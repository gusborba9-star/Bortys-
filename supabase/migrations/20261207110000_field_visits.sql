-- T-12: atendimento em campo, sobre a infraestrutura de anexos (T-11) e de direitos (T-10).
-- O que o mercado entrega: agenda e prova de presença da equipe, sem olhar a relação com a pessoa atendida.
-- O que o Bortys entrega: confirmação do cliente antes da visita pelo canal, localização só no começo e no fim
-- (nunca rastro contínuo), com a declaração de consentimento e coordenadas arredondadas, resultado padronizado que gera
-- pendência com prazo, orientação pós-visita com confirmação do cliente e fotos/documentos como anexos tipados.
-- Nasce desligado por empresa (recurso scheduling.field_visits): retirar o direito só impede visita nova.
--
-- risco: tabela e funções novas; recria app.purge_customer (duas linhas a mais: visitas e anexos já apagados do armazenamento), app.attachment_subject_ok
-- (um assunto a mais) e app.export_sections() (uma seção a mais).

create table public.field_visits (
  tenant_id            uuid not null,
  id                   uuid not null default gen_random_uuid(),
  customer_id          uuid not null,
  booking_id           uuid,
  professional_id      uuid not null,
  scheduled_for        timestamptz not null,
  address_note         text check (address_note is null or (btrim(address_note) <> '' and length(address_note) <= 300)),
  status               text not null default 'scheduled' check (status in ('scheduled', 'in_progress', 'finished', 'canceled')),
  customer_answer      text check (customer_answer in ('present', 'absent')),
  customer_answered_at timestamptz,
  location_consent     boolean not null default false,
  checkin_at           timestamptz,
  checkin_lat          numeric(6, 3) check (checkin_lat between -90 and 90),
  checkin_lng          numeric(6, 3) check (checkin_lng between -180 and 180),
  checkout_at          timestamptz,
  checkout_lat         numeric(6, 3) check (checkout_lat between -90 and 90),
  checkout_lng         numeric(6, 3) check (checkout_lng between -180 and 180),
  outcome              text check (outcome in ('done', 'absent', 'refused', 'address_not_found', 'rescheduled')),
  outcome_note         text check (outcome_note is null or length(outcome_note) <= 500),
  guidance             text check (guidance is null or length(guidance) <= 1000),
  guidance_confirmed_at timestamptz,
  followup_due         date,
  followup_done_at     timestamptz,
  followup_note        text check (followup_note is null or length(followup_note) <= 500),
  cancel_reason        text check (cancel_reason is null or length(cancel_reason) between 3 and 300),
  created_by           uuid not null,
  created_at           timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, booking_id) references public.bookings (tenant_id, id),
  foreign key (tenant_id, professional_id) references public.memberships (tenant_id, id),
  check ((checkin_lat is null) = (checkin_lng is null) and (checkout_lat is null) = (checkout_lng is null)),
  check (checkin_lat is null or (location_consent and checkin_at is not null)),
  check (checkout_lat is null or (location_consent and checkout_at is not null)),
  check ((status = 'finished') = (outcome is not null)),
  check ((status = 'canceled') = (cancel_reason is not null)),
  check (guidance is null or outcome = 'done'),
  check (outcome is distinct from 'done' or followup_due is null),
  check (followup_done_at is null or followup_due is not null)
);
create index field_visits_customer_idx on public.field_visits (tenant_id, customer_id, scheduled_for desc);
create index field_visits_professional_idx on public.field_visits (tenant_id, professional_id, scheduled_for);
create index field_visits_booking_idx on public.field_visits (tenant_id, booking_id);
create index field_visits_followup_idx on public.field_visits (tenant_id, followup_due) where followup_due is not null and followup_done_at is null;

alter table public.field_visits enable row level security;
revoke all on public.field_visits from public, anon, authenticated, bortys_worker;

-- A prova de presença e o resultado, depois de gravados, não mudam.
create function app.guard_field_visit_change() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'DELETE' then
    if coalesce(pg_catalog.current_setting('app.erasing', true), '') = 'on' then return old; end if;
    raise exception 'field visits are never deleted' using errcode = '42501';
  end if;
  if (new.tenant_id, new.id, new.customer_id, new.booking_id, new.professional_id, new.scheduled_for, new.created_by, new.created_at)
     is distinct from
     (old.tenant_id, old.id, old.customer_id, old.booking_id, old.professional_id, old.scheduled_for, old.created_by, old.created_at) then
    raise exception 'visit identity is immutable' using errcode = '42501';
  end if;
  if old.checkin_at is not null and (new.checkin_at, new.checkin_lat, new.checkin_lng, new.location_consent)
       is distinct from (old.checkin_at, old.checkin_lat, old.checkin_lng, old.location_consent) then
    raise exception 'presence proof is immutable' using errcode = '42501';
  end if;
  if old.checkout_at is not null and (new.checkout_at, new.checkout_lat, new.checkout_lng)
       is distinct from (old.checkout_at, old.checkout_lat, old.checkout_lng) then
    raise exception 'presence proof is immutable' using errcode = '42501';
  end if;
  if old.status in ('finished', 'canceled') and (new.status, new.outcome, new.cancel_reason, new.followup_due)
       is distinct from (old.status, old.outcome, old.cancel_reason, old.followup_due)
     and coalesce(pg_catalog.current_setting('app.erasing', true), '') <> 'on' then
    raise exception 'closed visit is immutable' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger field_visits_guard before update or delete on public.field_visits
  for each row execute function app.guard_field_visit_change();
create trigger b_guard_erased before insert or update or delete on public.field_visits
  for each row execute function app.guard_erased();
create trigger no_truncate before truncate on public.field_visits
  for each statement execute function app.forbid_change();
create trigger zz_audit after insert on public.field_visits
  for each row execute function app.audit_row('keys');

create function app.gate_field_visit() returns trigger
language plpgsql set search_path = '' as
$$
begin
  perform app.require_feature(new.tenant_id, 'scheduling.field_visits');
  return new;
end $$;
create trigger a_feature_gate before insert on public.field_visits
  for each row execute function app.gate_field_visit();

-- Ao apagar o titular, o que a visita guarda de texto livre some.
create function app.scrub_field_visits() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  update public.field_visits
     set address_note = null, outcome_note = null, guidance = null, followup_note = null
   where tenant_id = new.tenant_id and customer_id = new.id
     and (address_note is not null or outcome_note is not null or guidance is not null or followup_note is not null);
  return null;
end $$;
revoke all on function app.scrub_field_visits() from public, anon, authenticated;
create trigger scrub_field_visits after update of erased_at on public.customers
  for each row when (old.erased_at is null and new.erased_at is not null) execute function app.scrub_field_visits();

-- Anexos podem ser ligados a uma visita.
create or replace function app.attachment_subject_ok(p_tenant uuid, p_customer uuid, p_type text, p_id uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select case p_type
    when 'customer' then p_id = p_customer
    when 'booking' then exists (select 1 from public.bookings b
                                where b.tenant_id = p_tenant and b.id = p_id and b.customer_id = p_customer)
    when 'field_visit' then exists (select 1 from public.field_visits v
                                    where v.tenant_id = p_tenant and v.id = p_id and v.customer_id = p_customer)
    else false end
$$;

create function app.require_field(p_tenant uuid) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'schedule.write');
  if not app.module_enabled(p_tenant, 'scheduling') then
    raise exception 'module scheduling is off' using errcode = '42501';
  end if;
end $$;
revoke all on function app.require_field(uuid) from public, anon, authenticated;

create function public.schedule_field_visit(p_tenant uuid, p_customer uuid, p_professional uuid, p_when timestamptz,
                                            p_address_note text default null, p_booking uuid default null)
returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_note text := nullif(btrim(p_address_note), ''); v_id uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_field(p_tenant);
  if not app.can_see_customer(p_tenant, p_customer)
     or exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer and c.merged_into is not null) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if p_when is null or p_when <= now() or p_when > now() + interval '1 year' then
    raise exception 'invalid date' using errcode = '22023';
  end if;
  if v_note is not null and length(v_note) > 300 then
    raise exception 'note too long' using errcode = '22023';
  end if;
  if not exists (select 1 from public.memberships m
                 where m.tenant_id = p_tenant and m.id = p_professional and m.status = 'active' and m.user_id is not null
                   and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now())) then
    raise exception 'unknown or inactive professional' using errcode = '22023';
  end if;
  if p_booking is not null and not exists (select 1 from public.bookings b
                                           where b.tenant_id = p_tenant and b.id = p_booking and b.customer_id = p_customer) then
    raise exception 'unknown booking' using errcode = '22023';
  end if;
  if (select count(*) from public.field_visits x
      where x.tenant_id = p_tenant and x.customer_id = p_customer and x.status in ('scheduled', 'in_progress')) >= 20 then
    raise exception 'open visit limit reached for this customer' using errcode = '53400';
  end if;
  insert into public.field_visits (tenant_id, customer_id, booking_id, professional_id, scheduled_for, address_note, created_by)
  values (p_tenant, p_customer, p_booking, p_professional, p_when, v_note, app.uid())
  returning id into v_id;
  perform app.audit(p_tenant, 'field_visit_scheduled', 'field_visits', v_id::text, null,
    jsonb_build_object('professional', p_professional, 'when', p_when), 'visita agendada');
  return v_id;
end $$;

-- Arredonda para ~110 m e confere o consentimento: localização só vale com a declaração e em par.
create function app.visit_point(p_lat numeric, p_lng numeric, p_consent boolean)
returns numeric[]
language plpgsql immutable set search_path = '' as
$$
begin
  if p_lat is null and p_lng is null then return null; end if;
  if p_lat is null or p_lng is null or p_lat not between -90 and 90 or p_lng not between -180 and 180
     or p_consent is distinct from true then
    raise exception 'location needs both coordinates and consent' using errcode = '22023';
  end if;
  return array[round(p_lat, 3), round(p_lng, 3)];
end $$;
revoke all on function app.visit_point(numeric, numeric, boolean) from public, anon, authenticated;

create function public.field_visit_checkin(p_tenant uuid, p_visit uuid, p_lat numeric default null, p_lng numeric default null,
                                           p_consent boolean default false)
returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.field_visits; pt numeric[];
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_field(p_tenant);
  select * into v from public.field_visits x where x.tenant_id = p_tenant and x.id = p_visit for update;
  if not found or v.professional_id is distinct from app.my_membership(p_tenant) or v.status <> 'scheduled'
     or not app.can_see_customer(p_tenant, v.customer_id) then
    raise exception 'unknown visit' using errcode = '22023';
  end if;
  if now() < v.scheduled_for - interval '12 hours' or now() > v.scheduled_for + interval '12 hours' then
    raise exception 'outside the visit window' using errcode = '22023';
  end if;
  pt := app.visit_point(p_lat, p_lng, p_consent);
  update public.field_visits
     set status = 'in_progress', checkin_at = now(), location_consent = (pt is not null),
         checkin_lat = pt[1], checkin_lng = pt[2]
   where tenant_id = p_tenant and id = p_visit;
  perform app.audit(p_tenant, 'field_visit_checkin', 'field_visits', p_visit::text, null,
    jsonb_build_object('with_location', pt is not null), 'chegada registrada');
end $$;

create function public.field_visit_finish(p_tenant uuid, p_visit uuid, p_outcome text, p_note text default null,
                                          p_guidance text default null, p_lat numeric default null, p_lng numeric default null,
                                          p_consent boolean default false)
returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v public.field_visits; pt numeric[];
  v_note text := nullif(btrim(p_note), ''); v_guidance text := nullif(btrim(p_guidance), '');
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_field(p_tenant);
  select * into v from public.field_visits x where x.tenant_id = p_tenant and x.id = p_visit for update;
  if not found or v.professional_id is distinct from app.my_membership(p_tenant) or v.status not in ('scheduled', 'in_progress')
     or not app.can_see_customer(p_tenant, v.customer_id) then
    raise exception 'unknown visit' using errcode = '22023';
  end if;
  if p_outcome is null or p_outcome not in ('done', 'absent', 'refused', 'address_not_found', 'rescheduled')
     or length(coalesce(v_note, '')) > 500 or length(coalesce(v_guidance, '')) > 1000
     or (v_guidance is not null and p_outcome <> 'done')
     or (p_outcome = 'done' and v.status <> 'in_progress') then
    raise exception 'invalid outcome' using errcode = '22023';
  end if;
  pt := app.visit_point(p_lat, p_lng, p_consent);
  if pt is not null and v.status <> 'in_progress' then
    raise exception 'location only with a registered arrival' using errcode = '22023';
  end if;
  update public.field_visits
     set status = 'finished', outcome = p_outcome, outcome_note = v_note, guidance = v_guidance,
         checkout_at = case when v.status = 'in_progress' then now() end,
         checkout_lat = pt[1], checkout_lng = pt[2],
         followup_due = case when p_outcome = 'done' then null else (now() at time zone 'America/Sao_Paulo')::date + 2 end
   where tenant_id = p_tenant and id = p_visit;
  perform app.audit(p_tenant, 'field_visit_finished', 'field_visits', p_visit::text, null,
    jsonb_build_object('outcome', p_outcome, 'with_location', pt is not null), 'visita encerrada');
end $$;

create function public.cancel_field_visit(p_tenant uuid, p_visit uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.field_visits; v_reason text := btrim(p_reason);
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_field(p_tenant);
  if v_reason is null or length(v_reason) not between 3 and 300 then
    raise exception 'reason required' using errcode = '22023';
  end if;
  select * into v from public.field_visits x where x.tenant_id = p_tenant and x.id = p_visit for update;
  if not found or v.status <> 'scheduled' or not app.can_see_customer(p_tenant, v.customer_id) then
    raise exception 'unknown visit' using errcode = '22023';
  end if;
  if v.professional_id is distinct from app.my_membership(p_tenant) and not app.has_perm(p_tenant, 'customers.custody') then
    raise exception 'only the professional or custody may cancel' using errcode = '42501';
  end if;
  update public.field_visits set status = 'canceled', cancel_reason = v_reason where tenant_id = p_tenant and id = p_visit;
  perform app.audit(p_tenant, 'field_visit_canceled', 'field_visits', p_visit::text, null, '{}'::jsonb, v_reason);
end $$;

create function public.resolve_field_visit_followup(p_tenant uuid, p_visit uuid, p_note text default null) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.field_visits; v_note text := nullif(btrim(p_note), '');
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_field(p_tenant);
  if length(coalesce(v_note, '')) > 500 then raise exception 'note too long' using errcode = '22023'; end if;
  select * into v from public.field_visits x where x.tenant_id = p_tenant and x.id = p_visit for update;
  if not found or v.followup_due is null or v.followup_done_at is not null or not app.can_see_customer(p_tenant, v.customer_id) then
    raise exception 'unknown visit' using errcode = '22023';
  end if;
  if v.professional_id is distinct from app.my_membership(p_tenant) and not app.has_perm(p_tenant, 'customers.custody') then
    raise exception 'only the professional or custody may resolve' using errcode = '42501';
  end if;
  update public.field_visits set followup_done_at = now(), followup_note = v_note where tenant_id = p_tenant and id = p_visit;
  perform app.audit(p_tenant, 'field_visit_followup_done', 'field_visits', p_visit::text, null, '{}'::jsonb, 'pendência da visita resolvida');
end $$;

-- A lista da ficha e a fila de pendências (as minhas; quem tem a guarda vê todas). Nunca expõe coordenadas.
create function public.customer_field_visits(p_tenant uuid, p_customer uuid)
returns table (id uuid, professional_id uuid, scheduled_for timestamptz, status text, customer_answer text, outcome text,
               outcome_note text, guidance text, guidance_confirmed_at timestamptz, with_location boolean,
               followup_due date, followup_done_at timestamptz, address_note text)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.read');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
    select v.id, v.professional_id, v.scheduled_for, v.status, v.customer_answer, v.outcome, v.outcome_note, v.guidance,
           v.guidance_confirmed_at, v.location_consent, v.followup_due, v.followup_done_at, v.address_note
    from public.field_visits v where v.tenant_id = p_tenant and v.customer_id = p_customer
    order by v.scheduled_for desc, v.id;
end $$;

create function public.field_visits_pending(p_tenant uuid)
returns table (id uuid, customer_id uuid, scheduled_for timestamptz, outcome text, followup_due date, overdue boolean)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'schedule.write');
  return query
    select v.id, v.customer_id, v.scheduled_for, v.outcome, v.followup_due,
           v.followup_due < (now() at time zone 'America/Sao_Paulo')::date
    from public.field_visits v
    where v.tenant_id = p_tenant and v.followup_due is not null and v.followup_done_at is null
      and (v.professional_id = app.my_membership(p_tenant) or app.has_perm(p_tenant, 'customers.custody'))
      and app.can_see_customer(p_tenant, v.customer_id)
    order by v.followup_due, v.id;
end $$;

-- Lado do cliente (pelo canal): vê as visitas dele, confirma presença e confirma a orientação.
create function public.my_field_visits(p_link uuid)
returns table (id uuid, scheduled_for timestamptz, status text, customer_answer text, outcome text, guidance text,
               guidance_confirmed_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
    select v.id, v.scheduled_for, v.status, v.customer_answer, v.outcome, v.guidance, v.guidance_confirmed_at
    from public.field_visits v
    where v.tenant_id = l.tenant_id and v.customer_id = l.customer_id and v.status <> 'canceled'
    order by v.scheduled_for desc, v.id limit 50;
end $$;

create function public.answer_field_visit(p_link uuid, p_visit uuid, p_answer text) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links; v public.field_visits;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  if p_answer is null or p_answer not in ('present', 'absent') then
    raise exception 'invalid answer' using errcode = '22023';
  end if;
  select * into v from public.field_visits x
  where x.tenant_id = l.tenant_id and x.customer_id = l.customer_id and x.id = p_visit and x.status = 'scheduled'
    and x.scheduled_for > now() for update;
  if not found then raise exception 'unknown visit' using errcode = '22023'; end if;
  update public.field_visits set customer_answer = p_answer, customer_answered_at = now()
  where tenant_id = v.tenant_id and id = v.id;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (l.tenant_id, l.id, 'answer', 'field_visit');
  perform app.audit(l.tenant_id, 'field_visit_answered', 'field_visits', v.id::text, null,
    jsonb_build_object('answer', p_answer), 'cliente respondeu à visita');
end $$;

create function public.confirm_field_visit_guidance(p_link uuid, p_visit uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  update public.field_visits set guidance_confirmed_at = now()
  where tenant_id = l.tenant_id and customer_id = l.customer_id and id = p_visit
    and guidance is not null and guidance_confirmed_at is null;
  if not found then raise exception 'unknown visit' using errcode = '22023'; end if;
  perform app.audit(l.tenant_id, 'field_visit_guidance_confirmed', 'field_visits', p_visit::text, null, '{}'::jsonb,
    'orientação confirmada pelo cliente');
end $$;

revoke all on function public.schedule_field_visit(uuid, uuid, uuid, timestamptz, text, uuid),
  public.field_visit_checkin(uuid, uuid, numeric, numeric, boolean),
  public.field_visit_finish(uuid, uuid, text, text, text, numeric, numeric, boolean),
  public.cancel_field_visit(uuid, uuid, text), public.resolve_field_visit_followup(uuid, uuid, text),
  public.customer_field_visits(uuid, uuid), public.field_visits_pending(uuid),
  public.my_field_visits(uuid), public.answer_field_visit(uuid, uuid, text),
  public.confirm_field_visit_guidance(uuid, uuid) from public, anon;
grant execute on function public.schedule_field_visit(uuid, uuid, uuid, timestamptz, text, uuid),
  public.field_visit_checkin(uuid, uuid, numeric, numeric, boolean),
  public.field_visit_finish(uuid, uuid, text, text, text, numeric, numeric, boolean),
  public.cancel_field_visit(uuid, uuid, text), public.resolve_field_visit_followup(uuid, uuid, text),
  public.customer_field_visits(uuid, uuid), public.field_visits_pending(uuid),
  public.my_field_visits(uuid), public.answer_field_visit(uuid, uuid, text),
  public.confirm_field_visit_guidance(uuid, uuid) to authenticated;

-- A limpeza física ao fim da guarda também apaga as visitas.
create or replace function app.purge_customer(p_tenant uuid, p_customer uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  c public.customers;
begin
  select * into c from public.customers where tenant_id = p_tenant and id = p_customer for update;
  if not found or c.erased_at is null or c.purged_at is not null or c.retain_until is null or c.retain_until > now() then
    return null;
  end if;
  perform pg_catalog.set_config('app.erasing', 'on', true);

  delete from public.channel_checkins    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.channel_replies     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_reports    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_share_views where tenant_id = p_tenant
    and share_id in (select id from public.customer_shares where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.customer_shares     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.messages            where tenant_id = p_tenant
    and conversation_id in (select id from public.conversations where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.conversations       where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.care_closures       where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.care_tasks          where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.care_plans          where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.quote_cancellations where tenant_id = p_tenant
    and quote_id in (select id from public.quotes where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.quote_lines         where tenant_id = p_tenant
    and quote_id in (select id from public.quotes where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.work_orders         where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.quotes              where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.service_requests    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.bookings            where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.field_visits        where tenant_id = p_tenant and customer_id = p_customer;
  -- o arquivo físico já foi apagado pelo trabalhador; o que ainda não foi continua na fila até ser
  delete from public.attachments         where tenant_id = p_tenant and customer_id = p_customer and purged_at is not null;
  delete from public.customer_assets     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.channel_requests    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.sentinel_decisions  where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_relationships where tenant_id = p_tenant and customer_id = p_customer;

  -- o que fica como prova perde os dados pessoais
  update public.customer_guardians
     set name = 'Responsável removido', cpf = null, contact = null,
         case_ref = case when case_ref is null then null else 'removido' end
   where tenant_id = p_tenant and customer_id = p_customer;
  update public.customers
     set name = 'Titular removido', birth_date = null, import_fills = null, purged_at = now()
   where tenant_id = p_tenant and id = p_customer;
  perform pg_catalog.set_config('app.erasing', 'off', true);
  perform app.audit(p_tenant, 'customer_purged', 'customers', p_customer::text, null,
    '{}'::jsonb, 'guarda vencida: conteúdo apagado');
  return '{}'::jsonb;
end $$;

-- A cópia da empresa leva as visitas (coordenadas arredondadas fazem parte da prova de presença).
create or replace function app.export_sections() returns table (section text, kind text, omit text[])
language sql immutable set search_path = '' as
$$
  select * from (values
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
    ('quote_cancellations', 'uuid', '{}'),
    ('quote_lines', 'uuid', '{}'),
    ('quotes', 'uuid', '{}'),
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
