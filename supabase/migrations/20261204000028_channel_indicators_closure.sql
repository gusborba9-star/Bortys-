-- Onda 4, fatia C7: indicadores de resposta, abandono e carga, e encerramento do vínculo com aviso e plano de continuidade
-- (Blueprint §27, Roadmap §19 etapa 1; plano em docs/onda-4/06).
--
-- Mercado: as ferramentas de mensagem de clínica medem «tempo de resposta» por caixa, sem ligar à perda do paciente, e
-- encerram o vínculo num clique, sem aviso nem caminho para o paciente continuar o cuidado. A orientação de conselhos e
-- seguradoras de responsabilidade é a mesma: encerrar sem aviso suficiente e sem indicar como continuar o cuidado é o
-- que se chama abandono. Aqui os indicadores são calculados na leitura sobre o que a pessoa enxerga (mesma carteira da
-- fila e da sentinela), a carga é mostrada por pessoa só a quem gere o canal e como carga, nunca como ranking, e o
-- encerramento da empresa tem motivo codificado, aviso com data, plano de continuidade visível ao paciente e conclusão
-- só depois do aviso. O aviso mínimo para encerramento por decisão da empresa é uma regra de produto (30 dias) a
-- confirmar com o parecer jurídico; a decisão do paciente e a alta não pedem aviso.
--
-- risco: troca a restrição de tipo de evento do canal (channel_events_kind_check) para aceitar `closure`; nenhuma linha existente a viola.

alter table public.channel_events drop constraint channel_events_kind_check;
alter table public.channel_events add constraint channel_events_kind_check
  check (kind in ('linked', 'report', 'consent', 'unlinked', 'revoked', 'reply', 'transfer', 'hold', 'confirm', 'checkin', 'answer', 'closure'));

-- ───────────── encerramento com aviso ─────────────
create table public.care_closures (
  tenant_id    uuid not null,
  id           uuid not null default gen_random_uuid(),
  link_id      uuid not null,
  customer_id  uuid not null,
  reason       text not null,
  continuity   text,
  announced_by uuid not null,
  announced_at timestamptz not null default now(),
  notice_until timestamptz not null,
  status       text not null default 'announced',
  ended_at     timestamptz,
  ended_by     uuid,
  primary key (tenant_id, id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, announced_by) references public.memberships (tenant_id, id),
  foreign key (tenant_id, ended_by) references public.memberships (tenant_id, id),
  constraint care_closures_reason_check check (reason in ('care_completed', 'patient_request', 'moved_away', 'company_closing', 'team_change')),
  constraint care_closures_status_check check (status in ('announced', 'completed', 'cancelled')),
  constraint care_closures_continuity_len check (continuity is null or length(btrim(continuity)) between 1 and 300),
  constraint care_closures_window check (notice_until >= announced_at and notice_until <= announced_at + interval '91 days'),
  constraint care_closures_ended_matches check ((status = 'announced') = (ended_at is null)),
  constraint care_closures_ended_by_matches check ((status = 'announced') = (ended_by is null)),
  -- quando a empresa é quem encerra, o paciente precisa saber como continuar o cuidado
  constraint care_closures_continuity_required check (reason in ('care_completed', 'patient_request') or continuity is not null)
);
create index care_closures_link_idx on public.care_closures (tenant_id, link_id, status);
create index care_closures_customer_idx on public.care_closures (tenant_id, customer_id, announced_at desc);
create index care_closures_announcer_idx on public.care_closures (tenant_id, announced_by);
create index care_closures_ender_idx on public.care_closures (tenant_id, ended_by);
create unique index care_closures_one_open_idx on public.care_closures (tenant_id, link_id) where status = 'announced';
alter table public.care_closures enable row level security;
revoke all on public.care_closures from public, anon, authenticated, bortys_worker;

-- Quem pode encerrar: a gestão do canal, ou quem trabalha com acompanhamento e atende este cliente.
create function app.can_close_care(p_tenant uuid, p_customer uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select app.has_perm(p_tenant, 'channel.manage')
      or app.member_takes_customer(p_tenant, app.my_membership(p_tenant), p_customer)
$$;
revoke all on function app.can_close_care(uuid, uuid) from public, anon, authenticated;

create function public.announce_care_closure(p_tenant uuid, p_link uuid, p_reason text, p_days int, p_continuity text default null)
returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_cont text := nullif(btrim(coalesce(p_continuity, '')), '');
  v_member uuid;
  v_id uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'followups.work');
  select * into l from public.customer_links where tenant_id = p_tenant and id = p_link and status = 'active' for update;
  if not found or not app.can_see_customer(p_tenant, l.customer_id)
     or exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = l.customer_id and c.merged_into is not null) then
    raise exception 'unknown link' using errcode = '22023';
  end if;
  if not app.can_close_care(p_tenant, l.customer_id) then
    raise exception 'permission denied' using errcode = '42501';
  end if;
  if p_reason is null or p_reason not in ('care_completed', 'patient_request', 'moved_away', 'company_closing', 'team_change')
     or p_days is null or p_days not between 0 and 90 or length(coalesce(v_cont, '')) > 300 then
    raise exception 'invalid closure' using errcode = '22023';
  end if;
  -- quando a empresa decide encerrar, o aviso tem mínimo e o paciente recebe o caminho para continuar o cuidado
  if p_reason in ('moved_away', 'company_closing', 'team_change') and (p_days < 30 or v_cont is null) then
    raise exception 'notice too short or without continuity plan' using errcode = '22023';
  end if;
  v_member := app.my_membership(p_tenant);
  if v_member is null then raise exception 'unknown link' using errcode = '22023'; end if;
  begin
    insert into public.care_closures (tenant_id, link_id, customer_id, reason, continuity, announced_by, notice_until)
    values (p_tenant, l.id, l.customer_id, p_reason, v_cont, v_member, now() + p_days * interval '1 day')
    returning id into v_id;
  exception when unique_violation then
    raise exception 'closure already announced' using errcode = '22023';
  end;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (p_tenant, l.id, 'closure', 'announced');
  perform app.audit(p_tenant, 'care_closure_announced', 'care_closures', v_id::text, null,
    jsonb_build_object('customer', l.customer_id, 'reason', p_reason, 'days', p_days), 'encerramento do vínculo anunciado');
  return v_id;
end $$;

create function public.cancel_care_closure(p_tenant uuid, p_closure uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v public.care_closures;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'followups.work');
  select * into v from public.care_closures where tenant_id = p_tenant and id = p_closure and status = 'announced' for update;
  if not found or not app.can_see_customer(p_tenant, v.customer_id) then
    raise exception 'unknown closure' using errcode = '22023';
  end if;
  if not app.can_close_care(p_tenant, v.customer_id) then
    raise exception 'permission denied' using errcode = '42501';
  end if;
  update public.care_closures set status = 'cancelled', ended_at = now(), ended_by = app.my_membership(p_tenant)
  where tenant_id = p_tenant and id = p_closure;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (p_tenant, v.link_id, 'closure', 'cancelled');
  perform app.audit(p_tenant, 'care_closure_cancelled', 'care_closures', p_closure::text, null,
    jsonb_build_object('customer', v.customer_id), 'encerramento do vínculo cancelado');
end $$;

-- Só conclui depois da data do aviso; o vínculo é encerrado e a conversa fica no histórico da empresa.
create function public.complete_care_closure(p_tenant uuid, p_closure uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v public.care_closures;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'followups.work');
  select * into v from public.care_closures where tenant_id = p_tenant and id = p_closure and status = 'announced' for update;
  if not found or not app.can_see_customer(p_tenant, v.customer_id) then
    raise exception 'unknown closure' using errcode = '22023';
  end if;
  if not app.can_close_care(p_tenant, v.customer_id) then
    raise exception 'permission denied' using errcode = '42501';
  end if;
  if v.notice_until > now() then
    raise exception 'notice period not over' using errcode = '22023';
  end if;
  update public.customer_links set status = 'revoked', ended_at = now()
  where tenant_id = p_tenant and id = v.link_id and status in ('pending', 'active');
  delete from public.channel_holds where tenant_id = p_tenant and link_id = v.link_id;
  update public.care_closures set status = 'completed', ended_at = now(), ended_by = app.my_membership(p_tenant)
  where tenant_id = p_tenant and id = p_closure;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (p_tenant, v.link_id, 'closure', 'completed');
  insert into public.channel_events (tenant_id, link_id, kind) values (p_tenant, v.link_id, 'revoked');
  perform app.audit(p_tenant, 'care_closure_completed', 'care_closures', p_closure::text, null,
    jsonb_build_object('customer', v.customer_id, 'reason', v.reason), 'encerramento do vínculo concluído');
end $$;

create function public.customer_closures(p_tenant uuid, p_customer uuid)
returns table (cl_id uuid, cl_link uuid, cl_reason text, cl_continuity text, cl_announced_at timestamptz,
               cl_notice_until timestamptz, cl_status text, cl_ended_at timestamptz, cl_due boolean, cl_can_close boolean)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_channel(p_tenant, 'followups.work');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
  select c.id, c.link_id, c.reason, c.continuity, c.announced_at, c.notice_until, c.status, c.ended_at,
         (c.status = 'announced' and c.notice_until <= now()), app.can_close_care(p_tenant, p_customer)
  from public.care_closures c
  where c.tenant_id = p_tenant and c.customer_id = p_customer
  order by c.announced_at desc, c.id limit 10;
end $$;

-- O que o paciente vê do encerramento: motivo codificado, data e como continuar o cuidado. Nada interno.
create function public.my_channel_closure(p_link uuid)
returns table (cl_reason text, cl_continuity text, cl_announced_at timestamptz, cl_notice_until timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select c.reason, c.continuity, c.announced_at, c.notice_until from public.care_closures c
  where c.tenant_id = l.tenant_id and c.link_id = l.id and c.status = 'announced'
  limit 1;
end $$;

-- ───────────── encerramentos com aviso vencido ─────────────
-- Aviso cumprido e vínculo ainda aberto: alguém precisa concluir ou cancelar. Não usa a sentinela para não misturar
-- continuidade do cuidado com pendência de encerramento.
create function public.due_care_closures(p_tenant uuid)
returns table (cl_id uuid, cl_customer uuid, cl_customer_name text, cl_reason text, cl_notice_until timestamptz, cl_link uuid)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_channel(p_tenant, 'followups.work');
  return query
  select c.id, c.customer_id, u.name, c.reason, c.notice_until, c.link_id
  from public.care_closures c
  join public.customers u on u.tenant_id = c.tenant_id and u.id = c.customer_id
  where c.tenant_id = p_tenant and c.status = 'announced' and c.notice_until <= now()
    and u.merged_into is null and app.can_see_customer(p_tenant, c.customer_id)
  order by c.notice_until, c.id limit 100;
end $$;

-- ───────────── indicadores ─────────────
-- Tudo sobre os clientes que a pessoa enxerga (a mesma carteira da fila e da sentinela). O tempo de resposta conta da
-- primeira mensagem sem resposta até a resposta da equipe; «no prazo» usa o prazo vigente da empresa.
create function public.channel_indicators(p_tenant uuid, p_days int)
returns table (ind_key text, ind_value numeric)
language plpgsql stable security definer set search_path = '' as
$$
declare
  v_hours int;
  v_from timestamptz;
begin
  perform app.require_channel(p_tenant, 'followups.work');
  if p_days is null or p_days not in (7, 30, 90) then
    raise exception 'invalid window' using errcode = '22023';
  end if;
  v_hours := app.channel_hours(p_tenant);
  v_from := now() - p_days * interval '1 day';
  return query
  with seen as (
    select c.id from public.customers c
    where c.tenant_id = p_tenant and c.merged_into is null and app.can_see_customer(p_tenant, c.id)
  ), got as (
    select r.id from public.customer_reports r join seen s on s.id = r.customer_id
    where r.tenant_id = p_tenant and r.created_at >= v_from
  ), batch as (
    -- uma resposta fecha o lote de mensagens entre a resposta anterior e ela
    select y.id,
           y.created_at - (select min(r.created_at) from public.customer_reports r
                           where r.tenant_id = p_tenant and r.link_id = y.link_id and r.created_at < y.created_at
                             and r.created_at > coalesce((select max(y2.created_at) from public.channel_replies y2
                                                          where y2.tenant_id = p_tenant and y2.link_id = y.link_id and y2.created_at < y.created_at), '-infinity')) as took
    from public.channel_replies y join seen s on s.id = y.customer_id
    where y.tenant_id = p_tenant and y.created_at >= v_from
  ), answered as (
    select b.took from batch b where b.took is not null
  ), q as (
    select * from public.channel_queue(p_tenant)
  )
  select 'received'::text, count(*)::numeric from got
  union all select 'answered', count(*)::numeric from answered
  union all select 'in_time', count(*) filter (where d.took <= v_hours * interval '1 hour')::numeric from answered d
  union all select 'median_hours', coalesce(round((percentile_cont(0.5) within group (order by extract(epoch from d.took) / 3600))::numeric, 1), 0) from answered d
  union all select 'p90_hours', coalesce(round((percentile_cont(0.9) within group (order by extract(epoch from d.took) / 3600))::numeric, 1), 0) from answered d
  union all select 'waiting', count(*)::numeric from q
  union all select 'overdue', count(*) filter (where q.q_level in ('overdue', 'escalated'))::numeric from q
  union all select 'escalated', count(*) filter (where q.q_level = 'escalated')::numeric from q
  union all select 'checkins_sent', count(*)::numeric from public.channel_checkins k join seen s on s.id = k.customer_id
    where k.tenant_id = p_tenant and k.asked_at >= v_from
  union all select 'checkins_answered', count(*)::numeric from public.channel_checkins k join seen s on s.id = k.customer_id
    where k.tenant_id = p_tenant and k.asked_at >= v_from and k.answered_at is not null
  union all select 'sig_' || r.s_rule, count(*)::numeric from app.sentinel_rows(p_tenant, true) r group by r.s_rule
  union all select 'closures_due', count(*)::numeric from public.care_closures cl join seen s on s.id = cl.customer_id
    where cl.tenant_id = p_tenant and cl.status = 'announced' and cl.notice_until <= now()
  union all select 'closures_announced', count(*)::numeric from public.care_closures cl join seen s on s.id = cl.customer_id
    where cl.tenant_id = p_tenant and cl.announced_at >= v_from;
end $$;

-- Carga por pessoa: só para quem gere o canal, só tarefas de clientes que enxerga, e como carga (não é ranking).
create function public.channel_capacity(p_tenant uuid)
returns table (cap_member uuid, cap_open int, cap_overdue int, cap_waiting int)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_channel(p_tenant, 'channel.manage');
  return query
  select t.assignee_id,
         count(*)::int,
         (count(*) filter (where t.due_on < current_date))::int,
         (count(*) filter (where exists (select 1 from public.customer_reports r
                                         where r.tenant_id = p_tenant and r.task_id = t.id)))::int
  from public.care_tasks t
  where t.tenant_id = p_tenant and t.status = 'open' and app.can_see_customer(p_tenant, t.customer_id)
  group by t.assignee_id
  order by 2 desc, 1
  limit 200;
end $$;

revoke all on function public.announce_care_closure(uuid, uuid, text, int, text), public.cancel_care_closure(uuid, uuid),
  public.complete_care_closure(uuid, uuid), public.customer_closures(uuid, uuid), public.my_channel_closure(uuid),
  public.channel_indicators(uuid, int), public.channel_capacity(uuid), public.due_care_closures(uuid) from public, anon;
grant execute on function public.announce_care_closure(uuid, uuid, text, int, text), public.cancel_care_closure(uuid, uuid),
  public.complete_care_closure(uuid, uuid), public.customer_closures(uuid, uuid), public.my_channel_closure(uuid),
  public.channel_indicators(uuid, int), public.channel_capacity(uuid), public.due_care_closures(uuid) to authenticated;
