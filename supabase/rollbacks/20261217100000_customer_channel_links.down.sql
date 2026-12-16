-- Desfaz o canal do cliente (andamento, pedidos, documentos compartilhados, remarcação por link e fila de mensagens).
-- Perde esses dados. Restaura as funções que a migration redefiniu (guard_booking, export_sections, pontos de extensão, guarda do histórico).
drop trigger if exists scrub_order_channel on public.customers;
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
drop function if exists app.request_state(public.order_requests);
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
drop table if exists public.outbound_message_events;
drop table if exists public.outbound_messages;
drop table if exists public.booking_changes;
drop table if exists public.booking_change_policy;
drop table if exists public.order_shared_items;
drop table if exists public.order_requests;
drop table if exists public.order_updates;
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
create or replace function app.link_view_ext(p_link uuid, p_tenant uuid, p_unit uuid, p_kind text, p_subject uuid, p_expires timestamptz, p_company text)
returns jsonb language sql stable security definer set search_path = '' as
$$ select pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable') $$;
create or replace function app.link_order_channel(p_link uuid, p_tenant uuid, p_unit uuid, p_order uuid) returns jsonb
language sql stable security definer set search_path = '' as
$$ select '{}'::jsonb $$;
