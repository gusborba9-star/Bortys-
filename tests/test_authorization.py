"""Escopo por unidade, separação de funções e tentativas de elevar privilégio."""
import threading

import psycopg

from conftest import OWNER_A, PLATFORM, SUPPORT, insert, uid


def booking_sql():
    return """insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at, status)
              values (%s, %s, %s, %s, %s, %s, 'confirmed')"""


def test_unit_scoped_role_stays_in_its_unit(db, a):
    t = a["tenant"]
    resource2 = insert(db, a["owner"], "resources", {"tenant_id": t, "unit_id": a["unit2"], "name": "Sala 2"})
    user, _, _ = db.member(t, a["owner"], 110, ["schedule.read", "schedule.write"], unit=a["unit2"])
    db.run(user, booking_sql(), [t, a["unit2"], resource2, a["customer"], "2031-02-01 10:00+00", "2031-02-01 11:00+00"])
    db.fails("42501", user, booking_sql(),
             [t, a["unit"], a["resource"], a["customer"], "2031-02-02 10:00+00", "2031-02-02 11:00+00"])
    assert db.run(user, "select distinct unit_id::text from public.bookings") == [(a["unit2"],)]
    assert db.run(user, "update public.bookings set status = 'cancelled' where id = %s", [a["booking"]]) == 0
    # recurso de outra unidade não pode ser usado, mesmo informando a própria unidade
    db.fails("23503", user, booking_sql(),
             [t, a["unit2"], a["resource"], a["customer"], "2031-02-03 10:00+00", "2031-02-03 11:00+00"])


def test_unit_scoped_role_cannot_manage_external_links_of_the_company(db, a):
    user, _, _ = db.member(a["tenant"], a["owner"], 111, ["integrations.read", "integrations.write"], unit=a["unit2"])
    assert db.one(user, "select count(*) from public.external_links") == 0
    db.fails("42501", user, """insert into public.external_links (tenant_id, entity_type, entity_id, system,
             external_id, direction, source_of_truth) values (%s, 'ledger_entry', %s, 'x1', '1', 'inbound', 'bortys')""",
             [a["tenant"], a["ledger"]])


def send_quote(db, a):
    db.run(a["owner"], "update public.quotes set status = 'sent', valid_until = now() + interval '7 days' where id = %s",
           [a["quote"]])


def test_approval_is_separate_from_editing(db, a):
    send_quote(db, a)
    writer, _, _ = db.member(a["tenant"], a["owner"], 120, ["quotes.read", "quotes.write"])
    approver, _, _ = db.member(a["tenant"], a["owner"], 121, ["quotes.read", "quotes.approve"])
    db.fails("42501", writer, "update public.quotes set status = 'approved' where id = %s", [a["quote"]])
    db.fails("42501", approver, "update public.quotes set status = 'cancelled' where id = %s", [a["quote"]])
    db.fails("42501", approver, """insert into public.quotes (tenant_id, unit_id, customer_id)
             values (%s, %s, %s)""", [a["tenant"], a["unit"], a["customer"]])
    db.fails("23514", approver, "update public.quotes set valid_until = now() + interval '1 year' where id = %s",
             [a["quote"]])
    assert db.run(approver, "update public.quotes set status = 'approved' where id = %s", [a["quote"]]) == 1


def test_approver_cannot_edit_a_draft(db, a):
    approver, _, _ = db.member(a["tenant"], a["owner"], 122, ["quotes.read", "quotes.approve"])
    db.fails("42501", approver, "update public.quotes set valid_until = now() + interval '1 day' where id = %s",
             [a["quote"]])


def test_refund_permission_only_changes_payment_status(db, a):
    refunder, _, _ = db.member(a["tenant"], a["owner"], 123, ["finance.read", "finance.reverse"])
    db.run(a["owner"], "update public.payment_references set status = 'confirmed' where id = %s", [a["payment"]])
    db.fails("42501", refunder, "update public.payment_references set external_id = 'outro' where id = %s", [a["payment"]])
    db.fails("42501", refunder, """insert into public.payment_references (tenant_id, unit_id, provider, external_id)
             values (%s, %s, 'manual', 'z')""", [a["tenant"], a["unit"]])
    assert db.run(refunder, "update public.payment_references set status = 'refunded' where id = %s", [a["payment"]]) == 1


def owner_ids(db, tenant):
    role = db.admin("select id from public.roles where tenant_id = %s and is_owner", [tenant])[0][0]
    membership = db.admin("select id from public.memberships where tenant_id = %s and user_id = %s",
                          [tenant, OWNER_A])[0][0]
    assignment = db.admin("select id from public.role_assignments where tenant_id = %s and role_id = %s",
                          [tenant, role])[0][0]
    return role, membership, assignment


def test_access_manager_cannot_escalate(db, a):
    t = a["tenant"]
    manager, own_membership, own_role = db.member(t, a["owner"], 130, ["access.manage", "customers.read"])
    owner_role, owner_membership, owner_assignment = owner_ids(db, t)
    _, _, higher_role = db.member(t, a["owner"], 131, ["finance.read", "finance.write"])
    higher_membership = db.admin("select id from public.memberships where tenant_id = %s and user_id = %s",
                                 [t, uid(131)])[0][0]
    attempts = [
        ("select public.assign_role(%s, %s, %s, null)", [t, own_membership, owner_role]),
        ("select public.assign_role(%s, %s, %s, null)", [t, own_membership, higher_role]),
        ("select public.save_role(%s, 'r130', 'x', %s)", [t, ["access.manage", "customers.read", "finance.write"]]),
        ("select public.save_role(%s, 'novo', 'x', %s)", [t, ["finance.write"]]),
        ("select public.save_role(%s, 'owner', 'x', %s)", [t, []]),
        ("select public.save_role(%s, 'r131', 'x', %s)", [t, []]),
        ("select public.set_membership_status(%s, %s, 'suspended')", [t, owner_membership]),
        ("select public.set_membership_status(%s, %s, 'revoked')", [t, higher_membership]),
        ("select public.unassign_role(%s, %s)", [t, owner_assignment]),
        ("select public.set_tenant_module(%s, 'crm', false)", [t]),
        ("select public.create_unit(%s, 'x')", [t]),
    ]
    for sql, params in attempts:
        db.fails("42501", manager, sql, params)
    # o que está dentro do próprio alcance continua possível
    new = db.one(manager, "select public.save_role(%s, 'leitor', 'Leitor', %s)", [t, ["customers.read"]])
    db.run(manager, "select public.assign_role(%s, %s, %s, null)", [t, own_membership, new])


def test_unit_scoped_access_manager_has_no_company_administration(db, a):
    user, _, _ = db.member(a["tenant"], a["owner"], 132, ["access.manage"], unit=a["unit"])
    db.fails("42501", user, "select public.invite_member(%s, %s)", [a["tenant"], uid(999)])


def test_member_without_permission_cannot_administer(db, a):
    user, membership, role = db.member(a["tenant"], a["owner"], 133, ["customers.read"])
    db.fails("42501", user, "select public.invite_member(%s, %s)", [a["tenant"], uid(998)])
    db.fails("42501", user, "select public.assign_role(%s, %s, %s, null)", [a["tenant"], membership, role])
    assert db.one(user, "select count(*) from public.memberships") == 1
    assert db.one(user, "select count(*) from public.audit_events") == 0


def test_direct_writes_to_control_tables_are_denied(db, a):
    for sql in ["insert into public.memberships (tenant_id, user_id, status) values (%s, gen_random_uuid(), 'active')",
                "update public.roles set is_owner = true where tenant_id = %s",
                "update public.tenants set status = 'active' where id = %s",
                "delete from public.role_assignments where tenant_id = %s",
                "insert into public.tenant_entitlements (tenant_id, module_key) values (%s, 'crm')",
                "update public.tenant_modules set enabled = true where tenant_id = %s",
                "update public.modules set lifecycle = 'released' where %s::text is not null",
                "insert into public.outbox_events (tenant_id, event_type, version, source, aggregate_type, aggregate_id,"
                " aggregate_seq, payload) values (%s, 'a.b', 1, 'x', 'x', gen_random_uuid(), 1, '{}')",
                "insert into public.audit_events (tenant_id, actor_type, action, entity_type) "
                "values (%s, 'system', 'x', 'x')"]:
        db.fails("42501", a["owner"], sql, [a["tenant"]])
    db.fails("42501", a["owner"], "select * from public.platform_staff")
    db.fails("42501", a["owner"], "select app.audit(null, 'x', 'x', 'x')")
    db.fails("42501", a["owner"], "select app.emit_event(%s, 'a.b', 'x', gen_random_uuid(), '{}')", [a["tenant"]])


def test_invitation_flow_cannot_be_shortcut(db, a, b):
    t = a["tenant"]
    user = uid(140)
    membership = db.one(a["owner"], "select public.invite_member(%s, %s)", [t, user])
    role = db.one(a["owner"], "select public.save_role(%s, 'ler', 'Ler', %s)", [t, ["customers.read"]])
    db.run(a["owner"], "select public.assign_role(%s, %s, %s, null)", [t, membership, role])
    assert db.one(user, "select count(*) from public.customers") == 0
    db.fails("42501", b["owner"], "select public.accept_invitation(%s)", [t])
    for status in ("active", "suspended"):
        db.fails("22023", a["owner"], "select public.set_membership_status(%s, %s, %s)", [t, membership, status])
    db.run(user, "select public.accept_invitation(%s)", [t])
    assert db.one(user, "select count(*) from public.customers") == 1


def test_reinvitation_does_not_restore_old_privileges(db, a):
    t = a["tenant"]
    user, membership, _ = db.member(t, a["owner"], 141, ["customers.read", "finance.read"])
    db.run(a["owner"], "select public.set_membership_status(%s, %s, 'revoked')", [t, membership])
    db.fails("22023", a["owner"], "select public.set_membership_status(%s, %s, 'active')", [t, membership])
    db.run(a["owner"], "select public.invite_member(%s, %s)", [t, user])
    db.run(user, "select public.accept_invitation(%s)", [t])
    assert db.one(user, "select count(*) from public.ledger_entries") == 0
    assert db.admin("select count(*) from public.role_assignments where membership_id = %s", [membership])[0][0] == 0


def test_last_owner_cannot_be_removed(db, a):
    t = a["tenant"]
    _, membership, assignment = owner_ids(db, t)
    # a própria pessoa nem chega à regra do último proprietário: ninguém altera o próprio acesso
    for status in ("suspended", "revoked"):
        db.fails("42501", a["owner"], f"select public.set_membership_status(%s, %s, '{status}')", [t, membership])
    db.fails("23514", a["owner"], "select public.unassign_role(%s, %s)", [t, assignment])


def test_two_owners_removing_each_other_leave_exactly_one(db, a):
    t = a["tenant"]
    role, first, _ = owner_ids(db, t)
    for attempt in range(8):
        other = uid(150 + attempt)
        second = db.one(a["owner"], "select public.invite_member(%s, %s)", [t, other])
        db.run(other, "select public.accept_invitation(%s)", [t])
        db.run(a["owner"], "select public.assign_role(%s, %s, %s, null)", [t, second, role])
        barrier, results = threading.Barrier(2), []

        def remove(actor, target):
            barrier.wait()
            try:
                db.run(actor, "select public.set_membership_status(%s, %s, 'suspended')", [t, target])
                results.append("ok")
            except psycopg.Error as err:
                results.append(err.sqlstate)

        threads = [threading.Thread(target=remove, args=(a["owner"], second)),
                   threading.Thread(target=remove, args=(other, first))]
        [x.start() for x in threads]
        [x.join() for x in threads]
        assert results.count("ok") == 1, results
        assert db.admin("""select count(*) from public.memberships m
            join public.role_assignments r on r.membership_id = m.id and r.role_id = %s
            where m.status = 'active'""", [role])[0][0] == 1
        # restaura o proprietário original e retira o segundo para a próxima rodada
        db.admin("update public.memberships set status = 'active' where id = %s", [first])
        db.admin("delete from public.role_assignments where membership_id = %s", [second])


def test_platform_operations_require_staff_role_and_mfa(db, a):
    sql = "select public.platform_set_tenant_status(%s, 'suspended', 'tentativa indevida')"
    for user, aal in [(a["owner"], "aal2"), (PLATFORM, "aal1"), (SUPPORT, "aal2"), (None, "aal2")]:
        db.fails("42501", user, sql, [a["tenant"]], aal=aal)
    for call in ["select public.platform_provision_tenant('x', 'x', gen_random_uuid(), 100, 100, 100)",
                 "select public.platform_set_limits(gen_random_uuid(), 100, 100, 100, 'ataque')",
                 "select public.platform_usage(gen_random_uuid(), now() - interval '1 day', now())",
                 "select public.platform_shared_tax_roots()",
                 "select public.platform_schedule_reduction(gen_random_uuid(), 1, 1, 1, now() + interval '1 day', 'ataque')",
                 "select public.platform_apply_reduction(gen_random_uuid())",
                 "select public.platform_cancel_reduction(gen_random_uuid(), 'ataque')",
                 "select public.platform_close_unit(gen_random_uuid(), gen_random_uuid(), 'ataque')",
                 "select public.platform_extend_unit_closing(gen_random_uuid(), gen_random_uuid(), now() + interval '1 day', 'ataque')",
                 "select public.platform_release_unit_slot(gen_random_uuid(), gen_random_uuid(), 'ataque')",
                 "select public.platform_set_entity_kind(gen_random_uuid(), gen_random_uuid(), 'company', null, 'ataque')",
                 "select public.platform_correct_unit_tax_id(gen_random_uuid(), gen_random_uuid(), null, 'ataque')",
                 "select public.platform_correct_tax_root(gen_random_uuid(), gen_random_uuid(), '11111111', '{}', 'ataque')",
                 "select public.platform_set_module_lifecycle('crm', 'designed', 'ataque')",
                 "select public.platform_set_module_rollout('crm', 'none', 'ataque')",
                 "select public.platform_suspend_module('crm', true, 'ataque')",
                 "select public.platform_allow_module(gen_random_uuid(), 'crm', true, 'ataque')",
                 "select public.platform_set_entitlement(gen_random_uuid(), 'crm', null, 'ataque')",
                 "select public.platform_set_tenant_module(gen_random_uuid(), 'crm', false, 'ataque')",
                 "select public.platform_modules()",
                 "select public.platform_tenants()",
                 "select public.platform_tenant_modules(gen_random_uuid())",
                 "select public.platform_replay_event(gen_random_uuid(), 'ataque')"]:
        db.fails("42501", a["owner"], call, aal="aal2")
    db.admin("update public.platform_staff set active = false where user_id = %s", [PLATFORM])
    db.fails("42501", PLATFORM, sql, [a["tenant"]], aal="aal2")


def test_platform_staff_has_no_implicit_access_to_company_data(db, a):
    for table in ["customers", "ledger_entries", "messages", "audit_events", "memberships", "tenants"]:
        assert db.one(PLATFORM, f"select count(*) from public.{table}", aal="aal2") == 0, table


def test_nobody_changes_their_own_access(db, a):
    """Um gestor com `access.manage` não se tranca para fora, e o proprietário também não: outra pessoa decide."""
    t = a["tenant"]
    manager, membership, _ = db.member(t, a["owner"], 330, ["access.manage"])
    for status in ("suspended", "revoked", "active"):
        db.fails("42501", manager, "select public.set_membership_status(%s, %s, %s)", [t, membership, status])
    assert db.admin("select status from public.memberships where id = %s", [membership])[0][0] == "active"
    # outra pessoa com o mesmo poder continua podendo suspender e reativar
    other, _, _ = db.member(t, a["owner"], 331, ["access.manage"])
    db.run(other, "select public.set_membership_status(%s, %s, 'suspended')", [t, membership])
    db.run(a["owner"], "select public.set_membership_status(%s, %s, 'active')", [t, membership])
    assert db.admin("select status from public.memberships where id = %s", [membership])[0][0] == "active"
