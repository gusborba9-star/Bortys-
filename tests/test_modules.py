"""Ciclo de vida e ativação de módulos pelo painel (Blueprint §44.4)."""
from conftest import release, uid


def new_customer(db, company, name="novo"):
    return db.run(company["owner"], "insert into public.customers (tenant_id, name) values (%s, %s)",
                  [company["tenant"], name])


def toggle(db, company, module, on, **kw):
    db.run(company["owner"], "select public.set_tenant_module(%s, %s, %s)", [company["tenant"], module, on], **kw)


def lifecycle(db, module, state):
    db.platform("select public.platform_set_module_lifecycle(%s, %s, 'motivo de teste')", [module, state])


def rollout(db, module, value, suspended=False):
    db.platform("select public.platform_set_module_rollout(%s, %s, 'motivo de teste')", [module, value])
    db.platform("select public.platform_suspend_module(%s, %s, 'motivo de teste')", [module, suspended])


def test_lifecycle_cannot_skip_steps_and_unreleased_cannot_be_activated(db, a):
    db.admin("insert into public.modules (key, name) values ('lab', 'Laboratório')")
    db.platform("select public.platform_set_entitlement(%s, 'lab', null, 'motivo de teste')", [a["tenant"]])
    states = ["designed", "implemented", "tested", "security_reviewed", "homologated"]
    for index, state in enumerate(states):
        if index:
            lifecycle(db, "lab", state)
        for skipped in (states + ["released"])[index + 2:]:
            db.fails("23514", uid(1), "select public.platform_set_module_lifecycle('lab', %s, 'pulo indevido')",
                     [skipped], aal="aal2")
        # o que a Bortys não oferece responde como o que não existe
        db.fails("22023", a["owner"], "select public.set_tenant_module(%s, 'lab', true)", [a["tenant"]])
        db.fails("23514", uid(1), "select public.platform_set_module_rollout('lab', 'general', 'cedo demais')",
                 aal="aal2")
    lifecycle(db, "lab", "released")
    db.fails("22023", a["owner"], "select public.set_tenant_module(%s, 'lab', true)", [a["tenant"]])
    rollout(db, "lab", "general")
    toggle(db, a, "lab", True)


def test_allowlist_limits_pilot_release(db, a, b):
    db.admin("insert into public.modules (key, name) values ('pilot', 'Piloto')")
    release(db, "pilot", "allowlist")
    for company in (a, b):
        db.platform("select public.platform_set_entitlement(%s, 'pilot', null, 'motivo de teste')", [company["tenant"]])
    db.platform("select public.platform_allow_module(%s, 'pilot', true, 'motivo de teste')", [a["tenant"]])
    toggle(db, a, "pilot", True)
    db.fails("22023", b["owner"], "select public.set_tenant_module(%s, 'pilot', true)", [b["tenant"]])
    assert db.one(b["owner"], "select count(*) from public.modules where key = 'pilot'") == 0
    assert db.one(a["owner"], "select count(*) from public.modules where key = 'pilot'") == 1


def test_activation_requires_entitlement(db, a):
    db.admin("insert into public.modules (key, name) values ('extra', 'Extra')")
    release(db, "extra")
    db.fails("23514", a["owner"], "select public.set_tenant_module(%s, 'extra', true)", [a["tenant"]])
    assert db.admin("select count(*) from public.tenant_modules where module_key = 'extra'")[0][0] == 0


def test_unreleased_modules_are_not_advertised(db, a):
    db.admin("insert into public.modules (key, name) values ('secreto', 'Em estudo')")
    assert db.one(a["owner"], "select count(*) from public.modules where key = 'secreto'") == 0


def test_disabling_blocks_writes_keeps_history_and_reenabling_restores(db, a):
    for module in ["sales", "scheduling", "service", "inventory"]:
        toggle(db, a, module, False)
    toggle(db, a, "crm", False)
    db.fails("42501", a["owner"], "insert into public.customers (tenant_id, name) values (%s, 'x')", [a["tenant"]])
    # a RLS filtra a linha: nada é alterado (a API deve tratar zero linhas como recusa)
    assert db.run(a["owner"], "update public.customers set name = 'y' where id = %s", [a["customer"]]) == 0
    assert db.one(a["owner"], "select count(*) from public.customers") == 1
    toggle(db, a, "crm", True)
    assert new_customer(db, a) == 1
    assert db.one(a["owner"], "select count(*) from public.customers") == 2


def test_update_is_blocked_while_disabled(db, a):
    toggle(db, a, "finance", False)
    assert db.run(a["owner"], "update public.payment_references set status = 'confirmed' where id = %s",
                  [a["payment"]]) == 0
    assert db.admin("select status from public.payment_references where id = %s", [a["payment"]])[0][0] == "pending"


def test_dependencies_are_enforced_both_ways(db, a):
    db.fails("23514", a["owner"], "select public.set_tenant_module(%s, 'crm', false)", [a["tenant"]])
    for module in ["sales", "scheduling", "service", "inventory", "crm"]:
        toggle(db, a, module, False)
    db.fails("23514", a["owner"], "select public.set_tenant_module(%s, 'sales', true)", [a["tenant"]])


def test_circular_dependency_is_refused(db):
    db.admin_fails("23514", "insert into public.module_dependencies values ('crm', 'sales')")


def test_suspension_expiry_and_regression_stop_dependents_without_touching_others(db, a, b):
    def blocked(company):
        db.fails("42501", company["owner"], """insert into public.service_requests (tenant_id, unit_id, customer_id,
                 summary) values (%s, %s, %s, 'x')""", [company["tenant"], company["unit"], company["customer"]])

    def independent_module_works(n):
        db.run(a["owner"], """insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents,
               source_type, source_id) values (%s, %s, 'in', 1, 'chk', %s)""", [a["tenant"], a["unit"], str(n)])

    rollout(db, "crm", "general", suspended=True)
    blocked(a)
    blocked(b)
    independent_module_works(1)
    rollout(db, "crm", "general")
    db.platform("select public.platform_set_entitlement(%s, 'crm', now() - interval '1 minute', 'motivo de teste')", [a["tenant"]])
    blocked(a)
    independent_module_works(2)
    db.platform("select public.platform_set_entitlement(%s, 'crm', null, 'motivo de teste')", [a["tenant"]])
    lifecycle(db, "crm", "tested")
    blocked(b)
    assert db.one(b["owner"], "select count(*) from public.service_requests") == 1


def test_only_authorized_people_toggle_modules(db, a, b):
    db.fails("42501", b["owner"], "select public.set_tenant_module(%s, 'connect', false)", [a["tenant"]])
    db.fails("42501", uid(1), "select public.set_tenant_module(%s, 'connect', false)", [a["tenant"]], aal="aal1")
    # a equipe da Bortys age pela função própria, com motivo
    db.fails("42501", uid(1), "select public.set_tenant_module(%s, 'connect', false)", [a["tenant"]], aal="aal2")
    db.platform("select public.platform_set_tenant_module(%s, 'connect', false, 'pedido do cliente')", [a["tenant"]])
    manager, _, _ = db.member(a["tenant"], a["owner"], 160, ["modules.manage"])
    db.run(manager, "select public.set_tenant_module(%s, 'connect', true)", [a["tenant"]])


def test_every_change_is_audited_with_actor(db, a):
    toggle(db, a, "connect", False)
    rows = db.admin("""select actor_user_id::text, after ->> 'enabled' from public.audit_events
        where tenant_id = %s and entity_type = 'tenant_modules' order by id desc limit 1""", [a["tenant"]])
    assert rows == [(a["owner"], "false")]
