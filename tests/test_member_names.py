"""Nome de exibição: o histórico continua legível depois que a pessoa sai."""
import psycopg
import pytest

from conftest import uid
from test_customer_portfolio import clinic, provision  # noqa: F401


def names(db, user, tenant):
    return {r[0]: (r[1], r[2]) for r in db.run(user, "select * from public.member_names(%s)", [tenant])}


def test_each_person_sets_only_their_own_name_and_everyone_in_the_company_reads_it(db, clinic):
    c = clinic
    db.run(c["d1"], "select public.set_my_display_name(%s, '  Dra. Ana  ')", [c["tenant"]])
    seen = names(db, c["d2"], c["tenant"])
    assert seen[c["m1"]] == ("Dra. Ana", False)  # sem espaços sobrando
    assert seen[c["m2"]] == (None, False)  # quem não definiu fica sem nome, e o app mostra o e-mail ou um código
    # definir o nome de outra pessoa só pelo caminho de quem administra acessos
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(c["d2"], "select public.set_member_display_name(%s, %s, 'Outro nome')", [c["tenant"], c["m1"]])
    assert names(db, c["owner"], c["tenant"])[c["m1"]][0] == "Dra. Ana"


def test_the_administrator_names_a_member_and_it_is_audited(db, clinic):
    c = clinic
    db.run(c["owner"], "select public.set_member_display_name(%s, %s, 'Dr. Bruno')", [c["tenant"], c["m2"]])
    assert names(db, c["d1"], c["tenant"])[c["m2"]][0] == "Dr. Bruno"
    audit = db.run(c["owner"], "select after->>'display_name' from public.audit_events "
                               "where tenant_id = %s and action = 'member_renamed'", [c["tenant"]])
    assert audit == [("Dr. Bruno",)]


def test_invalid_names_are_refused(db, clinic):
    c = clinic
    for bad in ("", "   ", "x" * 121):
        with pytest.raises(psycopg.errors.InvalidParameterValue):
            db.run(c["d1"], "select public.set_my_display_name(%s, %s)", [c["tenant"], bad])
        with pytest.raises(psycopg.errors.InvalidParameterValue):
            db.run(c["owner"], "select public.set_member_display_name(%s, %s, %s)", [c["tenant"], c["m1"], bad])
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        db.run(c["owner"], "select public.set_member_display_name(%s, %s, 'x')", [c["tenant"], uid(999)])


def test_a_departed_person_keeps_the_name_and_is_marked(db, clinic):
    c = clinic
    db.run(c["d1"], "select public.set_my_display_name(%s, 'Dra. Ana')", [c["tenant"]])
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'revoked')", [c["tenant"], c["m1"]])
    assert names(db, c["d2"], c["tenant"])[c["m1"]] == ("Dra. Ana", True)
    # quem saiu não define nem lê mais nada
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(c["d1"], "select public.set_my_display_name(%s, 'Outro')", [c["tenant"]])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(c["d1"], "select * from public.member_names(%s)", [c["tenant"]])


def test_names_do_not_cross_companies(db, clinic):
    c = clinic
    other, other_owner, _ = provision(db, "by_professional")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(other_owner, "select * from public.member_names(%s)", [c["tenant"]])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(other_owner, "select public.set_my_display_name(%s, 'Intruso')", [c["tenant"]])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(other_owner, "select public.set_member_display_name(%s, %s, 'Intruso')", [c["tenant"], c["m1"]])
    assert names(db, c["owner"], c["tenant"])[c["m1"]][0] is None


def test_the_list_of_who_can_receive_customers_has_only_active_people_who_work_with_customers(db, clinic):
    c = clinic
    nurse, nurse_m, _ = db.member(c["tenant"], c["owner"], 700600, ["quotes.read"], role_key="semcliente")
    workers = {r[0] for r in db.run(c["d1"], "select * from public.customer_workers(%s)", [c["tenant"]])}
    assert {c["m1"], c["m2"]} <= workers and nurse_m not in workers
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'revoked')", [c["tenant"], c["m2"]])
    assert c["m2"] not in {r[0] for r in db.run(c["d1"], "select * from public.customer_workers(%s)", [c["tenant"]])}
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'suspended')", [c["tenant"], c["m1"]])
    assert c["m1"] not in {r[0] for r in db.run(c["owner"], "select * from public.customer_workers(%s)", [c["tenant"]])}
    other, other_owner, _ = provision(db, "by_professional")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(other_owner, "select * from public.customer_workers(%s)", [c["tenant"]])
