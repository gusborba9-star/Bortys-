-- Desfaz todo o modelo. Apaga dados: usar SOMENTE em banco descartável de teste.
-- Não é uma migração e nunca é aplicada no banco definitivo.
drop table if exists
  public.closing_events, public.formalizations, public.acceptances, public.acceptance_links, public.quote_proposals,
  public.closing_policies, public.closing_terms,
  public.usage_ledger, public.usage_reservations, public.tenant_meter_terms, public.tenant_addons,
  public.tenant_modality_history, public.tenant_modality, public.addons, public.modality_allowances, public.usage_meters,
  public.modality_modules, public.modalities,
  public.booking_service_events, public.wallet_entries, public.wallet_policies, public.wallet_instruments,
  public.automation_notifications, public.automation_tasks, public.automation_runs, public.automation_rules,
  public.activity_preset_recipes, public.activity_preset_items, public.applied_activity_presets,
  public.field_definitions, public.work_order_materials, public.work_order_recipe_snapshots, public.service_recipes, public.payable_payments, public.payables, public.purchase_receipt_items, public.purchase_receipts, public.purchase_order_items, public.purchase_orders, public.purchase_quote_items, public.purchase_quotes, public.purchase_request_items, public.purchase_requests, public.supplier_items, public.stock_rules, public.purchase_settings, public.suppliers,
  public.fiscal_events, public.fiscal_documents, public.reconciliation_issues, public.provider_settlements, public.payment_disputes, public.payment_refunds, public.payment_events, public.payment_attempts, public.provider_accounts, public.receivable_events, public.receivable_payments, public.receivables, public.public_contact_requests, public.public_booking_services, public.public_booking_policy, public.resource_services, public.agenda_absences, public.agenda_hours, public.public_profile_services, public.public_profiles, public.support_access_log, public.support_access, public.email_queue, public.incident_notices, public.incident_tenants, public.security_incidents, public.customer_guardians, public.data_requests, public.care_closures, public.sentinel_decisions, public.channel_checkins, public.channel_mutes, public.channel_holds, public.channel_policies, public.channel_replies, public.channel_requests, public.channel_entries, public.channel_events, public.customer_reports, public.customer_links, public.care_tasks, public.care_plans, public.care_template_steps, public.care_templates, public.customer_share_views, public.customer_shares, public.customer_imports, public.customer_accesses, public.customer_transfers, public.field_visits, public.attachments, public.attachment_kinds, public.tenant_features, public.features, public.customer_relationships, public.external_links, public.consent_records, public.messages, public.conversations,
  public.post_closure_operations, public.quote_cancellations, public.payment_references, public.ledger_entries, public.stock_movements, public.stock_items,
  public.work_orders, public.bookings, public.resources, public.quote_lines, public.quotes,
  public.service_requests, public.catalog_items, public.customer_assets, public.customers,
  public.tenant_modules, public.tenant_entitlements, public.module_allowlist, public.module_dependencies,
  public.modules, public.idempotency_keys, public.inbox_events, public.outbox_events, public.audit_events,
  public.user_preferences, public.platform_staff, public.role_assignments, public.role_permissions, public.roles, public.permissions,
  public.memberships, public.limit_changes, public.unit_closures, public.operation_blocks, public.closed_unit_blocks, public.quota_events, public.block_exceptions, public.tenant_limits, public.units, public.legal_entities, public.tenants
cascade;

do $$
declare f record;
begin
  for f in
    select p.oid::regprocedure as sig from pg_proc p
    where p.pronamespace = 'public'::regnamespace
      and p.proname in ('save_closing_terms', 'retire_closing_terms', 'set_closing_policy', 'issue_proposal', 'withdraw_proposal',
        'create_acceptance_link', 'revoke_acceptance_link', 'record_assisted_acceptance', 'record_formalization', 'effectuate_closing',
        'closing_status', 'closing_timeline', 'closing_board', 'closing_links', 'mark_link_shared', 'closing_settings', 'closing_result', 'acceptance_view', 'acceptance_accept', 'acceptance_request_change', 'acceptance_deposit', 'acceptance_request_payment', 'worker_payments_checkout',
        'platform_set_modality', 'platform_modality_preview', 'platform_tenant_modality', 'platform_set_modality_limits',
        'platform_set_allowance', 'platform_upsert_addon', 'platform_grant_addon', 'platform_revoke_addon', 'platform_grant_credits',
        'platform_set_meter_terms', 'my_usage', 'platform_tenant_usage', 'platform_provision_tenant', 'platform_set_tenant_status', 'platform_set_module_lifecycle',
        'platform_set_module_rollout', 'platform_allow_module', 'platform_set_entitlement',
        'platform_replay_event', 'create_unit', 'invite_member', 'accept_invitation', 'set_membership_status',
        'save_role', 'platform_set_limits', 'platform_usage', 'create_legal_entity', 'update_legal_entity',
        'set_unit_tax_id', 'platform_schedule_reduction', 'platform_apply_reduction', 'platform_cancel_reduction',
        'account_capacity', 'start_unit_closing', 'reopen_unit', 'reopen_unit_for_closing', 'platform_extend_unit_closing',
        'platform_release_unit_slot', 'regularize_self_employed', 'platform_set_entity_kind',
        'platform_correct_unit_tax_id', 'platform_correct_tax_root', 'unit_pendings', 'close_unit',
        'platform_close_unit', 'platform_release_unit_operation', 'platform_revoke_unit_operation_release',
        'platform_release_operation_block', 'platform_revoke_operation_block_release', 'platform_operation_blocks', 'platform_set_block_exception',
        'cancel_approved_quote', 'post_closure_reverse', 'post_closure_restore', 'post_closure_record_receipt',
        'post_closure_register_payment', 'post_closure_settle_payment', 'post_closure_link_payment', 'platform_shared_tax_roots', 'assign_role', 'unassign_role', 'set_tenant_module', 'worker_claim_events',
        'worker_claim_emails', 'worker_finish_email', 'worker_attachment_scan', 'worker_attachment_purge_queue', 'worker_attachment_purged', 'register_attachment', 'customer_attachments', 'open_attachment', 'remove_attachment', 'schedule_field_visit', 'field_visit_checkin', 'field_visit_finish', 'cancel_field_visit', 'resolve_field_visit_followup', 'customer_field_visits', 'field_visits_pending', 'my_field_visits', 'answer_field_visit', 'confirm_field_visit_guidance', 'worker_consume_once', 'worker_complete_event', 'worker_fail_event',
        'create_invitation', 'invitation_preview', 'accept_invitation_link', 'invitation_directory',
        'my_platform_role', 'platform_set_tenant_module', 'platform_suspend_module', 'tenant_module_status',
        'platform_modules', 'platform_tenants', 'platform_tenant_modules', 'platform_queue',
        'platform_queue_events', 'my_preferences', 'set_my_preferences', 'add_customer_professional',
        'remove_customer_professional', 'assign_orphan_customer', 'transfer_customer', 'tenant_features_status', 'platform_tenant_features', 'platform_features', 'platform_set_tenant_feature', 'platform_set_feature_default', 'carteira_overview', 'record_customer_view', 'customer_access_log', 'orphan_customers', 'reassign_departed_portfolio', 'set_my_display_name', 'set_member_display_name', 'member_names', 'customer_match', 'start_customer_import', 'import_customers', 'finish_customer_import', 'undo_customer_import', 'set_team_term', 'customer_timeline', 'invite_accountant', 'access_deadlines', 'set_access_deadline', 'advisor_companies', 'create_customer_share', 'revoke_customer_share', 'customer_share_list', 'my_customer_shares', 'shared_customer_timeline', 'save_care_template', 'set_care_template_active', 'care_templates', 'start_care_plan', 'add_care_task', 'finish_care_task', 'reassign_care_task', 'cancel_care_plan', 'my_followup_queue', 'customer_followups', 'followup_metrics', 'merge_candidates', 'merge_customers', 'unmerge_customer', 'customer_merged_records', 'create_customer_link', 'create_counter_link', 'preview_customer_link', 'my_channel_accesses', 'my_channel_shares', 'revoke_customer_link', 'customer_links', 'customer_reports', 'accept_customer_link', 'my_channel_companies', 'send_channel_report', 'my_channel_reports', 'my_channel_consents', 'set_my_consent', 'my_channel_events', 'unlink_channel', 'create_channel_entry', 'channel_entries', 'revoke_channel_entry', 'preview_channel_entry', 'request_channel_link', 'my_channel_requests', 'cancel_channel_request', 'channel_requests', 'channel_request_matches', 'approve_channel_request', 'reject_channel_request', 'reply_channel', 'channel_thread', 'my_channel_thread', 'mark_channel_read', 'my_channel_unread', 'channel_policy', 'set_channel_policy', 'channel_queue', 'transfer_channel', 'hold_channel', 'set_channel_mute', 'confirm_channel_guidance', 'my_channel_sla', 'channel_sentinel', 'sentinel_policy', 'set_sentinel_policy', 'resolve_sentinel', 'send_channel_checkin', 'channel_checkins', 'my_channel_checkins', 'answer_channel_checkin', 'announce_care_closure', 'cancel_care_closure', 'complete_care_closure', 'customer_closures', 'my_channel_closure', 'due_care_closures', 'channel_indicators', 'channel_capacity', 'set_company_sector', 'retention_rules', 'my_channel_basis', 'my_channel_retention', 'set_my_channel_basis', 'set_company_privacy_contact', 'set_company_booking_reminders', 'my_menu', 'platform_request_support_access', 'platform_support_diagnostic', 'grant_support_access', 'deny_support_request', 'revoke_support_access', 'my_support_access', 'request_my_data_right', 'register_data_request', 'data_requests_list', 'resolve_data_request', 'customer_data_export', 'company_export_plan', 'company_export_page', 'company_export_check', 'execute_erasure', 'my_privacy_requests', 'reiterate_my_data_request', 'platform_open_incident', 'platform_incident_add_tenant', 'platform_send_incident_notice', 'platform_close_incident', 'platform_incidents', 'platform_incident_tenants', 'incident_notices_list', 'acknowledge_incident_notice', 'incident_notices_pending', 'company_privacy', 'run_adulthood', 'set_customer_birth_date', 'mark_legal_representation', 'confirm_guardian_document', 'end_guardianship', 'customer_guardians_list', 'adulthood_notices', 'declare_guardian', 'my_channel_guardianship', 'customer_workers',
        'platform_set_customer_visibility', 'save_public_profile', 'publish_public_profile', 'set_public_services', 'my_public_profile', 'public_profile', 'request_public_contact', 'public_contact_inbox', 'handle_public_contact', 'public_contact_pending', 'public_contact_matches', 'convert_public_contact', 'public_booking_slots', 'public_booking_status', 'request_public_booking', 'set_agenda_hours', 'add_agenda_absence', 'remove_agenda_absence', 'set_resource_booking', 'set_public_booking_policy', 'set_public_booking_mode', 'agenda_setup', 'public_booking_requests', 'decide_public_booking', 'open_receivable', 'receive_receivable', 'reverse_receivable_payment', 'cancel_receivable', 'open_receivable_plan', 'cancel_receivable_plan', 'reschedule_receivable', 'receivable_history', 'receivables_report', 'receivables_integrity', 'receivables_overview', 'receivable_payments_list', 'register_provider_account', 'disable_provider_account', 'create_payment_attempt', 'cancel_payment_attempt', 'payment_attempts_list', 'provider_accounts_list', 'payments_reconciliation', 'resolve_reconciliation_issue', 'request_fiscal_document', 'request_fiscal_cancellation', 'fiscal_documents_list', 'payments_simulator_gate', 'customer_finance', 'cash_report', 'worker_payments_claim', 'worker_payments_created', 'worker_payments_failed', 'worker_payments_ingest', 'worker_payments_process', 'worker_payments_settlement', 'worker_payments_scan', 'worker_fiscal_claim', 'worker_fiscal_submitted', 'worker_fiscal_failed', 'worker_payments_account', 'upsert_supplier', 'set_supplier_price', 'set_stock_rule', 'set_purchase_settings', 'purchase_needs', 'create_purchase_request', 'add_purchase_quote', 'compare_purchase_quotes', 'create_purchase_order', 'award_purchase_request', 'cancel_purchase_request', 'approve_purchase_order', 'send_purchase_order', 'close_purchase_order', 'receive_purchase_order', 'bill_purchase_receipt', 'open_payable', 'pay_payable', 'reverse_payable_payment', 'cancel_payable', 'purchasing_overview', 'payables_overview', 'payables_report', 'payables_integrity', 'set_service_recipe', 'service_recipes_list', 'record_work_order_materials', 'return_work_order_material', 'work_order_costing', 'extensible_entities_list', 'field_definitions_list', 'save_field_definition', 'deactivate_field_definition',
        'create_wallet_instrument', 'wallet_hold', 'wallet_release', 'wallet_consume', 'wallet_reverse', 'apply_wallet_to_receivable', 'reverse_wallet_application', 'cancel_wallet_instrument', 'expire_wallet_instruments', 'customer_wallet', 'wallet_alerts', 'wallet_integrity', 'set_wallet_policy', 'wallet_policies_list', 'refund_wallet_instrument', 'reverse_wallet_refund', 'sell_wallet_instrument', 'set_booking_services', 'booking_services_of', 'wallet_settlement', 'activity_presets_list', 'apply_activity_preset', 'automation_dashboard', 'save_automation_rule', 'set_automation_rule_enabled', 'set_automation_task_status', 'mark_automation_notification_read')
  loop
    execute format('drop function %s', f.sig);
  end loop;
end $$;

-- os agendamentos chamam funções que deixam de existir
do $$
begin
  if to_regclass('cron.job') is not null then
    execute 'select cron.unschedule(jobid) from cron.job where jobname like ''bortys-%''';
  end if;
end $$;

drop schema if exists app cascade;
alter default privileges grant execute on functions to public;
-- devolve os privilégios padrão de um projeto Supabase
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
alter default privileges in schema public grant all on functions to anon, authenticated, service_role;
