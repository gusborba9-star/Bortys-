-- RPCs without a registered application consumer are not exposed to authenticated sessions.
-- Re-exposure requires a registered consumer, explicit security review, and negative authorization tests.
DO $migration$
DECLARE
  r record;
  v_count integer := 0;
  v_remaining integer;
BEGIN
  FOR r IN
    SELECT n.nspname, p.proname, pg_get_function_identity_arguments(p.oid) AS identity_args
    FROM pg_proc p
    JOIN pg_namespace n ON n.oid = p.pronamespace
    WHERE n.nspname = 'public'
      AND p.proname = ANY (ARRAY['platform_apply_reduction','platform_cancel_reduction','platform_close_unit','platform_correct_tax_root','platform_correct_unit_tax_id','platform_extend_unit_closing','platform_operation_blocks','platform_provision_tenant','platform_release_operation_block','platform_release_unit_operation','platform_release_unit_slot','platform_request_support_access','platform_revoke_operation_block_release','platform_revoke_unit_operation_release','platform_schedule_reduction','platform_set_block_exception','platform_set_customer_visibility','platform_set_entity_kind','platform_set_limits','platform_set_tenant_status','platform_shared_tax_roots','platform_support_diagnostic','platform_usage','accept_invitation','account_capacity','close_unit','create_legal_entity','create_unit','invite_member','regularize_self_employed','reopen_unit','reopen_unit_for_closing','set_company_booking_reminders','set_member_display_name','set_unit_tax_id','start_unit_closing','unit_pendings','update_legal_entity','post_closure_link_payment','post_closure_record_receipt','post_closure_register_payment','post_closure_restore','post_closure_reverse','post_closure_settle_payment','customer_reports','incident_notices_pending','my_channel_reports','cancel_approved_quote','run_adulthood']::text[])
      AND p.prosecdef
  LOOP
    EXECUTE format(
      'REVOKE EXECUTE ON FUNCTION %I.%I(%s) FROM PUBLIC, anon, authenticated',
      r.nspname, r.proname, r.identity_args
    );
    v_count := v_count + 1;
  END LOOP;

  IF v_count <> 49 THEN
    RAISE EXCEPTION 'Expected 49 classified SECURITY DEFINER RPCs, found %', v_count;
  END IF;

  SELECT count(*) INTO v_remaining
  FROM pg_proc p
  JOIN pg_namespace n ON n.oid = p.pronamespace
  WHERE n.nspname = 'public'
    AND p.proname = ANY (ARRAY['platform_apply_reduction','platform_cancel_reduction','platform_close_unit','platform_correct_tax_root','platform_correct_unit_tax_id','platform_extend_unit_closing','platform_operation_blocks','platform_provision_tenant','platform_release_operation_block','platform_release_unit_operation','platform_release_unit_slot','platform_request_support_access','platform_revoke_operation_block_release','platform_revoke_unit_operation_release','platform_schedule_reduction','platform_set_block_exception','platform_set_customer_visibility','platform_set_entity_kind','platform_set_limits','platform_set_tenant_status','platform_shared_tax_roots','platform_support_diagnostic','platform_usage','accept_invitation','account_capacity','close_unit','create_legal_entity','create_unit','invite_member','regularize_self_employed','reopen_unit','reopen_unit_for_closing','set_company_booking_reminders','set_member_display_name','set_unit_tax_id','start_unit_closing','unit_pendings','update_legal_entity','post_closure_link_payment','post_closure_record_receipt','post_closure_register_payment','post_closure_restore','post_closure_reverse','post_closure_settle_payment','customer_reports','incident_notices_pending','my_channel_reports','cancel_approved_quote','run_adulthood']::text[])
    AND (has_function_privilege('anon', p.oid, 'EXECUTE')
      OR has_function_privilege('authenticated', p.oid, 'EXECUTE'));

  IF v_remaining <> 0 THEN
    RAISE EXCEPTION '% classified RPCs remain executable by anon/authenticated', v_remaining;
  END IF;
END
$migration$;
