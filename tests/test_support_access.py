"""Onda 4.1: acesso do suporte da Bortys só com o consentimento da proprietária, por prazo, revogável e registrado."""
import psycopg
import pytest

from conftest import PLATFORM, SUPPORT
from test_customer_channel import _n, case  # noqa: F401
from test_customer_portfolio import provision

REASON = "Cliente relatou erro ao enviar lembretes"
REQUEST = "select public.platform_request_support_access(%s, %s)"
DIAG = "select public.platform_support_diagnostic(%s)"
GRANT = "select public.grant_support_access(%s, %s, %s, %s)"


def ask(db, tenant, who=SUPPORT):
    return str(db.run(who, REQUEST, [tenant, REASON], aal="aal2")[0][0])


def grant(db, c, hours=2, request=None, reason=None):
    return str(db.run(c["owner"], GRANT, [c["tenant"], hours, reason, request])[0][0])


def diag(db, tenant, who=SUPPORT):
    return db.run(who, DIAG, [tenant], aal="aal2")[0][0]


def test_without_consent_the_support_sees_nothing(db, case):
    db.fails("42501", SUPPORT, DIAG, [case["tenant"]], aal="aal2")
    ask(db, case["tenant"])  # pedir não libera nada
    db.fails("42501", SUPPORT, DIAG, [case["tenant"]], aal="aal2")


def test_request_grant_use_and_log(db, case):
    c = case
    req = ask(db, c["tenant"])
    # a proprietária enxerga o pedido e decide o prazo
    row = db.run(c["owner"], "select * from public.my_support_access(%s)", [c["tenant"]])[0]
    assert str(row[0]) == req and row[1] == "requested" and row[6] is False
    assert grant(db, c, 2, request=req) == req
    out = diag(db, c["tenant"])
    assert out["customers"] >= 1 and out["members"] >= 2 and "modules" in out
    assert "Maria" not in str(out) and "maria" not in str(out)  # só contagens e módulos, nunca dado de cliente
    diag(db, c["tenant"])
    row = db.run(c["owner"], "select * from public.my_support_access(%s)", [c["tenant"]])[0]
    assert row[1] == "granted" and row[6] is True and row[7] == 2 and row[8] is not None
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action in ('support_access_requested', 'support_access_granted')",
                    [c["tenant"]]) == [(2,)]


def test_only_the_owner_decides(db, case):
    c = case
    req = ask(db, c["tenant"])
    for who in (c["boss"], c["pro"], SUPPORT, PLATFORM):
        db.fails("42501", who, GRANT, [c["tenant"], 2, None, req], aal="aal2")
        db.fails("42501", who, "select public.deny_support_request(%s, %s)", [c["tenant"], req], aal="aal2")
        db.fails("42501", who, "select * from public.my_support_access(%s)", [c["tenant"]], aal="aal2")
    assert db.admin("select status from public.support_access where id = %s", [req]) == [("requested",)]


def test_deny_closes_the_request_and_allows_a_new_one(db, case):
    c = case
    req = ask(db, c["tenant"])
    db.run(c["owner"], "select public.deny_support_request(%s, %s)", [c["tenant"], req])
    db.fails("22023", c["owner"], "select public.deny_support_request(%s, %s)", [c["tenant"], req])
    db.fails("22023", c["owner"], GRANT, [c["tenant"], 2, None, req])  # pedido recusado não se aprova depois
    db.fails("42501", SUPPORT, DIAG, [c["tenant"]], aal="aal2")
    assert ask(db, c["tenant"]) != req


def test_one_open_request_and_no_double_grant(db, case):
    c = case
    ask(db, c["tenant"])
    with pytest.raises(psycopg.Error) as err:
        ask(db, c["tenant"])
    assert err.value.sqlstate == "23505"
    req = db.admin("select id from public.support_access where tenant_id = %s", [c["tenant"]])[0][0]
    grant(db, c, 1, request=str(req))
    db.fails("22023", c["owner"], GRANT, [c["tenant"], 1, REASON, None])
    with pytest.raises(psycopg.Error) as err:
        ask(db, c["tenant"])
    assert err.value.sqlstate == "22023"


def test_proactive_grant_needs_reason_and_valid_period(db, case):
    c = case
    for hours in (0, 73, -1, None):
        db.fails("22023", c["owner"], GRANT, [c["tenant"], hours, REASON, None])
    for reason in (None, "", "curto", "x" * 501):
        db.fails("22023", c["owner"], GRANT, [c["tenant"], 2, reason, None])
    db.fails("22023", c["owner"], GRANT, [c["tenant"], 2, None, "00000000-0000-0000-0000-000000000000"])
    grant(db, c, 72, reason=REASON)
    assert diag(db, c["tenant"])["members"] >= 2


def test_the_grant_expires_by_itself(db, case):
    c = case
    gid = grant(db, c, 1, reason=REASON)
    diag(db, c["tenant"])
    db.admin("update public.support_access set decided_at = now() - interval '3 hours', expires_at = now() - interval '2 hours' where id = %s", [gid])
    db.fails("42501", SUPPORT, DIAG, [c["tenant"]], aal="aal2")
    row = db.run(c["owner"], "select * from public.my_support_access(%s)", [c["tenant"]])[0]
    assert row[6] is False
    db.fails("22023", c["owner"], "select public.revoke_support_access(%s, %s)", [c["tenant"], gid])  # vencido não se revoga
    grant(db, c, 1, reason=REASON)  # e uma nova liberação é possível


def test_revoking_cuts_access_at_once(db, case):
    c = case
    gid = grant(db, c, 24, reason=REASON)
    diag(db, c["tenant"])
    db.fails("42501", c["boss"], "select public.revoke_support_access(%s, %s)", [c["tenant"], gid])
    db.run(c["owner"], "select public.revoke_support_access(%s, %s)", [c["tenant"], gid])
    db.fails("42501", SUPPORT, DIAG, [c["tenant"]], aal="aal2")
    db.fails("22023", c["owner"], "select public.revoke_support_access(%s, %s)", [c["tenant"], gid])
    row = db.run(c["owner"], "select * from public.my_support_access(%s)", [c["tenant"]])[0]
    assert row[1] == "revoked" and row[6] is False and row[7] == 1  # o uso anterior continua registrado


def test_a_grant_is_only_for_its_own_company(db, case):
    c = case
    other, other_owner, _ = provision(db, "shared")
    grant(db, c, 2, reason=REASON)
    db.fails("42501", SUPPORT, DIAG, [other], aal="aal2")
    # a proprietária de uma empresa não age sobre a outra
    db.fails("42501", c["owner"], GRANT, [other, 2, REASON, None])
    db.fails("42501", other_owner, "select * from public.my_support_access(%s)", [c["tenant"]])
    gid = db.admin("select id from public.support_access where tenant_id = %s", [c["tenant"]])[0][0]
    db.fails("42501", other_owner, "select public.revoke_support_access(%s, %s)", [c["tenant"], str(gid)])
    db.fails("22023", other_owner, "select public.revoke_support_access(%s, %s)", [other, str(gid)])  # id de outra empresa não vale


def test_a_request_of_one_company_cannot_be_answered_by_another(db, case):
    c = case
    other, other_owner, _ = provision(db, "shared")
    req = ask(db, c["tenant"])
    db.fails("22023", other_owner, GRANT, [other, 2, None, req])
    db.fails("22023", other_owner, "select public.deny_support_request(%s, %s)", [other, req])
    assert db.admin("select status from public.support_access where id = %s", [req]) == [("requested",)]
    db.fails("42501", SUPPORT, DIAG, [c["tenant"]], aal="aal2")


def test_the_platform_side_requires_staff_and_mfa(db, case):
    c = case
    grant(db, c, 2, reason=REASON)
    for who in (c["owner"], c["boss"], c["pro"]):
        db.fails("42501", who, DIAG, [c["tenant"]], aal="aal2")
        db.fails("42501", who, REQUEST, [c["tenant"], REASON], aal="aal2")
    db.fails("42501", SUPPORT, DIAG, [c["tenant"]])  # sem MFA
    db.fails("42501", SUPPORT, REQUEST, [c["tenant"], REASON])
    db.fails("42501", None, DIAG, [c["tenant"]], role="anon")
    db.fails("22023", SUPPORT, REQUEST, ["00000000-0000-0000-0000-000000000000", REASON], aal="aal2")


def test_tables_are_closed_and_the_log_is_append_only(db, case):
    c = case
    grant(db, c, 2, reason=REASON)
    diag(db, c["tenant"])
    for who in (c["owner"], SUPPORT):
        for table in ("support_access", "support_access_log"):
            db.fails("42501", who, f"select * from public.{table}")
    db.admin_fails("42501", "update public.support_access_log set action = 'diagnostic'")
    db.admin_fails("42501", "delete from public.support_access_log")
    db.admin_fails("23514", "update public.support_access set hours = 99")
    db.admin_fails("23514", "update public.support_access set scope = 'records'")
    for fn in ("app.support_grant(uuid)",):
        db.fails("42501", c["owner"], f"select {fn.split('(')[0]}(%s)", [c["tenant"]])


def test_the_diagnostic_never_includes_customer_content(db, case):
    c = case
    grant(db, c, 2, reason=REASON)
    out = diag(db, c["tenant"])
    assert set(out) == {"modules", "members", "units", "customers", "emails_failed", "emails_pending"}
    assert all(isinstance(v, (int, list)) for v in out.values())
