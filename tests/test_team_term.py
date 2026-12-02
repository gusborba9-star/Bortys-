"""Como a empresa chama a sua equipe: só rótulo, só a proprietária muda, tudo registrado."""
import psycopg
import pytest

from conftest import uid
from test_customer_portfolio import WORK, provision  # noqa: F401

TERMS = ["professional", "seller", "caregiver", "technician", "attendant"]


def term(db, tenant):
    return db.one(uid(1), "select 1") and db.admin("select team_term from public.tenants where id = %s", [tenant])[0][0]


def test_the_owner_chooses_the_term_and_it_is_audited(db):
    tenant, owner, _ = provision(db, "shared")
    assert term(db, tenant) == "professional"
    for name in TERMS[1:]:
        db.run(owner, "select public.set_team_term(%s, %s)", [tenant, name])
        assert term(db, tenant) == name
    # repetir o mesmo valor não gera registro novo
    before = db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'team_term_changed'", [tenant])[0][0]
    db.run(owner, "select public.set_team_term(%s, 'attendant')", [tenant])
    after = db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'team_term_changed'", [tenant])[0][0]
    assert before == 4 and after == 4
    last = db.admin("select before, after from public.audit_events where tenant_id = %s and action = 'team_term_changed' "
                    "order by id desc limit 1", [tenant])[0]
    assert last[0] == {"term": "technician"} and last[1] == {"term": "attendant"}


def test_nobody_but_the_owner_changes_it_and_only_known_terms_are_accepted(db):
    tenant, owner, _ = provision(db, "shared")
    other, _, _ = db.member(tenant, owner, 710001, WORK + ["access.manage"], role_key="gestor")
    stranger_tenant, stranger_owner, _ = provision(db, "shared")
    for user, target in [(other, tenant), (stranger_owner, tenant), (uid(710099), tenant)]:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.run(user, "select public.set_team_term(%s, 'seller')", [target])
    assert term(db, tenant) == "professional"
    for bad in ["", "boss", "SELLER", None, "seller; drop table tenants"]:
        with pytest.raises(psycopg.errors.InvalidParameterValue):
            db.run(owner, "select public.set_team_term(%s, %s)", [tenant, bad])
    # nem o administrador do banco grava um nome fora da lista
    with pytest.raises(psycopg.errors.CheckViolation):
        db.admin("update public.tenants set team_term = 'boss' where id = %s", [tenant])
    # sem login nada acontece
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(None, "select public.set_team_term(%s, 'seller')", [tenant])
    # e a coluna não se altera por fora da função
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(owner, "update public.tenants set team_term = 'seller' where id = %s", [tenant])
    assert term(db, tenant) == "professional"


def test_every_member_reads_the_term_and_other_companies_do_not(db):
    tenant, owner, _ = provision(db, "shared")
    db.run(owner, "select public.set_team_term(%s, 'caregiver')", [tenant])
    member, _, _ = db.member(tenant, owner, 710002, ["customers.read"], role_key="le")
    assert db.run(member, "select team_term from public.tenants where id = %s", [tenant]) == [("caregiver",)]
    _, stranger, _ = provision(db, "shared")
    assert db.run(stranger, "select team_term from public.tenants where id = %s", [tenant]) == []
