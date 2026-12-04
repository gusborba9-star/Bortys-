"""Quem enxerga cada cliente numa empresa em que a relação é entre cliente e profissional (a clínica)."""
import uuid

import pytest

from conftest import NEW_UNIT, cnpj, insert, uid

CLINIC_OWNER = uid(700001)
DOC1, DOC2, STAFF = uid(700011), uid(700012), uid(700013)
STRANGER = uid(700020)
WORK = ["customers.read", "customers.write", "conversations.read", "conversations.write",
        "requests.read", "requests.write", "quotes.read", "quotes.write"]
_slug = iter(range(1, 1000))


def provision(db, mode):
    n = next(_slug)
    owner = uid(700100 + n)
    root = f"{77100000 + n}"
    tenant = str(db.platform("select public.platform_provision_tenant(%s, %s, %s, 10, 60, 3, 'company', %s)",
                             [f"Clínica {n}", f"clinica-{n}", owner, root])[0][0])
    if mode != "shared":
        db.platform("select public.platform_set_customer_visibility(%s, %s, 'teste de visibilidade')", [tenant, mode])
    for module in ("crm", "sales"):
        db.platform("select public.platform_set_entitlement(%s, %s, null, 'teste')", [tenant, module])
        db.run(owner, "select public.set_tenant_module(%s, %s, true)", [tenant, module])
    unit = str(db.one(owner, NEW_UNIT, [tenant, "Consultório", None, cnpj(root, "0001")]))
    # as empresas de teste são da área da saúde (base: tutela da saúde); o padrão `other` é testado à parte
    db.admin("update public.tenants set care_sector = 'health' where id = %s", [tenant])
    return tenant, owner, unit


def doctor(db, tenant, owner, n):
    user, membership, _ = db.member(tenant, owner, 700200 + n, WORK, role_key=f"medico{n}")
    return user, membership


@pytest.fixture
def clinic(db):
    tenant, owner, unit = provision(db, "by_professional")
    d1, m1 = doctor(db, tenant, owner, next(_slug))
    d2, m2 = doctor(db, tenant, owner, next(_slug))
    return {"tenant": tenant, "owner": owner, "unit": unit, "d1": d1, "m1": m1, "d2": d2, "m2": m2}


def patient(db, c, who="d1", name="Paciente"):
    """Em empresa de carteira o cadastro informa o identificador e não pede a linha de volta."""
    customer = str(uuid.uuid4())
    db.run(c[who], "insert into public.customers (tenant_id, id, name) values (%s, %s, %s)", [c["tenant"], customer, name])
    return customer


def count(db, user, table, where="true", params=None):
    return db.one(user, f"select count(*) from public.{table} where {where}", params)


def test_the_professional_who_registers_a_customer_is_the_only_one_who_sees_it(db, clinic):
    c = clinic
    customer = patient(db, c)
    assert count(db, c["d1"], "customers", "id = %s", [customer]) == 1
    for other in (c["d2"], c["owner"]):
        assert count(db, other, "customers") == 0
        assert db.run(other, "update public.customers set name = 'x' where id = %s", [customer]) == 0
    assert db.admin("select name from public.customers where id = %s", [customer])[0][0] == "Paciente"


def test_what_hangs_from_a_customer_is_hidden_the_same_way(db, clinic):
    c = clinic
    customer = patient(db, c)
    base = {"tenant_id": c["tenant"]}
    unit = {**base, "unit_id": c["unit"]}
    insert(db, c["d1"], "customer_assets", {**base, "customer_id": customer, "kind": "pet", "label": "Rex"})
    insert(db, c["d1"], "consent_records", {**base, "customer_id": customer, "purpose": "marketing",
                                           "channel": "email", "version": "1", "granted": True, "origin": "balcao"})
    request = insert(db, c["d1"], "service_requests", {**unit, "customer_id": customer, "summary": "Consulta"})
    quote = insert(db, c["d1"], "quotes", {**unit, "customer_id": customer, "request_id": request})
    insert(db, c["d1"], "quote_lines", {**unit, "quote_id": quote, "description": "Consulta",
                                       "quantity": 1, "unit_price_cents": 1000})
    conversation = insert(db, c["d1"], "conversations", {**unit, "customer_id": customer, "channel": "phone"})
    insert(db, c["d1"], "messages", {**unit, "conversation_id": conversation, "direction": "inbound", "body": "dor"})
    tables = ["customer_assets", "consent_records", "service_requests", "quotes", "quote_lines", "conversations",
              "messages", "customer_relationships"]
    for table in tables:
        assert count(db, c["d1"], table) == 1, table
        for other in (c["d2"], c["owner"]):
            assert count(db, other, table) == 0, (table, other)
    # quem não é responsável também não inclui nada para esse cliente
    db.fails("42501", c["d2"], "insert into public.customer_assets (tenant_id, customer_id, kind, label) "
             "values (%s, %s, 'pet', 'intruso')", [c["tenant"], customer])
    db.fails("42501", c["owner"], "insert into public.consent_records (tenant_id, customer_id, purpose, channel, "
             "version, granted, origin) values (%s, %s, 'x', 'email', '1', true, 'y')", [c["tenant"], customer])


def test_only_a_responsible_professional_brings_in_another(db, clinic):
    c = clinic
    customer = patient(db, c)
    add = "select public.add_customer_professional(%s, %s, %s)"
    db.fails("42501", c["owner"], add, [c["tenant"], customer, c["m2"]])
    db.fails("42501", c["d2"], add, [c["tenant"], customer, c["m2"]])
    assert count(db, c["d2"], "customers") == 0
    db.run(c["d1"], add, [c["tenant"], customer, c["m2"]])
    assert count(db, c["d2"], "customers") == 1
    # outra pessoa qualquer da empresa, sem permissão para trabalhar com clientes, não pode ser incluída
    nobody, nobody_member, _ = db.member(c["tenant"], c["owner"], 700301, ["audit.read"], role_key="auditoria")
    db.fails("22023", c["d1"], add, [c["tenant"], customer, nobody_member])
    assert count(db, nobody, "customers") == 0


def test_a_customer_keeps_at_least_one_professional(db, clinic):
    c = clinic
    customer = patient(db, c)
    remove = "select public.remove_customer_professional(%s, %s, %s)"
    db.fails("23514", c["d1"], remove, [c["tenant"], customer, c["m1"]])
    db.run(c["d1"], "select public.add_customer_professional(%s, %s, %s)", [c["tenant"], customer, c["m2"]])
    db.run(c["d1"], remove, [c["tenant"], customer, c["m1"]])
    assert count(db, c["d1"], "customers") == 0
    assert count(db, c["d2"], "customers") == 1
    db.fails("42501", c["d1"], remove, [c["tenant"], customer, c["m2"]])
    db.fails("42501", c["owner"], remove, [c["tenant"], customer, c["m2"]])


def test_the_owner_sees_how_many_customers_each_professional_has_and_nothing_else(db, clinic):
    c = clinic
    patient(db, c, "d1", "A")
    patient(db, c, "d1", "B")
    patient(db, c, "d2", "C")
    rows = db.run(c["owner"], "select membership_id::text, customers from public.carteira_overview(%s)", [c["tenant"]])
    assert dict(rows) == {str(c["m1"]): 2, str(c["m2"]): 1}
    db.fails("42501", c["d1"], "select * from public.carteira_overview(%s)", [c["tenant"]])
    manager, _, _ = db.member(c["tenant"], c["owner"], 700302, ["customers.overview"], role_key="indicadores")
    assert len(db.run(manager, "select * from public.carteira_overview(%s)", [c["tenant"]])) == 2
    assert count(db, manager, "customers") == 0
    assert count(db, manager, "customer_relationships") == 0


def test_only_the_bortys_team_chooses_the_mode_and_only_before_there_are_customers(db, clinic):
    c = clinic
    mode = "select public.platform_set_customer_visibility(%s, %s, %s)"
    db.fails("42501", c["owner"], mode, [c["tenant"], "shared", "tentativa da empresa"])
    tenant, owner, _ = provision(db, "shared")
    db.fails("22023", uid(1), mode, [tenant, "shared", "x"], aal="aal2")
    db.fails("22023", uid(1), mode, [tenant, "todos", "motivo válido"], aal="aal2")
    db.fails("42501", uid(1), mode, [tenant, "by_professional", "motivo válido"], aal="aal1")
    db.platform(mode, [tenant, "by_professional", "motivo válido"])
    db.platform(mode, [tenant, "shared", "motivo válido"])
    insert(db, owner, "customers", {"tenant_id": tenant, "name": "Já existe"})
    db.fails("55000", uid(1), mode, [tenant, "by_professional", "motivo válido"], aal="aal2")
    # em modo normal não há carteira para administrar
    _, member, _ = db.member(tenant, owner, 700303, ["customers.read"], role_key="leitura")
    db.fails("22023", owner, "select public.add_customer_professional(%s, %s, %s)",
             [tenant, db.admin("select id from public.customers where tenant_id = %s", [tenant])[0][0], member])


def test_a_shared_company_behaves_as_before(db):
    tenant, owner, _ = provision(db, "shared")
    reader, _, _ = db.member(tenant, owner, 700304, ["customers.read"], role_key="leitura")
    customer = insert(db, owner, "customers", {"tenant_id": tenant, "name": "Cliente da loja"})
    assert count(db, reader, "customers", "id = %s", [customer]) == 1
    assert count(db, owner, "customer_relationships") == 0


def test_another_company_is_not_touched(db, clinic, b):
    patient(db, clinic)
    assert count(db, b["owner"], "customers") == db.admin(
        "select count(*) from public.customers where tenant_id = %s", [b["tenant"]])[0][0]
    other = str(db.admin("select id from public.customers where tenant_id = %s limit 1", [b["tenant"]])[0][0])
    db.fails("42501", b["owner"], "select public.add_customer_professional(%s, %s, %s)",
             [clinic["tenant"], other, clinic["m1"]])


def test_a_suspended_professional_loses_the_portfolio_until_returning(db, clinic):
    c = clinic
    customer = patient(db, c)
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'suspended')", [c["tenant"], c["m1"]])
    assert count(db, c["d1"], "customers") == 0
    # suspensa não é desligada: o cliente continua sendo dela e não passa para a guarda
    assert count(db, c["owner"], "customers") == 0
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'active')", [c["tenant"], c["m1"]])
    assert count(db, c["d1"], "customers", "id = %s", [customer]) == 1


def test_asking_for_the_new_row_back_is_refused_and_leaves_nothing(db, clinic):
    c = clinic
    db.fails("42501", c["d1"], "insert into public.customers (tenant_id, name) values (%s, 'x') returning id",
             [c["tenant"]])
    assert db.admin("select count(*) from public.customers where tenant_id = %s", [c["tenant"]])[0][0] == 0


def test_repeating_someone_elses_identifier_does_not_make_you_responsible(db, clinic):
    c = clinic
    customer = patient(db, c, "d1")
    db.run(c["d2"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'meu') "
           "on conflict do nothing", [c["tenant"], customer])
    assert count(db, c["d2"], "customers") == 0
    assert db.admin("select count(*) from public.customer_relationships where customer_id = %s", [customer])[0][0] == 1


def test_when_the_professional_leaves_the_customer_stays_with_the_company(db, clinic):
    c = clinic
    customer = patient(db, c, "d1", "Paciente antigo")
    base = {"tenant_id": c["tenant"]}
    insert(db, c["d1"], "customer_assets", {**base, "customer_id": customer, "kind": "pet", "label": "Histórico"})
    handover = "select public.assign_orphan_customer(%s, %s, %s, %s)"
    # enquanto o profissional está na empresa, a proprietária não vê nem assume
    assert count(db, c["owner"], "customers") == 0
    db.fails("22023", c["owner"], handover, [c["tenant"], customer, c["m2"], "profissional ainda ativo"])
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'revoked')", [c["tenant"], c["m1"]])
    # sem responsável vigente, a guarda enxerga tudo do cliente: nada se perde
    assert count(db, c["owner"], "customers", "id = %s", [customer]) == 1
    assert count(db, c["owner"], "customer_assets") == 1
    assert count(db, c["d2"], "customers") == 0
    assert db.admin("select count(*) from public.customer_relationships where customer_id = %s", [customer])[0][0] == 1
    db.fails("42501", c["d2"], handover, [c["tenant"], customer, c["m2"], "tentativa sem guarda"])
    db.fails("22023", c["owner"], handover, [c["tenant"], customer, c["m2"], "x"])
    db.fails("22023", c["owner"], handover, [c["tenant"], customer, c["m1"], "para quem saiu da empresa"])
    db.run(c["owner"], handover, [c["tenant"], customer, c["m2"], "continuidade do atendimento"])
    assert count(db, c["d2"], "customers", "id = %s", [customer]) == 1
    assert count(db, c["d2"], "customer_assets") == 1
    assert count(db, c["owner"], "customers") == 0
    db.fails("22023", c["owner"], handover, [c["tenant"], customer, c["m2"], "já tem responsável"])
    assert db.admin("select count(*) from public.audit_events where action = 'custody_handover' and entity_id = %s",
                    [customer])[0][0] == 1
