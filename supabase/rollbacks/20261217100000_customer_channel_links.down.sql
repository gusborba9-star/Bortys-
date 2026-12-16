-- Desfaz o canal do cliente (andamento, pedidos, documentos compartilhados, remarcação por link e fila de mensagens).
-- Perde esses dados. Restaura as funções que a migration redefiniu (guard_booking, export_sections, pontos de extensão, guarda do histórico).
drop trigger if exists scrub_order_channel on public.customers;
drop function if exists app.request_state(public.order_requests);
drop table if exists public.outbound_message_events;
drop table if exists public.outbound_messages;
drop table if exists public.booking_changes;
drop table if exists public.booking_change_policy;
drop table if exists public.order_shared_items;
drop table if exists public.order_requests;
drop table if exists public.order_updates;
drop function if exists public.publish_order_update(uuid, uuid, uuid, text, text, text);
drop function if exists public.create_order_request(uuid, uuid, uuid, text, text, text, bigint, int);
drop function if exists public.cancel_order_request(uuid, uuid, uuid, text);
drop function if exists public.share_order_item(uuid, uuid, uuid, uuid);
drop function if exists public.unshare_order_item(uuid, uuid, uuid, text);
drop function if exists public.order_channel(uuid, uuid, uuid);
drop function if exists public.link_answer(text, text, text, text);
drop function if exists public.set_booking_change_policy(uuid, uuid, int, int, boolean);
drop function if exists public.booking_change_policy_get(uuid, uuid);
drop function if exists public.create_booking_link(uuid, uuid, uuid, int);
drop function if exists public.link_booking_slots(text, date, int);
drop function if exists public.link_booking_change(text, timestamptz, text);
drop function if exists public.link_booking_cancel(text, text, text);
drop function if exists public.queue_customer_message(uuid, uuid, uuid, text, text, text, text, uuid, text, text);
drop function if exists public.outbox_list(uuid, uuid, uuid, uuid, int);
drop function if exists public.cancel_outbound_message(uuid, uuid, uuid, text);
drop function if exists public.requeue_outbound_message(uuid, uuid, uuid, text);
drop function if exists public.worker_outbox_claim(int, int);
drop function if exists public.worker_outbox_report(uuid, uuid, text, text, text);
drop function if exists public.worker_outbox_delivery(uuid, text, text);
drop function if exists app.guard_order_request();
drop function if exists app.guard_outbound();
drop function if exists app.scrub_order_channel();
drop function if exists app.outbox_gate(uuid, uuid, boolean);
drop function if exists app.link_customer(uuid, uuid);
drop function if exists app.booking_policy(uuid, uuid);
drop function if exists app.booking_item(uuid, uuid);
drop function if exists app.booking_link_op();
drop function if exists app.booking_link_slots(uuid, uuid, uuid, date, int);
drop function if exists app.outbound_event(uuid, uuid, text, jsonb);
drop function if exists app.outbound_address(uuid, uuid, text);
drop function if exists app.outbound_opted_out(uuid, uuid, text);
drop trigger if exists a_guard on public.document_link_events;
create trigger a_guard before update or delete on public.document_link_events
  for each row execute function app.guard_closing_row('__none__');
drop function if exists app.guard_link_event();
delete from public.tenant_features where feature_key in ('service.order_channel', 'service.booking_link', 'service.customer_messages');
delete from public.features where key in ('service.order_channel', 'service.booking_link', 'service.customer_messages');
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
    ('booking_service_events', 'uuid', '{}'),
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
    ('wallet_entries', 'uuid', '{idempotency_key}'),
    ('wallet_instruments', 'uuid', '{idempotency_key}'),
    ('wallet_policies', 'uuid', '{}'),
    ('work_order_materials', 'uuid', '{}'),
    ('work_order_recipe_snapshots', 'row', '{}'),
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;

-- Central de Links como era na 20261216200000 (os links dos tipos novos precisam ter sido apagados antes: o contrato antigo não os admite)
alter table public.document_links drop constraint document_links_kind_check, drop constraint document_links_power_check,
  drop constraint document_links_subject_type_check, drop constraint document_links_kind_power_subject_check;
alter table public.document_links
  add check (kind in ('charge_payment', 'order_tracking')), add check (power in ('view', 'pay')),
  add check (subject_type in ('receivable', 'work_order')),
  add check ((kind = 'charge_payment') = (power = 'pay') and (kind = 'charge_payment') = (subject_type = 'receivable')
         and (kind = 'order_tracking') = (power = 'view') and (kind = 'order_tracking') = (subject_type = 'work_order'));
alter table public.document_link_events drop constraint document_link_events_kind_check;
alter table public.document_link_events add check (kind in ('link_created', 'link_opened', 'link_shared', 'link_revoked', 'link_unavailable',
                                           'payment_requested', 'customer_message'));
-- Funções da Central de Links como eram na 20261216200000
create or replace function app.document_gate(p_tenant uuid, p_unit uuid, p_kind text, p_write boolean) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null then raise exception 'unit required' using errcode = '42501'; end if;
  if p_kind = 'charge_payment' then
    perform app.finance_gate(p_tenant, p_unit, case when p_write then 'finance.write' else 'finance.read' end);
  elsif p_kind = 'order_tracking' then
    if not app.module_enabled(p_tenant, 'service')
       or not app.has_perm(p_tenant, case when p_write then 'workorders.write' else 'workorders.read' end, p_unit) then
      raise exception 'permission workorders required' using errcode = '42501';
    end if;
  else
    raise exception 'unknown link kind' using errcode = '22023';
  end if;
end $$;

create or replace function app.document_link_context(p_token text)
returns table (link_id uuid, tenant_id uuid, unit_id uuid, kind text, power text, subject_id uuid, amount_cents bigint,
               expires_at timestamptz, ok boolean, why text)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.document_links; v_why text;
begin
  select * into l from public.document_links where token_hash = app.closing_text_hash(p_token);
  if not found then return; end if;
  v_why := case
    when l.state <> 'active' then 'revoked'
    when l.expires_at <= now() then 'expired'
    when not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active') then 'unavailable'
    when not exists (select 1 from public.units u where u.tenant_id = l.tenant_id and u.id = l.unit_id and u.state = 'active' and not u.account_blocked) then 'unavailable'
    when not app.feature_effective(l.tenant_id, case l.kind when 'charge_payment' then 'finance.charge_link' else 'service.order_tracking' end) then 'unavailable'
    else null end;
  return query select l.id, l.tenant_id, l.unit_id, l.kind, l.power, l.subject_id, l.amount_cents, l.expires_at, v_why is null, v_why;
end $$;

create or replace function public.acceptance_request_payment(p_token text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; r public.receivables; v jsonb;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_write_guard('acceptance_pay:all', 300);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select * into c from app.closing_link_context(p_token);
  if c.link_id is null then
    perform app.public_write_guard('acceptance_pay:unknown', 60);
    return v_unavailable;
  end if;
  perform app.public_write_guard('acceptance_pay:' || c.link_id::text, 10);
  if not c.ok then return v_unavailable; end if;
  perform app.lock_tenant(c.tenant_id);
  select * into r from public.receivables x
   where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.source_type = 'quote' and x.source_id = c.quote_id
     and x.kind = 'deposit' and x.status <> 'cancelled' for update;
  if not found then return pg_catalog.jsonb_build_object('ok', false, 'error', 'no_deposit'); end if;
  v := app.link_payment_attempt(r, c.link_id::text, p_key, null, least(c.expires_at, now() + interval '3 days'));
  if v ->> 'state' = 'requested' then
    perform app.closing_event(r.tenant_id, r.unit_id, c.quote_id, c.proposal_id, 'payment_requested', 'customer',
      pg_catalog.jsonb_build_object('attempt', v ->> 'attempt', 'amount_cents', (v ->> 'amount_cents')::bigint));
  end if;
  return v - 'attempt' - 'amount_cents';
end $$;

create or replace function public.create_document_link(p_tenant uuid, p_unit uuid, p_kind text, p_subject uuid, p_days int default null,
                                            p_amount bigint default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  v_days int; v_token text; v_id uuid; v_exp timestamptz; r public.receivables; w public.work_orders;
begin
  perform app.document_gate(p_tenant, p_unit, p_kind, true);
  perform app.require_feature(p_tenant, case p_kind when 'charge_payment' then 'finance.charge_link' else 'service.order_tracking' end);
  perform app.lock_tenant(p_tenant);
  v_days := coalesce(p_days, case p_kind when 'charge_payment' then 7 else 30 end);
  if v_days not between 1 and 90 or (p_kind = 'order_tracking' and p_amount is not null)
     or (p_amount is not null and p_amount not between 1 and 1000000000000) then
    raise exception 'invalid link' using errcode = '22023';
  end if;
  if p_kind = 'charge_payment' then
    select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_subject for update;
    if not found then raise exception 'unknown receivable' using errcode = '22023'; end if;
    if r.status not in ('open', 'partial') then raise exception 'receivable is closed' using errcode = '55000'; end if;
    if p_amount is not null and p_amount > r.total_cents - r.paid_cents then
      raise exception 'amount exceeds the balance' using errcode = '23514';
    end if;
  else
    select * into w from public.work_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_subject for update;
    if not found or w.status = 'cancelled' then raise exception 'unknown or cancelled work order' using errcode = '22023'; end if;
  end if;
  if (select count(*) from public.document_links x where x.tenant_id = p_tenant and x.subject_id = p_subject and x.state = 'active'
        and x.expires_at > now()) >= 5 then
    raise exception 'too many active links for this subject' using errcode = '53400';
  end if;
  v_token := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
  v_exp := now() + make_interval(days => v_days);
  insert into public.document_links (tenant_id, unit_id, kind, power, subject_type, subject_id, token_hash, expires_at, amount_cents, created_by)
  values (p_tenant, p_unit, p_kind, case p_kind when 'charge_payment' then 'pay' else 'view' end,
          case p_kind when 'charge_payment' then 'receivable' else 'work_order' end, p_subject,
          app.closing_text_hash(v_token), v_exp, p_amount, app.uid()) returning id into v_id;
  perform app.document_event(p_tenant, v_id, 'link_created', 'staff', pg_catalog.jsonb_build_object('expires_at', v_exp, 'amount_cents', p_amount));
  return pg_catalog.jsonb_build_object('link_id', v_id, 'token', v_token, 'expires_at', v_exp, 'kind', p_kind);
end $$;

create or replace function public.document_links_list(p_tenant uuid, p_unit uuid, p_kind text default null, p_subject uuid default null)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_kinds text[]; k text;
begin
  v_kinds := '{}';
  foreach k in array array['charge_payment', 'order_tracking'] loop
    if p_kind is null or p_kind = k then
      begin
        perform app.document_gate(p_tenant, p_unit, k, false);
        v_kinds := array_append(v_kinds, k);
      exception when insufficient_privilege then
        if p_kind = k then raise; end if;
      end;
    end if;
  end loop;
  if cardinality(v_kinds) = 0 then raise exception 'permission required' using errcode = '42501'; end if;
  return coalesce((
    select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object(
      'id', l.id, 'kind', l.kind, 'power', l.power, 'subject', l.subject_id, 'amount_cents', l.amount_cents,
      'state', case when l.state = 'revoked' then 'revoked' when l.expires_at <= now() then 'expired' else 'active' end,
      'created_at', l.created_at, 'expires_at', l.expires_at, 'views', l.view_count, 'opened_at', l.opened_at,
      'blocked_count', l.blocked_count, 'shares', l.share_count, 'last_shared_how', l.last_shared_how, 'last_shared_at', l.last_shared_at,
      'revoked_reason', l.revoked_reason,
      'messages', (select count(*) from public.document_link_events e where e.tenant_id = l.tenant_id and e.link_id = l.id and e.kind = 'customer_message'),
      'payment_requests', (select count(*) from public.document_link_events e where e.tenant_id = l.tenant_id and e.link_id = l.id and e.kind = 'payment_requested'))
      order by l.created_at desc, l.id)
    from public.document_links l
    where l.tenant_id = p_tenant and l.unit_id = p_unit and l.kind = any (v_kinds) and (p_subject is null or l.subject_id = p_subject)), '[]'::jsonb);
end $$;

create or replace function public.links_overview(p_tenant uuid, p_unit uuid, p_limit int default 100) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_acc boolean; v_chg boolean; v_ord boolean; v_lim int := least(greatest(coalesce(p_limit, 100), 1), 200);
begin
  v_acc := p_unit is not null and app.module_enabled(p_tenant, 'sales') and app.has_perm(p_tenant, 'quotes.read', p_unit);
  v_chg := p_unit is not null and app.module_enabled(p_tenant, 'finance') and app.has_perm(p_tenant, 'finance.read', p_unit);
  v_ord := p_unit is not null and app.module_enabled(p_tenant, 'service') and app.has_perm(p_tenant, 'workorders.read', p_unit);
  if not (v_acc or v_chg or v_ord) then raise exception 'permission required' using errcode = '42501'; end if;
  return coalesce((select pg_catalog.jsonb_agg(row_to_json(u)::jsonb order by u.created_at desc, u.id) from (
    select * from (
      select l.id, 'acceptance'::text as kind, 'accept'::text as power, p.quote_id as subject, null::bigint as amount_cents,
             case when l.state = 'revoked' then 'revoked' when exists (select 1 from public.acceptances a where a.tenant_id = l.tenant_id and a.proposal_id = l.proposal_id) then 'used'
                  when p.state <> 'current' then 'closed' when l.expires_at <= now() then 'expired' else 'active' end as state,
             l.created_at, l.expires_at, l.view_count as views, l.blocked_count,
             (select count(*) from public.closing_events e where e.tenant_id = l.tenant_id and e.proposal_id = l.proposal_id and e.kind = 'link_shared')::int as shares
        from public.acceptance_links l join public.quote_proposals p on p.tenant_id = l.tenant_id and p.id = l.proposal_id
       where v_acc and l.tenant_id = p_tenant and l.unit_id = p_unit
      union all
      select d.id, d.kind, d.power, d.subject_id, d.amount_cents,
             case when d.state = 'revoked' then 'revoked' when d.expires_at <= now() then 'expired' else 'active' end,
             d.created_at, d.expires_at, d.view_count, d.blocked_count, d.share_count
        from public.document_links d
       where d.tenant_id = p_tenant and d.unit_id = p_unit
         and ((d.kind = 'charge_payment' and v_chg) or (d.kind = 'order_tracking' and v_ord))
    ) x order by created_at desc, id limit v_lim) u), '[]'::jsonb);
end $$;

create or replace function public.link_view(p_token text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; r public.receivables; w public.work_orders; a public.payment_attempts; v_company text; v_provider boolean; v_lines jsonb;
  v_start timestamptz; v_end timestamptz; v_hired_by text; v_hired_at timestamptz; v_quote public.quotes; v_total bigint; v_paid bigint; v_open_links int;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_read_guard('link:all', 3000);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' then
    perform app.public_read_guard('link:unknown', 60);
    return v_unavailable;
  end if;
  select * into c from app.document_link_context(p_token);
  perform app.public_read_guard(case when c.link_id is not null then 'link:' || c.link_id::text else 'link:unknown' end,
                                case when c.link_id is not null then 120 else 60 end);
  if c.link_id is null then return v_unavailable; end if;
  if not c.ok then
    perform app.document_link_blocked(c.tenant_id, c.link_id, c.why);
    return v_unavailable;
  end if;
  update public.document_links set view_count = view_count + 1, opened_at = coalesce(opened_at, now()) where tenant_id = c.tenant_id and id = c.link_id;
  if (select opened_at is not null and view_count = 1 from public.document_links where tenant_id = c.tenant_id and id = c.link_id) then
    perform app.document_event(c.tenant_id, c.link_id, 'link_opened', 'customer');
  end if;
  select t.name into v_company from public.tenants t where t.id = c.tenant_id;

  if c.kind = 'charge_payment' then
    select * into r from public.receivables x where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.id = c.subject_id;
    if not found or r.status = 'cancelled' then return v_unavailable; end if;
    select * into a from public.payment_attempts x where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id and x.receivable_id = r.id
     order by x.created_at desc, x.id desc limit 1;
    select exists (select 1 from public.provider_accounts x where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id
                    and x.channel = 'payments' and x.status = 'active' and x.mode in ('simulator', 'sandbox')) into v_provider;
    return pg_catalog.jsonb_build_object('ok', true, 'kind', 'charge_payment', 'company', v_company, 'expires_at', c.expires_at,
      'title', r.title, 'state', r.status, 'currency', r.currency, 'due_on', r.due_on, 'total_cents', r.total_cents, 'paid_cents', r.paid_cents,
      'balance_cents', r.total_cents - r.paid_cents,
      'pay_cents', case when r.status = 'paid' then 0 when c.amount_cents is null then r.total_cents - r.paid_cents else least(c.amount_cents, r.total_cents - r.paid_cents) end,
      'partial', c.amount_cents is not null and c.amount_cents < r.total_cents - r.paid_cents,
      'provider', case when v_provider then 'ready' else 'missing' end,
      'attempt', case when a.id is null then null else pg_catalog.jsonb_build_object(
        'status', a.status, 'live', a.status in ('created', 'pending') and (a.expires_at is null or a.expires_at > now()),
        'checkout_url', case when a.status = 'pending' and (a.expires_at is null or a.expires_at > now()) then a.checkout_url end,
        'expires_at', a.expires_at) end);
  end if;

  -- order_tracking: só o que o cliente já conhece ou precisa saber; nada de custo, margem, equipe, notas internas ou outros clientes
  select * into w from public.work_orders x where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.id = c.subject_id;
  if not found then return v_unavailable; end if;
  if w.quote_id is not null then
    select * into v_quote from public.quotes where tenant_id = w.tenant_id and unit_id = w.unit_id and id = w.quote_id;
    select pr.content -> 'lines' into v_lines from public.quote_proposals pr where pr.tenant_id = w.tenant_id and pr.quote_id = w.quote_id
      and pr.state in ('current', 'superseded') order by pr.version desc limit 1;
    select a2.signer_name, a2.accepted_at into v_hired_by, v_hired_at from public.acceptances a2 join public.quote_proposals pr on pr.tenant_id = a2.tenant_id and pr.id = a2.proposal_id
     where pr.tenant_id = w.tenant_id and pr.quote_id = w.quote_id order by a2.accepted_at desc limit 1;
  end if;
  if w.booking_id is not null then
    select b.starts_at, b.ends_at into v_start, v_end from public.bookings b where b.tenant_id = w.tenant_id and b.id = w.booking_id;
  end if;
  select coalesce(sum(x.total_cents), 0), coalesce(sum(x.paid_cents), 0) into v_total, v_paid from public.receivables x
   where x.tenant_id = w.tenant_id and x.unit_id = w.unit_id and x.status <> 'cancelled'
     and ((x.source_type = 'work_order' and x.source_id = w.id) or (w.quote_id is not null and x.source_type = 'quote' and x.source_id = w.quote_id));
  return pg_catalog.jsonb_build_object('ok', true, 'kind', 'order_tracking', 'company', v_company, 'expires_at', c.expires_at,
    'status', w.status, 'created_at', w.created_at,
    'hired', case when v_hired_at is null then null else pg_catalog.jsonb_build_object('by', v_hired_by, 'at', v_hired_at) end,
    'lines', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('description', e ->> 'description', 'quantity', e -> 'quantity'))
                       from pg_catalog.jsonb_array_elements(coalesce(v_lines, '[]'::jsonb)) e), '[]'::jsonb),
    'schedule', case when v_start is null then null else pg_catalog.jsonb_build_object('starts_at', v_start, 'ends_at', v_end) end,
    'finance', case when v_total = 0 then null else pg_catalog.jsonb_build_object('total_cents', v_total, 'paid_cents', v_paid, 'open_cents', greatest(v_total - v_paid, 0)) end,
    'messages', (select count(*) from public.document_link_events e where e.tenant_id = c.tenant_id and e.link_id = c.link_id and e.kind = 'customer_message'));
end $$;
-- os pontos de extensão só existem com o canal do cliente (o link_view original não os chama)
drop function if exists app.link_view_ext(uuid, uuid, uuid, text, uuid, timestamptz, text);
drop function if exists app.link_order_channel(uuid, uuid, uuid, uuid);
