-- Onda 4, fatia C5: fila do canal com prazo (SLA), escalonamento, pausa justificada, transferência, tipos de mensagem e
-- silenciar sem esconder o que está atrasado (Blueprint §27, Roadmap §19 etapa 1; plano em docs/onda-4/06).
--
-- Mercado: portais de clínica recebem a mensagem e ninguém sabe em quanto tempo ela será respondida; o paciente fica sem
-- prazo e a gestão sem fila. Aqui a empresa fixa o prazo da primeira resposta e o texto do horário de atendimento e do
-- aviso de urgência; o paciente vê o prazo e o aviso; a equipe vê a fila ordenada pelo prazo, com atraso e escalonamento
-- calculados na leitura (sem tarefa agendada que possa falhar). Pausar o prazo exige motivo codificado e tem teto; silenciar
-- afeta só o aviso de quem silenciou e nunca esconde item atrasado. Orientação do profissional pede confirmação do
-- paciente. Nada aqui interpreta conteúdo: prazo e fila são operacionais, não prioridade clínica.
--
-- risco: troca a restrição de tipo de evento do canal (channel_events_kind_check) para aceitar `transfer`, `hold` e `confirm`; nenhuma linha existente a viola.
-- risco: recria reply_channel (agora com tipo da mensagem, quarto parâmetro continua opcional), channel_thread e my_channel_thread (colunas novas no retorno); sem dados afetados.

alter table public.channel_events drop constraint channel_events_kind_check;
alter table public.channel_events add constraint channel_events_kind_check
  check (kind in ('linked', 'report', 'consent', 'unlinked', 'revoked', 'reply', 'transfer', 'hold', 'confirm'));

-- Tipo da mensagem da equipe e confirmação do paciente (só orientação pede confirmação).
alter table public.channel_replies add column kind text not null default 'answer';
alter table public.channel_replies add column confirmed_at timestamptz;
alter table public.channel_replies add constraint channel_replies_kind_check
  check (kind in ('answer', 'guidance', 'confirmation'));
alter table public.channel_replies add constraint channel_replies_confirm_check
  check (confirmed_at is null or kind = 'guidance');

-- Política do canal por empresa: prazo da primeira resposta, horário e aviso de urgência.
create table public.channel_policies (
  tenant_id            uuid primary key references public.tenants (id),
  first_response_hours smallint not null default 24,
  hours_text           text,
  urgency_notice       text,
  updated_by           uuid,
  updated_at           timestamptz not null default now(),
  constraint channel_policies_hours check (first_response_hours between 1 and 168),
  constraint channel_policies_hours_text_len check (hours_text is null or length(hours_text) <= 200),
  constraint channel_policies_urgency_len check (urgency_notice is null or length(urgency_notice) <= 300)
);

-- Pausa do prazo de uma conversa, com motivo codificado e fim obrigatório.
create table public.channel_holds (
  tenant_id  uuid not null,
  link_id    uuid not null,
  until_at   timestamptz not null,
  reason     text not null,
  created_by uuid not null,
  created_at timestamptz not null default now(),
  primary key (tenant_id, link_id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id),
  foreign key (tenant_id, created_by) references public.memberships (tenant_id, id),
  constraint channel_holds_reason check (reason in ('awaiting_patient', 'awaiting_exam', 'awaiting_team', 'other')),
  constraint channel_holds_window check (until_at <= created_at + interval '7 days')
);
create index channel_holds_member_idx on public.channel_holds (tenant_id, created_by);

-- Silenciar a conversa para si mesmo: só o aviso de quem silenciou; a fila e o atraso continuam iguais.
create table public.channel_mutes (
  tenant_id uuid not null,
  link_id   uuid not null,
  member_id uuid not null,
  created_at timestamptz not null default now(),
  primary key (tenant_id, link_id, member_id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id),
  foreign key (tenant_id, member_id) references public.memberships (tenant_id, id)
);
create index channel_mutes_member_idx on public.channel_mutes (tenant_id, member_id);

do $$
declare t text;
begin
  foreach t in array array['channel_policies', 'channel_holds', 'channel_mutes'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated, bortys_worker', t);
  end loop;
end $$;

-- Prazo vigente (padrão de 24 h quando a empresa ainda não definiu).
create function app.channel_hours(p_tenant uuid) returns smallint
language sql stable security definer set search_path = '' as
$$ select coalesce((select p.first_response_hours from public.channel_policies p where p.tenant_id = p_tenant), 24::smallint) $$;
revoke all on function app.channel_hours(uuid) from public, anon, authenticated;

-- Quem pode receber a conversa de um cliente: membro ativo com acompanhamento e, em carteira, responsável pelo cliente.
create function app.member_takes_customer(p_tenant uuid, p_member uuid, p_customer uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select exists (
    select 1 from public.memberships m
    join public.tenants t on t.id = m.tenant_id
    where m.tenant_id = p_tenant and m.id = p_member and m.status = 'active'
      and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now())
      and exists (select 1 from public.role_assignments a
                  join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
                  where a.tenant_id = m.tenant_id and a.membership_id = m.id and a.unit_id is null
                    and (r.is_owner or exists (select 1 from public.role_permissions rp
                         where rp.tenant_id = r.tenant_id and rp.role_id = r.id and rp.permission_code = 'followups.work')))
      and (t.customer_visibility = 'shared'
           or exists (select 1 from public.customer_relationships cr
                      where cr.tenant_id = p_tenant and cr.customer_id = p_customer and cr.membership_id = m.id)))
$$;
revoke all on function app.member_takes_customer(uuid, uuid, uuid) from public, anon, authenticated;

-- ───────────── política ─────────────
create function public.channel_policy(p_tenant uuid)
returns table (first_response_hours smallint, hours_text text, urgency_notice text)
language plpgsql stable security definer set search_path = '' as
$$
begin
  if not (app.has_perm(p_tenant, 'followups.work') or app.has_perm(p_tenant, 'channel.manage')) then
    raise exception 'permission denied' using errcode = '42501';
  end if;
  return query
  select app.channel_hours(p_tenant), p.hours_text, p.urgency_notice
  from (select 1) d left join public.channel_policies p on p.tenant_id = p_tenant;
end $$;

create function public.set_channel_policy(p_tenant uuid, p_hours int, p_hours_text text, p_urgency text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_hours_text text := nullif(btrim(coalesce(p_hours_text, '')), '');
  v_urgency text := nullif(btrim(coalesce(p_urgency, '')), '');
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'channel.manage');
  if p_hours is null or p_hours not between 1 and 168 then
    raise exception 'deadline must be between 1 and 168 hours' using errcode = '22023';
  end if;
  if length(coalesce(v_hours_text, '')) > 200 or length(coalesce(v_urgency, '')) > 300 then
    raise exception 'text too long' using errcode = '22023';
  end if;
  insert into public.channel_policies (tenant_id, first_response_hours, hours_text, urgency_notice, updated_by, updated_at)
  values (p_tenant, p_hours, v_hours_text, v_urgency, app.uid(), now())
  on conflict (tenant_id) do update
    set first_response_hours = excluded.first_response_hours, hours_text = excluded.hours_text,
        urgency_notice = excluded.urgency_notice, updated_by = excluded.updated_by, updated_at = excluded.updated_at;
  perform app.audit(p_tenant, 'channel_policy_set', 'channel_policies', p_tenant::text, null,
    jsonb_build_object('hours', p_hours), 'prazo e avisos do canal definidos');
end $$;

-- ───────────── fila da equipe ─────────────
-- Conversas com mensagem do paciente sem resposta, pelo prazo. Nível calculado na leitura:
--   paused (pausa vigente) · escalated (passou do prazo por mais um prazo inteiro) · overdue · due_soon (último quarto) · ok.
-- `notify` é o aviso de quem consulta: silenciar só vale enquanto o item não estiver atrasado.
create function public.channel_queue(p_tenant uuid)
returns table (q_link uuid, q_customer uuid, q_customer_name text, q_since timestamptz, q_deadline timestamptz,
               q_level text, q_assignee uuid, q_waiting int, q_notify boolean, q_muted boolean,
               q_hold_until timestamptz, q_hold_reason text)
language plpgsql stable security definer set search_path = '' as
$$
declare
  v_hours interval;
  v_me uuid;
begin
  perform app.require_channel(p_tenant, 'followups.work');
  v_hours := app.channel_hours(p_tenant) * interval '1 hour';
  v_me := app.my_membership(p_tenant);
  return query
  with w as (
    select l.id as link_id, l.customer_id,
           min(r.created_at) as since, count(r.id)::int as waiting
    from public.customer_links l
    join public.customer_reports r on r.tenant_id = l.tenant_id and r.link_id = l.id
    where l.tenant_id = p_tenant and l.status = 'active'
      and r.created_at > coalesce((select max(p.created_at) from public.channel_replies p
                                   where p.tenant_id = l.tenant_id and p.link_id = l.id), '-infinity')
    group by l.id, l.customer_id
  ), x as (
    select w.*, c.name, w.since + v_hours as deadline,
           (select t.assignee_id from public.customer_reports r2
            join public.care_tasks t on t.tenant_id = r2.tenant_id and t.id = r2.task_id and t.status = 'open'
            where r2.tenant_id = p_tenant and r2.link_id = w.link_id order by r2.created_at desc limit 1) as assignee,
           h.until_at, h.reason,
           exists (select 1 from public.channel_mutes mu where mu.tenant_id = p_tenant and mu.link_id = w.link_id
                   and mu.member_id = v_me) as muted
    from w
    join public.customers c on c.tenant_id = p_tenant and c.id = w.customer_id and c.merged_into is null
    left join public.channel_holds h on h.tenant_id = p_tenant and h.link_id = w.link_id and h.until_at > now()
    where app.can_see_customer(p_tenant, w.customer_id)
  ), y as (
    select x.*, (case
        when x.until_at is not null then 'paused'
        when now() > x.deadline + v_hours then 'escalated'
        when now() > x.deadline then 'overdue'
        when now() > x.deadline - v_hours / 4 then 'due_soon'
        else 'ok' end)::text as level
    from x
  )
  select y.link_id, y.customer_id, y.name, y.since, y.deadline, y.level, y.assignee, y.waiting,
         (not y.muted) or y.level in ('overdue', 'escalated'), y.muted, y.until_at, y.reason
  from y
  order by (y.level = 'paused'), y.deadline, y.link_id
  limit 200;
end $$;

-- ───────────── transferir, pausar, silenciar ─────────────
create function public.transfer_channel(p_tenant uuid, p_link uuid, p_to uuid, p_reason text) returns int
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_moved int;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'followups.work');
  if p_reason is null or p_reason not in ('absence', 'specialty', 'workload', 'request', 'other') then
    raise exception 'invalid reason' using errcode = '22023';
  end if;
  select * into l from public.customer_links where tenant_id = p_tenant and id = p_link and status = 'active';
  if not found or not app.can_see_customer(p_tenant, l.customer_id)
     or exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = l.customer_id and c.merged_into is not null) then
    raise exception 'unknown link' using errcode = '22023';
  end if;
  if not app.member_takes_customer(p_tenant, p_to, l.customer_id) then
    raise exception 'that person cannot take this conversation' using errcode = '22023';
  end if;
  -- quem não é o responsável só transfere com a gestão do acompanhamento
  if not app.has_perm(p_tenant, 'followups.manage') and exists (
       select 1 from public.customer_reports r
       join public.care_tasks t on t.tenant_id = r.tenant_id and t.id = r.task_id and t.status = 'open'
       where r.tenant_id = p_tenant and r.link_id = l.id and t.assignee_id <> app.my_membership(p_tenant)) then
    raise exception 'permission denied' using errcode = '42501';
  end if;
  update public.care_tasks t set assignee_id = p_to
  where t.tenant_id = p_tenant and t.status = 'open' and t.plan_id is null and t.assignee_id <> p_to
    and t.id in (select r.task_id from public.customer_reports r
                 where r.tenant_id = p_tenant and r.link_id = l.id and r.task_id is not null);
  get diagnostics v_moved = row_count;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (p_tenant, l.id, 'transfer', p_reason);
  perform app.audit(p_tenant, 'channel_transferred', 'customer_links', l.id::text, null,
    jsonb_build_object('reason', p_reason, 'tasks', v_moved), 'conversa passada a outra pessoa');
  return v_moved;
end $$;

-- Pausa o prazo (máx. 7 dias) com motivo codificado; p_days = 0 retira a pausa.
create function public.hold_channel(p_tenant uuid, p_link uuid, p_reason text, p_days int) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_member uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'followups.work');
  select * into l from public.customer_links where tenant_id = p_tenant and id = p_link and status = 'active';
  if not found or not app.can_see_customer(p_tenant, l.customer_id) then
    raise exception 'unknown link' using errcode = '22023';
  end if;
  v_member := app.my_membership(p_tenant);
  if v_member is null then raise exception 'unknown link' using errcode = '22023'; end if;
  if p_days is null or p_days not between 0 and 7 then
    raise exception 'pause must be between 0 and 7 days' using errcode = '22023';
  end if;
  if p_days = 0 then
    delete from public.channel_holds where tenant_id = p_tenant and link_id = l.id;
  else
    if p_reason is null or p_reason not in ('awaiting_patient', 'awaiting_exam', 'awaiting_team', 'other') then
      raise exception 'invalid reason' using errcode = '22023';
    end if;
    insert into public.channel_holds (tenant_id, link_id, until_at, reason, created_by, created_at)
    values (p_tenant, l.id, now() + p_days * interval '1 day', p_reason, v_member, now())
    on conflict (tenant_id, link_id) do update
      set until_at = excluded.until_at, reason = excluded.reason, created_by = excluded.created_by, created_at = excluded.created_at;
  end if;
  insert into public.channel_events (tenant_id, link_id, kind, detail)
  values (p_tenant, l.id, 'hold', case when p_days = 0 then 'released' else p_reason end);
  perform app.audit(p_tenant, 'channel_hold', 'customer_links', l.id::text, null,
    jsonb_build_object('reason', p_reason, 'days', p_days), 'prazo da conversa pausado ou retomado');
end $$;

create function public.set_channel_mute(p_tenant uuid, p_link uuid, p_muted boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_member uuid;
begin
  perform app.require_channel(p_tenant, 'followups.work');
  v_member := app.my_membership(p_tenant);
  if v_member is null or not exists (select 1 from public.customer_links l
        where l.tenant_id = p_tenant and l.id = p_link and l.status = 'active' and app.can_see_customer(p_tenant, l.customer_id)) then
    raise exception 'unknown link' using errcode = '22023';
  end if;
  if coalesce(p_muted, false) then
    insert into public.channel_mutes (tenant_id, link_id, member_id) values (p_tenant, p_link, v_member)
    on conflict do nothing;
  else
    delete from public.channel_mutes where tenant_id = p_tenant and link_id = p_link and member_id = v_member;
  end if;
end $$;

-- ───────────── resposta com tipo ─────────────
drop function public.reply_channel(uuid, uuid, text, boolean);
create function public.reply_channel(p_tenant uuid, p_link uuid, p_body text, p_close boolean default true,
                                     p_kind text default 'answer') returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_body text := btrim(coalesce(p_body, ''));
  v_member uuid;
  v_id uuid;
  v_closed int := 0;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'followups.work');
  select * into l from public.customer_links where tenant_id = p_tenant and id = p_link and status = 'active';
  if not found or not app.can_see_customer(p_tenant, l.customer_id)
     or exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = l.customer_id and c.merged_into is not null) then
    raise exception 'unknown link' using errcode = '22023';
  end if;
  if length(v_body) not between 1 and 1000 or p_kind is null or p_kind not in ('answer', 'guidance', 'confirmation') then
    raise exception 'invalid reply' using errcode = '22023';
  end if;
  v_member := app.my_membership(p_tenant);
  if v_member is null then raise exception 'unknown link' using errcode = '22023'; end if;
  if (select count(*) from public.channel_replies r
      where r.tenant_id = p_tenant and r.link_id = l.id and r.created_at > now() - interval '24 hours') >= 30 then
    raise exception 'too many replies' using errcode = '53400';
  end if;
  insert into public.channel_replies (tenant_id, link_id, customer_id, author_member, body, kind)
  values (p_tenant, l.id, l.customer_id, v_member, v_body, p_kind)
  returning id into v_id;
  -- responder encerra a pausa: o prazo seguinte volta a correr a partir da próxima mensagem do paciente
  delete from public.channel_holds where tenant_id = p_tenant and link_id = l.id;
  if coalesce(p_close, true) then
    update public.care_tasks t
    set status = 'done', outcome = 'reached', done_at = now(), done_by = app.uid()
    where t.tenant_id = p_tenant and t.status = 'open' and t.plan_id is null
      and t.id in (select r.task_id from public.customer_reports r
                   where r.tenant_id = p_tenant and r.link_id = l.id and r.task_id is not null);
    get diagnostics v_closed = row_count;
  end if;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (p_tenant, l.id, 'reply', p_kind);
  perform app.audit(p_tenant, 'channel_reply_sent', 'channel_replies', v_id::text, null,
    jsonb_build_object('customer', l.customer_id, 'tasks_closed', v_closed, 'kind', p_kind), 'resposta da equipe no canal');
  return v_id;
end $$;

-- ───────────── conversa (com tipo e confirmação) ─────────────
drop function public.channel_thread(uuid, uuid);
create function public.channel_thread(p_tenant uuid, p_customer uuid)
returns table (msg_id uuid, msg_direction text, msg_kind text, msg_body text, msg_at timestamptz, msg_author uuid,
               msg_read_at timestamptz, task_status text, task_due date, task_assignee uuid, msg_confirmed_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'followups.work');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
  select * from (
    select r.id, 'in'::text, r.kind, r.body, r.created_at, null::uuid, null::timestamptz, t.status, t.due_on, t.assignee_id,
           null::timestamptz
    from public.customer_reports r
    left join public.care_tasks t on t.tenant_id = r.tenant_id and t.id = r.task_id
    where r.tenant_id = p_tenant and r.customer_id = p_customer
    union all
    select p.id, 'out'::text, p.kind, p.body, p.created_at, p.author_member, p.read_at, null::text, null::date, null::uuid,
           p.confirmed_at
    from public.channel_replies p
    where p.tenant_id = p_tenant and p.customer_id = p_customer
  ) x order by 5 desc, 1 limit 100;
end $$;

drop function public.my_channel_thread(uuid);
create function public.my_channel_thread(p_link uuid)
returns table (msg_id uuid, msg_direction text, msg_kind text, msg_body text, msg_at timestamptz, msg_author text,
               msg_read_at timestamptz, msg_state text, msg_confirmed_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select * from (
    select r.id, 'in'::text, r.kind, r.body, r.created_at, null::text, null::timestamptz,
           (case when t.status is null or t.status = 'open' then 'received' else 'handled' end)::text, null::timestamptz
    from public.customer_reports r
    left join public.care_tasks t on t.tenant_id = r.tenant_id and t.id = r.task_id
    where r.tenant_id = l.tenant_id and r.link_id = l.id
    union all
    select p.id, 'out'::text, p.kind, p.body, p.created_at, coalesce(m.display_name, 'Equipe'), p.read_at, null::text, p.confirmed_at
    from public.channel_replies p
    left join public.memberships m on m.tenant_id = p.tenant_id and m.id = p.author_member
    where p.tenant_id = l.tenant_id and p.link_id = l.id
  ) x order by 5 desc, 1 limit 100;
end $$;

-- O paciente confirma que entendeu uma orientação.
create function public.confirm_channel_guidance(p_link uuid, p_reply uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_done int;
begin
  l := app.my_active_link(p_link);
  update public.channel_replies set confirmed_at = now()
  where tenant_id = l.tenant_id and link_id = l.id and id = p_reply and kind = 'guidance' and confirmed_at is null;
  get diagnostics v_done = row_count;
  if v_done = 0 then
    raise exception 'unknown guidance' using errcode = '22023';
  end if;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (l.tenant_id, l.id, 'confirm', null);
end $$;

-- ───────────── o que o paciente vê do prazo ─────────────
create function public.my_channel_sla(p_link uuid)
returns table (sla_waiting boolean, sla_since timestamptz, sla_deadline timestamptz, sla_state text,
               sla_hours smallint, sla_hours_text text, sla_urgency text)
language plpgsql stable security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_since timestamptz;
  v_hours smallint;
  v_paused boolean;
begin
  l := app.my_active_link(p_link);
  v_hours := app.channel_hours(l.tenant_id);
  select min(r.created_at) into v_since from public.customer_reports r
  where r.tenant_id = l.tenant_id and r.link_id = l.id
    and r.created_at > coalesce((select max(p.created_at) from public.channel_replies p
                                 where p.tenant_id = l.tenant_id and p.link_id = l.id), '-infinity');
  v_paused := exists (select 1 from public.channel_holds h
                      where h.tenant_id = l.tenant_id and h.link_id = l.id and h.until_at > now());
  return query
  select v_since is not null, v_since, v_since + v_hours * interval '1 hour',
         (case when v_since is null then 'none'
               when v_paused then 'paused'
               when now() > v_since + v_hours * interval '1 hour' then 'late'
               else 'within' end)::text,
         v_hours, p.hours_text, p.urgency_notice
  from (select 1) d left join public.channel_policies p on p.tenant_id = l.tenant_id;
end $$;

revoke all on function public.channel_policy(uuid), public.set_channel_policy(uuid, int, text, text), public.channel_queue(uuid),
  public.transfer_channel(uuid, uuid, uuid, text), public.hold_channel(uuid, uuid, text, int),
  public.set_channel_mute(uuid, uuid, boolean), public.reply_channel(uuid, uuid, text, boolean, text),
  public.channel_thread(uuid, uuid), public.my_channel_thread(uuid), public.confirm_channel_guidance(uuid, uuid),
  public.my_channel_sla(uuid) from public, anon;
grant execute on function public.channel_policy(uuid), public.set_channel_policy(uuid, int, text, text), public.channel_queue(uuid),
  public.transfer_channel(uuid, uuid, uuid, text), public.hold_channel(uuid, uuid, text, int),
  public.set_channel_mute(uuid, uuid, boolean), public.reply_channel(uuid, uuid, text, boolean, text),
  public.channel_thread(uuid, uuid), public.my_channel_thread(uuid), public.confirm_channel_guidance(uuid, uuid),
  public.my_channel_sla(uuid) to authenticated;
