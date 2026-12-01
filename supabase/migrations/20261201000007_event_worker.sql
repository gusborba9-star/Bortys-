-- Etapa 7: worker da outbox dentro do banco, saúde da fila para a equipe da Bortys e correlação de pedidos.
-- Definição, ameaças e limites: docs/onda-2/05-eventos-e-observabilidade.md
--
-- risco: a rotina diária apaga só o registro de execuções dos próprios agendamentos da Bortys com mais
-- de 7 dias (cron.job_run_details). Nenhum dado de negócio, evento ou auditoria é apagado. Para
-- desfazer: select cron.unschedule('bortys-cron-log').

-- ───────────────────────── correlação do pedido ─────────────────────────

-- O valor definido dentro do banco manda; sem ele, vale o cabeçalho que a aplicação envia pela API.
-- É só uma pista para ligar registros: quem fala direto com a API pode inventá-la, e ela não prova nada.
create function app.correlation_id() returns text
language sql stable set search_path = '' as
$$
  select coalesce(
    left(nullif(current_setting('app.correlation_id', true), ''), 200),
    (select h from (select nullif(current_setting('request.headers', true), '')::json ->> 'x-correlation-id' as h) q
     where h ~ '^[A-Za-z0-9-]{8,64}$'))
$$;

create or replace function app.audit(p_tenant uuid, p_action text, p_entity text, p_entity_id text,
                                     p_before jsonb default null, p_after jsonb default null,
                                     p_reason text default null) returns void
language sql security definer set search_path = '' as
$$
  insert into public.audit_events (tenant_id, actor_user_id, actor_type, action, entity_type,
    entity_id, reason, correlation_id, request_id, before, after)
  values (p_tenant, app.uid(), case when app.uid() is null then 'system' else 'user' end,
    p_action, p_entity, p_entity_id, p_reason,
    app.correlation_id(),
    left(nullif(current_setting('app.request_id', true), ''), 200),
    p_before, p_after)
$$;

-- Chamar somente dentro da transação que já bloqueou a linha do agregado.
create or replace function app.emit_event(p_tenant uuid, p_type text, p_aggregate_type text,
                                          p_aggregate_id uuid, p_payload jsonb) returns void
language sql security definer set search_path = '' as
$$
  insert into public.outbox_events (tenant_id, event_type, version, actor_id, source, correlation_id,
    aggregate_type, aggregate_id, aggregate_seq, payload)
  select p_tenant, p_type, 1, app.uid(), 'bortys.database', app.correlation_id(),
    p_aggregate_type, p_aggregate_id,
    coalesce(max(e.aggregate_seq), 0) + 1, p_payload
  from public.outbox_events e
  where e.tenant_id = p_tenant and e.aggregate_type = p_aggregate_type and e.aggregate_id = p_aggregate_id
$$;

-- ───────────────────────── worker ─────────────────────────

-- Quem reage a cada tipo de evento. Só migração grava aqui: o nome vira chamada de função.
-- A função recebe a linha do evento, fica no schema `app` e o efeito dela é atômico com a entrega.
create table app.event_handlers (
  event_type text not null check (event_type ~ '^[a-z_]+(\.[a-z_]+)+$'),
  consumer   text not null check (consumer ~ '^[a-z][a-z0-9_.]{0,63}$'),
  handler    text not null check (handler ~ '^[a-z_][a-z0-9_]{0,62}$'),
  primary key (event_type, consumer)
);

-- Sinal de vida: parado é o que não escreve aqui.
create table app.worker_heartbeat (
  worker       text primary key,
  last_run_at  timestamptz not null,
  last_done    int not null,
  last_failed  int not null,
  total_done   bigint not null,
  total_failed bigint not null
);

alter table app.event_handlers enable row level security;
alter table app.worker_heartbeat enable row level security;
revoke all on app.event_handlers, app.worker_heartbeat from public, anon, authenticated, bortys_worker;

-- A fila é lida em ordem de chegada, um evento por vez; os mortos, em lista própria.
create index outbox_queue_idx on public.outbox_events (occurred_at, id) where status in ('pending', 'processing');
create index outbox_dead_idx on public.outbox_events (occurred_at, id) where status = 'dead';

-- Uma rodada: reserva um evento, entrega a quem reage a ele e conclui. A falha desfaz o efeito daquele
-- evento (e só dele) e agenda nova tentativa; a oitava o deixa morto. Evento sem ninguém interessado é
-- concluído e continua guardado.
create function app.run_outbox(p_limit int default 200, p_seconds int default 20) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  v_started    timestamptz := clock_timestamp();
  v_limit      int := least(greatest(coalesce(p_limit, 200), 0), 500);
  v_budget     interval := make_interval(secs => least(greatest(coalesce(p_seconds, 20), 1), 50));
  v_event      public.outbox_events;
  v_next       record;
  v_consumer   text;
  v_state      text;
  v_constraint text;
  v_done       int := 0;
  v_failed     int := 0;
  v_stopped    boolean := false;
begin
  -- esperar linha travada por outro não pode prender a fila inteira
  perform set_config('lock_timeout', '2s', true);
  while v_done + v_failed < v_limit and not v_stopped and clock_timestamp() - v_started < v_budget loop
    select * into v_event from public.worker_claim_events(1, 60);
    exit when not found;
    v_consumer := null;
    begin
      -- o que o consumidor gravar fica ligado ao pedido que gerou o evento
      perform set_config('app.correlation_id', coalesce(v_event.correlation_id, ''), true);
      for v_next in select h.consumer, h.handler from app.event_handlers h
                    where h.event_type = v_event.event_type order by h.consumer loop
        v_consumer := v_next.consumer;
        if public.worker_consume_once(v_next.consumer, v_event.id) then
          execute format('select app.%I($1)', v_next.handler) using v_event;
        end if;
      end loop;
      -- regra adiada para o fim da transação é cobrada já: lá fora ela desfaria a rodada inteira
      set constraints all immediate;
      perform public.worker_complete_event(v_event.id, v_event.lease_token);
      v_done := v_done + 1;
    exception when others or query_canceled or assert_failure then
      -- só o código do erro, o consumidor e a regra violada: a mensagem pode trazer dado de cliente
      get stacked diagnostics v_state = returned_sqlstate, v_constraint = constraint_name;
      perform public.worker_fail_event(v_event.id, v_event.lease_token,
                                       concat_ws(' ', v_state, v_consumer, nullif(v_constraint, '')));
      v_failed := v_failed + 1;
      -- tempo esgotado ou cancelamento: encerra a rodada, já registrada
      v_stopped := v_state = '57014';
    end;
    perform set_config('app.correlation_id', '', true);
  end loop;
  insert into app.worker_heartbeat as h
    (worker, last_run_at, last_done, last_failed, total_done, total_failed)
  values ('outbox', clock_timestamp(), v_done, v_failed, v_done, v_failed)
  on conflict (worker) do update set last_run_at = excluded.last_run_at, last_done = excluded.last_done,
    last_failed = excluded.last_failed, total_done = h.total_done + excluded.last_done,
    total_failed = h.total_failed + excluded.last_failed;
  return jsonb_build_object('done', v_done, 'failed', v_failed, 'stopped', v_stopped);
end $$;
revoke all on function app.run_outbox(int, int), app.correlation_id() from public;

-- ───────────────────────── saúde da fila (equipe da Bortys) ─────────────────────────

create function public.platform_queue()
returns table (health text, waiting bigint, retrying bigint, held bigint, dead bigint,
               oldest_wait_seconds bigint, last_run_at timestamptz, last_run_age_seconds bigint,
               scheduled boolean)
language plpgsql stable security definer set search_path = '' as
$$
#variable_conflict use_column
declare
  v_scheduled boolean := false;
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  -- sem a extensão de agendamento (banco de teste), a consulta nem é montada
  if pg_catalog.to_regclass('cron.job') is not null then
    execute 'select exists (select 1 from cron.job where jobname = ''bortys-outbox'' and active)'
      into v_scheduled;
  end if;
  return query
  with open_events as materialized (
    select o.tenant_id, o.aggregate_type, o.aggregate_id, o.aggregate_seq, o.status, o.attempts, o.next_attempt_at
    from public.outbox_events o where o.status in ('pending', 'processing')
  ), dead_events as materialized (
    select o.tenant_id, o.aggregate_type, o.aggregate_id, o.aggregate_seq
    from public.outbox_events o where o.status = 'dead'
  ), heads as (
    -- o primeiro evento aberto de cada registro: só ele pode ser entregue
    select distinct on (e.tenant_id, e.aggregate_type, e.aggregate_id) e.*
    from open_events e
    order by e.tenant_id, e.aggregate_type, e.aggregate_id, e.aggregate_seq
  ), numbers as (
    select
      (select count(*) from open_events) as waiting,
      (select count(*) from open_events e where e.attempts > 0) as retrying,
      (select count(*) from open_events e where exists (
         select 1 from dead_events d where d.tenant_id = e.tenant_id and d.aggregate_type = e.aggregate_type
           and d.aggregate_id = e.aggregate_id and d.aggregate_seq < e.aggregate_seq)) as held,
      (select count(*) from dead_events) as dead,
      -- há quanto tempo o que já podia ter sido entregue espera; o retido por um morto não conta
      coalesce((select extract(epoch from now() - min(h.next_attempt_at))::bigint from heads h
        where h.next_attempt_at <= now() and not exists (
          select 1 from dead_events d where d.tenant_id = h.tenant_id and d.aggregate_type = h.aggregate_type
            and d.aggregate_id = h.aggregate_id and d.aggregate_seq < h.aggregate_seq)), 0) as oldest
  ), beat as (
    select max(b.last_run_at) as at from app.worker_heartbeat b where b.worker = 'outbox'
  )
  select
    case when beat.at is null or now() - beat.at > interval '5 minutes' then 'stopped'
         when numbers.dead > 0 then 'dead'
         when numbers.oldest > 300 then 'late'
         else 'ok' end,
    numbers.waiting, numbers.retrying, numbers.held, numbers.dead, greatest(numbers.oldest, 0), beat.at,
    greatest(extract(epoch from now() - beat.at)::bigint, 0), v_scheduled
  from numbers, beat;
end $$;

-- Eventos que pedem atenção: os mortos ou os que estão em nova tentativa. Sem o conteúdo do evento.
create function public.platform_queue_events(p_state text default 'dead', p_after_at timestamptz default null,
                                             p_after_id uuid default null, p_limit int default 50)
returns table (id uuid, tenant_id uuid, tenant_name text, event_type text, aggregate_id uuid,
               attempts int, occurred_at timestamptz, next_attempt_at timestamptz, error text, held bigint)
language plpgsql stable security definer set search_path = '' as
$$
#variable_conflict use_column
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  if p_state is null or p_state not in ('dead', 'retrying') then
    raise exception 'unknown queue state' using errcode = '22023';
  end if;
  return query
  select o.id, o.tenant_id, t.name, o.event_type, o.aggregate_id, o.attempts, o.occurred_at,
    o.next_attempt_at,
    -- um consumidor externo grava o texto que quiser: só sai o formato que não carrega dado
    case when o.last_error is null then null
         when o.last_error = 'lease expired'
           or o.last_error ~ '^[0-9A-Z]{5}( [a-z][a-z0-9_.]{0,63}){0,2}$' then o.last_error
         else 'hidden' end,
    (select count(*) from public.outbox_events n
     where n.tenant_id = o.tenant_id and n.aggregate_type = o.aggregate_type
       and n.aggregate_id = o.aggregate_id and n.aggregate_seq > o.aggregate_seq and n.status <> 'done')
  from public.outbox_events o join public.tenants t on t.id = o.tenant_id
  where case when p_state = 'dead' then o.status = 'dead'
             else o.status in ('pending', 'processing') and o.attempts > 0 and o.last_error is not null end
    and (p_after_at is null or (o.occurred_at, o.id) > (p_after_at, p_after_id))
  order by o.occurred_at, o.id
  limit least(greatest(coalesce(p_limit, 50), 1), 100);
end $$;

revoke all on function public.platform_queue(), public.platform_queue_events(text, timestamptz, uuid, int)
  from public, anon;
grant execute on function public.platform_queue(), public.platform_queue_events(text, timestamptz, uuid, int)
  to authenticated;

-- ───────────────────────── agendamento ─────────────────────────

-- No Supabase o worker roda pelo agendador do próprio banco: sem servidor, sem senha e sem chave.
-- Onde a extensão não existe (banco descartável de teste), as funções são chamadas diretamente.
do $$
begin
  if current_database() = 'postgres'
     and exists (select 1 from pg_catalog.pg_available_extensions where name = 'pg_cron') then
    create extension if not exists pg_cron with schema pg_catalog;
    perform cron.schedule('bortys-outbox', '* * * * *', 'select app.run_outbox()');
    perform cron.schedule('bortys-cron-log', '17 6 * * *',
      $cmd$delete from cron.job_run_details d using cron.job j
           where d.jobid = j.jobid and j.jobname like 'bortys-%' and d.end_time < now() - interval '7 days'$cmd$);
  end if;
end $$;
