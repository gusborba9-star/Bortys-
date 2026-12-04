-- Onda 4, fatia C6: Sentinela de continuidade e check-in respondido pelo paciente (Blueprint §27, Roadmap §19 etapa 1;
-- plano em docs/onda-4/06).
--
-- Mercado: sistemas de clínica e de acompanhamento avisam o que está marcado, não o que deixou de acontecer: o paciente
-- some, o plano termina sem revisão, a ligação sem resposta fica no esquecimento. A Sentinela olha para a continuidade
-- do cuidado (sinais operacionais, nunca clínicos): contato sem resposta, check-in parado, plano concluído sem revisão e
-- paciente sem retorno. Cada sinal vem com a regra que o gerou e o tempo parado, e a equipe registra o que decidiu;
-- a decisão só adia o aviso por prazo fixo, nunca o apaga. Tudo é calculado na leitura, sem tarefa agendada.
-- O check-in é uma pergunta curta da equipe que o paciente responde no canal (uma escolha, mais nota opcional); a
-- resposta baixa a tarefa de origem. O tipo `presence` deixa pronto o gancho da confirmação de visita da fatia de campo.
-- Base legal: execução do contrato (acompanhamento que o paciente contratou); sem finalidade de marketing, sem IA.
--
-- risco: troca a restrição de tipo de evento do canal (channel_events_kind_check) para aceitar `checkin` e `answer`; nenhuma linha existente a viola.
-- risco: recria my_channel_events (mesma assinatura): deixa de devolver eventos internos de pausa e transferência e o detalhe interno; só reduz o que o paciente recebe.
-- risco: acrescenta duas colunas com padrão e limite a channel_policies; as linhas existentes ficam com os padrões.

alter table public.channel_events drop constraint channel_events_kind_check;
alter table public.channel_events add constraint channel_events_kind_check
  check (kind in ('linked', 'report', 'consent', 'unlinked', 'revoked', 'reply', 'transfer', 'hold', 'confirm', 'checkin', 'answer'));

alter table public.channel_policies add column sentinel_return_days smallint not null default 90;
alter table public.channel_policies add column checkin_wait_days smallint not null default 3;
alter table public.channel_policies add constraint channel_policies_sentinel_days_check
  check (sentinel_return_days between 30 and 730);
alter table public.channel_policies add constraint channel_policies_checkin_wait_check
  check (checkin_wait_days between 1 and 30);

-- ───────────── check-in ─────────────
create table public.channel_checkins (
  tenant_id   uuid not null,
  id          uuid not null default gen_random_uuid(),
  link_id     uuid not null,
  customer_id uuid not null,
  purpose     text not null,
  note        text,
  task_id     uuid,
  asked_by    uuid not null,
  asked_at    timestamptz not null default now(),
  answer      text,
  answer_note text,
  answered_at timestamptz,
  expired_at  timestamptz,
  primary key (tenant_id, id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, task_id) references public.care_tasks (tenant_id, id),
  foreign key (tenant_id, asked_by) references public.memberships (tenant_id, id),
  constraint channel_checkins_purpose_check check (purpose in ('checkin', 'presence')),
  constraint channel_checkins_note_len check (note is null or length(btrim(note)) between 1 and 200),
  constraint channel_checkins_answer_note_len check (answer_note is null or length(btrim(answer_note)) between 1 and 500),
  constraint channel_checkins_answer_check check (
    answer is null or (purpose = 'checkin' and answer in ('ok', 'help', 'later'))
                   or (purpose = 'presence' and answer in ('yes', 'no'))),
  constraint channel_checkins_answered_check check ((answer is null) = (answered_at is null)),
  constraint channel_checkins_note_needs_answer check (answer_note is null or answer is not null)
);
create index channel_checkins_link_idx on public.channel_checkins (tenant_id, link_id, asked_at desc);
create index channel_checkins_customer_idx on public.channel_checkins (tenant_id, customer_id, asked_at desc);
create index channel_checkins_task_idx on public.channel_checkins (tenant_id, task_id);
create index channel_checkins_asker_idx on public.channel_checkins (tenant_id, asked_by);
-- um check-in aberto por vínculo e tipo
create unique index channel_checkins_one_open_idx on public.channel_checkins (tenant_id, link_id, purpose) where answered_at is null and expired_at is null;
alter table public.channel_checkins enable row level security;
revoke all on public.channel_checkins from public, anon, authenticated, bortys_worker;

-- ───────────── decisões da Sentinela ─────────────
create table public.sentinel_decisions (
  tenant_id   uuid not null,
  customer_id uuid not null,
  rule        text not null,
  outcome     text not null,
  until_at    timestamptz not null,
  decided_by  uuid not null,
  decided_at  timestamptz not null default now(),
  primary key (tenant_id, customer_id, rule),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, decided_by) references public.memberships (tenant_id, id),
  constraint sentinel_decisions_rule_check check (rule in ('checkin_unanswered', 'contact_failed', 'plan_review', 'no_return')),
  constraint sentinel_decisions_outcome_check check (outcome in ('contacted', 'scheduled', 'not_needed', 'task')),
  constraint sentinel_decisions_window check (until_at > decided_at and until_at <= decided_at + interval '91 days')
);
create index sentinel_decisions_decider_idx on public.sentinel_decisions (tenant_id, decided_by);
alter table public.sentinel_decisions enable row level security;
revoke all on public.sentinel_decisions from public, anon, authenticated, bortys_worker;

-- ───────────── motor da Sentinela ─────────────
-- Um sinal por cliente, pela prioridade: check-in parado > contato sem resposta > plano concluído sem revisão > sem retorno.
-- Só entram clientes em acompanhamento (vínculo ativo, plano ou tarefa já concluída) que a pessoa enxerga. Quem tem tarefa
-- aberta não gera sinal de retorno: a tarefa já cobra. `p_include_snoozed` traz também os adiados (para conferir antes de decidir).
create function app.sentinel_rows(p_tenant uuid, p_include_snoozed boolean)
returns table (s_customer uuid, s_customer_name text, s_rule text, s_since timestamptz, s_days int, s_link uuid,
               s_snoozed_until timestamptz)
language sql stable security definer set search_path = '' as
$$
  with pol as (
    select coalesce(max(p.sentinel_return_days), 90)::int as ret, coalesce(max(p.checkin_wait_days), 3)::int as wait
    from (select 1) d left join public.channel_policies p on p.tenant_id = p_tenant
  ), cust as (
    select c.id, c.name, c.created_at from public.customers c
    where c.tenant_id = p_tenant and c.merged_into is null and c.status = 'active'
      and app.can_see_customer(p_tenant, c.id)
      and (exists (select 1 from public.customer_links l where l.tenant_id = p_tenant and l.customer_id = c.id and l.status = 'active')
           or exists (select 1 from public.care_plans pl where pl.tenant_id = p_tenant and pl.customer_id = c.id)
           or exists (select 1 from public.care_tasks t where t.tenant_id = p_tenant and t.customer_id = c.id and t.status = 'done'))
  ), act as (
    select c.id, c.name, greatest(c.created_at,
      coalesce((select max(t.done_at) from public.care_tasks t where t.tenant_id = p_tenant and t.customer_id = c.id), '-infinity'),
      coalesce((select max(r.created_at) from public.customer_reports r where r.tenant_id = p_tenant and r.customer_id = c.id), '-infinity'),
      coalesce((select max(y.created_at) from public.channel_replies y where y.tenant_id = p_tenant and y.customer_id = c.id), '-infinity'),
      coalesce((select max(k.answered_at) from public.channel_checkins k where k.tenant_id = p_tenant and k.customer_id = c.id), '-infinity'),
      coalesce((select max(greatest(pl.started_on::timestamptz, coalesce(pl.ended_at, '-infinity'))) from public.care_plans pl where pl.tenant_id = p_tenant and pl.customer_id = c.id), '-infinity'),
      coalesce((select max(s.created_at) from public.service_requests s where s.tenant_id = p_tenant and s.customer_id = c.id), '-infinity'),
      coalesce((select max(w.created_at) from public.work_orders w where w.tenant_id = p_tenant and w.customer_id = c.id), '-infinity'),
      coalesce((select max(b.starts_at) from public.bookings b where b.tenant_id = p_tenant and b.customer_id = c.id and b.starts_at <= now()), '-infinity'),
      coalesce((select max(v.created_at) from public.conversations v where v.tenant_id = p_tenant and v.customer_id = c.id), '-infinity')
    ) as last_act,
    exists (select 1 from public.care_tasks t where t.tenant_id = p_tenant and t.customer_id = c.id and t.status = 'open') as has_open
    from cust c
  ), sig as (
    -- 1) check-in sem resposta
    select k.customer_id as cid, 1 as prio, 'checkin_unanswered'::text as rule, min(k.asked_at) as since
    from public.channel_checkins k, pol
    where k.tenant_id = p_tenant and k.answered_at is null and k.asked_at < now() - pol.wait * interval '1 day'
    group by k.customer_id
    union all
    -- 2) última tentativa de contato sem resposta, sem nova tarefa nem nova atividade do paciente
    select a.id, 2, 'contact_failed', t.done_at
    from act a, pol
    join public.care_tasks t on t.tenant_id = p_tenant
    where t.customer_id = a.id and t.status = 'done' and t.outcome = 'no_answer'
      and t.done_at = (select max(t2.done_at) from public.care_tasks t2 where t2.tenant_id = p_tenant and t2.customer_id = a.id and t2.status = 'done')
      and t.done_at < now() - pol.wait * interval '1 day' and not a.has_open and a.last_act <= t.done_at
    union all
    -- 3) último plano concluído há tempo, sem tarefa aberta nem atividade depois
    select a.id, 3, 'plan_review', pl.ended_at
    from act a, pol
    join public.care_plans pl on pl.tenant_id = p_tenant
    where pl.customer_id = a.id and pl.status = 'completed' and pl.ended_at is not null
      and pl.ended_at = (select max(p2.ended_at) from public.care_plans p2 where p2.tenant_id = p_tenant and p2.customer_id = a.id)
      and pl.ended_at < now() - greatest(10, pol.ret / 3) * interval '1 day'
      and not a.has_open and a.last_act <= pl.ended_at
      and not exists (select 1 from public.care_plans p3 where p3.tenant_id = p_tenant and p3.customer_id = a.id and p3.status = 'active')
    union all
    -- 4) sem nenhuma atividade há mais que o prazo da empresa
    select a.id, 4, 'no_return', a.last_act
    from act a, pol
    where not a.has_open and a.last_act < now() - pol.ret * interval '1 day'
      and not exists (select 1 from public.care_plans p4 where p4.tenant_id = p_tenant and p4.customer_id = a.id and p4.status = 'active')
  ), one as (
    select distinct on (s.cid) s.cid, s.rule, s.since from sig s order by s.cid, s.prio, s.since
  )
  select a.id, a.name, o.rule, o.since, greatest(0, floor(extract(epoch from now() - o.since) / 86400))::int,
         (select l.id from public.customer_links l where l.tenant_id = p_tenant and l.customer_id = a.id and l.status = 'active'
          order by l.accepted_at desc limit 1),
         d.until_at
  from one o
  join act a on a.id = o.cid
  left join public.sentinel_decisions d on d.tenant_id = p_tenant and d.customer_id = o.cid and d.rule = o.rule and d.until_at > now()
  where p_include_snoozed or d.until_at is null
  order by 5 desc, a.name, a.id
  limit 200
$$;
revoke all on function app.sentinel_rows(uuid, boolean) from public, anon, authenticated;

create function public.channel_sentinel(p_tenant uuid)
returns table (s_customer uuid, s_customer_name text, s_rule text, s_since timestamptz, s_days int, s_link uuid)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_channel(p_tenant, 'followups.work');
  return query select r.s_customer, r.s_customer_name, r.s_rule, r.s_since, r.s_days, r.s_link
               from app.sentinel_rows(p_tenant, false) r;
end $$;

create function public.sentinel_policy(p_tenant uuid)
returns table (return_days smallint, checkin_wait_days smallint)
language plpgsql stable security definer set search_path = '' as
$$
begin
  if not (app.has_perm(p_tenant, 'followups.work') or app.has_perm(p_tenant, 'channel.manage')) then
    raise exception 'permission denied' using errcode = '42501';
  end if;
  return query
  select coalesce(p.sentinel_return_days, 90::smallint), coalesce(p.checkin_wait_days, 3::smallint)
  from (select 1) d left join public.channel_policies p on p.tenant_id = p_tenant;
end $$;

create function public.set_sentinel_policy(p_tenant uuid, p_return_days int, p_wait_days int) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'channel.manage');
  if p_return_days is null or p_return_days not between 30 and 730 or p_wait_days is null or p_wait_days not between 1 and 30 then
    raise exception 'invalid sentinel policy' using errcode = '22023';
  end if;
  insert into public.channel_policies (tenant_id, sentinel_return_days, checkin_wait_days, updated_by, updated_at)
  values (p_tenant, p_return_days, p_wait_days, app.uid(), now())
  on conflict (tenant_id) do update
    set sentinel_return_days = excluded.sentinel_return_days, checkin_wait_days = excluded.checkin_wait_days,
        updated_by = excluded.updated_by, updated_at = excluded.updated_at;
  perform app.audit(p_tenant, 'sentinel_policy_set', 'channel_policies', p_tenant::text, null,
    jsonb_build_object('return_days', p_return_days, 'wait_days', p_wait_days), 'regras da sentinela definidas');
end $$;

-- A decisão adia o aviso por prazo fixo (nunca apaga o sinal): contatado/agendado 30 dias, não precisa 90, tarefa 7.
-- Só vale para um sinal que existe agora; assim ninguém «silencia por antecipação».
create function public.resolve_sentinel(p_tenant uuid, p_customer uuid, p_rule text, p_outcome text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_member uuid;
  v_days int;
  v_task uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'followups.work');
  if p_rule is null or p_rule not in ('checkin_unanswered', 'contact_failed', 'plan_review', 'no_return')
     or p_outcome is null or p_outcome not in ('contacted', 'scheduled', 'not_needed', 'task') then
    raise exception 'invalid decision' using errcode = '22023';
  end if;
  v_member := app.my_membership(p_tenant);
  if v_member is null or not exists (select 1 from app.sentinel_rows(p_tenant, true) r
                                     where r.s_customer = p_customer and r.s_rule = p_rule) then
    raise exception 'unknown signal' using errcode = '22023';
  end if;
  v_days := case p_outcome when 'not_needed' then 90 when 'task' then 7 else 30 end;
  if p_outcome = 'task' then
    if not app.member_takes_customer(p_tenant, v_member, p_customer) then
      raise exception 'unknown signal' using errcode = '22023';
    end if;
    if (select count(*) from public.care_tasks t
        where t.tenant_id = p_tenant and t.customer_id = p_customer and t.status = 'open' and t.plan_id is null) >= 100 then
      raise exception 'too many open tasks' using errcode = '53400';
    end if;
    insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by)
    values (p_tenant, p_customer, 'Retomar contato (sentinela)', 'contact', current_date, v_member, app.uid())
    returning id into v_task;
  end if;
  insert into public.sentinel_decisions (tenant_id, customer_id, rule, outcome, until_at, decided_by, decided_at)
  values (p_tenant, p_customer, p_rule, p_outcome, now() + v_days * interval '1 day', v_member, now())
  on conflict (tenant_id, customer_id, rule) do update
    set outcome = excluded.outcome, until_at = excluded.until_at, decided_by = excluded.decided_by, decided_at = excluded.decided_at;
  perform app.audit(p_tenant, 'sentinel_resolved', 'customers', p_customer::text, null,
    jsonb_build_object('rule', p_rule, 'outcome', p_outcome, 'days', v_days, 'task', v_task), 'sinal da sentinela decidido');
end $$;

-- ───────────── check-in: equipe pergunta, paciente responde ─────────────
create function public.send_channel_checkin(p_tenant uuid, p_link uuid, p_purpose text, p_note text default null,
                                            p_task uuid default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_note text := nullif(btrim(coalesce(p_note, '')), '');
  v_member uuid;
  v_id uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'followups.work');
  select * into l from public.customer_links where tenant_id = p_tenant and id = p_link and status = 'active';
  if not found or not app.can_see_customer(p_tenant, l.customer_id)
     or exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = l.customer_id and c.merged_into is not null) then
    raise exception 'unknown link' using errcode = '22023';
  end if;
  if p_purpose is null or p_purpose not in ('checkin', 'presence') or length(coalesce(v_note, '')) > 200 then
    raise exception 'invalid checkin' using errcode = '22023';
  end if;
  v_member := app.my_membership(p_tenant);
  if v_member is null then raise exception 'unknown link' using errcode = '22023'; end if;
  if p_task is not null and not exists (select 1 from public.care_tasks t
      where t.tenant_id = p_tenant and t.id = p_task and t.customer_id = l.customer_id and t.status = 'open') then
    raise exception 'unknown task' using errcode = '22023';
  end if;
  if (select count(*) from public.channel_checkins k
      where k.tenant_id = p_tenant and k.link_id = l.id and k.asked_at > now() - interval '24 hours') >= 5 then
    raise exception 'too many checkins' using errcode = '53400';
  end if;
  -- pergunta aberta há mais de 14 dias já não aparece ao paciente: a nova a substitui (o sinal da Sentinela continua)
  update public.channel_checkins set expired_at = now()
  where tenant_id = p_tenant and link_id = l.id and purpose = p_purpose and answered_at is null and expired_at is null
    and asked_at <= now() - interval '14 days';
  begin
    insert into public.channel_checkins (tenant_id, link_id, customer_id, purpose, note, task_id, asked_by)
    values (p_tenant, l.id, l.customer_id, p_purpose, v_note, p_task, v_member)
    returning id into v_id;
  exception when unique_violation then
    raise exception 'checkin already open' using errcode = '22023';
  end;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (p_tenant, l.id, 'checkin', p_purpose);
  perform app.audit(p_tenant, 'channel_checkin_sent', 'channel_checkins', v_id::text, null,
    jsonb_build_object('customer', l.customer_id, 'purpose', p_purpose, 'task', p_task), 'check-in enviado ao paciente');
  return v_id;
end $$;

create function public.channel_checkins(p_tenant uuid, p_customer uuid)
returns table (ck_id uuid, ck_link uuid, ck_purpose text, ck_note text, ck_asked_at timestamptz, ck_answer text,
               ck_answer_note text, ck_answered_at timestamptz, ck_expired boolean)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_channel(p_tenant, 'followups.work');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
  select k.id, k.link_id, k.purpose, k.note, k.asked_at, k.answer, k.answer_note, k.answered_at,
         (k.answered_at is null and (k.expired_at is not null or k.asked_at <= now() - interval '14 days'))
  from public.channel_checkins k
  where k.tenant_id = p_tenant and k.customer_id = p_customer
  order by k.asked_at desc, k.id limit 20;
end $$;

create function public.my_channel_checkins(p_link uuid)
returns table (ck_id uuid, ck_purpose text, ck_note text, ck_asked_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select k.id, k.purpose, k.note, k.asked_at from public.channel_checkins k
  where k.tenant_id = l.tenant_id and k.link_id = l.id and k.answered_at is null and k.expired_at is null and k.asked_at > now() - interval '14 days'
  order by k.asked_at desc limit 5;
end $$;

create function public.answer_channel_checkin(p_link uuid, p_checkin uuid, p_answer text, p_note text default null) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  k public.channel_checkins;
  v_note text := nullif(btrim(coalesce(p_note, '')), '');
  v_outcome text;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  select * into k from public.channel_checkins
  where tenant_id = l.tenant_id and link_id = l.id and id = p_checkin and answered_at is null and expired_at is null
    and asked_at > now() - interval '14 days' for update;
  if not found then
    raise exception 'unknown checkin' using errcode = '22023';
  end if;
  if p_answer is null or length(coalesce(v_note, '')) > 500
     or not ((k.purpose = 'checkin' and p_answer in ('ok', 'help', 'later')) or (k.purpose = 'presence' and p_answer in ('yes', 'no'))) then
    raise exception 'invalid answer' using errcode = '22023';
  end if;
  update public.channel_checkins set answer = p_answer, answer_note = v_note, answered_at = now()
  where tenant_id = k.tenant_id and id = k.id;
  -- a resposta baixa a tarefa de origem (menos «depois», que é só um adiamento)
  if k.task_id is not null and p_answer <> 'later' then
    v_outcome := case p_answer when 'no' then 'rescheduled' else 'reached' end;
    update public.care_tasks set status = 'done', outcome = v_outcome, done_at = now(), done_by = app.uid(),
           note = 'Respondido pelo paciente no canal'
    where tenant_id = k.tenant_id and id = k.task_id and status = 'open';
    if exists (select 1 from public.care_tasks t where t.tenant_id = k.tenant_id and t.id = k.task_id and t.plan_id is not null)
       and not exists (select 1 from public.care_tasks t2 join public.care_tasks t3 on t3.tenant_id = t2.tenant_id and t3.plan_id = t2.plan_id
                       where t2.tenant_id = k.tenant_id and t2.id = k.task_id and t3.status = 'open') then
      update public.care_plans set status = 'completed', ended_at = now()
      where tenant_id = k.tenant_id and status = 'active'
        and id = (select t.plan_id from public.care_tasks t where t.tenant_id = k.tenant_id and t.id = k.task_id);
    end if;
  end if;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (l.tenant_id, l.id, 'answer', k.purpose);
  perform app.audit(l.tenant_id, 'channel_checkin_answered', 'channel_checkins', k.id::text, null,
    jsonb_build_object('purpose', k.purpose, 'answer', p_answer), 'check-in respondido pelo paciente');
  -- «preciso falar com a equipe» entra na fila do canal como pedido (mesmas travas e prazo das outras mensagens)
  if p_answer = 'help' then
    perform public.send_channel_report(l.id, 'request',
      'Respondi ao check-in: preciso falar com a equipe.' || coalesce(' ' || v_note, ''));
  end if;
end $$;

-- ───────────── eventos que o paciente enxerga ─────────────
-- Pausa e transferência são organização interna: o paciente não recebe nem o evento nem o motivo.
create or replace function public.my_channel_events(p_link uuid)
returns table (event_kind text, event_detail text, event_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select e.kind, case when e.kind = 'reply' then e.detail else null end, e.at from public.channel_events e
  where e.tenant_id = l.tenant_id and e.link_id = l.id and e.kind not in ('hold', 'transfer')
  order by e.at desc, e.id limit 100;
end $$;

revoke all on function public.channel_sentinel(uuid), public.sentinel_policy(uuid), public.set_sentinel_policy(uuid, int, int),
  public.resolve_sentinel(uuid, uuid, text, text), public.send_channel_checkin(uuid, uuid, text, text, uuid),
  public.channel_checkins(uuid, uuid), public.my_channel_checkins(uuid),
  public.answer_channel_checkin(uuid, uuid, text, text), public.my_channel_events(uuid) from public, anon;
grant execute on function public.channel_sentinel(uuid), public.sentinel_policy(uuid), public.set_sentinel_policy(uuid, int, int),
  public.resolve_sentinel(uuid, uuid, text, text), public.send_channel_checkin(uuid, uuid, text, text, uuid),
  public.channel_checkins(uuid, uuid), public.my_channel_checkins(uuid),
  public.answer_channel_checkin(uuid, uuid, text, text), public.my_channel_events(uuid) to authenticated;
