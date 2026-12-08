-- O3-11 C2 — Agendamento público com disponibilidade real.
--
-- Reaproveita o motor de agenda do Core (resources, bookings, conflito por exclusão no banco, reserva provisória com validade)
-- e acrescenta só o que faltava: horários de funcionamento e escalas, ausências e feriados, habilitação profissional×serviço,
-- política de reserva pública e UMA definição de "horário disponível" (app.slot_fits), usada por oferta, reserva e confirmação.
--  * Dois modos por empresa e por serviço: 'request' (solicitar atendimento: nunca confirma sozinho; é o pedido C1a de tipo
--    'booking') e 'book' (reservar horário: cria uma reserva provisória que bloqueia o horário até a equipe confirmar ou vencer).
--  * A reserva pública nasce SEM cliente (a visitante é anônima): o Core passa a aceitar bookings.customer_id nulo apenas em
--    reserva provisória, cancelada ou vencida; confirmar exige cliente. O cliente entra pelo fluxo C1b (reuso sem duplicar).
--  * Confirmar = converter o pedido (C1b) + vincular o cliente + confirmar a reserva, numa transação, revalidando validade e
--    disponibilidade. Reserva não cria orçamento nem cobrança.
--  * Anônimo: três funções (oferta de horários, reservar, consultar o estado pela chave secreta da reserva).
--
-- risco: aditiva, exceto: bookings.customer_id deixa de ser obrigatório (com check que o exige fora de provisória/cancelada/vencida);
-- app.guard_booking, app.release_expired_holds, app.enforce_state e app.guard_public_contact recriadas (mesma assinatura).
-- Para desfazer: remover as funções e tabelas novas, restaurar as funções anteriores e o NOT NULL (só sem reservas sem cliente).

insert into public.features (key, module_key, name, description, default_on) values
  ('scheduling.public_booking', 'scheduling', 'Agendamento público',
   'Reserva de horário ou pedido de atendimento no perfil público, com disponibilidade real da agenda', false);

-- ───────────────────────── Core: reserva sem cliente só enquanto provisória ─────────────────────────
alter table public.bookings alter column customer_id drop not null;
alter table public.bookings add constraint bookings_customer_required
  check (customer_id is not null or status in ('held', 'cancelled', 'expired'));

alter table public.resources add column public_label text
  check (public_label is null or length(btrim(public_label)) between 2 and 60);

-- Operação autorizada por função de reserva pública (valor local da transação; só as funções abaixo o ligam).
create function app.public_booking_op() returns boolean
language sql stable set search_path = '' as
$$ select coalesce(pg_catalog.current_setting('app.public_booking', true), '') = 'on' $$;
revoke all on function app.public_booking_op() from public, anon, authenticated;

create or replace function app.guard_booking() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  -- a reserva pública anônima só pode nascer provisória e sem cliente, ou vencer; o resto exige permissão de agenda
  if app.public_booking_op() and (
       (tg_op = 'INSERT' and new.status = 'held' and new.customer_id is null and new.source_channel = 'public_profile')
    or (tg_op = 'UPDATE' and old.status = 'held' and old.source_channel = 'public_profile' and new.status = 'expired'
        and (new.starts_at, new.ends_at, new.resource_id, new.customer_id)
            is not distinct from (old.starts_at, old.ends_at, old.resource_id, old.customer_id))) then
    null;
  else
    perform app.require_write(new.tenant_id, 'schedule.write', new.unit_id);
  end if;
  -- antes da restrição de conflito, para a mensagem não revelar a agenda de outra unidade
  if not exists (select 1 from public.resources r where r.tenant_id = new.tenant_id
                 and r.unit_id = new.unit_id and r.id = new.resource_id) then
    raise foreign_key_violation using message = 'resource does not belong to this unit';
  end if;
  if tg_op = 'UPDATE' then
    if new.status in ('cancelled', 'expired', 'no_show', 'completed') and new.status = old.status
       and to_jsonb(new) is distinct from to_jsonb(old) then
      raise exception 'finished booking is frozen' using errcode = '23514';
    end if;
    if new.status <> old.status and
       (new.starts_at, new.ends_at, new.resource_id, new.customer_id, new.buffer_before, new.buffer_after)
       is distinct from
       (old.starts_at, old.ends_at, old.resource_id, old.customer_id, old.buffer_before, old.buffer_after) then
      raise exception 'status change cannot move the booking' using errcode = '23514';
    end if;
    if old.status = 'held' and new.status = 'confirmed' and old.hold_expires_at <= now() then
      raise exception 'hold has expired' using errcode = '23514';
    end if;
    if old.status = 'held' and new.status = 'expired' and old.hold_expires_at > now() then
      raise exception 'hold is still valid' using errcode = '23514';
    end if;
  end if;
  new.busy := tstzrange(new.starts_at - make_interval(mins => new.buffer_before),
                        new.ends_at + make_interval(mins => new.buffer_after), '[)');
  if new.status = 'held' then
    if tg_op = 'INSERT' or new.hold_expires_at is distinct from old.hold_expires_at then
      if new.hold_expires_at is null or new.hold_expires_at <= now()
         or new.hold_expires_at > now() + interval '24 hours' then
        raise exception 'hold needs an expiry within 24 hours' using errcode = '23514';
      end if;
    end if;
  end if;
  return new;
end $$;

create or replace function app.release_expired_holds() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  if not (app.public_booking_op() and new.status = 'held' and new.source_channel = 'public_profile') then
    perform app.require_write(new.tenant_id, 'schedule.write', new.unit_id);
  end if;
  -- fila por recurso: a disputa termina em erro de conflito, não em deadlock
  perform pg_advisory_xact_lock(hashtextextended(new.tenant_id::text || new.resource_id::text, 0));
  update public.bookings set status = 'expired'
  where tenant_id = new.tenant_id and unit_id = new.unit_id and resource_id = new.resource_id
    and status = 'held' and hold_expires_at <= now();
  return new;
end $$;

-- A máquina de estados continua exigindo identidade; só a operação pública ligada pelas funções abaixo dispensa o login.
create or replace function app.enforce_state() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare
  v_perm text;
  v_unit uuid := nullif(to_jsonb(new) ->> 'unit_id', '')::uuid;
  v_ok boolean;
begin
  if app.uid() is null and not app.is_db_admin()
     and not (app.public_booking_op() and tg_table_name = 'bookings') then
    raise exception 'authentication required' using errcode = '42501';
  end if;
  if tg_op = 'INSERT' then
    if not exists (select 1 from app.state_initial where machine = tg_table_name and state = new.status) then
      raise exception '% cannot start as %', tg_table_name, new.status using errcode = '23514';
    end if;
    return new;
  end if;
  if new.status = old.status then return new; end if;
  select permission into v_perm from app.state_transitions
  where machine = tg_table_name and from_state = old.status and to_state = new.status;
  -- única exceção às transições declaradas: a função que cancela orçamento aprovado deixa a autorização
  if v_perm is null and tg_table_name = 'quotes' and old.status = 'approved' and new.status = 'cancelled' then
    if app.consume_grant('quotes', new.id, 'cancel_approved') then v_perm := 'quotes.approve'; end if;
  end if;
  if v_perm is null then
    raise exception '% cannot go from % to %', tg_table_name, old.status, new.status using errcode = '23514';
  end if;
  if app.uid() is not null then
    v_ok := case when tg_table_name = 'customers'
                 then app.has_perm_entity(new.tenant_id, v_perm, (to_jsonb(new) ->> 'legal_entity_id')::uuid)
                 else app.has_perm(new.tenant_id, v_perm, v_unit) end;
    if not v_ok then
      raise exception 'permission % required', v_perm using errcode = '42501';
    end if;
  end if;
  perform app.emit_event(new.tenant_id, tg_table_name || '.status_changed', tg_table_name, new.id,
    jsonb_build_object('from', old.status, 'to', new.status, 'unit_id', v_unit));
  return new;
end $$;

-- ───────────────────────── Horários, ausências, habilitação e política ─────────────────────────
-- resource_id nulo = horário de funcionamento da unidade; preenchido = escala do recurso/profissional.
create table public.agenda_hours (
  tenant_id   uuid not null references public.tenants (id),
  unit_id     uuid not null,
  id          uuid not null default gen_random_uuid(),
  resource_id uuid,
  weekday     smallint not null check (weekday between 0 and 6),
  opens       time not null,
  closes      time not null,
  primary key (tenant_id, id),
  check (closes > opens),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, unit_id, resource_id) references public.resources (tenant_id, unit_id, id)
);
create index agenda_hours_lookup on public.agenda_hours (tenant_id, unit_id, resource_id, weekday);
alter table public.agenda_hours enable row level security;
revoke all on public.agenda_hours from public, anon, authenticated, bortys_worker;

-- Ausência, feriado ou bloqueio: de um recurso, ou da unidade inteira (resource_id nulo).
create table public.agenda_absences (
  tenant_id   uuid not null references public.tenants (id),
  unit_id     uuid not null,
  id          uuid not null default gen_random_uuid(),
  resource_id uuid,
  starts_at   timestamptz not null,
  ends_at     timestamptz not null,
  reason      text check (reason is null or length(reason) <= 2000),
  created_by  uuid,
  created_at  timestamptz not null default now(),
  primary key (tenant_id, id),
  check (ends_at > starts_at and ends_at - starts_at <= interval '366 days'),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, unit_id, resource_id) references public.resources (tenant_id, unit_id, id)
);
create index agenda_absences_lookup on public.agenda_absences (tenant_id, unit_id, resource_id, starts_at);
alter table public.agenda_absences enable row level security;
revoke all on public.agenda_absences from public, anon, authenticated, bortys_worker;

-- Quem faz o quê: sem linha, o recurso não atende o serviço.
create table public.resource_services (
  tenant_id   uuid not null references public.tenants (id),
  unit_id     uuid not null,
  resource_id uuid not null,
  item_id     uuid not null,
  primary key (tenant_id, resource_id, item_id),
  foreign key (tenant_id, unit_id, resource_id) references public.resources (tenant_id, unit_id, id),
  foreign key (tenant_id, item_id) references public.catalog_items (tenant_id, id)
);
create index resource_services_resource on public.resource_services (tenant_id, unit_id, resource_id);
create index resource_services_item on public.resource_services (tenant_id, item_id);
alter table public.resource_services enable row level security;
revoke all on public.resource_services from public, anon, authenticated, bortys_worker;

-- Política única da empresa para o canal público. Sem linha, o canal está desligado.
create table public.public_booking_policy (
  tenant_id        uuid primary key references public.tenants (id),
  unit_id          uuid not null,
  default_mode     text not null default 'request' check (default_mode in ('request', 'book')),
  hold_minutes     integer not null default 120 check (hold_minutes between 5 and 1440),
  min_notice_min   integer not null default 120 check (min_notice_min between 0 and 20160),
  max_advance_days integer not null default 60 check (max_advance_days between 1 and 365),
  slot_step_min    integer not null default 30 check (slot_step_min between 5 and 240),
  updated_at       timestamptz not null default now(),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);
create index public_booking_policy_unit on public.public_booking_policy (tenant_id, unit_id);
alter table public.public_booking_policy enable row level security;
revoke all on public.public_booking_policy from public, anon, authenticated, bortys_worker;

-- Exceção por serviço: 'off' (não aparece para agendar), 'request' ou 'book'.
create table public.public_booking_services (
  tenant_id uuid not null references public.tenants (id),
  item_id   uuid not null,
  mode      text not null check (mode in ('off', 'request', 'book')),
  primary key (tenant_id, item_id),
  foreign key (tenant_id, item_id) references public.catalog_items (tenant_id, id)
);
alter table public.public_booking_services enable row level security;
revoke all on public.public_booking_services from public, anon, authenticated, bortys_worker;

-- Ligação do pedido de contato com a reserva e a chave de idempotência da visitante.
alter table public.public_contact_requests add column booking_id uuid;
alter table public.public_contact_requests add column idempotency_key text
  check (idempotency_key is null or idempotency_key ~ '^[A-Za-z0-9_-]{22,64}$');
alter table public.public_contact_requests add constraint public_contact_requests_booking_fkey
  foreign key (tenant_id, booking_id) references public.bookings (tenant_id, id);
create index public_contact_requests_booking on public.public_contact_requests (tenant_id, booking_id);
create unique index public_contact_requests_idem on public.public_contact_requests (tenant_id, idempotency_key);

create or replace function app.guard_public_contact() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if (new.tenant_id, new.id, new.kind, new.name, new.phone, new.email, new.message, new.item_id, new.consent_version,
      new.consent_at, new.contact_key, new.created_at, new.expires_at, new.booking_id, new.idempotency_key)
     is distinct from (old.tenant_id, old.id, old.kind, old.name, old.phone, old.email, old.message, old.item_id,
      old.consent_version, old.consent_at, old.contact_key, old.created_at, old.expires_at, old.booking_id, old.idempotency_key) then
    raise exception 'a contact request is immutable except for its status' using errcode = '23514';
  end if;
  if old.status in ('accepted', 'dismissed') and new.status <> old.status then
    raise exception 'a handled request is final' using errcode = '22023';
  end if;
  if (old.converted_customer_id is not null and new.converted_customer_id is not null
        and new.converted_customer_id <> old.converted_customer_id)
     or (old.converted_request_id is not null and new.converted_request_id is not null
        and new.converted_request_id <> old.converted_request_id)
     or (old.converted_quote_id is not null and new.converted_quote_id is not null
        and new.converted_quote_id <> old.converted_quote_id)
     or (old.converted_at is not null and new.converted_at is distinct from old.converted_at) then
    raise exception 'a converted request keeps its conversion' using errcode = '22023';
  end if;
  return new;
end $$;

-- ───────────────────────── A definição única de "horário disponível" ─────────────────────────
-- Vale para um recurso, um serviço e um instante de início: unidade ativa, recurso ativo e habilitado, dentro da escala do
-- recurso e do funcionamento da unidade (se a unidade declarou horários), sem ausência/feriado e sem outra reserva válida
-- (confirmada, em andamento ou provisória não vencida; buffers incluídos). Não olha antecedência nem intervalo de oferta.
create function app.slot_fits(p_tenant uuid, p_unit uuid, p_item uuid, p_resource uuid, p_start timestamptz,
  p_exclude uuid default null) returns boolean
language plpgsql stable security definer set search_path = '' as
$$
declare
  v_tz text;
  v_item public.catalog_items;
  v_end timestamptz;
  v_ls timestamp;
  v_le timestamp;
  v_dow smallint;
begin
  select t.timezone into v_tz from public.tenants t where t.id = p_tenant;
  select * into v_item from public.catalog_items i
  where i.tenant_id = p_tenant and i.id = p_item and i.active and i.kind = 'service' and i.duration_min is not null;
  if v_tz is null or v_item.id is null or p_start is null then return false; end if;
  if not exists (select 1 from public.units u where u.tenant_id = p_tenant and u.id = p_unit and u.state = 'active') then
    return false;
  end if;
  if not exists (select 1 from public.resources r where r.tenant_id = p_tenant and r.unit_id = p_unit
                 and r.id = p_resource and r.active) then
    return false;
  end if;
  if not exists (select 1 from public.resource_services s where s.tenant_id = p_tenant and s.unit_id = p_unit
                 and s.resource_id = p_resource and s.item_id = p_item) then
    return false;
  end if;
  v_end := p_start + make_interval(mins => v_item.duration_min);
  v_ls := p_start at time zone v_tz;
  v_le := v_end at time zone v_tz;
  if v_le::date <> v_ls::date then return false; end if;
  v_dow := extract(dow from v_ls)::smallint;
  if not exists (select 1 from public.agenda_hours h where h.tenant_id = p_tenant and h.unit_id = p_unit
                 and h.resource_id = p_resource and h.weekday = v_dow
                 and h.opens <= v_ls::time and v_le::time <= h.closes) then
    return false;
  end if;
  if exists (select 1 from public.agenda_hours h where h.tenant_id = p_tenant and h.unit_id = p_unit and h.resource_id is null)
     and not exists (select 1 from public.agenda_hours h where h.tenant_id = p_tenant and h.unit_id = p_unit
                     and h.resource_id is null and h.weekday = v_dow
                     and h.opens <= v_ls::time and v_le::time <= h.closes) then
    return false;
  end if;
  if exists (select 1 from public.agenda_absences a where a.tenant_id = p_tenant and a.unit_id = p_unit
             and (a.resource_id = p_resource or a.resource_id is null)
             and tstzrange(a.starts_at, a.ends_at, '[)') && tstzrange(p_start, v_end, '[)')) then
    return false;
  end if;
  if exists (select 1 from public.bookings b
             where b.tenant_id = p_tenant and b.resource_id = p_resource and (p_exclude is null or b.id <> p_exclude)
               and (b.status in ('confirmed', 'in_progress') or (b.status = 'held' and b.hold_expires_at > now()))
               and b.busy && tstzrange(p_start - make_interval(mins => v_item.buffer_before),
                                       v_end + make_interval(mins => v_item.buffer_after), '[)')) then
    return false;
  end if;
  return true;
end $$;
revoke all on function app.slot_fits(uuid, uuid, uuid, uuid, timestamptz, uuid) from public, anon, authenticated;

-- Os horários OFERECIDOS ao público: a grade da política sobre a escala, com antecedência mínima/máxima, só recursos
-- com nome público e habilitados, cada um validado por app.slot_fits.
create function app.public_slots(p_tenant uuid, p_item uuid, p_resource uuid, p_from date, p_days integer)
returns table (slot_start timestamptz, slot_resource uuid)
language plpgsql stable security definer set search_path = '' as
$$
declare
  v_pol public.public_booking_policy;
  v_tz text;
  v_dur integer;
  v_today date;
  v_day date;
  v_r uuid;
  v_w record;
  v_s timestamp;
  v_ts timestamptz;
begin
  select * into v_pol from public.public_booking_policy p where p.tenant_id = p_tenant;
  select t.timezone into v_tz from public.tenants t where t.id = p_tenant;
  select i.duration_min into v_dur from public.catalog_items i
  where i.tenant_id = p_tenant and i.id = p_item and i.active and i.kind = 'service';
  if v_pol.tenant_id is null or v_tz is null or v_dur is null then return; end if;
  v_today := (now() at time zone v_tz)::date;
  for v_day in
    select d::date from generate_series(greatest(p_from, v_today)::timestamp,
      least((p_from + (p_days - 1))::timestamp, (v_today + v_pol.max_advance_days)::timestamp), interval '1 day') d
  loop
    for v_r in
      select s.resource_id from public.resource_services s
      join public.resources r on r.tenant_id = s.tenant_id and r.unit_id = s.unit_id and r.id = s.resource_id
      where s.tenant_id = p_tenant and s.unit_id = v_pol.unit_id and s.item_id = p_item
        and r.active and r.public_label is not null and (p_resource is null or s.resource_id = p_resource)
      order by r.public_label, s.resource_id
    loop
      for v_w in
        select h.opens, h.closes from public.agenda_hours h
        where h.tenant_id = p_tenant and h.unit_id = v_pol.unit_id and h.resource_id = v_r
          and h.weekday = extract(dow from v_day)::smallint
      loop
        for v_s in
          select g from generate_series(v_day + v_w.opens, v_day + v_w.closes - make_interval(mins => v_dur),
                                        make_interval(mins => v_pol.slot_step_min)) g
        loop
          v_ts := v_s at time zone v_tz;
          if v_ts >= now() + make_interval(mins => v_pol.min_notice_min)
             and v_ts <= now() + make_interval(days => v_pol.max_advance_days)
             and app.slot_fits(p_tenant, v_pol.unit_id, p_item, v_r, v_ts) then
            slot_start := v_ts;
            slot_resource := v_r;
            return next;
          end if;
        end loop;
      end loop;
    end loop;
  end loop;
end $$;
revoke all on function app.public_slots(uuid, uuid, uuid, date, integer) from public, anon, authenticated;

-- Modo efetivo de um serviço: a exceção do serviço ou o padrão da empresa; sem política, desligado.
create function app.public_booking_mode(p_tenant uuid, p_item uuid) returns text
language sql stable security definer set search_path = '' as
$$
  select coalesce((select s.mode from public.public_booking_services s where s.tenant_id = p_tenant and s.item_id = p_item),
                  (select p.default_mode from public.public_booking_policy p where p.tenant_id = p_tenant), 'off')
$$;
revoke all on function app.public_booking_mode(uuid, uuid) from public, anon, authenticated;

-- Recolhe as reservas públicas provisórias vencidas da empresa (libera o horário e deixa a trilha de auditoria).
create function app.expire_public_holds(p_tenant uuid) returns integer
language plpgsql security definer set search_path = '' as
$$
declare
  v_count integer;
begin
  perform pg_catalog.set_config('app.public_booking', 'on', true);
  update public.bookings set status = 'expired'
  where tenant_id = p_tenant and status = 'held' and source_channel = 'public_profile' and hold_expires_at <= now();
  get diagnostics v_count = row_count;
  perform pg_catalog.set_config('app.public_booking', 'off', true);
  return v_count;
end $$;
revoke all on function app.expire_public_holds(uuid) from public, anon, authenticated;

-- ───────────────────────── Anônimo: oferta, reserva e consulta ─────────────────────────
-- Sem serviço: o modo de cada serviço do perfil. Com serviço: profissionais (nome público) e horários livres.
create function public.public_booking_slots(p_slug text, p_service integer default null, p_resource uuid default null,
  p_from date default null, p_days integer default 7) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  v_tenant uuid;
  v_item public.catalog_items;
  v_mode text;
  v_tz text;
  v_from date;
  v_days integer := least(greatest(coalesce(p_days, 7), 1), 14);
  v_unit uuid;
begin
  perform app.public_read_guard('public_booking:read', 600);
  if p_slug is null or p_slug !~ '^[a-z0-9](-?[a-z0-9])*$' or length(p_slug) > 40
     or (p_service is not null and (p_service < 1 or p_service > 30)) then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select p.tenant_id, t.timezone into v_tenant, v_tz
  from public.public_profiles p join public.tenants t on t.id = p.tenant_id
  where p.slug = p_slug and p.published and t.status = 'active'
    and app.feature_effective(p.tenant_id, 'crm.public_profile')
    and app.feature_effective(p.tenant_id, 'crm.public_contact')
    and app.feature_effective(p.tenant_id, 'scheduling.public_booking');
  if v_tenant is null then
    perform app.public_read_guard('public_booking:unknown', 60);
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
  end if;
  perform app.public_read_guard('public_booking:' || v_tenant::text, 120);
  select pol.unit_id into v_unit from public.public_booking_policy pol where pol.tenant_id = v_tenant;
  if v_unit is null then
    return pg_catalog.jsonb_build_object('ok', true, 'services', '[]'::jsonb);
  end if;
  if p_service is null then
    return pg_catalog.jsonb_build_object('ok', true, 'services', coalesce((
      select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('position', s.position,
        'mode', app.public_booking_mode(v_tenant, s.item_id)) order by s.position)
      from public.public_profile_services s join public.catalog_items c on c.tenant_id = s.tenant_id and c.id = s.item_id
      where s.tenant_id = v_tenant and c.active and c.kind = 'service'
        and app.public_booking_mode(v_tenant, s.item_id) <> 'off'), '[]'::jsonb));
  end if;
  select c.* into v_item from public.public_profile_services s
  join public.catalog_items c on c.tenant_id = s.tenant_id and c.id = s.item_id
  where s.tenant_id = v_tenant and s.position = p_service and c.active and c.kind = 'service';
  v_mode := case when v_item.id is null then 'off' else app.public_booking_mode(v_tenant, v_item.id) end;
  if v_mode = 'off' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
  end if;
  v_from := coalesce(p_from, (now() at time zone v_tz)::date);
  if v_from > (now() at time zone v_tz)::date + 400 then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  return pg_catalog.jsonb_build_object('ok', true, 'mode', v_mode, 'timezone', v_tz,
    'duration_min', v_item.duration_min,
    'resources', coalesce((
      select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('id', r.id, 'label', r.public_label) order by r.public_label, r.id)
      from public.resource_services s
      join public.resources r on r.tenant_id = s.tenant_id and r.unit_id = s.unit_id and r.id = s.resource_id
      where s.tenant_id = v_tenant and s.unit_id = v_unit and s.item_id = v_item.id and r.active and r.public_label is not null),
      '[]'::jsonb),
    'slots', case when v_mode <> 'book' or v_item.duration_min is null then '[]'::jsonb else coalesce((
      select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('starts_at', x.starts_at, 'resource_id', x.rid) order by x.starts_at, x.rid)
      from (select q.slot_start as starts_at,
                   p_resource as rid
            from (select distinct on (u.slot_start) u.slot_start, u.slot_resource
                  from app.public_slots(v_tenant, v_item.id, p_resource, v_from, v_days) u
                  order by u.slot_start, u.slot_resource) q
            limit 300) x), '[]'::jsonb) end);
end $$;

-- Estado de uma reserva pela chave secreta guardada no navegador da visitante: só dela, sem dado de ninguém mais.
create function public.public_booking_status(p_slug text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  v_tenant uuid;
  r public.public_contact_requests;
  b public.bookings;
  v_state text;
begin
  perform app.public_read_guard('public_booking:status', 600);
  if p_slug is null or p_slug !~ '^[a-z0-9](-?[a-z0-9])*$' or length(p_slug) > 40
     or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select p.tenant_id into v_tenant from public.public_profiles p
  where p.slug = p_slug and p.published and app.feature_effective(p.tenant_id, 'crm.public_profile');
  if v_tenant is null then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
  end if;
  select * into r from public.public_contact_requests x where x.tenant_id = v_tenant and x.idempotency_key = p_key;
  if not found then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
  end if;
  if r.booking_id is null then
    return pg_catalog.jsonb_build_object('ok', true, 'state', case r.status when 'dismissed' then 'declined' else 'review' end);
  end if;
  select * into b from public.bookings x where x.tenant_id = v_tenant and x.id = r.booking_id;
  v_state := case when b.status = 'held' and b.hold_expires_at <= now() then 'expired'
                  when b.status in ('in_progress', 'completed', 'no_show') then 'confirmed'
                  else b.status end;
  return pg_catalog.jsonb_build_object('ok', true, 'state', v_state, 'starts_at', b.starts_at, 'ends_at', b.ends_at,
    'hold_expires_at', case when v_state = 'held' then b.hold_expires_at end);
end $$;

-- A reserva. Cada recusa que precisa contar volta como resultado; só o excesso é erro (53400).
create function public.request_public_booking(p_slug text, p_service integer, p_resource uuid, p_starts_at timestamptz,
  p_name text, p_phone text, p_email text, p_message text, p_consent boolean, p_trap text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  v_name text := btrim(coalesce(p_name, ''));
  v_message text := coalesce(nullif(btrim(coalesce(p_message, '')), ''), 'Reserva pelo perfil público');
  v_phone text := app.digits(p_phone);
  v_email text := nullif(lower(btrim(coalesce(p_email, ''))), '');
  v_tenant uuid;
  v_pol public.public_booking_policy;
  v_item public.catalog_items;
  v_unit public.units;
  v_cand uuid;
  v_booking uuid;
  v_ckey text;
  v_existing public.public_contact_requests;
  v_reason text;
  v_hold timestamptz;
  v_taken boolean := false;
begin
  perform app.public_write_guard('public_booking:all', 600);
  if p_slug is null or p_slug !~ '^[a-z0-9](-?[a-z0-9])*$' or length(p_slug) > 40
     or p_service is null or p_service < 1 or p_service > 30 or p_starts_at is null
     or length(v_name) < 2 or length(v_name) > 80 or length(v_message) < 2 or length(v_message) > 600
     or (v_phone is null and v_email is null)
     or (v_phone is not null and v_phone !~ '^[0-9]{10,15}$')
     or (v_email is not null and (length(v_email) > 254 or v_email !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$'))
     or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$'
     or coalesce(p_consent, false) is not true then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  if btrim(coalesce(p_trap, '')) <> '' then
    perform app.public_write_guard('public_booking:trap', 300);
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'review');
  end if;
  select p.tenant_id into v_tenant
  from public.public_profiles p join public.tenants t on t.id = p.tenant_id
  where p.slug = p_slug and p.published and t.status = 'active'
    and app.feature_effective(p.tenant_id, 'crm.public_profile')
    and app.feature_effective(p.tenant_id, 'crm.public_contact')
    and app.feature_effective(p.tenant_id, 'scheduling.public_booking');
  if v_tenant is null then
    perform app.public_write_guard('public_booking:unknown', 60);
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
  end if;
  perform app.public_write_guard('public_booking:' || v_tenant::text, 30);
  -- a mesma chave de volta (duplo clique, reenvio, rede ruim) devolve o que já existe: nunca uma segunda reserva
  select * into v_existing from public.public_contact_requests x where x.tenant_id = v_tenant and x.idempotency_key = p_key;
  if found then
    return public.public_booking_status(p_slug, p_key);
  end if;
  if (select count(*) from public.public_contact_requests r
      where r.tenant_id = v_tenant and r.created_at > now() - interval '1 hour') >= 60 then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  v_ckey := pg_catalog.md5(coalesce(v_phone, '') || '|' || coalesce(v_email, ''));
  if (select count(*) from public.public_contact_requests r
      where r.tenant_id = v_tenant and r.contact_key = v_ckey and r.booking_id is not null
        and r.created_at > now() - interval '1 day') >= 3 then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  select * into v_pol from public.public_booking_policy where tenant_id = v_tenant;
  select c.* into v_item from public.public_profile_services s
  join public.catalog_items c on c.tenant_id = s.tenant_id and c.id = s.item_id
  where s.tenant_id = v_tenant and s.position = p_service and c.active and c.kind = 'service';
  if v_pol.tenant_id is null or v_item.id is null or app.public_booking_mode(v_tenant, v_item.id) <> 'book' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
  end if;
  -- suspeito (link/campanha): vai para a quarentena SEM reservar horário; a visitante vê "em análise"
  v_reason := app.contact_suspect(v_name, v_message);
  if v_reason is null and exists (select 1 from public.public_contact_requests r
      where r.tenant_id = v_tenant and r.message = v_message and r.contact_key <> v_ckey and r.created_at > now() - interval '1 hour') then
    v_reason := 'repeat';
  end if;
  if v_reason is not null then
    insert into public.public_contact_requests (tenant_id, kind, name, phone, email, message, item_id, status, reason,
        consent_version, contact_key, idempotency_key)
      values (v_tenant, 'booking', v_name, v_phone, v_email, v_message, v_item.id, 'quarantine', v_reason,
        'reserva-v1', v_ckey, p_key);
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'review');
  end if;
  -- contra quem acumula horários: teto de reservas provisórias abertas por empresa
  perform app.expire_public_holds(v_tenant);
  if (select count(*) from public.bookings b where b.tenant_id = v_tenant and b.status = 'held'
      and b.source_channel = 'public_profile' and b.hold_expires_at > now()) >= 50 then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'busy');
  end if;
  -- a hora pedida precisa ser uma das oferecidas (grade, antecedência, escala, ausências e conflitos)
  select * into v_unit from public.units u where u.tenant_id = v_tenant and u.id = v_pol.unit_id;
  for v_cand in
    select s.slot_resource from app.public_slots(v_tenant, v_item.id, p_resource,
        (p_starts_at at time zone (select t.timezone from public.tenants t where t.id = v_tenant))::date, 1) s
    where s.slot_start = p_starts_at
    order by s.slot_resource
  loop
    begin
      perform pg_catalog.set_config('app.public_booking', 'on', true);
      v_hold := now() + make_interval(mins => v_pol.hold_minutes);
      insert into public.bookings (tenant_id, unit_id, legal_entity_id, resource_id, customer_id, starts_at, ends_at,
          buffer_before, buffer_after, status, hold_expires_at, source_channel)
        values (v_tenant, v_unit.id, v_unit.legal_entity_id, v_cand, null, p_starts_at,
          p_starts_at + make_interval(mins => v_item.duration_min), v_item.buffer_before, v_item.buffer_after,
          'held', v_hold, 'public_profile')
        returning id into v_booking;
      perform pg_catalog.set_config('app.public_booking', 'off', true);
      exit;
    exception when exclusion_violation then
      perform pg_catalog.set_config('app.public_booking', 'off', true);
      v_booking := null;
      v_taken := true;
    end;
  end loop;
  if v_booking is null then
    return pg_catalog.jsonb_build_object('ok', false, 'error', case when v_taken then 'taken' else 'unavailable' end);
  end if;
  insert into public.public_contact_requests (tenant_id, kind, name, phone, email, message, item_id, status,
      consent_version, contact_key, booking_id, idempotency_key)
    values (v_tenant, 'booking', v_name, v_phone, v_email, v_message, v_item.id, 'new', 'reserva-v1', v_ckey, v_booking, p_key);
  perform app.audit(v_tenant, 'public_booking_held', 'bookings', v_booking::text, null,
    pg_catalog.jsonb_build_object('hold_expires_at', v_hold), 'reserva provisória pelo perfil público');
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'held', 'starts_at', p_starts_at,
    'ends_at', p_starts_at + make_interval(mins => v_item.duration_min), 'hold_expires_at', v_hold);
end $$;

-- ───────────────────────── Equipe: configurar, ver e decidir ─────────────────────────
-- Horários: troca a lista inteira de janelas de um recurso (ou da unidade, com p_resource nulo).
-- p_rows: [{"weekday":1,"opens":"09:00","closes":"18:00"}, ...] sem janelas sobrepostas no mesmo dia.
create function public.set_agenda_hours(p_tenant uuid, p_unit uuid, p_resource uuid, p_rows jsonb) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_row jsonb;
  v_n integer;
begin
  perform app.require_write(p_tenant, 'schedule.write', p_unit);
  perform app.lock_tenant(p_tenant);
  if p_rows is null or pg_catalog.jsonb_typeof(p_rows) <> 'array' or pg_catalog.jsonb_array_length(p_rows) > 28 then
    raise exception 'invalid hours' using errcode = '22023';
  end if;
  if not exists (select 1 from public.units u where u.tenant_id = p_tenant and u.id = p_unit) then
    raise exception 'no such unit' using errcode = '22023';
  end if;
  if p_resource is not null and not exists (select 1 from public.resources r
        where r.tenant_id = p_tenant and r.unit_id = p_unit and r.id = p_resource) then
    raise exception 'no such resource' using errcode = '22023';
  end if;
  for v_row in select * from pg_catalog.jsonb_array_elements(p_rows) loop
    if pg_catalog.jsonb_typeof(v_row) <> 'object' or (v_row ->> 'weekday') !~ '^[0-6]$'
       or (v_row ->> 'opens') !~ '^[0-2][0-9]:[0-5][0-9]$' or (v_row ->> 'closes') !~ '^[0-2][0-9]:[0-5][0-9]$'
       or (v_row ->> 'opens')::time >= (v_row ->> 'closes')::time
       or (v_row ->> 'opens')::time >= time '24:00' then
      raise exception 'invalid hours' using errcode = '22023';
    end if;
  end loop;
  select count(*) into v_n from pg_catalog.jsonb_array_elements(p_rows) a, pg_catalog.jsonb_array_elements(p_rows) b
  where a.value <> b.value and (a.value ->> 'weekday') = (b.value ->> 'weekday')
    and (a.value ->> 'opens')::time < (b.value ->> 'closes')::time
    and (b.value ->> 'opens')::time < (a.value ->> 'closes')::time;
  if v_n > 0 then raise exception 'overlapping hours' using errcode = '22023'; end if;
  delete from public.agenda_hours h where h.tenant_id = p_tenant and h.unit_id = p_unit
    and h.resource_id is not distinct from p_resource;
  insert into public.agenda_hours (tenant_id, unit_id, resource_id, weekday, opens, closes)
    select p_tenant, p_unit, p_resource, (x ->> 'weekday')::smallint, (x ->> 'opens')::time, (x ->> 'closes')::time
    from pg_catalog.jsonb_array_elements(p_rows) x;
  perform app.audit(p_tenant, 'agenda_hours_set', 'agenda_hours', coalesce(p_resource, p_unit)::text, null,
    pg_catalog.jsonb_build_object('windows', pg_catalog.jsonb_array_length(p_rows)), 'horários da agenda atualizados');
end $$;

create function public.add_agenda_absence(p_tenant uuid, p_unit uuid, p_resource uuid, p_starts timestamptz,
  p_ends timestamptz, p_reason text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_id uuid := gen_random_uuid();
begin
  perform app.require_write(p_tenant, 'schedule.write', p_unit);
  if p_starts is null or p_ends is null or p_ends <= p_starts or p_ends - p_starts > interval '366 days'
     or length(coalesce(p_reason, '')) > 120 then
    raise exception 'invalid absence' using errcode = '22023';
  end if;
  if p_resource is not null and not exists (select 1 from public.resources r
        where r.tenant_id = p_tenant and r.unit_id = p_unit and r.id = p_resource) then
    raise exception 'no such resource' using errcode = '22023';
  end if;
  if not exists (select 1 from public.units u where u.tenant_id = p_tenant and u.id = p_unit) then
    raise exception 'no such unit' using errcode = '22023';
  end if;
  insert into public.agenda_absences (tenant_id, unit_id, id, resource_id, starts_at, ends_at, reason, created_by)
    values (p_tenant, p_unit, v_id, p_resource, p_starts, p_ends, nullif(btrim(p_reason), ''), app.uid());
  perform app.audit(p_tenant, 'agenda_absence_added', 'agenda_absences', v_id::text, null, null, 'ausência ou bloqueio na agenda');
  return v_id;
end $$;

create function public.remove_agenda_absence(p_tenant uuid, p_id uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_unit uuid;
begin
  select a.unit_id into v_unit from public.agenda_absences a where a.tenant_id = p_tenant and a.id = p_id;
  if v_unit is null then raise exception 'no such absence' using errcode = '22023'; end if;
  perform app.require_write(p_tenant, 'schedule.write', v_unit);
  delete from public.agenda_absences where tenant_id = p_tenant and id = p_id;
  perform app.audit(p_tenant, 'agenda_absence_removed', 'agenda_absences', p_id::text, null, null, 'ausência removida da agenda');
end $$;

-- Quais serviços o recurso atende e como ele aparece para o público (nome vazio = não aparece nem é oferecido).
create function public.set_resource_booking(p_tenant uuid, p_unit uuid, p_resource uuid, p_items uuid[], p_label text)
returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_items uuid[] := coalesce(p_items, '{}');
  v_label text := nullif(btrim(coalesce(p_label, '')), '');
begin
  perform app.require_write(p_tenant, 'schedule.write', p_unit);
  perform app.lock_tenant(p_tenant);
  if not exists (select 1 from public.resources r where r.tenant_id = p_tenant and r.unit_id = p_unit and r.id = p_resource) then
    raise exception 'no such resource' using errcode = '22023';
  end if;
  if cardinality(v_items) > 100 or cardinality(v_items) <> (select count(distinct x) from unnest(v_items) x)
     or exists (select 1 from unnest(v_items) x where x is null)
     or (v_label is not null and length(v_label) not between 2 and 60) then
    raise exception 'invalid resource booking' using errcode = '22023';
  end if;
  if (select count(*) from public.catalog_items c
      where c.tenant_id = p_tenant and c.id = any (v_items) and c.kind = 'service') <> cardinality(v_items) then
    raise exception 'unknown service' using errcode = '22023';
  end if;
  delete from public.resource_services where tenant_id = p_tenant and unit_id = p_unit and resource_id = p_resource;
  insert into public.resource_services (tenant_id, unit_id, resource_id, item_id)
    select p_tenant, p_unit, p_resource, x from unnest(v_items) x;
  update public.resources set public_label = v_label where tenant_id = p_tenant and id = p_resource;
  perform app.audit(p_tenant, 'resource_booking_set', 'resources', p_resource::text, null,
    pg_catalog.jsonb_build_object('services', cardinality(v_items), 'public', v_label is not null),
    'habilitação do recurso atualizada');
end $$;

create function public.set_public_booking_policy(p_tenant uuid, p_unit uuid, p_default_mode text, p_hold_minutes integer,
  p_min_notice_min integer, p_max_advance_days integer, p_slot_step_min integer) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'access.manage');
  perform app.require_feature(p_tenant, 'scheduling.public_booking');
  perform app.lock_tenant(p_tenant);
  if p_default_mode is null or p_default_mode not in ('request', 'book') or p_hold_minutes not between 5 and 1440
     or p_min_notice_min not between 0 and 20160 or p_max_advance_days not between 1 and 365
     or p_slot_step_min not between 5 and 240 then
    raise exception 'invalid policy' using errcode = '22023';
  end if;
  if not exists (select 1 from public.units u where u.tenant_id = p_tenant and u.id = p_unit and u.state = 'active') then
    raise exception 'no such unit' using errcode = '22023';
  end if;
  insert into public.public_booking_policy as p (tenant_id, unit_id, default_mode, hold_minutes, min_notice_min,
      max_advance_days, slot_step_min)
    values (p_tenant, p_unit, p_default_mode, p_hold_minutes, p_min_notice_min, p_max_advance_days, p_slot_step_min)
  on conflict (tenant_id) do update set unit_id = excluded.unit_id, default_mode = excluded.default_mode,
    hold_minutes = excluded.hold_minutes, min_notice_min = excluded.min_notice_min,
    max_advance_days = excluded.max_advance_days, slot_step_min = excluded.slot_step_min, updated_at = now();
  perform app.audit(p_tenant, 'public_booking_policy_set', 'public_booking_policy', p_tenant::text, null,
    pg_catalog.jsonb_build_object('default_mode', p_default_mode, 'hold_minutes', p_hold_minutes), 'política de reserva pública');
end $$;

-- Modo de um serviço; nulo remove a exceção (volta ao padrão da empresa). Desligar o canal na política é o freio geral.
create function public.set_public_booking_mode(p_tenant uuid, p_item uuid, p_mode text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'access.manage');
  perform app.require_feature(p_tenant, 'scheduling.public_booking');
  if p_mode is not null and p_mode not in ('off', 'request', 'book') then
    raise exception 'invalid mode' using errcode = '22023';
  end if;
  if not exists (select 1 from public.catalog_items c where c.tenant_id = p_tenant and c.id = p_item and c.kind = 'service') then
    raise exception 'unknown service' using errcode = '22023';
  end if;
  if p_mode is null then
    delete from public.public_booking_services where tenant_id = p_tenant and item_id = p_item;
  else
    insert into public.public_booking_services (tenant_id, item_id, mode) values (p_tenant, p_item, p_mode)
    on conflict (tenant_id, item_id) do update set mode = excluded.mode;
  end if;
  perform app.audit(p_tenant, 'public_booking_mode_set', 'public_booking_services', p_item::text, null,
    pg_catalog.jsonb_build_object('mode', p_mode), 'modo de reserva do serviço');
end $$;

-- O que a tela de configuração mostra: política, serviços com modo, horários da unidade e, por recurso, nome público,
-- serviços atendidos e escala.
create function public.agenda_setup(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if not app.has_perm(p_tenant, 'schedule.read', p_unit) then
    raise exception 'permission schedule.read required' using errcode = '42501';
  end if;
  return pg_catalog.jsonb_build_object(
    'policy', (select pg_catalog.to_jsonb(p) - 'tenant_id' - 'updated_at'
               from public.public_booking_policy p where p.tenant_id = p_tenant),
    'unit_hours', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('weekday', h.weekday,
        'opens', to_char(h.opens, 'HH24:MI'), 'closes', to_char(h.closes, 'HH24:MI')) order by h.weekday, h.opens)
      from public.agenda_hours h where h.tenant_id = p_tenant and h.unit_id = p_unit and h.resource_id is null), '[]'::jsonb),
    'services', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('id', c.id, 'name', c.name,
        'duration_min', c.duration_min, 'mode', s.mode) order by c.name)
      from public.catalog_items c
      left join public.public_booking_services s on s.tenant_id = c.tenant_id and s.item_id = c.id
      where c.tenant_id = p_tenant and c.kind = 'service' and c.active), '[]'::jsonb),
    'resources', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('id', r.id, 'name', r.name,
        'public_label', r.public_label, 'active', r.active,
        'items', coalesce((select pg_catalog.jsonb_agg(rs.item_id) from public.resource_services rs
                           where rs.tenant_id = r.tenant_id and rs.resource_id = r.id), '[]'::jsonb),
        'hours', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('weekday', h.weekday,
            'opens', to_char(h.opens, 'HH24:MI'), 'closes', to_char(h.closes, 'HH24:MI')) order by h.weekday, h.opens)
          from public.agenda_hours h where h.tenant_id = r.tenant_id and h.resource_id = r.id), '[]'::jsonb)) order by r.name)
      from public.resources r where r.tenant_id = p_tenant and r.unit_id = p_unit), '[]'::jsonb),
    'absences', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('id', a.id, 'resource_id', a.resource_id,
        'starts_at', a.starts_at, 'ends_at', a.ends_at, 'reason', a.reason) order by a.starts_at)
      from public.agenda_absences a where a.tenant_id = p_tenant and a.unit_id = p_unit and a.ends_at > now()), '[]'::jsonb));
end $$;

-- Pedidos de reserva e de horário da empresa (recolhe as provisórias vencidas antes de listar).
create function public.public_booking_requests(p_tenant uuid)
returns table (contact_id uuid, booking_id uuid, unit_id uuid, name text, phone text, email text, message text, service text,
  resource_name text, starts_at timestamptz, ends_at timestamptz, hold_expires_at timestamptz, booking_status text,
  contact_status text, customer_id uuid, matches integer, created_at timestamptz)
language plpgsql volatile security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.write');
  perform app.expire_public_holds(p_tenant);
  return query
    select r.id, b.id, b.unit_id, r.name, r.phone, r.email, r.message, c.name, re.name, b.starts_at, b.ends_at,
           b.hold_expires_at, b.status, r.status,
           case when app.contact_customer_visible(p_tenant, b.customer_id) then b.customer_id end,
           case when r.status = 'new' then (select count(*)::integer from public.public_contact_matches(p_tenant, r.id)) else 0 end,
           r.created_at
    from public.public_contact_requests r
    join public.bookings b on b.tenant_id = r.tenant_id and b.id = r.booking_id
    join public.resources re on re.tenant_id = b.tenant_id and re.id = b.resource_id
    left join public.catalog_items c on c.tenant_id = r.tenant_id and c.id = r.item_id
    where r.tenant_id = p_tenant and app.has_perm(p_tenant, 'schedule.read', b.unit_id)
      and (b.status in ('held', 'confirmed') or r.created_at > now() - interval '14 days')
      and (r.expires_at > now() or r.converted_at is not null)
    order by b.starts_at desc limit 100;
end $$;

-- Confirmar ou recusar uma reserva pública. Confirmar converte o pedido (cliente reaproveitado ou novo, sem duplicar),
-- vincula o cliente e confirma a reserva, revalidando validade e disponibilidade. Não cria orçamento nem cobrança.
create function public.decide_public_booking(p_tenant uuid, p_id uuid, p_decision text, p_customer uuid default null,
  p_new boolean default false) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  r public.public_contact_requests;
  b public.bookings;
  v_conv jsonb;
  v_customer uuid;
begin
  perform app.require_perm(p_tenant, 'customers.write');
  if p_decision is null or p_decision not in ('confirm', 'refuse') then
    raise exception 'invalid decision' using errcode = '22023';
  end if;
  select * into r from public.public_contact_requests x where x.tenant_id = p_tenant and x.id = p_id for update;
  if not found or r.booking_id is null then raise exception 'no such booking request' using errcode = '22023'; end if;
  select * into b from public.bookings x where x.tenant_id = p_tenant and x.id = r.booking_id for update;
  perform app.require_write(p_tenant, 'schedule.write', b.unit_id);
  if p_decision = 'confirm' then
    if b.status = 'confirmed' then
      return pg_catalog.jsonb_build_object('booking_id', b.id, 'customer_id', b.customer_id, 'repeated', true);
    end if;
    if b.status <> 'held' then raise exception 'the booking is no longer pending' using errcode = '22023'; end if;
    if b.hold_expires_at <= now() then raise exception 'hold has expired' using errcode = '23514'; end if;
    if not app.slot_fits(p_tenant, b.unit_id, r.item_id, b.resource_id, b.starts_at, b.id) then
      raise exception 'the slot is no longer available' using errcode = '23514';
    end if;
    v_conv := public.convert_public_contact(p_tenant, p_id, b.unit_id, p_customer, p_new, false);
    v_customer := (v_conv ->> 'customer_id')::uuid;
    update public.bookings set customer_id = v_customer where tenant_id = p_tenant and id = b.id;
    update public.bookings set status = 'confirmed' where tenant_id = p_tenant and id = b.id;
    perform app.audit(p_tenant, 'public_booking_confirmed', 'bookings', b.id::text, null,
      pg_catalog.jsonb_build_object('contact_id', p_id, 'customer_id', v_customer), 'reserva pública confirmada');
    return pg_catalog.jsonb_build_object('booking_id', b.id, 'customer_id', v_customer, 'repeated', false);
  end if;
  -- recusar
  if b.status = 'confirmed' then
    raise exception 'a confirmed booking is cancelled in the agenda' using errcode = '22023';
  end if;
  if b.status = 'held' and b.hold_expires_at > now() then
    update public.bookings set status = 'cancelled' where tenant_id = p_tenant and id = b.id;
  elsif b.status = 'held' then
    perform app.expire_public_holds(p_tenant);
  end if;
  if r.status in ('new', 'quarantine') then
    if r.status = 'quarantine' then
      perform public.handle_public_contact(p_tenant, p_id, 'release');
    end if;
    perform public.handle_public_contact(p_tenant, p_id, 'dismiss');
  end if;
  perform app.audit(p_tenant, 'public_booking_refused', 'bookings', b.id::text, null,
    pg_catalog.jsonb_build_object('contact_id', p_id), 'reserva pública recusada');
  return pg_catalog.jsonb_build_object('booking_id', b.id, 'refused', true);
end $$;

revoke all on function public.public_booking_slots(text, integer, uuid, date, integer),
  public.public_booking_status(text, text),
  public.request_public_booking(text, integer, uuid, timestamptz, text, text, text, text, boolean, text, text),
  public.set_agenda_hours(uuid, uuid, uuid, jsonb), public.add_agenda_absence(uuid, uuid, uuid, timestamptz, timestamptz, text),
  public.remove_agenda_absence(uuid, uuid), public.set_resource_booking(uuid, uuid, uuid, uuid[], text),
  public.set_public_booking_policy(uuid, uuid, text, integer, integer, integer, integer),
  public.set_public_booking_mode(uuid, uuid, text), public.agenda_setup(uuid, uuid),
  public.public_booking_requests(uuid), public.decide_public_booking(uuid, uuid, text, uuid, boolean)
  from public, anon, authenticated;
grant execute on function public.public_booking_slots(text, integer, uuid, date, integer),
  public.public_booking_status(text, text),
  public.request_public_booking(text, integer, uuid, timestamptz, text, text, text, text, boolean, text, text) to anon;
grant execute on function public.set_agenda_hours(uuid, uuid, uuid, jsonb),
  public.add_agenda_absence(uuid, uuid, uuid, timestamptz, timestamptz, text),
  public.remove_agenda_absence(uuid, uuid), public.set_resource_booking(uuid, uuid, uuid, uuid[], text),
  public.set_public_booking_policy(uuid, uuid, text, integer, integer, integer, integer),
  public.set_public_booking_mode(uuid, uuid, text), public.agenda_setup(uuid, uuid),
  public.public_booking_requests(uuid), public.decide_public_booking(uuid, uuid, text, uuid, boolean) to authenticated;

-- A cópia da empresa leva também horários, ausências, habilitações e a política de reserva pública.
create or replace function app.export_sections() returns table (section text, kind text, omit text[])
language sql immutable set search_path = '' as
$$
  select * from (values
    ('agenda_absences', 'uuid', '{}'),
    ('agenda_hours', 'uuid', '{}'),
    ('attachments', 'uuid', '{storage_key}'),
    ('audit_events', 'bigint', '{}'::text[]),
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
    ('field_visits', 'uuid', '{}'),
    ('incident_notices', 'uuid', '{}'),
    ('ledger_entries', 'uuid', '{}'),
    ('legal_entities', 'uuid', '{}'),
    ('memberships', 'uuid', '{}'),
    ('messages', 'uuid', '{}'),
    ('payment_references', 'uuid', '{}'),
    ('public_booking_policy', 'row', '{}'),
    ('public_booking_services', 'row', '{}'),
    ('public_contact_requests', 'uuid', '{contact_key}'),
    ('public_profile_services', 'row', '{}'),
    ('public_profiles', 'row', '{}'),
    ('quote_cancellations', 'uuid', '{}'),
    ('quote_lines', 'uuid', '{}'),
    ('quotes', 'uuid', '{}'),
    ('resource_services', 'row', '{}'),
    ('resources', 'uuid', '{}'),
    ('role_assignments', 'uuid', '{}'),
    ('role_permissions', 'row', '{}'),
    ('roles', 'uuid', '{}'),
    ('sentinel_decisions', 'row', '{}'),
    ('service_requests', 'uuid', '{}'),
    ('stock_items', 'uuid', '{}'),
    ('stock_movements', 'uuid', '{}'),
    ('support_access', 'uuid', '{}'),
    ('support_access_log', 'bigint', '{}'),
    ('tenant_entitlements', 'row', '{}'),
    ('tenant_features', 'row', '{}'),
    ('tenant_limits', 'row', '{}'),
    ('tenant_modules', 'row', '{}'),
    ('unit_closures', 'uuid', '{}'),
    ('units', 'uuid', '{}'),
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;

-- unidade encerrada: as tabelas de configuração da agenda pública seguem o mesmo bloqueio das demais com unidade
do $$
declare t text;
begin
  foreach t in array array['agenda_hours', 'agenda_absences', 'resource_services', 'public_booking_policy'] loop
    execute format('create trigger q_unit_state after insert or update or delete on public.%I
                    for each row execute function app.guard_unit_state()', t);
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
  end loop;
end $$;
