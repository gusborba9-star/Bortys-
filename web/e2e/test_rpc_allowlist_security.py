"""Negative authorization coverage for the 49 reviewed privileged RPC exceptions."""
import uuid

import psycopg
import pytest


RPCS = (
    "platform_apply_reduction", "platform_cancel_reduction", "platform_close_unit",
    "platform_correct_tax_root", "platform_correct_unit_tax_id", "platform_extend_unit_closing",
    "platform_operation_blocks", "platform_provision_tenant", "platform_release_operation_block",
    "platform_release_unit_operation", "platform_release_unit_slot", "platform_request_support_access",
    "platform_revoke_operation_block_release", "platform_revoke_unit_operation_release",
    "platform_schedule_reduction", "platform_set_block_exception", "platform_set_customer_visibility",
    "platform_set_entity_kind", "platform_set_limits", "platform_set_tenant_status",
    "platform_shared_tax_roots", "platform_support_diagnostic", "platform_usage",
    "accept_invitation", "account_capacity", "close_unit", "create_legal_entity", "create_unit",
    "invite_member", "regularize_self_employed", "reopen_unit", "reopen_unit_for_closing",
    "set_company_booking_reminders", "set_member_display_name", "set_unit_tax_id",
    "start_unit_closing", "unit_pendings", "update_legal_entity",
    "post_closure_link_payment", "post_closure_record_receipt", "post_closure_register_payment",
    "post_closure_restore", "post_closure_reverse", "post_closure_settle_payment",
    "customer_reports", "incident_notices_pending", "my_channel_reports",
    "cancel_approved_quote", "run_adulthood",
)


def test_unconsumed_privileged_rpcs_reject_cross_tenant_authenticated_user(backend, world):
    """A tenant-B owner cannot invoke privileged RPCs against tenant A."""
    tenant_a = world["accounts"]["a"]["id"]
    attacker = world["ids"]["dono-b"]

    metadata = backend.sql(
        """
        select p.proname, p.proargnames, p.pronargs,
               has_function_privilege('anon', p.oid, 'EXECUTE') as anon_exec,
               has_function_privilege('authenticated', p.oid, 'EXECUTE') as auth_exec
        from pg_proc p
        join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public' and p.proname = any(%s)
        order by p.proname
        """,
        [list(RPCS)],
    )
    assert len(metadata) == len(RPCS)
    assert all(not row[3] and row[4] for row in metadata), "RPC grants changed unexpectedly"

    for name, arg_names, arg_count, _, _ in metadata:
        args = ["NULL"] * arg_count
        first_name = (arg_names or [None])[0]
        if first_name == "p_tenant":
            args[0] = f"'{tenant_a}'::uuid"
        elif first_name == "p_link":
            args[0] = f"'{uuid.uuid4()}'::uuid"

        statement = f"select public.{name}({', '.join(args)})"
        with pytest.raises(psycopg.Error) as denied:
            backend.sql(statement, user=attacker, aal="aal2")
        assert denied.value.sqlstate in {"42501", "22023"}, (
            name, denied.value.sqlstate, str(denied.value)
        )


def test_reviewed_privileged_rpc_exceptions_are_never_anon_executable(backend):
    rows = backend.sql(
        """
        select p.proname, has_function_privilege('anon', p.oid, 'EXECUTE')
        from pg_proc p
        join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public' and p.proname = any(%s)
        """,
        [list(RPCS)],
    )
    assert len(rows) == len(RPCS)
    assert all(not executable for _, executable in rows)
