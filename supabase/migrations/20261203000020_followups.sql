-- Onda 3, fatia 12: acompanhamento depois do atendimento (Blueprint §23, Roadmap §15).
-- O que o mercado entrega: lembrete de retorno solto, sem ligação com o atendimento, sem dono, sem fila e sem medir
-- se a pessoa voltou. O que o Bortys entrega: modelo de plano (passos com prazo) que vira tarefas na ficha do cliente,
-- cada tarefa com responsável e prazo, uma fila de trabalho que respeita a carteira, desfecho registrado como fato
-- operacional (nunca diagnóstico) e um indicador de continuidade com definição aberta.
-- Tudo passa por funções: as tabelas não têm acesso direto. Quem não enxerga o cliente não enxerga a tarefa.

insert into public.permissions (code, description) values
  ('followups.manage', 'Criar e editar modelos de acompanhamento e ver os indicadores de continuidade'),
  ('followups.work', 'Iniciar planos de acompanhamento e cumprir tarefas dos clientes que a pessoa enxerga');

create table public.care_templates (
  tenant_id  uuid not null references public.tenants (id),
  id         uuid not null default gen_random_uuid(),
  name       text not null check (length(btrim(name)) between 1 and 80),
  active     boolean not null default true,
  created_by uuid not null,
  created_at timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, name)
);

create table public.care_template_steps (
  tenant_id   uuid not null,
  template_id uuid not null,
  position    smallint not null check (position between 1 and 12),
  title       text not null check (length(btrim(title)) between 1 and 120),
  kind        text not null check (kind in ('contact', 'checkin', 'return')),
  offset_days integer not null check (offset_days between 0 and 730),
  primary key (tenant_id, template_id, position),
  foreign key (tenant_id, template_id) references public.care_templates (tenant_id, id) on delete cascade
);

create table public.care_plans (
  tenant_id   uuid not null,
  id          uuid not null default gen_random_uuid(),
  customer_id uuid not null,
  template_id uuid,
  title       text not null check (length(btrim(title)) between 1 and 120),
  status      text not null default 'active' check (status in ('active', 'completed', 'cancelled')),
  started_on  date not null,
  created_by  uuid not null,
  created_at  timestamptz not null default now(),
  ended_at    timestamptz,
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, template_id) references public.care_templates (tenant_id, id)
);
create index care_plans_customer_idx on public.care_plans (tenant_id, customer_id, status);

create table public.care_tasks (
  tenant_id     uuid not null,
  id            uuid not null default gen_random_uuid(),
  plan_id       uuid,
  customer_id   uuid not null,
  title         text not null check (length(btrim(title)) between 1 and 120),
  kind          text not null check (kind in ('contact', 'checkin', 'return')),
  due_on        date not null,
  assignee_id   uuid not null,
  status        text not null default 'open' check (status in ('open', 'done', 'skipped')),
  outcome       text check (outcome in ('reached', 'no_answer', 'returned', 'declined', 'rescheduled', 'other', 'cancelled')),
  note          text check (length(note) <= 500),
  done_at       timestamptz,
  done_by       uuid,
  created_by    uuid not null,
  created_at    timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, plan_id) references public.care_plans (tenant_id, id),
  foreign key (tenant_id, assignee_id) references public.memberships (tenant_id, id),
  check ((status = 'open') = (done_at is null)),
  check (status <> 'done' or outcome is not null)
);
create index care_tasks_queue_idx on public.care_tasks (tenant_id, status, due_on);
create index care_tasks_customer_idx on public.care_tasks (tenant_id, customer_id, due_on);
create index care_tasks_plan_idx on public.care_tasks (tenant_id, plan_id);
create index care_tasks_assignee_idx on public.care_tasks (tenant_id, assignee_id, status, due_on);
create index care_plans_template_idx on public.care_plans (tenant_id, template_id);

do $$
declare t text;
begin
  foreach t in array array['care_templates', 'care_template_steps', 'care_plans', 'care_tasks'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated, bortys_worker', t);
  end loop;
end $$;

-- Escrever exige o módulo de relacionamento ligado; ler o histórico continua possível com ele desligado.
create function app.require_followups(p_tenant uuid, p_code text) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, p_code);
  if not app.module_enabled(p_tenant, 'crm') then
    raise exception 'module crm is off' using errcode = '42501';
  end if;
end $$;
revoke all on function app.require_followups(uuid, text) from public, anon, authenticated;

-- ───────────── modelos ─────────────
create function public.save_care_template(p_tenant uuid, p_template uuid, p_name text, p_steps jsonb) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_id uuid := p_template;
  v_name text := btrim(coalesce(p_name, ''));
  v_step jsonb;
  v_pos smallint := 0;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_followups(p_tenant, 'followups.manage');
  if length(v_name) not between 1 and 80 then
    raise exception 'invalid name' using errcode = '22023';
  end if;
  if p_steps is null or jsonb_typeof(p_steps) <> 'array' or jsonb_array_length(p_steps) not between 1 and 12 then
    raise exception 'a template has 1 to 12 steps' using errcode = '22023';
  end if;
  for v_step in select * from jsonb_array_elements(p_steps) loop
    if jsonb_typeof(v_step) <> 'object'
       or jsonb_typeof(v_step -> 'title') is distinct from 'string'
       or length(btrim(v_step ->> 'title')) not between 1 and 120
       or (v_step ->> 'kind') not in ('contact', 'checkin', 'return')
       or jsonb_typeof(v_step -> 'offset_days') is distinct from 'number'
       or (v_step ->> 'offset_days') !~ '^[0-9]{1,3}$'
       or (v_step ->> 'offset_days')::int > 730 then
      raise exception 'invalid step' using errcode = '22023';
    end if;
  end loop;
  if v_id is null then
    insert into public.care_templates (tenant_id, name, created_by) values (p_tenant, v_name, app.uid())
    returning id into v_id;
  else
    update public.care_templates set name = v_name where tenant_id = p_tenant and id = v_id;
    if not found then raise exception 'unknown template' using errcode = '22023'; end if;
    delete from public.care_template_steps where tenant_id = p_tenant and template_id = v_id;
  end if;
  for v_step in select * from jsonb_array_elements(p_steps) loop
    v_pos := v_pos + 1;
    insert into public.care_template_steps (tenant_id, template_id, position, title, kind, offset_days)
    values (p_tenant, v_id, v_pos, btrim(v_step ->> 'title'), v_step ->> 'kind', (v_step ->> 'offset_days')::int);
  end loop;
  perform app.audit(p_tenant, 'care_template_saved', 'care_templates', v_id::text, null,
    jsonb_build_object('steps', v_pos), 'modelo de acompanhamento');
  return v_id;
exception when unique_violation then
  raise exception 'name already used' using errcode = '23505';
end $$;

create function public.set_care_template_active(p_tenant uuid, p_template uuid, p_active boolean) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_followups(p_tenant, 'followups.manage');
  update public.care_templates set active = coalesce(p_active, false) where tenant_id = p_tenant and id = p_template;
  if not found then raise exception 'unknown template' using errcode = '22023'; end if;
  perform app.audit(p_tenant, 'care_template_active', 'care_templates', p_template::text, null,
    jsonb_build_object('active', p_active), 'modelo ativado ou desativado');
end $$;

create function public.care_templates(p_tenant uuid)
returns table (id uuid, name text, active boolean, steps jsonb)
language plpgsql stable security definer set search_path = '' as
$$
begin
  if not (app.has_perm(p_tenant, 'followups.work') or app.has_perm(p_tenant, 'followups.manage')) then
    raise exception 'permission followups required' using errcode = '42501';
  end if;
  return query
  select t.id, t.name, t.active,
         coalesce((select jsonb_agg(jsonb_build_object('title', s.title, 'kind', s.kind, 'offset_days', s.offset_days)
                                    order by s.position)
                   from public.care_template_steps s where s.tenant_id = t.tenant_id and s.template_id = t.id), '[]'::jsonb)
  from public.care_templates t
  where t.tenant_id = p_tenant
  order by t.active desc, t.name, t.id
  limit 200;
end $$;

-- ───────────── planos e tarefas ─────────────
create function public.start_care_plan(p_tenant uuid, p_customer uuid, p_template uuid, p_start date default null)
returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_member uuid := app.my_membership(p_tenant);
  v_tpl public.care_templates;
  v_plan uuid;
  v_start date := coalesce(p_start, current_date);
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_followups(p_tenant, 'followups.work');
  if v_member is null or not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  select * into v_tpl from public.care_templates where tenant_id = p_tenant and id = p_template and active;
  if not found then raise exception 'unknown template' using errcode = '22023'; end if;
  if v_start < current_date - 30 or v_start > current_date + 365 then
    raise exception 'start date out of range' using errcode = '22023';
  end if;
  if (select count(*) from public.care_plans p
      where p.tenant_id = p_tenant and p.customer_id = p_customer and p.status = 'active') >= 5 then
    raise exception 'too many active plans' using errcode = '53400';
  end if;
  insert into public.care_plans (tenant_id, customer_id, template_id, title, started_on, created_by)
  values (p_tenant, p_customer, v_tpl.id, v_tpl.name, v_start, app.uid())
  returning id into v_plan;
  insert into public.care_tasks (tenant_id, plan_id, customer_id, title, kind, due_on, assignee_id, created_by)
  select p_tenant, v_plan, p_customer, s.title, s.kind, v_start + s.offset_days, v_member, app.uid()
  from public.care_template_steps s where s.tenant_id = p_tenant and s.template_id = v_tpl.id;
  perform app.audit(p_tenant, 'care_plan_started', 'care_plans', v_plan::text, null,
    jsonb_build_object('customer', p_customer, 'template', v_tpl.id), 'plano de acompanhamento');
  return v_plan;
end $$;

create function public.add_care_task(p_tenant uuid, p_customer uuid, p_title text, p_kind text, p_due date)
returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_member uuid := app.my_membership(p_tenant);
  v_id uuid;
begin
  perform app.require_followups(p_tenant, 'followups.work');
  if v_member is null or not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if length(btrim(coalesce(p_title, ''))) not between 1 and 120 or p_kind not in ('contact', 'checkin', 'return')
     or p_due is null or p_due < current_date - 30 or p_due > current_date + 730 then
    raise exception 'invalid task' using errcode = '22023';
  end if;
  if (select count(*) from public.care_tasks t
      where t.tenant_id = p_tenant and t.customer_id = p_customer and t.status = 'open') >= 100 then
    raise exception 'too many open tasks' using errcode = '53400';
  end if;
  insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by)
  values (p_tenant, p_customer, btrim(p_title), p_kind, p_due, v_member, app.uid()) returning id into v_id;
  return v_id;
end $$;

-- Cumprir ou dispensar uma tarefa. O desfecho é um fato operacional escolhido de uma lista; a observação é curta
-- e não substitui o prontuário.
create function public.finish_care_task(p_tenant uuid, p_task uuid, p_status text, p_outcome text default null,
  p_note text default null) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v public.care_tasks;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_followups(p_tenant, 'followups.work');
  if p_status not in ('done', 'skipped')
     or (p_status = 'done' and (p_outcome is null or p_outcome not in ('reached', 'no_answer', 'returned', 'declined', 'rescheduled', 'other')))
     or (p_status = 'skipped' and p_outcome is not null)
     or length(coalesce(p_note, '')) > 500 then
    raise exception 'invalid outcome' using errcode = '22023';
  end if;
  select * into v from public.care_tasks where tenant_id = p_tenant and id = p_task for update;
  if not found or v.status <> 'open' or not app.can_see_customer(p_tenant, v.customer_id) then
    raise exception 'unknown task' using errcode = '22023';
  end if;
  update public.care_tasks
  set status = p_status, outcome = p_outcome, note = nullif(btrim(coalesce(p_note, '')), ''), done_at = now(), done_by = app.uid()
  where tenant_id = p_tenant and id = p_task;
  if v.plan_id is not null and not exists (select 1 from public.care_tasks t
      where t.tenant_id = p_tenant and t.plan_id = v.plan_id and t.status = 'open') then
    update public.care_plans set status = 'completed', ended_at = now()
    where tenant_id = p_tenant and id = v.plan_id and status = 'active';
  end if;
  perform app.audit(p_tenant, 'care_task_finished', 'care_tasks', p_task::text, null,
    jsonb_build_object('customer', v.customer_id, 'status', p_status, 'outcome', p_outcome), 'tarefa de acompanhamento');
end $$;

-- Passar a tarefa para outra pessoa que também trabalha com acompanhamento e enxerga este cliente.
create function public.reassign_care_task(p_tenant uuid, p_task uuid, p_membership uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.care_tasks;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_followups(p_tenant, 'followups.work');
  select * into v from public.care_tasks where tenant_id = p_tenant and id = p_task for update;
  if not found or v.status <> 'open' or not app.can_see_customer(p_tenant, v.customer_id) then
    raise exception 'unknown task' using errcode = '22023';
  end if;
  -- quem recebe precisa ser membro ativo com a permissão e, em carteira, responsável pelo cliente
  if not exists (
       select 1 from public.memberships m
       join public.tenants t on t.id = m.tenant_id
       where m.tenant_id = p_tenant and m.id = p_membership and m.status = 'active'
         and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now())
         and exists (select 1 from public.role_assignments a
                     join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
                     where a.tenant_id = m.tenant_id and a.membership_id = m.id and a.unit_id is null
                       and (r.is_owner or exists (select 1 from public.role_permissions rp
                            where rp.tenant_id = r.tenant_id and rp.role_id = r.id and rp.permission_code = 'followups.work')))
         and (t.customer_visibility = 'shared'
              or exists (select 1 from public.customer_relationships cr
                         where cr.tenant_id = p_tenant and cr.customer_id = v.customer_id and cr.membership_id = m.id))) then
    raise exception 'that person cannot take this task' using errcode = '22023';
  end if;
  update public.care_tasks set assignee_id = p_membership where tenant_id = p_tenant and id = p_task;
  perform app.audit(p_tenant, 'care_task_reassigned', 'care_tasks', p_task::text, null,
    jsonb_build_object('customer', v.customer_id), 'tarefa passada a outra pessoa');
end $$;

create function public.cancel_care_plan(p_tenant uuid, p_plan uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.care_plans;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_followups(p_tenant, 'followups.work');
  select * into v from public.care_plans where tenant_id = p_tenant and id = p_plan for update;
  if not found or v.status <> 'active' or not app.can_see_customer(p_tenant, v.customer_id) then
    raise exception 'unknown plan' using errcode = '22023';
  end if;
  update public.care_tasks set status = 'skipped', outcome = 'cancelled', done_at = now(), done_by = app.uid()
  where tenant_id = p_tenant and plan_id = p_plan and status = 'open';
  update public.care_plans set status = 'cancelled', ended_at = now() where tenant_id = p_tenant and id = p_plan;
  perform app.audit(p_tenant, 'care_plan_cancelled', 'care_plans', p_plan::text, null,
    jsonb_build_object('customer', v.customer_id), 'plano cancelado');
end $$;

-- ───────────── leitura ─────────────
-- A fila: tarefas abertas dos clientes que a pessoa enxerga. `mine` = só as dela.
create function public.my_followup_queue(p_tenant uuid, p_scope text default 'mine')
returns table (task_id uuid, customer_id uuid, customer text, title text, kind text, due_on date, state text,
  mine boolean, plan_id uuid)
language plpgsql stable security definer set search_path = '' as
$$
declare v_member uuid := app.my_membership(p_tenant);
begin
  perform app.require_perm(p_tenant, 'followups.work');
  if p_scope not in ('mine', 'all') then
    raise exception 'invalid scope' using errcode = '22023';
  end if;
  if v_member is null or not app.has_perm(p_tenant, 'customers.read') then return; end if;
  return query
  select t.id, t.customer_id, c.name, t.title, t.kind, t.due_on,
         case when t.due_on < current_date then 'overdue' when t.due_on = current_date then 'today' else 'upcoming' end,
         t.assignee_id = v_member, t.plan_id
  from public.care_tasks t
  join public.customers c on c.tenant_id = t.tenant_id and c.id = t.customer_id
  where t.tenant_id = p_tenant and t.status = 'open'
    and (p_scope = 'all' or t.assignee_id = v_member)
    and (p_tenant = any (app.shared_tenants())
         or t.customer_id in (select p.customer_id from app.my_portfolio() p where p.tenant_id = p_tenant))
  order by t.due_on, t.created_at, t.id
  limit 300;
end $$;

create function public.customer_followups(p_tenant uuid, p_customer uuid)
returns table (task_id uuid, plan_id uuid, plan_title text, plan_status text, title text, kind text, due_on date,
  status text, outcome text, note text, done_at timestamptz, mine boolean)
language plpgsql stable security definer set search_path = '' as
$$
declare v_member uuid := app.my_membership(p_tenant);
begin
  perform app.require_perm(p_tenant, 'followups.work');
  if not app.can_see_customer(p_tenant, p_customer) then return; end if;
  return query
  select t.id, t.plan_id, p.title, p.status, t.title, t.kind, t.due_on, t.status, t.outcome, t.note, t.done_at,
         t.assignee_id = v_member
  from public.care_tasks t
  left join public.care_plans p on p.tenant_id = t.tenant_id and p.id = t.plan_id
  where t.tenant_id = p_tenant and t.customer_id = p_customer
  order by (t.status = 'open') desc, t.due_on desc, t.id
  limit 200;
end $$;

-- Indicadores de continuidade, com a definição à vista:
--   no prazo = cumprida até o dia do prazo; atrasada = cumprida depois ou ainda aberta e vencida;
--   continuidade = cumpridas ÷ (cumpridas + dispensadas + abertas vencidas); retorno = desfecho «voltou» ÷ tarefas de retorno cumpridas.
-- Só números da empresa, sem ficha de ninguém.
create function public.followup_metrics(p_tenant uuid, p_days int default 90)
returns table (template text, planned bigint, on_time bigint, late bigint, skipped bigint, overdue_open bigint,
  returned bigint, return_tasks_done bigint)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'followups.manage');
  if p_days is null or p_days < 1 or p_days > 366 then
    raise exception 'period must be between 1 and 366 days' using errcode = '22023';
  end if;
  return query
  select coalesce(p.title, 'avulsa'),
         count(*)::bigint,
         count(*) filter (where t.status = 'done' and t.done_at::date <= t.due_on)::bigint,
         count(*) filter (where t.status = 'done' and t.done_at::date > t.due_on)::bigint,
         count(*) filter (where t.status = 'skipped' and t.outcome is distinct from 'cancelled')::bigint,
         count(*) filter (where t.status = 'open' and t.due_on < current_date)::bigint,
         count(*) filter (where t.status = 'done' and t.kind = 'return' and t.outcome = 'returned')::bigint,
         count(*) filter (where t.status = 'done' and t.kind = 'return')::bigint
  from public.care_tasks t
  left join public.care_plans p on p.tenant_id = t.tenant_id and p.id = t.plan_id
  where t.tenant_id = p_tenant and t.due_on >= current_date - p_days and t.due_on <= current_date
    and not (t.status = 'skipped' and t.outcome = 'cancelled')
  group by coalesce(p.title, 'avulsa')
  order by 1
  limit 200;
end $$;

revoke all on function public.save_care_template(uuid, uuid, text, jsonb), public.set_care_template_active(uuid, uuid, boolean),
  public.care_templates(uuid), public.start_care_plan(uuid, uuid, uuid, date), public.add_care_task(uuid, uuid, text, text, date),
  public.finish_care_task(uuid, uuid, text, text, text), public.reassign_care_task(uuid, uuid, uuid),
  public.cancel_care_plan(uuid, uuid), public.my_followup_queue(uuid, text), public.customer_followups(uuid, uuid),
  public.followup_metrics(uuid, int) from public, anon;
grant execute on function public.save_care_template(uuid, uuid, text, jsonb), public.set_care_template_active(uuid, uuid, boolean),
  public.care_templates(uuid), public.start_care_plan(uuid, uuid, uuid, date), public.add_care_task(uuid, uuid, text, text, date),
  public.finish_care_task(uuid, uuid, text, text, text), public.reassign_care_task(uuid, uuid, uuid),
  public.cancel_care_plan(uuid, uuid), public.my_followup_queue(uuid, text), public.customer_followups(uuid, uuid),
  public.followup_metrics(uuid, int) to authenticated;
