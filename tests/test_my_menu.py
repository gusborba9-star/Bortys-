"""Menu da casca: só o que a pessoa pode abrir (módulo ligado + permissão de leitura), nunca dado de cliente."""
import pytest

from conftest import uid
from test_customer_portfolio import clinic, provision  # noqa: F401


def menu(db, user, tenant):
    return db.one(user, "select public.my_menu(%s)", [tenant])


def test_the_owner_sees_every_entry_of_the_enabled_modules(db, clinic):
    c = clinic
    assert menu(db, c["owner"], c["tenant"]) == ["catalog", "customers", "followups", "quotes", "requests"]


def test_a_member_sees_only_what_the_role_reads(db, clinic):
    c = clinic
    # o papel de trabalho lê clientes, solicitações e orçamentos (não catálogo nem acompanhamento)
    assert menu(db, c["d1"], c["tenant"]) == ["customers", "quotes", "requests"]


def test_turning_a_module_off_removes_its_entries(db, clinic):
    c = clinic
    db.run(c["owner"], "select public.set_tenant_module(%s, 'sales', false)", [c["tenant"]])
    assert menu(db, c["d1"], c["tenant"]) == ["customers"]
    assert menu(db, c["owner"], c["tenant"]) == ["catalog", "customers", "followups"]


def test_a_person_without_a_role_sees_nothing_and_a_stranger_is_refused(db, clinic):
    c = clinic
    user, _, _ = db.member(c["tenant"], c["owner"], 700290, [], role_key="semleitura")
    assert menu(db, user, c["tenant"]) == []
    with pytest.raises(Exception) as refused:
        menu(db, uid(700020), c["tenant"])
    assert getattr(refused.value, "sqlstate", None) == "42501"


def test_a_suspended_member_is_refused(db, clinic):
    c = clinic
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'suspended')", [c["tenant"], c["m1"]])
    with pytest.raises(Exception) as refused:
        menu(db, c["d1"], c["tenant"])
    assert getattr(refused.value, "sqlstate", None) == "42501"


def test_either_followup_permission_opens_the_followups_entry(db, clinic):
    c = clinic
    manager, _, _ = db.member(c["tenant"], c["owner"], 700291, ["followups.manage"], role_key="gestao")
    worker, _, _ = db.member(c["tenant"], c["owner"], 700292, ["followups.work"], role_key="trabalho")
    assert menu(db, manager, c["tenant"]) == ["followups"]
    assert menu(db, worker, c["tenant"]) == ["followups"]
