-- Reverte o modelo de referência. Apaga dados: usar só em banco descartável.
drop table if exists
  public.external_links, public.consent_records, public.messages, public.conversations,
  public.payment_references, public.ledger_entries, public.stock_movements, public.stock_items,
  public.work_orders, public.bookings, public.resources, public.quote_lines, public.quotes,
  public.service_requests, public.catalog_items, public.customer_assets, public.customers,
  public.tenant_modules, public.tenant_entitlements, public.module_allowlist, public.module_dependencies,
  public.modules, public.idempotency_keys, public.inbox_events, public.outbox_events, public.audit_events,
  public.platform_staff, public.role_assignments, public.role_permissions, public.roles, public.permissions,
  public.memberships, public.quota_events, public.tenant_limits, public.units, public.legal_entities, public.tenants
cascade;

do $$
declare f record;
begin
  for f in
    select p.oid::regprocedure as sig from pg_proc p
    where p.pronamespace = 'public'::regnamespace
      and p.proname in ('platform_provision_tenant', 'platform_set_tenant_status', 'platform_set_module_lifecycle',
        'platform_set_module_rollout', 'platform_allow_module', 'platform_set_entitlement',
        'platform_replay_event', 'create_unit', 'invite_member', 'accept_invitation', 'set_membership_status',
        'save_role', 'platform_set_limits', 'platform_usage', 'create_legal_entity', 'update_legal_entity',
        'set_unit_active', 'set_unit_tax_id', 'platform_shared_tax_roots', 'assign_role', 'unassign_role', 'set_tenant_module', 'worker_claim_events',
        'worker_consume_once', 'worker_complete_event', 'worker_fail_event')
  loop
    execute format('drop function %s', f.sig);
  end loop;
end $$;

drop schema if exists app cascade;
alter default privileges grant execute on functions to public;
