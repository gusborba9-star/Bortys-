-- Etapa 3 / I-3: automações configuráveis, com ações internas, idempotência e limites.
-- O worker só executa ações fixas; nenhuma regra pode executar SQL, chamar URL ou alterar o estado do negócio.
-- As ações v1 criam tarefas internas ou notificações. Elas não emitem eventos e, portanto, não formam ciclos.

create table public.automation_rules (
  tenant_id     uuid not null references public.tenants (id),
  id            uuid not null default gen_random_uuid(),
  name          text not null check (length(btrim(name)) between 3 and 80),
  event_type    text not null check (event_type in (
    'work_orders.status_changed',
    'quotes.status_changed',
    'bookings.status_changed',
    'service_requests.status_changed',
    'customers.status_changed'
  )),
  conditions    jsonb not null default '{}'::jsonb check (jsonb_typeof(conditions) = 'object'),
  action_type   text not null check (action_type in ('notify_internal', 'create_followup_task')),
  action_config jsonb not null check (jsonb_typeof(action_config) = 'object'),
  enabled       boolean not null default true,
  rule_version  int not null default 1 check (rule_version > 0),
  created_at    timestamptz not null default now(),
  created_by    uuid,
  updated_at    timestamptz not null default now(),
  updated_by    uuid,
  primary key (tenant_id, id),
  unique (tenant_id, id)
);
create unique index automation_rules_name on public.automation_rules (tenant_id, lower(btrim(name)));
create index automation_rules_event on public.automation_rules (tenant_id, event_type) where enabled;

create table public.automation_runs (
  tenant_id    uuid not null references public.tenants (id),
  id           uuid not null default gen_random_uuid(),
  rule_id      uuid not null,
  event_id     uuid not null, -- vínculo lógico com outbox_events (sem FK: a tabela do outbox não tem unicidade por tenant)
  event_type   text not null,
  rule_version int not null,
  outcome      text not null check (outcome in ('succeeded', 'skipped', 'rate_limited')),
  details      jsonb not null default '{}'::jsonb check (jsonb_typeof(details) = 'object'),
  created_at   timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, rule_id, event_id),
  foreign key (tenant_id, rule_id) references public.automation_rules (tenant_id, id)
);
create index automation_runs_rule on public.automation_runs (tenant_id, rule_id);
create index automation_runs_recent on public.automation_runs (tenant_id, created_at desc);
create index automation_runs_event on public.automation_runs (tenant_id, event_id);

create table public.automation_tasks (
  tenant_id    uuid not null references public.tenants (id),
  id           uuid not null default gen_random_uuid(),
  rule_id      uuid not null,
  event_id     uuid not null, -- vínculo lógico com outbox_events (sem FK: a tabela do outbox não tem unicidade por tenant)
  related_type text not null check (related_type in ('work_orders','quotes','bookings','service_requests','customers')),
  related_id   uuid not null,
  unit_id      uuid,
  customer_id  uuid,
  title        text not null check (length(btrim(title)) between 3 and 120),
  description  text check (description is null or length(description) <= 300),
  due_at       timestamptz not null,
  status       text not null default 'open' check (status in ('open','done','cancelled')),
  created_at   timestamptz not null default now(),
  completed_at timestamptz,
  primary key (tenant_id, id),
  unique (tenant_id, rule_id, event_id),
  foreign key (tenant_id, rule_id) references public.automation_rules (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  check ((status = 'done') = (completed_at is not null))
);
create index automation_tasks_due on public.automation_tasks (tenant_id, status, due_at);
create index automation_tasks_unit on public.automation_tasks (tenant_id, unit_id);
create index automation_tasks_customer on public.automation_tasks (tenant_id, customer_id);

create table public.automation_notifications (
  tenant_id    uuid not null references public.tenants (id),
  id           uuid not null default gen_random_uuid(),
  rule_id      uuid not null,
  event_id     uuid not null, -- vínculo lógico com outbox_events (sem FK: a tabela do outbox não tem unicidade por tenant)
  title        text not null check (length(btrim(title)) between 3 and 120),
  body         text not null check (length(body) between 1 and 300),
  severity     text not null default 'info' check (severity in ('info','warning')),
  read_at      timestamptz,
  read_by      uuid,
  created_at   timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, rule_id, event_id),
  foreign key (tenant_id, rule_id) references public.automation_rules (tenant_id, id)
);
create index automation_notifications_rule on public.automation_notifications (tenant_id, rule_id);
create index automation_notifications_recent on public.automation_notifications (tenant_id, created_at desc);

do $$
declare t text;
begin
  foreach t in array array['automation_rules', 'automation_tasks', 'automation_notifications', 'automation_runs'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated, service_role', t);
    execute format('create trigger no_truncate before truncate on public.%I
                    for each statement execute function app.forbid_change()', t);
  end loop;
  -- regras e avisos são configuração/registro da empresa (como o catálogo); só a tarefa, que tem unidade, segue a fila
  create trigger a0_account_gate before insert or update or delete on public.automation_tasks
    for each row execute function app.gate_account_writes();
  -- a tarefa tem unidade e cliente: segue o estado da unidade (como as demais tabelas operacionais) e a trava de titular apagado
  create trigger q_unit_state after insert or update or delete on public.automation_tasks
    for each row execute function app.guard_unit_state();
  create trigger b_guard_erased before insert or update or delete on public.automation_tasks
    for each row execute function app.guard_erased();
  create trigger append_only before update or delete on public.automation_runs
    for each row execute function app.forbid_change();
end $$;

create function public.save_automation_rule(
  p_tenant uuid,
  p_rule_id uuid,
  p_name text,
  p_event_type text,
  p_conditions jsonb,
  p_action_type text,
  p_action_config jsonb
) returns uuid
language plpgsql security definer set search_path = ''
as $$
declare
  v_id uuid;
  v_old public.automation_rules;
  v_conditions jsonb := coalesce(p_conditions, '{}'::jsonb);
  v_config jsonb := p_action_config;
  v_due int;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_name is null or length(btrim(p_name)) not between 3 and 80
     or p_event_type is null or p_event_type not in ('work_orders.status_changed','quotes.status_changed','bookings.status_changed',
                             'service_requests.status_changed','customers.status_changed')
     or p_action_type is null or p_action_type not in ('notify_internal','create_followup_task')
     or jsonb_typeof(v_conditions) <> 'object'
     or v_config is null or jsonb_typeof(v_config) <> 'object' then
    raise exception 'invalid automation rule' using errcode = '22023';
  end if;

  if exists (select 1 from jsonb_object_keys(v_conditions) as keys(key) where keys.key not in ('from','to','unit_id')) then
    raise exception 'unsupported automation condition' using errcode = '22023';
  end if;
  if (v_conditions ? 'from' and (jsonb_typeof(v_conditions -> 'from') <> 'string'
      or length(v_conditions ->> 'from') > 40))
     or (v_conditions ? 'to' and (jsonb_typeof(v_conditions -> 'to') <> 'string'
      or length(v_conditions ->> 'to') > 40)) then
    raise exception 'invalid status condition' using errcode = '22023';
  end if;
  if v_conditions ? 'unit_id' then
    if jsonb_typeof(v_conditions -> 'unit_id') <> 'string'
       or app.try_uuid(v_conditions ->> 'unit_id') is null
       or not exists (select 1 from public.units u
                       where u.tenant_id = p_tenant and u.id = app.try_uuid(v_conditions ->> 'unit_id')) then
      raise exception 'invalid automation unit scope' using errcode = '22023';
    end if;
  end if;

  if jsonb_typeof(v_config -> 'title') is distinct from 'string'
     or length(btrim(v_config ->> 'title')) not between 3 and 120 then
    raise exception 'automation action needs a valid title' using errcode = '22023';
  end if;
  if p_action_type = 'notify_internal' then
    if exists (select 1 from jsonb_object_keys(v_config) as keys(key) where keys.key not in ('title','severity'))
       or (v_config ? 'severity' and jsonb_typeof(v_config -> 'severity') is distinct from 'string')
       or coalesce(v_config ->> 'severity','info') not in ('info','warning') then
      raise exception 'invalid internal notification configuration' using errcode = '22023';
    end if;
  else
    if exists (select 1 from jsonb_object_keys(v_config) as keys(key) where keys.key not in ('title','description','due_in_hours'))
       or (v_config ? 'description' and (jsonb_typeof(v_config -> 'description') is distinct from 'string'
           or length(v_config ->> 'description') > 300))
       or jsonb_typeof(v_config -> 'due_in_hours') is distinct from 'number'
       or (v_config ->> 'due_in_hours') !~ '^[0-9]{1,3}$' then
      raise exception 'invalid follow-up task configuration' using errcode = '22023';
    end if;
    v_due := (v_config ->> 'due_in_hours')::int;
    if v_due not between 1 and 720 then
      raise exception 'follow-up deadline must be between 1 and 720 hours' using errcode = '22023';
    end if;
  end if;

  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(p_tenant::text || ':automation-rules', 0)
  );
  if p_rule_id is null then
    if (select count(*) from public.automation_rules r where r.tenant_id = p_tenant) >= 20 then
      raise exception 'automation rule limit reached' using errcode = '23514';
    end if;
    insert into public.automation_rules
      (tenant_id,name,event_type,conditions,action_type,action_config,created_by,updated_by)
    values (p_tenant,btrim(p_name),p_event_type,v_conditions,p_action_type,v_config,app.uid(),app.uid())
    returning id into v_id;
    perform app.audit(p_tenant,'automation_rule_created','automation_rules',v_id::text,null,
      jsonb_build_object('name',btrim(p_name),'event_type',p_event_type,'action_type',p_action_type),'regra de automação');
  else
    select * into v_old from public.automation_rules r
     where r.tenant_id = p_tenant and r.id = p_rule_id for update;
    if not found then raise exception 'unknown automation rule' using errcode = '22023'; end if;
    update public.automation_rules set name=btrim(p_name),event_type=p_event_type,conditions=v_conditions,
      action_type=p_action_type,action_config=v_config,rule_version=rule_version+1,
      updated_at=clock_timestamp(),updated_by=app.uid()
     where tenant_id=p_tenant and id=p_rule_id;
    v_id := p_rule_id;
    perform app.audit(p_tenant,'automation_rule_updated','automation_rules',v_id::text,
      jsonb_build_object('name',v_old.name,'event_type',v_old.event_type,'action_type',v_old.action_type,'version',v_old.rule_version),
      jsonb_build_object('name',btrim(p_name),'event_type',p_event_type,'action_type',p_action_type,'version',v_old.rule_version+1),
      'regra de automação');
  end if;
  return v_id;
end $$;

create function public.set_automation_rule_enabled(p_tenant uuid, p_rule_id uuid, p_enabled boolean) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare v_old boolean;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_enabled is null then raise exception 'enabled is required' using errcode = '22023'; end if;
  select enabled into v_old from public.automation_rules
   where tenant_id=p_tenant and id=p_rule_id for update;
  if not found then raise exception 'unknown automation rule' using errcode = '22023'; end if;
  if v_old = p_enabled then return false; end if;
  update public.automation_rules set enabled=p_enabled,rule_version=rule_version+1,updated_at=clock_timestamp(),updated_by=app.uid()
   where tenant_id=p_tenant and id=p_rule_id;
  perform app.audit(p_tenant,'automation_rule_toggled','automation_rules',p_rule_id::text,
    jsonb_build_object('enabled',v_old),jsonb_build_object('enabled',p_enabled,'version',(select rule_version from public.automation_rules where tenant_id=p_tenant and id=p_rule_id)),'ativação de automação');
  return true;
end $$;

create function public.set_automation_task_status(p_tenant uuid, p_task_id uuid, p_status text) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare v_old text;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_status is null or p_status not in ('open','done','cancelled') then
    raise exception 'invalid automation task status' using errcode = '22023';
  end if;
  select status into v_old from public.automation_tasks
   where tenant_id=p_tenant and id=p_task_id for update;
  if not found then raise exception 'unknown automation task' using errcode = '22023'; end if;
  if v_old = p_status then return false; end if;
  update public.automation_tasks set status=p_status,
    completed_at=case when p_status='done' then clock_timestamp() else null end
   where tenant_id=p_tenant and id=p_task_id;
  perform app.audit(p_tenant,'automation_task_status_changed','automation_tasks',p_task_id::text,
    jsonb_build_object('status',v_old),jsonb_build_object('status',p_status),'tarefa de automação');
  return true;
end $$;

create function public.mark_automation_notification_read(p_tenant uuid, p_notification_id uuid) returns boolean
language plpgsql security definer set search_path = ''
as $$
begin
  perform app.require_write(p_tenant, 'catalog.read', null);
  update public.automation_notifications set read_at=clock_timestamp(),read_by=app.uid()
   where tenant_id=p_tenant and id=p_notification_id and read_at is null;
  return found;
end $$;

create function public.automation_dashboard(p_tenant uuid) returns jsonb
language plpgsql stable security definer set search_path = ''
as $$
begin
  if not app.has_perm(p_tenant,'catalog.read',null) and not app.has_perm(p_tenant,'catalog.write',null) then
    raise exception 'permission catalog.read required' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'can_manage',app.has_perm(p_tenant,'catalog.write',null),
    'rules',coalesce((select jsonb_agg(x.row_data order by x.created_at desc) from (
      select jsonb_build_object('id',r.id,'name',r.name,'event_type',r.event_type,'conditions',r.conditions,
        'action_type',r.action_type,'action_config',r.action_config,'enabled',r.enabled,'rule_version',r.rule_version,
        'created_at',r.created_at) as row_data,r.created_at
      from public.automation_rules r where r.tenant_id=p_tenant order by r.created_at desc limit 50
    ) x),'[]'::jsonb),
    'runs',coalesce((select jsonb_agg(x.row_data order by x.created_at desc) from (
      select jsonb_build_object('id',r.id,'rule_id',r.rule_id,'rule_name',ar.name,'event_type',r.event_type,'outcome',r.outcome,
        'details',r.details,'created_at',r.created_at) as row_data,r.created_at
      from public.automation_runs r join public.automation_rules ar on ar.tenant_id=r.tenant_id and ar.id=r.rule_id where r.tenant_id=p_tenant order by r.created_at desc limit 50
    ) x),'[]'::jsonb),
    'tasks',coalesce((select jsonb_agg(x.row_data order by x.due_at asc) from (
      select jsonb_build_object('id',t.id,'rule_id',t.rule_id,'related_type',t.related_type,'related_id',t.related_id,
        'title',t.title,'description',t.description,
        'due_at',t.due_at,'status',t.status,'created_at',t.created_at) as row_data,t.due_at
      from public.automation_tasks t where t.tenant_id=p_tenant and t.status='open'
      order by t.due_at asc limit 50
    ) x),'[]'::jsonb),
    'notifications',coalesce((select jsonb_agg(x.row_data order by x.created_at desc) from (
      select jsonb_build_object('id',n.id,'rule_id',n.rule_id,'title',n.title,'body',n.body,
        'severity',n.severity,'read_at',n.read_at,'created_at',n.created_at) as row_data,n.created_at
      from public.automation_notifications n where n.tenant_id=p_tenant
      order by n.created_at desc limit 50
    ) x),'[]'::jsonb)
  );
end $$;

create function app.process_automation_event(p_event public.outbox_events) returns void
language plpgsql security definer set search_path = ''
as $$
declare
  v_rule public.automation_rules;
  v_run uuid;
  v_unit uuid;
  v_customer uuid;
  v_match boolean;
  v_count int;
  v_due int;
  v_body text;
  v_outcome text;
  v_reason text;
  v_related_found boolean;
begin
  for v_rule in
    select * from public.automation_rules r
     where r.tenant_id=p_event.tenant_id and r.event_type=p_event.event_type and r.enabled
     order by r.created_at,r.id
  loop
    v_match := true;
    v_reason := null;
    v_unit := null;
    v_customer := null;
    v_related_found := true;

    if v_rule.conditions ? 'from' and (v_rule.conditions ->> 'from') is distinct from (p_event.payload ->> 'from') then
      v_match := false;
    end if;
    if v_rule.conditions ? 'to' and (v_rule.conditions ->> 'to') is distinct from (p_event.payload ->> 'to') then
      v_match := false;
    end if;
    if v_rule.conditions ? 'unit_id' and (v_rule.conditions ->> 'unit_id') is distinct from (p_event.payload ->> 'unit_id') then
      v_match := false;
    end if;

    if v_rule.action_type='create_followup_task' then
      if p_event.aggregate_type='work_orders' then
        select w.unit_id,w.customer_id into v_unit,v_customer from public.work_orders w
         where w.tenant_id=p_event.tenant_id and w.id=p_event.aggregate_id;
        v_related_found := found;
      elsif p_event.aggregate_type='quotes' then
        select q.unit_id,q.customer_id into v_unit,v_customer from public.quotes q
         where q.tenant_id=p_event.tenant_id and q.id=p_event.aggregate_id;
        v_related_found := found;
      elsif p_event.aggregate_type='bookings' then
        select b.unit_id,b.customer_id into v_unit,v_customer from public.bookings b
         where b.tenant_id=p_event.tenant_id and b.id=p_event.aggregate_id;
        v_related_found := found;
      elsif p_event.aggregate_type='service_requests' then
        select r.unit_id,r.customer_id into v_unit,v_customer from public.service_requests r
         where r.tenant_id=p_event.tenant_id and r.id=p_event.aggregate_id;
        v_related_found := found;
      elsif p_event.aggregate_type='customers' then
        v_customer := p_event.aggregate_id;
        v_related_found := exists (select 1 from public.customers c
          where c.tenant_id=p_event.tenant_id and c.id=p_event.aggregate_id);
      else
        v_related_found := false;
      end if;
      if not v_related_found then
        v_reason := 'related_record_missing';
      elsif v_unit is not null and not exists (select 1 from public.units u
        where u.tenant_id=p_event.tenant_id and u.id=v_unit and u.state='active') then
        v_reason := 'unit_inactive';
      elsif v_customer is not null and exists (select 1 from public.customers c
        where c.tenant_id=p_event.tenant_id and c.id=v_customer and c.erased_at is not null) then
        v_reason := 'customer_erased';
      end if;
    end if;

    if not exists (select 1 from public.tenants t where t.id=p_event.tenant_id and t.status='active') then
      v_reason := 'tenant_inactive';
    end if;

    perform pg_catalog.pg_advisory_xact_lock(
      pg_catalog.hashtextextended(p_event.tenant_id::text || ':automation-rate', 0)
    );
    select count(*)::int into v_count from public.automation_runs r
     where r.tenant_id=p_event.tenant_id and r.outcome='succeeded'
       and r.created_at >= clock_timestamp() - interval '1 hour';

    if not v_match then
      v_outcome := 'skipped';
      v_reason := 'conditions_not_matched';
    elsif v_reason is not null then
      v_outcome := 'skipped';
    elsif v_count >= 200 then
      v_outcome := 'rate_limited';
      v_reason := 'tenant_hourly_limit';
    else
      v_outcome := 'succeeded';
    end if;

    v_run := null;
    insert into public.automation_runs (tenant_id,rule_id,event_id,event_type,rule_version,outcome,details)
    values (p_event.tenant_id,v_rule.id,p_event.id,p_event.event_type,v_rule.rule_version,v_outcome,
      jsonb_build_object('from',p_event.payload ->> 'from','to',p_event.payload ->> 'to',
                         'reason',v_reason))
    on conflict (tenant_id,rule_id,event_id) do nothing
    returning id into v_run;
    if v_run is null or v_outcome <> 'succeeded' then
      continue;
    end if;

    if v_rule.action_type='notify_internal' then
      v_body := concat('Evento ',p_event.event_type,': ',
        coalesce(p_event.payload ->> 'from','(vazio)'),' → ',
        coalesce(p_event.payload ->> 'to','(vazio)'));
      insert into public.automation_notifications (tenant_id,rule_id,event_id,title,body,severity)
      values (p_event.tenant_id,v_rule.id,p_event.id,v_rule.action_config ->> 'title',v_body,
        coalesce(v_rule.action_config ->> 'severity','info'))
      on conflict (tenant_id,rule_id,event_id) do nothing;
    else
      v_due := (v_rule.action_config ->> 'due_in_hours')::int;
      insert into public.automation_tasks
        (tenant_id,rule_id,event_id,related_type,related_id,unit_id,customer_id,title,description,due_at)
      values (p_event.tenant_id,v_rule.id,p_event.id,p_event.aggregate_type,p_event.aggregate_id,
        v_unit,v_customer,v_rule.action_config ->> 'title',
        nullif(v_rule.action_config ->> 'description',''),
        p_event.occurred_at + make_interval(hours => v_due))
      on conflict (tenant_id,rule_id,event_id) do nothing;
    end if;

    perform app.audit(p_event.tenant_id,'automation_executed','automation_rules',v_rule.id::text,null,
      jsonb_build_object('event_id',p_event.id,'event_type',p_event.event_type,'action_type',v_rule.action_type),
      'execução de automação');
  end loop;
end $$;

insert into app.event_handlers (event_type,consumer,handler) values
  ('work_orders.status_changed','automation_rules','process_automation_event'),
  ('quotes.status_changed','automation_rules','process_automation_event'),
  ('bookings.status_changed','automation_rules','process_automation_event'),
  ('service_requests.status_changed','automation_rules','process_automation_event'),
  ('customers.status_changed','automation_rules','process_automation_event')
on conflict (event_type,consumer) do nothing;

revoke all on function app.process_automation_event(public.outbox_events) from public, anon, authenticated, service_role;
revoke all on function public.save_automation_rule(uuid,uuid,text,text,jsonb,text,jsonb),
  public.set_automation_rule_enabled(uuid,uuid,boolean),
  public.set_automation_task_status(uuid,uuid,text),
  public.mark_automation_notification_read(uuid,uuid),
  public.automation_dashboard(uuid) from public, anon;
grant execute on function public.save_automation_rule(uuid,uuid,text,text,jsonb,text,jsonb),
  public.set_automation_rule_enabled(uuid,uuid,boolean),
  public.set_automation_task_status(uuid,uuid,text),
  public.mark_automation_notification_read(uuid,uuid),
  public.automation_dashboard(uuid) to authenticated;

comment on table public.automation_rules is 'Regras de automação por tenant, evento, condições limitadas e ação autorizada.';
comment on table public.automation_runs is 'Execução idempotente de uma regra para um evento do outbox.';
comment on table public.automation_tasks is 'Tarefas internas criadas por automações; não alteram o estado do domínio.';
comment on table public.automation_notifications is 'Notificações internas criadas por automações; sem envio externo.';

-- Privacidade: a tarefa liga um titular a um evento de atendimento (cliente, ordem, data), portanto é dado pessoal.
-- Exclusão atendida: o que está aberto é cancelado e o histórico fica trancado (como as tarefas de cuidado);
-- fim da guarda (purge_customer): as tarefas do titular são apagadas. Avisos e execuções não guardam titular.
create function app.automation_tasks_on_erasure() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  update public.automation_tasks set status = 'cancelled'
  where tenant_id = new.tenant_id and customer_id = new.id and status = 'open';
  return null;
end $$;
revoke all on function app.automation_tasks_on_erasure() from public, anon, authenticated, service_role;
create trigger automation_tasks_erasure after update of erased_at on public.customers
  for each row when (old.erased_at is null and new.erased_at is not null)
  execute function app.automation_tasks_on_erasure();

create function app.automation_tasks_on_purge() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  delete from public.automation_tasks where tenant_id = new.tenant_id and customer_id = new.id;
  return null;
end $$;
revoke all on function app.automation_tasks_on_purge() from public, anon, authenticated, service_role;
create trigger automation_tasks_purge after update of purged_at on public.customers
  for each row when (old.purged_at is null and new.purged_at is not null)
  execute function app.automation_tasks_on_purge();


-- Acesso do titular: a cópia dos dados inclui as tarefas automáticas ligadas a ele.
create or replace function public.customer_data_export(p_tenant uuid, p_customer uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v jsonb;
begin
  perform app.require_privacy(p_tenant);
  if not exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  select jsonb_build_object(
    'customer', (select jsonb_build_object('name', c.name, 'phone', c.phone, 'email', c.email, 'birth_date', c.birth_date, 'status', c.status, 'created_at', c.created_at)
                 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer),
    'assets', coalesce((select jsonb_agg(jsonb_build_object('kind', a.kind, 'label', a.label, 'attributes', a.attributes) order by a.label, a.id)
                        from public.customer_assets a where a.tenant_id = p_tenant and a.customer_id = p_customer), '[]'::jsonb),
    'consents', coalesce((select jsonb_agg(jsonb_build_object('purpose', k.purpose, 'channel', k.channel, 'granted', k.granted, 'recorded_at', k.recorded_at, 'origin', k.origin) order by k.recorded_at, k.id)
                          from public.consent_records k where k.tenant_id = p_tenant and k.customer_id = p_customer), '[]'::jsonb),
    'reports', coalesce((select jsonb_agg(jsonb_build_object('kind', x.kind, 'body', x.body, 'created_at', x.created_at) order by x.created_at, x.id)
                         from public.customer_reports x where x.tenant_id = p_tenant and x.customer_id = p_customer), '[]'::jsonb),
    'replies', coalesce((select jsonb_agg(jsonb_build_object('body', y.body, 'created_at', y.created_at) order by y.created_at, y.id)
                         from public.channel_replies y where y.tenant_id = p_tenant and y.customer_id = p_customer), '[]'::jsonb),
    'checkins', coalesce((select jsonb_agg(jsonb_build_object('purpose', z.purpose, 'note', z.note, 'asked_at', z.asked_at, 'answer', z.answer, 'answer_note', z.answer_note, 'answered_at', z.answered_at) order by z.asked_at, z.id)
                          from public.channel_checkins z where z.tenant_id = p_tenant and z.customer_id = p_customer), '[]'::jsonb),
    'plans', coalesce((select jsonb_agg(jsonb_build_object('title', p.title, 'status', p.status, 'started_on', p.started_on) order by p.created_at, p.id)
                       from public.care_plans p where p.tenant_id = p_tenant and p.customer_id = p_customer), '[]'::jsonb),
    'tasks', coalesce((select jsonb_agg(jsonb_build_object('title', t.title, 'kind', t.kind, 'status', t.status, 'outcome', t.outcome, 'due_on', t.due_on, 'done_at', t.done_at, 'note', t.note) order by t.created_at, t.id)
                       from public.care_tasks t where t.tenant_id = p_tenant and t.customer_id = p_customer), '[]'::jsonb),
    'automation_tasks', coalesce((select jsonb_agg(jsonb_build_object('title', a.title, 'status', a.status, 'related_type', a.related_type, 'due_at', a.due_at, 'created_at', a.created_at) order by a.created_at, a.id)
                                  from public.automation_tasks a where a.tenant_id = p_tenant and a.customer_id = p_customer), '[]'::jsonb),
    'closures', coalesce((select jsonb_agg(jsonb_build_object('reason', q.reason, 'continuity', q.continuity, 'announced_at', q.announced_at, 'notice_until', q.notice_until, 'status', q.status) order by q.announced_at, q.id)
                          from public.care_closures q where q.tenant_id = p_tenant and q.customer_id = p_customer), '[]'::jsonb))
  into v;
  perform app.audit(p_tenant, 'customer_data_exported', 'customers', p_customer::text, null,
    jsonb_build_object('sections', (select count(*) from jsonb_object_keys(v))), 'cópia dos dados do titular gerada');
  return v;
end $$;

-- Defeito encontrado ao testar o purge: linhas de orçamento já enviado/aprovado/encerrado só podiam ser alteradas com o
-- orçamento em rascunho, então o fim da guarda (app.purge_customer) falhava para quem tinha qualquer orçamento fechado.
-- Só a exclusão de titular (app.erasing) apaga essas linhas; todo o resto continua exigindo rascunho e permissão.
create or replace function app.guard_quote_line() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_line public.quote_lines; v_status text;
begin
  if tg_op = 'DELETE' and coalesce(pg_catalog.current_setting('app.erasing', true), '') = 'on' then
    return old;
  end if;
  if tg_op = 'DELETE' then v_line := old; else v_line := new; end if;
  perform app.require_write(v_line.tenant_id, 'quotes.write', v_line.unit_id);
  if tg_op = 'UPDATE' and (new.quote_id <> old.quote_id or new.unit_id <> old.unit_id) then
    raise exception 'line cannot move between quotes' using errcode = '23514';
  end if;
  -- bloqueio do orçamento serializa inclusão de linha com envio
  select status into v_status from public.quotes
  where tenant_id = v_line.tenant_id and unit_id = v_line.unit_id and id = v_line.quote_id for update;
  if v_status is distinct from 'draft' then
    raise exception 'lines can only change while the quote is a draft' using errcode = '23514';
  end if;
  if tg_op = 'DELETE' then return old; end if;
  return new;
end $$;

-- Mesma causa: o total do orçamento é recalculado a cada linha apagada, e o orçamento fechado é imutável.
-- Na exclusão de titular o orçamento inteiro será apagado em seguida; o total deixa de importar.
create or replace function app.recompute_quote_total() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_tenant uuid; v_quote uuid;
begin
  if tg_op = 'DELETE' and coalesce(pg_catalog.current_setting('app.erasing', true), '') = 'on' then
    return null;
  end if;
  if tg_op = 'DELETE' then v_tenant := old.tenant_id; v_quote := old.quote_id;
  else v_tenant := new.tenant_id; v_quote := new.quote_id; end if;
  update public.quotes q set total_cents = coalesce((
      select sum(round(l.quantity * l.unit_price_cents))::bigint from public.quote_lines l
      where l.tenant_id = v_tenant and l.quote_id = v_quote), 0)
  where q.tenant_id = v_tenant and q.id = v_quote;
  return null;
end $$;

-- Cópia da empresa: as tabelas de campos, presets e automações entram na exportação (registro único em app.export_sections).
create or replace function app.export_sections() returns table (section text, kind text, omit text[])
language sql immutable set search_path = '' as
$$
  select * from (values
    ('activity_preset_items', 'row', '{}'),
    ('activity_preset_recipes', 'row', '{}'),
    ('agenda_absences', 'uuid', '{}'),
    ('agenda_hours', 'uuid', '{}'),
    ('applied_activity_presets', 'row', '{}'),
    ('attachments', 'uuid', '{storage_key}'),
    ('audit_events', 'bigint', '{}'::text[]),
    ('automation_notifications', 'uuid', '{}'),
    ('automation_rules', 'uuid', '{}'),
    ('automation_runs', 'uuid', '{}'),
    ('automation_tasks', 'uuid', '{}'),
    ('bookings', 'uuid', '{}'),
    ('care_closures', 'uuid', '{}'),
    ('care_plans', 'uuid', '{}'),
    ('care_tasks', 'uuid', '{}'),
    ('care_template_steps', 'row', '{}'),
    ('care_templates', 'uuid', '{}'),
    ('catalog_items', 'uuid', '{}'),
    ('channel_checkins', 'uuid', '{}'),
    ('channel_events', 'uuid', '{}'),
    ('channel_holds', 'row', '{}'),
    ('channel_mutes', 'row', '{}'),
    ('channel_policies', 'row', '{}'),
    ('channel_replies', 'uuid', '{}'),
    ('channel_requests', 'uuid', '{}'),
    ('consent_records', 'uuid', '{}'),
    ('conversations', 'uuid', '{}'),
    ('customer_accesses', 'uuid', '{}'),
    ('customer_assets', 'uuid', '{}'),
    ('customer_guardians', 'uuid', '{cpf,declared_ip}'),
    ('customer_imports', 'uuid', '{}'),
    ('customer_links', 'uuid', '{token_hash}'),
    ('customer_relationships', 'row', '{}'),
    ('customer_reports', 'uuid', '{}'),
    ('customer_share_views', 'row', '{}'),
    ('customer_shares', 'uuid', '{}'),
    ('customer_transfers', 'uuid', '{}'),
    ('customers', 'uuid', '{}'),
    ('data_requests', 'uuid', '{}'),
    ('external_links', 'uuid', '{}'),
    ('field_definitions', 'uuid', '{}'),
    ('field_visits', 'uuid', '{}'),
    ('fiscal_documents', 'uuid', '{idempotency_key}'),
    ('fiscal_events', 'uuid', '{}'),
    ('incident_notices', 'uuid', '{}'),
    ('ledger_entries', 'uuid', '{}'),
    ('legal_entities', 'uuid', '{}'),
    ('memberships', 'uuid', '{}'),
    ('messages', 'uuid', '{}'),
    ('payable_payments', 'uuid', '{idempotency_key}'),
    ('payables', 'uuid', '{}'),
    ('payment_attempts', 'uuid', '{idempotency_key}'),
    ('payment_disputes', 'uuid', '{}'),
    ('payment_events', 'uuid', '{}'),
    ('payment_references', 'uuid', '{}'),
    ('payment_refunds', 'uuid', '{}'),
    ('provider_accounts', 'uuid', '{secret_ref,secret_fingerprint}'),
    ('provider_settlements', 'uuid', '{}'),
    ('public_booking_policy', 'row', '{}'),
    ('public_booking_services', 'row', '{}'),
    ('public_contact_requests', 'uuid', '{contact_key}'),
    ('public_profile_services', 'row', '{}'),
    ('public_profiles', 'row', '{}'),
    ('purchase_order_items', 'uuid', '{}'),
    ('purchase_orders', 'uuid', '{idempotency_key}'),
    ('purchase_quote_items', 'uuid', '{}'),
    ('purchase_quotes', 'uuid', '{}'),
    ('purchase_receipt_items', 'uuid', '{}'),
    ('purchase_receipts', 'uuid', '{idempotency_key}'),
    ('purchase_request_items', 'uuid', '{}'),
    ('purchase_requests', 'uuid', '{idempotency_key}'),
    ('purchase_settings', 'row', '{}'),
    ('quote_cancellations', 'uuid', '{}'),
    ('quote_lines', 'uuid', '{}'),
    ('quotes', 'uuid', '{}'),
    ('receivable_events', 'uuid', '{}'),
    ('receivable_payments', 'uuid', '{idempotency_key}'),
    ('receivables', 'uuid', '{}'),
    ('reconciliation_issues', 'uuid', '{}'),
    ('resource_services', 'row', '{}'),
    ('resources', 'uuid', '{}'),
    ('role_assignments', 'uuid', '{}'),
    ('role_permissions', 'row', '{}'),
    ('roles', 'uuid', '{}'),
    ('sentinel_decisions', 'row', '{}'),
    ('service_recipes', 'uuid', '{}'),
    ('service_requests', 'uuid', '{}'),
    ('stock_items', 'uuid', '{}'),
    ('stock_movements', 'uuid', '{}'),
    ('stock_rules', 'row', '{}'),
    ('supplier_items', 'uuid', '{}'),
    ('suppliers', 'uuid', '{}'),
    ('support_access', 'uuid', '{}'),
    ('support_access_log', 'bigint', '{}'),
    ('tenant_entitlements', 'row', '{}'),
    ('tenant_features', 'row', '{}'),
    ('tenant_limits', 'row', '{}'),
    ('tenant_modules', 'row', '{}'),
    ('unit_closures', 'uuid', '{}'),
    ('units', 'uuid', '{}'),
    ('work_order_materials', 'uuid', '{}'),
    ('work_order_recipe_snapshots', 'row', '{}'),
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;
