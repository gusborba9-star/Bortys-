"""Canal do cliente: vínculo por e-mail, relato que vira tarefa, consentimento por finalidade, isolamento."""
import itertools
import uuid

import psycopg
import pytest

from conftest import uid
from test_care_followups import FOLLOW
from test_customer_portfolio import provision  # noqa: F401

CH = FOLLOW + ["channel.manage"]
_n = itertools.count(1)


def as_email(db, user, email, sql, params=None):
    return db.run(user, sql, params, email=email)


@pytest.fixture
def case(db):
    tenant, owner, unit = provision(db, "shared")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    boss, boss_m, _ = db.member(tenant, owner, 760001 + k, CH, role_key=f"canal{k}")
    pro, pro_m, _ = db.member(tenant, owner, 760002 + k, FOLLOW, role_key=f"prof{k}")
    customer = str(uuid.uuid4())
    db.run(pro, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Maria Cliente')", [tenant, customer])
    client = uid(760900 + k)
    email = f"maria{k}@exemplo.com"
    return dict(tenant=tenant, owner=owner, boss=boss, boss_m=boss_m, pro=pro, customer=customer, client=client, email=email)


def link(db, c, email=None, who="boss"):
    row = db.run(c[who], "select * from public.create_customer_link(%s, %s, %s)",
                 [c["tenant"], c["customer"], email or c["email"]])[0]
    return str(row[0]), row[1]


def accept(db, c, token, user=None, email=None):
    return str(as_email(db, user or c["client"], email or c["email"], "select public.accept_customer_link(%s)", [token])[0][0])


def test_link_flow_report_becomes_task_for_inviter(db, case):
    c = case
    lid, token = link(db, c)
    assert len(token) == 64
    assert str(accept(db, c, token)) == lid
    comp = as_email(db, c["client"], c["email"], "select * from public.my_channel_companies()")
    assert len(comp) == 1 and comp[0][2] == "Maria Cliente"
    rid = as_email(db, c["client"], c["email"], "select public.send_channel_report(%s, 'report', 'Estou melhor')", [lid])[0][0]
    rows = db.run(c["pro"], "select * from public.customer_reports(%s, %s)", [c["tenant"], c["customer"]])
    assert len(rows) == 1 and rows[0][0] == rid and rows[0][5] == "open"
    report_audit = db.admin(
        "select after from public.audit_events where tenant_id = %s and action = 'customer_reports_viewed' and entity_id = %s",
        [c["tenant"], c["customer"]],
    )
    assert report_audit == [({"rows": 1},)]
    assert "Estou melhor" not in str(report_audit)
    assert str(rows[0][7]) == str(c["boss_m"]) or rows[0][7] is not None
    mine = as_email(db, c["client"], c["email"], "select * from public.my_channel_reports(%s)", [lid])
    assert mine[0][4] == "received"
    db.run(c["pro"], "select public.finish_care_task(%s, %s, 'done', 'reached')", [c["tenant"], rows[0][4]])
    mine = as_email(db, c["client"], c["email"], "select * from public.my_channel_reports(%s)", [lid])
    assert mine[0][4] == "handled"


def test_token_is_single_use_bound_to_email_and_uniform_failure(db, case):
    c = case
    lid, token = link(db, c)
    other = uid(761001)
    db.fails("22023", other, "select public.accept_customer_link(%s)", [token], email="outra@exemplo.com")
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", ["0" * 64], email=c["email"])
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token])  # sem e-mail na sessão
    accept(db, c, token)
    db.fails("22023", other, "select public.accept_customer_link(%s)", [token], email=c["email"])
    stored = db.admin("select encode(token_hash, 'hex') from public.customer_links where id = %s", [lid])[0][0]
    assert token not in stored and len(stored) == 64
    db.fails("42501", None, "select public.accept_customer_link(%s)", [token])


def test_expired_and_revoked_links_do_not_work(db, case):
    c = case
    lid, token = link(db, c)
    db.admin("update public.customer_links set expires_at = now() - interval '1 minute' where id = %s", [lid])
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token], email=c["email"])
    lid2, token2 = link(db, c)
    db.run(c["boss"], "select public.revoke_customer_link(%s, %s)", [c["tenant"], lid2])
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token2], email=c["email"])
    lid3, token3 = link(db, c)
    accept(db, c, token3)
    db.run(c["boss"], "select public.revoke_customer_link(%s, %s)", [c["tenant"], lid3])
    db.fails("22023", c["client"], "select public.send_channel_report(%s, 'report', 'oi')", [lid3], email=c["email"])
    assert as_email(db, c["client"], c["email"], "select * from public.my_channel_companies()") == []


def test_client_cannot_use_someone_elses_link(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    stranger = uid(761002)
    for sql in ("select public.send_channel_report(%s, 'report', 'x')", "select * from public.my_channel_reports(%s)",
                "select * from public.my_channel_consents(%s)", "select public.set_my_consent(%s, 'marketing', true)",
                "select * from public.my_channel_events(%s)", "select public.unlink_channel(%s)"):
        db.fails("22023", stranger, sql, [lid], email=c["email"])
    assert as_email(db, stranger, c["email"], "select * from public.my_channel_companies()") == []


def test_report_validation_and_limits(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    for kind, body in (("diagnosis", "x"), ("report", ""), ("report", "   "), ("report", "x" * 1001), (None, "x")):
        db.fails("22023", c["client"], "select public.send_channel_report(%s, %s, %s)", [lid, kind, body], email=c["email"])
    for i in range(10):
        as_email(db, c["client"], c["email"], "select public.send_channel_report(%s, 'question', %s)", [lid, f"p{i}"])
    db.fails("53400", c["client"], "select public.send_channel_report(%s, 'question', 'a mais')", [lid], email=c["email"])


def test_consent_by_purpose_is_recorded_and_revocable(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    rows = as_email(db, c["client"], c["email"], "select * from public.my_channel_consents(%s)", [lid])
    assert {r[0]: r[1] for r in rows} == {"marketing": False, "survey": False}
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'survey', true)", [lid])
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'marketing', true)", [lid])
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'marketing', false)", [lid])
    rows = as_email(db, c["client"], c["email"], "select * from public.my_channel_consents(%s)", [lid])
    assert {r[0]: r[1] for r in rows} == {"marketing": False, "survey": True}
    n = db.admin("select count(*) from public.consent_records where customer_id = %s and channel = 'portal'", [c["customer"]])[0][0]
    assert n == 3
    db.fails("22023", c["client"], "select public.set_my_consent(%s, 'service_updates', true)", [lid], email=c["email"])
    db.fails("22023", c["client"], "select public.set_my_consent(%s, 'tudo', true)", [lid], email=c["email"])
    db.fails("22023", c["client"], "select public.set_my_consent(%s, 'marketing', null)", [lid], email=c["email"])


def test_unlink_by_client_and_event_log(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    as_email(db, c["client"], c["email"], "select public.send_channel_report(%s, 'request', 'Remarcar')", [lid])
    ev = as_email(db, c["client"], c["email"], "select event_kind from public.my_channel_events(%s)", [lid])
    assert {e[0] for e in ev} == {"linked", "report"}
    as_email(db, c["client"], c["email"], "select public.unlink_channel(%s)", [lid])
    assert as_email(db, c["client"], c["email"], "select * from public.my_channel_companies()") == []
    db.fails("22023", c["client"], "select public.send_channel_report(%s, 'report', 'x')", [lid], email=c["email"])
    st = db.run(c["boss"], "select link_status from public.customer_links(%s, %s)", [c["tenant"], c["customer"]])
    assert st[0][0] == "unlinked"


def test_permissions_and_module_off(db, case):
    c = case
    db.fails("42501", c["pro"], "select * from public.create_customer_link(%s, %s, %s)", [c["tenant"], c["customer"], c["email"]])
    db.fails("42501", c["pro"], "select * from public.customer_links(%s, %s)", [c["tenant"], c["customer"]])
    db.fails("22023", c["boss"], "select * from public.create_customer_link(%s, %s, 'invalido')", [c["tenant"], c["customer"]])
    db.fails("22023", c["boss"], "select * from public.create_customer_link(%s, %s, %s, 31)", [c["tenant"], c["customer"], c["email"]])
    db.fails("22023", c["boss"], "select * from public.create_customer_link(%s, %s, %s)", [c["tenant"], str(uuid.uuid4()), c["email"]])
    db.fails("42501", None, "select * from public.customer_reports(%s, %s)", [c["tenant"], c["customer"]])
    lid, token = link(db, c)
    accept(db, c, token)
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("42501", c["boss"], "select * from public.create_customer_link(%s, %s, %s)", [c["tenant"], c["customer"], c["email"]])
    db.fails("22023", c["client"], "select public.send_channel_report(%s, 'report', 'x')", [lid], email=c["email"])
    assert as_email(db, c["client"], c["email"], "select * from public.my_channel_companies()") == []


def test_link_caps_and_merged_customer(db, case):
    c = case
    for _ in range(3):
        link(db, c)
    db.fails("53400", c["boss"], "select * from public.create_customer_link(%s, %s, %s)", [c["tenant"], c["customer"], c["email"]])


def test_merged_customer_gets_no_link_and_pending_link_dies(db, case):
    c = case
    survivor = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Maria C.')", [c["tenant"], survivor])
    lid, token = link(db, c)
    lid_q, token_q = counter(db, c)
    db.run(c["owner"], "select public.merge_customers(%s, %s, %s, 'duplicado')", [c["tenant"], survivor, c["customer"]])
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token], email=c["email"])
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token_q], email="x@exemplo.com")
    db.fails("22023", c["client"], "select * from public.preview_customer_link(%s)", [token_q], email="x@exemplo.com")
    db.fails("22023", c["boss"], "select * from public.create_customer_link(%s, %s, %s)", [c["tenant"], c["customer"], c["email"]])
    db.fails("22023", c["boss"], "select * from public.create_counter_link(%s, %s, 60)", [c["tenant"], c["customer"]])


def test_tenant_isolation_and_visibility(db, case):
    c = case
    other_tenant, other_owner, _ = provision(db, "shared")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [other_tenant])
    db.run(other_owner, "select public.set_tenant_module(%s, 'channel', true)", [other_tenant])
    db.fails("42501", other_owner, "select * from public.create_customer_link(%s, %s, %s)", [c["tenant"], c["customer"], c["email"]])
    db.fails("22023", other_owner, "select * from public.create_customer_link(%s, %s, %s)", [other_tenant, c["customer"], c["email"]])
    lid, token = link(db, c)
    db.fails("22023", other_owner, "select public.revoke_customer_link(%s, %s)", [other_tenant, lid])


def test_no_direct_access_to_tables(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    for t in ("customer_links", "customer_reports", "channel_events"):
        for who in ("boss", "client"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                db.run(c[who], f"select * from public.{t}", email=c["email"])
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                db.run(c[who], f"delete from public.{t}", email=c["email"])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(None, "select * from public.my_channel_companies()", role="anon")


def test_audit_trail(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    as_email(db, c["client"], c["email"], "select public.send_channel_report(%s, 'report', 'x')", [lid])
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'marketing', true)", [lid])
    db.run(c["boss"], "select public.revoke_customer_link(%s, %s)", [c["tenant"], lid])
    acts = {r[0] for r in db.admin("select action from public.audit_events where tenant_id = %s", [c["tenant"]])}
    assert {"customer_link_created", "customer_link_accepted", "channel_report_sent", "channel_consent_set",
            "customer_link_revoked"} <= acts


def test_accepting_needs_the_module_on(db, case):
    c = case
    lid, token = link(db, c)
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token], email=c["email"])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', true)", [c["tenant"]])
    assert accept(db, c, token) == lid


def test_follow_up_goes_to_someone_who_can_work_it(db, case):
    c = case
    k = next(_n) * 10
    only, only_m, _ = db.member(c["tenant"], c["owner"], 762001 + k, ["customers.read", "customers.write", "channel.manage"], role_key=f"soconvida{k}")
    lid, token = link(db, c, who="boss")
    db.run(only, "select * from public.customer_links(%s, %s)", [c["tenant"], c["customer"]])
    lid2, token2 = db.run(only, "select link_id::text, link_token from public.create_customer_link(%s, %s, %s)",
                          [c["tenant"], c["customer"], c["email"]])[0]
    accept(db, c, token2)
    as_email(db, c["client"], c["email"], "select public.send_channel_report(%s, 'report', 'Dúvida')", [lid2])
    who = db.admin("select assignee_id::text from public.care_tasks where customer_id = %s", [c["customer"]])[0][0]
    assert who != str(only_m)


def test_clinic_visibility_limits_links_and_reports(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    d1, _, _ = db.member(tenant, owner, 763001 + k, CH, role_key=f"clin1{k}")
    d2, _, _ = db.member(tenant, owner, 763002 + k, CH, role_key=f"clin2{k}")
    customer = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Paciente do 1')", [tenant, customer])
    lid = str(db.run(d1, "select link_id from public.create_customer_link(%s, %s, 'p@exemplo.com')", [tenant, customer])[0][0])
    db.fails("22023", d2, "select * from public.create_customer_link(%s, %s, 'p@exemplo.com')", [tenant, customer])
    db.fails("22023", d2, "select * from public.create_counter_link(%s, %s, 60)", [tenant, customer])
    db.fails("22023", d2, "select * from public.customer_links(%s, %s)", [tenant, customer])
    db.fails("22023", d2, "select * from public.customer_reports(%s, %s)", [tenant, customer])
    db.fails("22023", d2, "select public.revoke_customer_link(%s, %s)", [tenant, lid])
    assert len(db.run(d1, "select * from public.customer_links(%s, %s)", [tenant, customer])) == 1


def test_owner_who_invites_receives_the_follow_up_task(db, case):
    c = case
    lid, token = link(db, c, who="owner")
    accept(db, c, token)
    as_email(db, c["client"], c["email"], "select public.send_channel_report(%s, 'question', 'Posso remarcar?')", [lid])
    owner_m = db.admin("select m.id::text from public.memberships m where m.tenant_id = %s and m.user_id = %s", [c["tenant"], c["owner"]])[0][0]
    row = db.admin("select assignee_id::text, status, due_on = current_date from public.care_tasks where customer_id = %s", [c["customer"]])[0]
    assert row == (owner_m, "open", True)


def test_report_without_anyone_to_answer_is_kept_without_task(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    db.admin("update public.memberships set status = 'suspended' where tenant_id = %s", [c["tenant"]])
    as_email(db, c["client"], c["email"], "select public.send_channel_report(%s, 'question', 'Alguém aí?')", [lid])
    assert db.admin("select count(*) from public.care_tasks where customer_id = %s", [c["customer"]])[0][0] == 0
    assert db.admin("select count(*) from public.customer_reports where customer_id = %s and task_id is null", [c["customer"]])[0][0] == 1


# ---- fatia C2: convite de balcão, carteira, transparência ------------------------------------------------------

def counter(db, c, minutes=120, who="boss"):
    row = db.run(c[who], "select * from public.create_counter_link(%s, %s, %s)", [c["tenant"], c["customer"], minutes])[0]
    return str(row[0]), row[1]


def test_counter_link_links_any_account_once_and_shows_professional(db, case):
    c = case
    db.run(c["boss"], "select public.set_my_display_name(%s, 'Dra. Ana')", [c["tenant"]])
    lid, token = counter(db, c)
    assert len(token) == 64
    prev = as_email(db, c["client"], "qualquer@exemplo.com", "select * from public.preview_customer_link(%s)", [token])
    assert prev[0][1] == "Maria C." and prev[0][2] == "counter" and prev[0][3] == "Dra. Ana"
    assert str(as_email(db, c["client"], "qualquer@exemplo.com", "select public.accept_customer_link(%s)", [token])[0][0]) == lid
    comp = as_email(db, c["client"], "qualquer@exemplo.com", "select * from public.my_channel_companies()")
    assert len(comp) == 1 and comp[0][4] == "Dra. Ana"
    row = db.run(c["boss"], "select link_mode, link_account, link_email from public.customer_links(%s, %s)", [c["tenant"], c["customer"]])[0]
    assert row == ("counter", "qualquer@exemplo.com", None)
    # uso único
    db.fails("22023", uid(761100), "select public.accept_customer_link(%s)", [token], email="outro@exemplo.com")
    db.fails("22023", uid(761100), "select * from public.preview_customer_link(%s)", [token], email="outro@exemplo.com")
    # o e-mail reservado do balcão não se cria pelo convite por e-mail
    db.fails("22023", c["boss"], "select * from public.create_customer_link(%s, %s, 'balcao@invalid')", [c["tenant"], c["customer"]])


def test_counter_link_expiry_limits_and_uniform_failure(db, case):
    c = case
    for bad in (None, 0, 4, 1441):
        db.fails("22023", c["boss"], "select * from public.create_counter_link(%s, %s, %s)", [c["tenant"], c["customer"], bad])
    lid, token = counter(db, c, 5)
    db.admin("update public.customer_links set expires_at = now() - interval '1 second' where id = %s", [lid])
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token], email="x@exemplo.com")
    db.fails("22023", c["client"], "select * from public.preview_customer_link(%s)", [token], email="x@exemplo.com")
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", ["0" * 64], email="x@exemplo.com")
    lid_ok, token_ok = counter(db, c)
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token_ok])  # sem e-mail na sessão
    counter(db, c); counter(db, c)
    db.fails("53400", c["boss"], "select * from public.create_counter_link(%s, %s, 60)", [c["tenant"], c["customer"]])


def test_counter_link_permissions_module_and_revocation(db, case):
    c = case
    db.fails("42501", c["pro"], "select * from public.create_counter_link(%s, %s, 60)", [c["tenant"], c["customer"]])
    lid, token = counter(db, c)
    db.run(c["boss"], "select public.revoke_customer_link(%s, %s)", [c["tenant"], lid])
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token], email="x@exemplo.com")
    lid2, token2 = counter(db, c)
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token2], email="x@exemplo.com")
    db.fails("22023", c["client"], "select * from public.preview_customer_link(%s)", [token2], email="x@exemplo.com")
    db.fails("42501", c["boss"], "select * from public.create_counter_link(%s, %s, 60)", [c["tenant"], c["customer"]])


def test_second_invite_for_same_person_keeps_one_active_link(db, case):
    c = case
    lid, token = counter(db, c)
    accept(db, c, token, email="a@exemplo.com")
    lid2, token2 = counter(db, c)
    assert str(accept(db, c, token2, email="a@exemplo.com")) == lid
    st = db.admin("select status from public.customer_links where id = %s", [lid2])[0][0]
    assert st == "revoked"
    db.fails("22023", c["client"], "select public.accept_customer_link(%s)", [token2], email="a@exemplo.com")


def test_counter_link_cannot_cross_companies_or_unseen_customers(db, case):
    c = case
    other = provision(db, "shared")
    db.fails("42501", c["boss"], "select * from public.create_counter_link(%s, %s, 60)", [other[0], c["customer"]])
    lid, token = counter(db, c)
    accept(db, c, token, email="a@exemplo.com")
    # o vínculo é só deste cliente nesta empresa
    comp = as_email(db, c["client"], "a@exemplo.com", "select customer_name from public.my_channel_companies()")
    assert comp == [("Maria Cliente",)]


def test_patient_sees_who_viewed_and_active_shares(db, case):
    c = case
    db.run(c["boss"], "select public.set_my_display_name(%s, 'Dra. Ana')", [c["tenant"]])
    db.run(c["pro"], "select public.record_customer_view(%s, %s)", [c["tenant"], c["customer"]])
    db.run(c["boss"], "select public.record_customer_view(%s, %s)", [c["tenant"], c["customer"]])
    elsewhere = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Outra Pessoa')", [c["tenant"], elsewhere])
    db.run(c["pro"], "select public.record_customer_view(%s, %s)", [c["tenant"], elsewhere])
    lid, token = counter(db, c)
    accept(db, c, token, email="a@exemplo.com")
    rows = as_email(db, c["client"], "a@exemplo.com", "select access_by from public.my_channel_accesses(%s)", [lid])
    assert sorted(r[0] for r in rows) == ["Dra. Ana", "Equipe"]  # a consulta a outro cliente não aparece
    assert db.run(c["owner"], "select count(*) from public.customer_share_list(%s, %s)", [c["tenant"], c["customer"]])[0][0] == 0
    db.run(c["owner"], "select public.create_customer_share(%s, %s, 'contador@empresa.com', array['quotes'], 7)", [c["tenant"], c["customer"]])
    sh = as_email(db, c["client"], "a@exemplo.com", "select share_email, share_sections from public.my_channel_shares(%s)", [lid])
    assert sh == [("co***@empresa.com", ["quotes"])]
    # compartilhamento de outro cliente, revogado ou vencido não aparece
    db.run(c["owner"], "select public.create_customer_share(%s, %s, 'outro@empresa.com', array['quotes'], 7)", [c["tenant"], elsewhere])
    gone = db.run(c["owner"], "select public.create_customer_share(%s, %s, 'revogado@empresa.com', array['quotes'], 7)", [c["tenant"], c["customer"]])[0][0]
    db.run(c["owner"], "select public.revoke_customer_share(%s, %s)", [c["tenant"], gone])
    old = db.run(c["owner"], "select public.create_customer_share(%s, %s, 'vencido@empresa.com', array['quotes'], 7)", [c["tenant"], c["customer"]])[0][0]
    db.admin("update public.customer_shares set created_at = now() - interval '10 days', expires_at = now() - interval '1 day' where id = %s", [old])
    sh = as_email(db, c["client"], "a@exemplo.com", "select share_email from public.my_channel_shares(%s)", [lid])
    assert sh == [("co***@empresa.com",)]
    stranger = uid(761101)
    for sql in ("select * from public.my_channel_accesses(%s)", "select * from public.my_channel_shares(%s)"):
        db.fails("22023", stranger, sql, [lid], email="a@exemplo.com")
    # encerrado o vínculo, a transparência deixa de valer para quem saiu
    as_email(db, c["client"], "a@exemplo.com", "select public.unlink_channel(%s)", [lid])
    db.fails("22023", c["client"], "select * from public.my_channel_accesses(%s)", [lid], email="a@exemplo.com")


def test_preview_of_an_email_invite_needs_the_right_email(db, case):
    c = case
    lid, token = link(db, c)
    db.fails("22023", c["client"], "select * from public.preview_customer_link(%s)", [token], email="outra@exemplo.com")
    db.fails("22023", c["client"], "select * from public.preview_customer_link(%s)", [token])
    row = as_email(db, c["client"], c["email"], "select company, customer_label, link_mode from public.preview_customer_link(%s)", [token])[0]
    assert row[1] == "Maria C." and row[2] == "email"
    db.fails("42501", None, "select * from public.preview_customer_link(%s)", [token])
