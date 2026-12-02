"""Registro de quem consultou cada cliente e entrega em lote dos clientes de quem saiu."""
import psycopg
import pytest

from conftest import uid
from test_customer_portfolio import WORK, clinic, count, doctor, patient, provision  # noqa: F401

AUDITOR = ["customers.audit"]


def view(db, user, tenant, customer):
    db.run(user, "select public.record_customer_view(%s, %s)", [tenant, customer])


def log(db, user, tenant, customer=None):
    return db.run(user, "select at, user_id, membership_id, customer_id, custody "
                         "from public.customer_access_log(%s, %s, 100)", [tenant, customer])


def test_opening_a_record_registers_who_looked_once_per_ten_minutes(db, clinic):
    c = clinic
    customer = patient(db, c)
    for _ in range(3):
        view(db, c["d1"], c["tenant"], customer)
    rows = log(db, c["owner"], c["tenant"], customer)
    assert len(rows) == 1
    assert str(rows[0][1]) == str(c["d1"]) and rows[0][4] is False
    assert str(rows[0][2]) == str(c["m1"])


def test_only_what_the_person_can_see_can_be_registered_and_only_in_their_name(db, clinic):
    c = clinic
    customer = patient(db, c)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        view(db, c["d2"], c["tenant"], customer)  # não é responsável: não enxerga
    # tentativa de gravar em nome de outra pessoa: o banco ignora o que vem de fora e usa a sessão
    db.run(c["d1"], "insert into public.customer_accesses (tenant_id, customer_id) values (%s, %s) on conflict do nothing",
           [c["tenant"], customer])
    assert {str(r[1]) for r in log(db, c["owner"], c["tenant"], customer)} == {str(c["d1"])}
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(c["d1"], "insert into public.customer_accesses (tenant_id, customer_id, user_id, custody) "
                        "values (%s, %s, %s, false)", [c["tenant"], customer, c["d2"]])


def test_the_record_is_never_changed_or_erased_and_only_the_auditor_reads_it(db, clinic):
    c = clinic
    customer = patient(db, c)
    view(db, c["d1"], c["tenant"], customer)
    for sql in ("update public.customer_accesses set custody = true",
                "delete from public.customer_accesses", "truncate public.customer_accesses"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.run(c["owner"], sql)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.run(c["d1"], sql)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(c["d1"], "select * from public.customer_accesses")
    # o médico não tem a permissão de auditoria; a proprietária tem
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        log(db, c["d1"], c["tenant"])
    assert len(log(db, c["owner"], c["tenant"])) == 1
    # nem quem administra o banco altera o que já foi registrado
    db.admin_fails("42501", "update public.customer_accesses set custody = true")
    db.admin_fails("42501", "delete from public.customer_accesses")
    db.admin_fails("42501", "truncate public.customer_accesses")


def test_a_company_that_shares_its_customers_also_keeps_the_record(db):
    tenant, owner, _ = provision(db, "shared")
    user, _ = doctor(db, tenant, owner, 91)
    customer = str(__import__("uuid").uuid4())
    db.run(user, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Cliente')", [tenant, customer])
    view(db, user, tenant, customer)
    rows = log(db, owner, tenant, customer)
    assert len(rows) == 1 and rows[0][4] is False


def test_the_custody_holder_who_opens_an_orphan_is_marked_as_custody(db, clinic):
    c = clinic
    customer = patient(db, c)
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'revoked')", [c["tenant"], c["m1"]])
    view(db, c["owner"], c["tenant"], customer)
    rows = log(db, c["owner"], c["tenant"], customer)
    assert len(rows) == 1 and rows[0][4] is True


def test_the_departed_portfolio_moves_at_once_and_only_what_is_orphaned(db, clinic):
    c = clinic
    mine = [patient(db, c, "d1", f"P{i}") for i in range(3)]
    shared = patient(db, c, "d1", "Dividido")
    d3, m3, _ = db.member(c["tenant"], c["owner"], 700400, WORK)
    db.run(c["d1"], "select public.add_customer_professional(%s, %s, %s)", [c["tenant"], shared, m3])
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'revoked')", [c["tenant"], c["m1"]])
    assert {str(r[0]) for r in db.run(c["owner"], "select customer_id from public.orphan_customers(%s)",
                                      [c["tenant"]])} == set(mine)
    moved = db.one(c["owner"], "select public.reassign_departed_portfolio(%s, %s, %s, 'saída da dra.')",
                   [c["tenant"], c["m1"], c["m2"]])
    assert moved == 3  # o cliente dividido já tinha responsável e não foi tocado
    assert count(db, c["d2"], "customers") == 3  # d2 recebeu os 3 órfãos, não o do colega
    assert count(db, d3, "customers") == 1
    assert db.one(c["owner"], "select count(*) from public.orphan_customers(%s)", [c["tenant"]]) == 0
    audit = db.run(c["owner"], "select after from public.audit_events where tenant_id = %s "
                                "and action = 'custody_bulk_handover'", [c["tenant"]])
    assert len(audit) == 1 and audit[0][0]["customers"] == 3


def test_the_bulk_handover_refuses_the_wrong_cases(db, clinic):
    c = clinic
    patient(db, c)
    args = [c["tenant"], c["m1"], c["m2"]]
    sql = "select public.reassign_departed_portfolio(%s, %s, %s, %s)"
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        db.run(c["owner"], sql, [*args, "motivo"])  # m1 ainda trabalha
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'revoked')", [c["tenant"], c["m1"]])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(c["d2"], sql, [*args, "motivo"])  # sem a guarda
    with pytest.raises(psycopg.Error):
        db.run(c["owner"], sql, [*args, "  "])  # sem motivo
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        db.run(c["owner"], sql, [c["tenant"], c["m1"], c["m1"], "motivo"])  # para quem saiu
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        db.run(c["owner"], sql, [c["tenant"], c["m1"], uid(999), "motivo"])  # desconhecido
    nurse, nurse_m, _ = db.member(c["tenant"], c["owner"], 700300, ["quotes.read"], role_key="semcliente")
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        db.run(c["owner"], sql, [c["tenant"], c["m1"], nurse_m, "motivo"])  # quem não atende clientes
    other, other_owner, _ = provision(db, "by_professional")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(other_owner, sql, [c["tenant"], c["m1"], c["m2"], "motivo"])  # de outra empresa
    shared, shared_owner, _ = provision(db, "shared")
    _, sm1, _ = db.member(shared, shared_owner, 700500, WORK)
    _, sm2, _ = db.member(shared, shared_owner, 700501, WORK)
    db.run(shared_owner, "select public.set_membership_status(%s, %s, 'revoked')", [shared, sm1])
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        db.run(shared_owner, sql, [shared, sm1, sm2, "motivo"])  # empresa que compartilha não tem carteira
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'suspended')", [c["tenant"], c["m2"]])
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        db.run(c["owner"], sql, [*args, "motivo"])  # destino suspenso não recebe carteira
    assert db.one(c["owner"], "select count(*) from public.customer_relationships "
                              "where tenant_id = %s and membership_id = %s", [c["tenant"], c["m2"]]) == 0


def test_only_the_custody_holder_lists_the_orphans(db, clinic):
    c = clinic
    patient(db, c, "d1", "Sem dono")
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'revoked')", [c["tenant"], c["m1"]])
    rows = db.run(c["owner"], "select name, former_membership_ids from public.orphan_customers(%s)", [c["tenant"]])
    assert [r[0] for r in rows] == ["Sem dono"] and [str(x) for x in rows[0][1]] == [str(c["m1"])]
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(c["d2"], "select * from public.orphan_customers(%s)", [c["tenant"]])
