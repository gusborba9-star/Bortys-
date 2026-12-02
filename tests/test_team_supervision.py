"""Supervisão por unidade: o gerente vê a carteira da equipe, a proprietária não vê tudo por ser proprietária."""
import uuid

import pytest

from conftest import NEW_UNIT, cnpj, uid
from test_customer_portfolio import WORK, count, provision  # noqa: F401

SUP = ["customers.supervise"]


def customer_of(db, user, tenant, name):
    cid = str(uuid.uuid4())
    db.run(user, "insert into public.customers (tenant_id, id, name) values (%s, %s, %s)", [tenant, cid, name])
    return cid


@pytest.fixture
def chain(db):
    """Clínica por profissional com duas unidades, duas médicas na A, uma na B e gerentes."""
    tenant, owner, unit_a = provision(db, "by_professional")
    root = db.admin("select tax_root from public.legal_entities where tenant_id = %s", [tenant])[0][0]
    unit_b = str(db.one(owner, NEW_UNIT, [tenant, "Filial", None, cnpj(root, "0002")]))
    a1, _, _ = db.member(tenant, owner, 720001, WORK, unit=unit_a, role_key="med_a1")
    a2, _, _ = db.member(tenant, owner, 720002, WORK, unit=unit_a, role_key="med_a2")
    b1, _, _ = db.member(tenant, owner, 720003, WORK, unit=unit_b, role_key="med_b1")
    boss_a, _, _ = db.member(tenant, owner, 720004, ["customers.read"] + SUP, unit=unit_a, role_key="gerente_a")
    boss_all, _, _ = db.member(tenant, owner, 720005, ["customers.read"] + SUP, role_key="gerente_geral")
    c = {"tenant": tenant, "owner": owner, "a1": a1, "a2": a2, "b1": b1, "boss_a": boss_a, "boss_all": boss_all,
         "unit_a": unit_a, "unit_b": unit_b}
    c["ca1"] = customer_of(db, a1, tenant, "Cliente A1")
    c["ca2"] = customer_of(db, a2, tenant, "Cliente A2")
    c["cb1"] = customer_of(db, b1, tenant, "Cliente B1")
    return c


def names(db, user):
    return sorted(r[0] for r in db.run(user, "select name from public.customers"))


def test_a_unit_manager_sees_only_the_customers_of_that_units_team(db, chain):
    c = chain
    assert names(db, c["boss_a"]) == ["Cliente A1", "Cliente A2"]
    assert names(db, c["a1"]) == ["Cliente A1"]  # quem atende continua só com os seus
    assert names(db, c["boss_all"]) == ["Cliente A1", "Cliente A2", "Cliente B1"]


def test_the_owner_does_not_see_everything_just_for_being_the_owner(db, chain):
    assert names(db, chain["owner"]) == []


def test_supervising_is_only_seeing_not_editing(db, chain):
    c = chain
    assert db.run(c["boss_a"], "update public.customers set name = 'x' where id = %s", [c["ca1"]]) == 0
    assert db.admin("select name from public.customers where id = %s", [c["ca1"]])[0][0] == "Cliente A1"
    # o gerente também lê o que pende do cliente quando o papel tem a permissão de leitura correspondente
    assert count(db, c["boss_a"], "customer_relationships", "customer_id = %s", [c["ca1"]]) == 1


def test_the_view_ends_when_the_professional_leaves_the_unit_or_the_manager_loses_the_permission(db, chain):
    c = chain
    # a médica sai da unidade A (a atribuição é retirada): o gerente da A deixa de ver os clientes dela
    membership = db.admin("select m.id from public.memberships m where m.tenant_id = %s and m.user_id = %s", [c["tenant"], c["a2"]])[0][0]
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'revoked')", [c["tenant"], membership])
    assert names(db, c["boss_a"]) == ["Cliente A1"]
    # quem não tem a permissão não herda por ter o mesmo papel em outra unidade
    plain, _, _ = db.member(c["tenant"], c["owner"], 720006, ["customers.read"], unit=c["unit_a"], role_key="leitor_a")
    assert names(db, plain) == []


def test_the_supervision_of_one_unit_does_not_cross_to_another_company(db, chain):
    other_tenant, other_owner, other_unit = provision(db, "by_professional")
    other_doc, _, _ = db.member(other_tenant, other_owner, 720010, WORK, unit=other_unit, role_key="med_o")
    customer_of(db, other_doc, other_tenant, "Cliente de Outra")
    assert "Cliente de Outra" not in names(db, chain["boss_all"])
    assert "Cliente A1" not in names(db, other_owner)


def test_in_a_shared_company_nothing_changes(db):
    tenant, owner, unit = provision(db, "shared")
    doc, _, _ = db.member(tenant, owner, 720020, WORK, unit=unit, role_key="med")
    boss, _, _ = db.member(tenant, owner, 720021, ["customers.read"] + SUP, unit=unit, role_key="ger")
    customer_of(db, doc, tenant, "Compartilhado")
    assert names(db, boss) == ["Compartilhado"]
    assert names(db, owner) == ["Compartilhado"]


def test_every_look_of_the_supervisor_is_in_the_access_log(db, chain):
    c = chain
    db.run(c["boss_a"], "select public.record_customer_view(%s, %s)", [c["tenant"], c["ca1"]])
    rows = db.admin("select custody from public.customer_accesses where tenant_id = %s and customer_id = %s", [c["tenant"], c["ca1"]])
    assert rows == [(True,)]


def test_a_suspended_or_revoked_manager_sees_nothing_more(db, chain):
    c = chain
    membership = db.admin("select id from public.memberships where tenant_id = %s and user_id = %s", [c["tenant"], c["boss_a"]])[0][0]
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'suspended')", [c["tenant"], membership])
    assert db.run(c["boss_a"], "select name from public.customers") == []
