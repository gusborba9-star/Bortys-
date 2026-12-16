"""Isolamento entre empresas e superfície de privilégios."""
import os
import uuid

import psycopg
import pytest
from psycopg.types.json import Jsonb

import remote
from conftest import insert

BUSINESS = ["customers", "customer_assets", "catalog_items", "service_requests", "quotes", "quote_lines",
            "resources", "bookings", "work_orders", "stock_items", "stock_movements", "ledger_entries",
            "payment_references", "conversations", "messages", "consent_records", "external_links"]


def tenant_tables(db):
    return [r[0] for r in db.admin(
        """select c.relname from pg_class c join pg_attribute a on a.attrelid = c.oid
           where c.relnamespace = 'public'::regnamespace and c.relkind = 'r' and a.attname = 'tenant_id'
             and not a.attisdropped order by 1""")]


def test_every_table_has_rls(db):
    rows = db.admin("""select relname from pg_class where relnamespace = 'public'::regnamespace
                       and relkind in ('r', 'p') and not relrowsecurity""")
    assert rows == []


def test_no_views_that_could_bypass_rls(db):
    assert db.admin("""select relname from pg_class where relnamespace = 'public'::regnamespace
                       and relkind in ('v', 'm')""") == []


def test_anon_and_public_have_nothing(db):
    tables = db.admin("""select c.relname, p from pg_class c,
        unnest(array['select','insert','update','delete','truncate','references','trigger']) p
        where c.relnamespace = 'public'::regnamespace and c.relkind = 'r'
          and has_table_privilege('anon', c.oid, p)""")
    assert tables == []
    functions = db.admin("""select p.oid::regprocedure::text from pg_proc p
        where p.pronamespace in ('public'::regnamespace, 'app'::regnamespace)
          and has_function_privilege('anon', p.oid, 'execute')""")
    # a leitura pública e o envio do formulário de contato: as duas únicas, declaradas no registro de contratos
    assert sorted(f for (f,) in functions) == sorted(
        ["public_profile(text)", "request_public_contact(text,text,text,text,text,text,integer,boolean,text)",
         "acceptance_accept(text,text,text,text,boolean,text)", "acceptance_request_change(text,text,text)", "link_answer(text,text,text,text)", "link_booking_cancel(text,text,text)", "link_booking_change(text,timestamp with time zone,text)", "link_booking_slots(text,date,integer)", "link_message(text,text,text)", "link_pay(text,text)", "link_view(text)", "acceptance_deposit(text)", "acceptance_request_payment(text,text)", "acceptance_view(text)", "public_booking_slots(text,integer,uuid,date,integer)", "public_booking_status(text,text)",
         "request_public_booking(text,integer,uuid,timestamp with time zone,text,text,text,text,boolean,text,text)"])
    assert db.admin("select has_schema_privilege('anon', 'app', 'usage')")[0][0] is False


def privileges(db, role):
    """Todo privilégio efetivo do papel sobre tabelas, sequências e funções do modelo."""
    tables = db.admin("""select c.relname, p from pg_class c,
        unnest(array['select','insert','update','delete','truncate','references','trigger']) p
        where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'v', 'm', 'p', 'f')
          and (has_table_privilege(%(r)s, c.oid, p)
               or (p in ('select','insert','update','references') and has_any_column_privilege(%(r)s, c.oid, p)))""",
        {"r": role})
    sequences = db.admin("""select c.relname, p from pg_class c, unnest(array['usage','select','update']) p
        where c.relnamespace in ('public'::regnamespace, 'app'::regnamespace) and c.relkind = 'S'
          and has_sequence_privilege(%s, c.oid, p)""", [role])
    functions = db.admin("""select p.proname from pg_proc p
        where p.pronamespace in ('public'::regnamespace, 'app'::regnamespace)
          and has_function_privilege(%s, p.oid, 'execute')""", [role])
    return tables, sequences, functions


@pytest.mark.parametrize("role", ["anon", "service_role"])
def test_roles_outside_the_model_have_no_privilege_at_all(db, role):
    """`service_role` ignora RLS: sem concessão, uma chave vazada não alcança o modelo."""
    tables, sequences, functions = privileges(db, role)
    assert (tables, sequences, sorted(functions)) == ([], [], [("acceptance_accept",), ("acceptance_deposit",), ("acceptance_request_change",), ("acceptance_request_payment",), ("acceptance_view",), ("link_answer",), ("link_booking_cancel",), ("link_booking_change",), ("link_booking_slots",), ("link_message",), ("link_pay",), ("link_view",), ("public_booking_slots",), ("public_booking_status",), ("public_profile",), ("request_public_booking",), ("request_public_contact",)] if role == "anon" else [])
    assert db.admin("select has_schema_privilege(%s, 'app', 'usage')", [role])[0][0] is False


@pytest.mark.parametrize("role", ["authenticated", "bortys_worker"])
def test_no_client_role_touches_a_sequence(db, role):
    assert privileges(db, role)[1] == []


def test_the_worker_reaches_no_table(db):
    assert privileges(db, "bortys_worker")[0] == []


def test_objects_created_later_are_born_closed(db):
    """Uma migração futura que esqueça de revogar não expõe nada."""
    try:
        with db.owner() as conn:  # quem cria numa migração é o dono, não um superusuário
            conn.execute("create table public.zz_probe (id bigint generated always as identity)")
            conn.execute("create function public.zz_probe_fn() returns int language sql as 'select 1'")
        for role in ("anon", "authenticated", "service_role"):
            tables, sequences, functions = privileges(db, role)
            assert not [t for t in tables if t[0] == "zz_probe"], role
            assert not [s for s in sequences if s[0].startswith("zz_probe")], role
            assert "zz_probe_fn" not in [f[0] for f in functions], role
    finally:
        db.admin("drop function if exists public.zz_probe_fn()")
        db.admin("drop table if exists public.zz_probe")


def test_authenticated_table_privileges_are_exactly_the_expected(db):
    got = {}
    for name, priv in db.admin("""select c.relname, p from pg_class c,
            unnest(array['select','insert','update','delete','truncate','references','trigger']) p
            where c.relnamespace = 'public'::regnamespace and c.relkind = 'r'
              and (has_table_privilege('authenticated', c.oid, p)
                   or (p in ('select','insert','update','references')
                       and has_any_column_privilege('authenticated', c.oid, p)))"""):
        got.setdefault(name, set()).add(priv)
    read = {"select"}
    expected = {t: read for t in ["tenants", "units", "memberships", "permissions", "roles", "role_permissions",
                "role_assignments", "audit_events", "modules", "module_dependencies", "tenant_entitlements",
                "tenant_modules", "legal_entities", "tenant_limits", "quota_events", "limit_changes",
                "unit_closures", "post_closure_operations", "quote_cancellations", "customer_relationships",
                "customer_transfers"]}
    append = {"select", "insert"}
    for t in ["consent_records", "messages", "stock_items", "stock_movements", "ledger_entries"]:
        expected[t] = append
    for t in BUSINESS:
        expected.setdefault(t, {"select", "insert", "update"})
    expected["quote_lines"] = {"select", "insert", "update", "delete"}
    expected["customer_imports"] = {"select"}
    expected["customer_accesses"] = {"select", "insert"}  # só colunas: a chave do `on conflict` e a pessoa que consulta
    assert got == expected


def test_function_surface_is_exactly_the_expected(db):
    def callable_by(role):
        return {r[0] for r in db.admin(
            """select n.nspname || '.' || p.proname from pg_proc p join pg_namespace n on n.oid = p.pronamespace
               where n.nspname in ('public', 'app') and has_function_privilege(%s, p.oid, 'execute')""", [role])}

    helpers = {f"app.{n}" for n in ["claims", "uid", "member_active", "has_perm", "has_perm_any", "has_perm_entity",
                                    "is_owner", "module_visible", "module_enabled", "my_tenants",
                                    "perm_tenants", "perm_any_tenants", "perm_units", "perm_entities", "owner_tenants",
                                    "module_tenants", "my_membership", "is_responsible", "shared_tenants", "my_portfolio",
                                    "my_conversations", "my_quotes", "email_key", "phone_key", "name_key"]}
    rpcs = {f"public.{n}" for n in [
        "platform_provision_tenant", "platform_set_tenant_status", "platform_set_module_lifecycle",
        "platform_set_module_rollout", "platform_allow_module", "platform_set_entitlement", "platform_replay_event",
        "create_unit", "invite_member", "accept_invitation", "set_membership_status", "save_role", "assign_role",
        "unassign_role", "set_tenant_module", "platform_set_limits", "platform_usage", "save_closing_terms", "retire_closing_terms", "set_closing_policy", "issue_proposal", "withdraw_proposal", "create_acceptance_link", "revoke_acceptance_link", "record_assisted_acceptance", "record_formalization", "effectuate_closing", "closing_status", "closing_timeline", "closing_board", "closing_links", "mark_link_shared", "closing_settings", "closing_result", "create_document_link", "document_links_list", "document_link_timeline", "mark_document_link_shared", "revoke_document_link", "links_overview", "publish_order_update", "create_order_request", "cancel_order_request", "share_order_item", "unshare_order_item", "order_channel", "set_booking_change_policy", "booking_change_policy_get", "create_booking_link", "queue_customer_message", "outbox_list", "cancel_outbound_message", "requeue_outbound_message", "platform_set_modality", "platform_modality_preview", "platform_tenant_modality", "platform_set_modality_limits", "platform_set_allowance", "platform_upsert_addon", "platform_grant_addon", "platform_revoke_addon", "platform_grant_credits", "platform_set_meter_terms", "my_usage", "platform_tenant_usage",
        "platform_shared_tax_roots", "create_legal_entity", "update_legal_entity", "set_unit_tax_id",
        "platform_schedule_reduction", "platform_apply_reduction", "platform_cancel_reduction",
        "account_capacity", "start_unit_closing", "reopen_unit", "reopen_unit_for_closing", "unit_pendings", "close_unit",
        "platform_close_unit", "platform_extend_unit_closing", "platform_release_unit_slot",
        "platform_release_unit_operation", "platform_revoke_unit_operation_release", "cancel_approved_quote",
        "platform_release_operation_block", "platform_revoke_operation_block_release", "platform_operation_blocks",
        "set_agenda_hours", "add_agenda_absence", "remove_agenda_absence", "set_resource_booking", "set_public_booking_policy",
        "set_public_booking_mode", "agenda_setup", "public_booking_requests", "decide_public_booking",
        "regularize_self_employed", "platform_set_entity_kind", "platform_correct_unit_tax_id",
        "platform_correct_tax_root", "post_closure_reverse", "post_closure_restore",
        "post_closure_record_receipt", "post_closure_register_payment", "post_closure_settle_payment",
        "post_closure_link_payment", "platform_set_block_exception", "create_invitation", "invitation_preview",
        "accept_invitation_link", "invitation_directory", "my_platform_role", "platform_set_tenant_module",
        "platform_suspend_module", "tenant_module_status", "platform_tenant_modules", "platform_modules",
        "platform_tenants", "platform_queue", "platform_queue_events", "my_preferences",
        "set_my_preferences", "add_customer_professional", "remove_customer_professional",
        "assign_orphan_customer", "transfer_customer", "tenant_features_status", "platform_tenant_features", "platform_features", "platform_set_tenant_feature", "platform_set_feature_default", "carteira_overview", "platform_set_customer_visibility",
        "record_customer_view", "customer_access_log", "orphan_customers", "reassign_departed_portfolio",
        "set_my_display_name", "set_member_display_name", "member_names", "customer_workers", "my_menu", "platform_request_support_access", "platform_support_diagnostic", "grant_support_access", "deny_support_request", "revoke_support_access", "my_support_access", "customer_match", "start_customer_import",
        "import_customers", "finish_customer_import", "undo_customer_import", "set_team_term", "customer_timeline",
        "invite_accountant", "access_deadlines", "set_access_deadline", "advisor_companies",
        "create_customer_share", "revoke_customer_share", "customer_share_list", "my_customer_shares", "shared_customer_timeline",
        "save_care_template", "set_care_template_active", "care_templates", "start_care_plan", "add_care_task",
        "finish_care_task", "reassign_care_task", "cancel_care_plan", "my_followup_queue", "customer_followups", "followup_metrics",
        "merge_candidates", "merge_customers", "unmerge_customer", "customer_merged_records",
        "create_customer_link", "create_counter_link", "preview_customer_link", "my_channel_accesses", "my_channel_shares", "revoke_customer_link", "customer_links", "customer_reports", "accept_customer_link",
        "my_channel_companies", "send_channel_report", "my_channel_reports", "my_channel_consents", "set_my_consent",
        "my_channel_events", "unlink_channel",
        "create_channel_entry", "channel_entries", "revoke_channel_entry", "preview_channel_entry", "request_channel_link",
        "my_channel_requests", "cancel_channel_request", "channel_requests", "channel_request_matches", "approve_channel_request",
        "reject_channel_request", "reply_channel", "channel_thread", "my_channel_thread", "mark_channel_read", "my_channel_unread",
        "channel_sentinel", "sentinel_policy", "set_sentinel_policy", "resolve_sentinel", "send_channel_checkin", "channel_checkins",
        "my_channel_checkins", "answer_channel_checkin", "announce_care_closure", "cancel_care_closure", "complete_care_closure",
        "customer_closures", "my_channel_closure", "due_care_closures", "channel_indicators", "channel_capacity", "set_company_sector", "set_company_booking_reminders", "retention_rules", "my_channel_basis", "my_channel_retention", "set_my_channel_basis", "set_company_privacy_contact", "request_my_data_right", "register_data_request", "data_requests_list", "resolve_data_request", "customer_data_export", "company_export_plan", "company_export_page", "company_export_check", "execute_erasure", "my_privacy_requests", "reiterate_my_data_request", "platform_open_incident", "platform_incident_add_tenant", "platform_send_incident_notice", "platform_close_incident", "platform_incidents", "platform_incident_tenants", "incident_notices_list", "acknowledge_incident_notice", "incident_notices_pending", "company_privacy", "run_adulthood", "set_customer_birth_date", "mark_legal_representation", "confirm_guardian_document", "end_guardianship", "customer_guardians_list", "adulthood_notices", "declare_guardian", "my_channel_guardianship", "channel_policy", "set_channel_policy", "channel_queue", "transfer_channel", "hold_channel", "set_channel_mute",
        "confirm_channel_guidance", "my_channel_sla",
        "register_attachment", "customer_attachments", "open_attachment", "remove_attachment", "schedule_field_visit", "field_visit_checkin",
        "field_visit_finish", "cancel_field_visit", "resolve_field_visit_followup", "customer_field_visits", "field_visits_pending",
        "my_field_visits", "answer_field_visit", "confirm_field_visit_guidance",
        "save_public_profile", "publish_public_profile", "set_public_services", "my_public_profile",
        "public_contact_inbox", "handle_public_contact", "public_contact_pending",
        "public_contact_matches", "convert_public_contact",
        "receivables_overview", "receivable_payments_list", "open_receivable", "receive_receivable", "reverse_receivable_payment", "cancel_receivable",
        "open_receivable_plan", "cancel_receivable_plan", "reschedule_receivable", "receivable_history", "receivables_report",
        "receivables_integrity",
        "create_wallet_instrument", "wallet_hold", "wallet_release", "wallet_consume", "wallet_reverse", "apply_wallet_to_receivable",
        "reverse_wallet_application", "cancel_wallet_instrument", "expire_wallet_instruments", "customer_wallet", "wallet_alerts", "wallet_integrity", "set_wallet_policy", "wallet_policies_list", "refund_wallet_instrument", "reverse_wallet_refund", "sell_wallet_instrument", "set_booking_services", "booking_services_of", "wallet_settlement",
        "register_provider_account", "disable_provider_account", "create_payment_attempt", "cancel_payment_attempt", "payment_attempts_list",
        "provider_accounts_list", "payments_reconciliation", "payments_simulator_gate", "customer_finance", "cash_report", "resolve_reconciliation_issue", "request_fiscal_document",
        "request_fiscal_cancellation", "fiscal_documents_list",
        "set_service_recipe", "service_recipes_list", "record_work_order_materials", "return_work_order_material", "work_order_costing",
        "extensible_entities_list", "field_definitions_list", "save_field_definition", "deactivate_field_definition",
        "activity_presets_list", "apply_activity_preset",
        "save_automation_rule", "set_automation_rule_enabled", "set_automation_task_status",
        "mark_automation_notification_read", "automation_dashboard",
        "upsert_supplier", "set_supplier_price", "set_stock_rule", "set_purchase_settings", "purchase_needs", "create_purchase_request", "add_purchase_quote", "compare_purchase_quotes", "create_purchase_order", "award_purchase_request", "cancel_purchase_request", "approve_purchase_order", "send_purchase_order", "close_purchase_order", "receive_purchase_order", "bill_purchase_receipt", "open_payable", "pay_payable", "reverse_payable_payment", "cancel_payable", "purchasing_overview", "payables_overview", "payables_report", "payables_integrity"]}
    assert callable_by("anon") == {"public.acceptance_view", "public.acceptance_accept", "public.acceptance_request_change", "public.acceptance_deposit", "public.acceptance_request_payment", "public.link_view", "public.link_pay", "public.link_message", "public.link_answer", "public.link_booking_slots", "public.link_booking_change", "public.link_booking_cancel", "public.public_profile", "public.request_public_contact", "public.public_booking_slots", "public.public_booking_status", "public.request_public_booking"}
    assert callable_by("authenticated") == helpers | rpcs
    assert callable_by("bortys_worker") == {f"public.worker_{n}" for n in
                                            ["claim_events", "consume_once", "complete_event", "fail_event", "claim_emails", "finish_email",
                                             "attachment_scan", "attachment_purge_queue", "attachment_purged", "payments_claim", "payments_created", "payments_checkout",
                                             "payments_failed", "payments_ingest", "payments_process", "payments_settlement", "payments_scan",
                                             "fiscal_claim", "fiscal_submitted", "fiscal_failed", "payments_account",
                                                 "outbox_claim", "outbox_report", "outbox_delivery"]}


def test_security_definer_functions_pin_search_path(db):
    rows = db.admin("""select p.oid::regprocedure::text from pg_proc p
        where p.pronamespace in ('public'::regnamespace, 'app'::regnamespace) and p.prosecdef
          and not coalesce(p.proconfig, '{}') @> array['search_path=""']""")
    assert rows == []


def test_every_reference_between_company_tables_carries_the_tenant(db):
    """Garantia estrutural: nenhuma chave estrangeira liga registros de empresas diferentes."""
    tables = set(tenant_tables(db))
    rows = db.admin("""select con.conname, f.relname, t.relname,
        (select array_agg(a.attname::text) from pg_attribute a where a.attrelid = con.conrelid and a.attnum = any(con.conkey)),
        (select array_agg(a.attname::text) from pg_attribute a where a.attrelid = con.confrelid and a.attnum = any(con.confkey))
        from pg_constraint con join pg_class f on f.oid = con.conrelid join pg_class t on t.oid = con.confrelid
        where con.contype = 'f' and f.relnamespace = 'public'::regnamespace""")
    bad = [r for r in rows if r[1] in tables and r[2] in tables and ("tenant_id" not in r[3] or "tenant_id" not in r[4])]
    assert bad == []


def test_other_company_reads_nothing(db, a, b):
    for table in tenant_tables(db):
        total = db.admin(f"select count(*) from public.{table} where tenant_id = %s", [a["tenant"]])[0][0]
        try:
            seen = db.one(b["owner"], f"select count(*) from public.{table} where tenant_id = %s", [a["tenant"]])
        except psycopg.errors.InsufficientPrivilege:
            continue
        assert seen == 0, table
        if table in BUSINESS:
            assert total > 0, f"cenário vazio para {table}"
            assert db.one(a["owner"], f"select count(*) from public.{table} where tenant_id = %s", [a["tenant"]]) == total
    assert db.run(b["owner"], "select id from public.tenants") == [(uuid.UUID(b["tenant"]),)]


def test_messages_need_the_conversation_permission_inside_the_same_company(db, a):
    # a cada empresa a sua: o isolamento entre empresas não basta, a leitura dentro da empresa também exige a permissão
    total = db.admin("select count(*) from public.messages where tenant_id = %s", [a["tenant"]])[0][0]
    assert total > 0
    blind, _, _ = db.member(a["tenant"], a["owner"], 971, ["customers.read"])
    reader, _, _ = db.member(a["tenant"], a["owner"], 972, ["conversations.read"])
    assert db.one(blind, "select count(*) from public.messages where tenant_id = %s", [a["tenant"]]) == 0
    assert db.one(reader, "select count(*) from public.messages where tenant_id = %s", [a["tenant"]]) == total


def test_request_without_identity_sees_nothing_and_writes_nothing(db, a):
    assert db.one(None, "select app.module_enabled(%s, 'crm')", [a["tenant"]]) is False
    for table in BUSINESS:
        assert db.one(None, f"select count(*) from public.{table}") == 0, table
    db.fails("42501", None, "insert into public.customers (tenant_id, name) values (%s, 'x')", [a["tenant"]])
    db.fails("42501", None, "select public.create_unit(%s, 'x')", [a["tenant"]])


def row_of(db, table, tenant):
    with db.connect() as conn:
        cur = conn.execute(f"select * from public.{table} where tenant_id = %s limit 1", [tenant])
        row = dict(zip([d.name for d in cur.description], cur.fetchone()))
    return {k: (Jsonb(v) if isinstance(v, dict) else v) for k, v in row.items() if k != "busy"}


INITIAL = {"customers": "active", "service_requests": "new", "quotes": "draft", "bookings": "confirmed",
           "work_orders": "open", "payment_references": "pending", "conversations": "open"}


@pytest.mark.parametrize("table", BUSINESS)
def test_other_company_cannot_insert(db, a, b, table):
    row = row_of(db, table, a["tenant"])
    row["id"] = uuid.uuid4()
    if table == "stock_items":
        row["on_hand"] = 0
    if table in INITIAL:
        row["status"] = INITIAL[table]
    cols = ", ".join(row) + (", busy" if table == "bookings" else "")
    marks = ", ".join(["%s"] * len(row)) + (", 'empty'" if table == "bookings" else "")
    db.fails("42501", b["owner"], f"insert into public.{table} ({cols}) values ({marks})", list(row.values()))


@pytest.mark.parametrize("table", BUSINESS)
def test_other_company_cannot_change_or_delete(db, a, b, table):
    before = db.admin(f"select md5(string_agg(t::text, ',' order by id)) from public.{table} t")
    for sql in (f"update public.{table} set tenant_id = tenant_id where tenant_id = %s",
                f"update public.{table} set tenant_id = %s",
                f"delete from public.{table} where tenant_id = %s"):
        target = b["tenant"] if sql.endswith("= %s") and "where" not in sql else a["tenant"]
        try:
            changed = db.run(b["owner"], sql, [target])
        except psycopg.Error as err:
            assert err.sqlstate in ("42501", "23514", "23503", "23505"), f"{table}: {err}"
        else:
            if "where" in sql:
                assert changed == 0, f"{table}: {sql}"
    assert db.admin(f"select md5(string_agg(t::text, ',' order by id)) from public.{table} t") == before


def test_cannot_move_own_rows_into_another_company(db, a, b):
    db.fails("23514", b["owner"], "update public.customers set tenant_id = %s where id = %s",
             [a["tenant"], b["customer"]])


def test_database_refuses_cross_company_links_even_without_rls(db, a, b):
    sql = """insert into public.service_requests (tenant_id, unit_id, customer_id, summary, legal_entity_id)
             values (%s, %s, %s, 'x', %s)"""
    entity = db.admin("select legal_entity_id from public.units where id = %s", [a["unit"]])[0][0]
    forged = [[a["tenant"], a["unit"], b["customer"], entity], [a["tenant"], b["unit"], a["customer"], entity]]
    # com o gatilho que deriva a empresa legal: sem origem válida, nada entra
    for params in forged:
        with pytest.raises(psycopg.errors.IntegrityError):
            db.admin(sql, params)
    # sem ele, as chaves estrangeiras sozinhas ainda recusam
    db.admin("alter table public.service_requests disable trigger user")
    for params in forged:
        db.admin_fails("23503", sql, params)


def test_triggers_do_not_reveal_other_company_records(db, a, b):
    """Gatilhos com privilégio elevado respondem igual para registro alheio e inexistente."""
    ghost = str(uuid.uuid4())
    attempts = {
        "line": """insert into public.quote_lines (tenant_id, unit_id, quote_id, description, quantity, unit_price_cents)
                   values (%(t)s, %(u)s, %(x)s, 'x', 1, 1)""",
        "order": """insert into public.work_orders (tenant_id, unit_id, customer_id, quote_id)
                    values (%(t)s, %(u)s, %(c)s, %(x)s)""",
        "ledger": """insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents, source_type,
                     source_id, reverses_id) values (%(t)s, %(u)s, 'out', 10000, 'probe', '1', %(x)s)""",
        "link": """insert into public.external_links (tenant_id, entity_type, entity_id, system, external_id,
                   direction, source_of_truth) values (%(t)s, 'customer', %(x)s, 'probe', '1', 'inbound', 'bortys')""",
    }
    real = {"line": a["quote"], "order": a["quote"], "ledger": a["ledger"], "link": a["customer"]}
    for name, sql in attempts.items():
        for tenant in (b, a):  # com a própria empresa e forjando a empresa alvo
            answers = []
            for target in (real[name], ghost):
                with pytest.raises(psycopg.Error) as err:
                    db.run(b["owner"], sql, {"t": tenant["tenant"], "u": tenant["unit"],
                                             "c": tenant["customer"], "x": target})
                answers.append((err.value.sqlstate, err.value.diag.message_primary))
            assert answers[0] == answers[1], f"{name}: {answers}"


def test_suspended_member_expired_member_and_suspended_company_lose_access(db, a):
    user, membership, _ = db.member(a["tenant"], a["owner"], 101, ["customers.read", "customers.write"])
    count = "select count(*) from public.customers"
    assert db.one(user, count) == 1
    assert db.one(user, "select count(*) from public.tenants") == 1
    db.run(a["owner"], "select public.set_membership_status(%s, %s, 'suspended')", [a["tenant"], membership])
    assert db.one(user, count) == 0
    db.run(a["owner"], "select public.set_membership_status(%s, %s, 'active')", [a["tenant"], membership])
    db.admin("""update public.memberships set valid_from = now() - interval '2 days',
                valid_until = now() - interval '1 day' where id = %s""", [membership])
    assert db.one(user, count) == 0
    assert db.one(user, "select count(*) from public.tenants") == 0
    db.platform("select public.platform_set_tenant_status(%s, 'suspended', 'inadimplência de teste')", [a["tenant"]])
    assert db.one(a["owner"], count) == 0
    assert db.one(a["owner"], "select count(*) from public.tenants") == 0
    db.fails("42501", a["owner"], "insert into public.customers (tenant_id, name) values (%s, 'x')", [a["tenant"]])


def test_membership_in_two_companies_keeps_contexts_apart(db, a, b):
    user, _, _ = db.member(a["tenant"], a["owner"], 102, ["customers.read", "customers.write"])
    db.member(b["tenant"], b["owner"], 102, ["catalog.read"])
    assert db.run(user, "select tenant_id::text from public.customers") == [(a["tenant"],)]
    db.fails("42501", user, "insert into public.customers (tenant_id, name) values (%s, 'x')", [b["tenant"]])
    insert(db, user, "customers", {"tenant_id": a["tenant"], "name": "ok"})


@pytest.mark.parametrize("call", [
    "select app.module_enabled(%(t)s, 'crm')",
    "select app.require_write(%(t)s, 'quotes.write', %(u)s)",
])
def test_a_role_granted_later_does_not_skip_the_identity_checks(db, a, call):
    """Papel que ganhe acesso no futuro é tratado como cliente: só a administração do banco é isenta."""
    params = {"t": a["tenant"], "u": a["unit"]}
    db.admin("create role bortys_futuro nologin")
    try:
        db.admin("grant usage on schema app to bortys_futuro")
        # com todas as funções liberadas, só a checagem de identidade pode barrar
        db.admin("grant execute on all functions in schema app to bortys_futuro")
        if "module_enabled" in call:
            assert db.one(None, call, params, role="bortys_futuro") is False
        else:
            assert "authentication required" in db.fails("42501", None, call, params, role="bortys_futuro")
        db.admin(call, params)  # a administração do banco continua isenta
    finally:
        db.admin("drop owned by bortys_futuro")
        db.admin("drop role bortys_futuro")


@pytest.mark.skipif(remote.ENABLED, reason="abre conexão direta com um papel recém-criado")
def test_a_direct_login_is_not_treated_as_database_administration(db, a):
    """Sem `set role`, vale o papel da conexão: um login novo não herda a isenção."""
    db.admin("create role bortys_futuro login")
    try:
        db.admin("grant usage on schema app to bortys_futuro")
        db.admin("grant execute on all functions in schema app to bortys_futuro")
        with psycopg.connect(host=os.environ["BORTYS_PGHOST"], port=os.environ["BORTYS_PGPORT"],
                             user="bortys_futuro", dbname=db.name, autocommit=True) as conn:
            assert conn.execute("select app.module_enabled(%s, 'crm')", [a["tenant"]]).fetchone() == (False,)
            with pytest.raises(psycopg.errors.InsufficientPrivilege, match="authentication required"):
                conn.execute("select app.require_write(%s, 'quotes.write', %s)", [a["tenant"], a["unit"]])
    finally:
        db.admin("drop owned by bortys_futuro")
        db.admin("drop role bortys_futuro")


def test_a_role_granted_later_cannot_change_a_state_without_identity(db, a):
    db.admin("create role bortys_futuro nologin bypassrls")
    try:
        db.admin("grant select, update on public.service_requests to bortys_futuro")
        status = db.admin("""select to_state from app.state_transitions
            where machine = 'service_requests' and from_state = 'new' limit 1""")
        db.admin("grant usage on schema app to bortys_futuro")
        db.admin("grant execute on all functions in schema app to bortys_futuro")
        assert "authentication required" in db.fails(
            "42501", None, "update public.service_requests set status = %s where id = %s",
            [status[0][0], a["request"]], role="bortys_futuro")
    finally:
        db.admin("drop owned by bortys_futuro")
        db.admin("drop role bortys_futuro")


def test_every_foreign_key_has_a_covering_index(db):
    """Sem índice, apagar ou juntar pela chave varre a tabela; chave nova precisa do índice dela."""
    rows = db.admin("""select c.conrelid::regclass::text, c.conname from pg_constraint c
        where c.contype = 'f' and c.connamespace = 'public'::regnamespace
          and not exists (select 1 from pg_index i where i.indrelid = c.conrelid and i.indpred is null
            and (i.indkey::int2[])[0:cardinality(c.conkey) - 1] @> c.conkey)
        order by 1, 2""")
    assert rows == []

