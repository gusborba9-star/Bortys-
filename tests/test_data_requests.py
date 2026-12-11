"""J1b: pedidos dos titulares, caixa com prazo de 15 dias, exportação e exclusão que tranca o histórico."""
import uuid

import psycopg
import pytest

from conftest import uid
from test_channel_sentinel import checkin, old_customer, sentinel
from test_channel_sla import queue
from test_channel_thread import reply, say, started
from test_customer_channel import _n, accept, as_email, case, link  # noqa: F401
from test_customer_portfolio import provision

PRIV = ["privacy.manage"]


@pytest.fixture
def priv(db, case):
    k = next(_n) * 10
    user, membership, _ = db.member(case["tenant"], case["owner"], 762001 + k, PRIV, role_key=f"priv{k}")
    case["priv"] = user
    case["priv_m"] = membership
    return case


def open_request(db, c, lid, kind="deletion", note=None):
    return str(as_email(db, c["client"], c["email"], "select public.request_my_data_right(%s, %s, %s)", [lid, kind, note])[0][0])


def inbox(db, c, scope="open", who="priv"):
    return db.run(c[who], "select * from public.data_requests_list(%s, %s)", [c["tenant"], scope])


def age(db, request, days):
    db.admin("update public.data_requests set created_at = now() - %s * interval '1 day', due_at = now() - %s * interval '1 day' + interval '15 days' where id = %s",
             [days, days, request])


def mine(db, c):
    return as_email(db, c["client"], c["email"], "select * from public.my_privacy_requests()")


def resolve(db, c, rid, outcome="done", reason="answered", note=None, who="priv"):
    return db.run(c[who], "select public.resolve_data_request(%s, %s, %s, %s, %s)", [c["tenant"], rid, outcome, reason, note])


def erase(db, c, rid, who="priv"):
    return db.one(c[who], "select public.execute_erasure(%s, %s)", [c["tenant"], rid])


def other_company(db):
    tenant, owner, _ = provision(db, "shared")
    return tenant, owner


# ───────────── entrada ─────────────
def test_patient_opens_a_request_that_reaches_the_company_inbox(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "access", "Quero uma cópia")
    rows = inbox(db, c)
    assert len(rows) == 1
    r = rows[0]
    assert str(r[0]) == rid and r[3] == "access" and r[4] == "channel" and r[5] == "Quero uma cópia" and r[6] == "open" and r[9] == "ok"
    assert (r[8] - r[7]).days == 15
    ev = db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'data_request_opened'", [c["tenant"]])
    assert ev == [(1,)]


def test_request_validation_and_one_open_per_kind(db, priv):
    c = priv
    lid = started(db, c)
    for bad in (None, "tudo", "DELETION", ""):
        db.fails("22023", c["client"], "select public.request_my_data_right(%s, %s)", [lid, bad], email=c["email"])
    db.fails("22023", c["client"], "select public.request_my_data_right(%s, 'access', %s)", [lid, "x" * 501], email=c["email"])
    open_request(db, c, lid, "access")
    db.fails("22023", c["client"], "select public.request_my_data_right(%s, 'access')", [lid], email=c["email"])
    open_request(db, c, lid, "export")  # outro tipo pode
    assert len(inbox(db, c)) == 2


def test_after_an_answer_the_same_kind_can_be_asked_again(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    resolve(db, c, rid, "done", "answered")
    open_request(db, c, lid, "access")
    assert len(inbox(db, c)) == 1 and len(inbox(db, c, "all")) == 2


def test_only_the_owner_of_the_link_opens_requests(db, priv):
    c = priv
    lid = started(db, c)
    db.fails("22023", uid(762900), "select public.request_my_data_right(%s, 'access')", [lid], email="outro@exemplo.com")
    db.fails("42501", None, "select public.request_my_data_right(%s, 'access')", [lid])
    db.fails("22023", c["boss"], "select public.request_my_data_right(%s, 'access')", [lid])  # equipe não pede pelo paciente
    assert inbox(db, c) == []


def test_company_registers_what_the_holder_asked_at_the_counter(db, priv):
    c = priv
    rid = str(db.one(c["priv"], "select public.register_data_request(%s, %s, 'correction', 'Telefone errado')", [c["tenant"], c["customer"]]))
    r = inbox(db, c)[0]
    assert str(r[0]) == rid and r[4] == "counter" and r[3] == "correction"
    db.fails("22023", c["priv"], "select public.register_data_request(%s, %s, 'correction')", [c["tenant"], c["customer"]])
    db.fails("22023", c["priv"], "select public.register_data_request(%s, %s, 'outro')", [c["tenant"], c["customer"]])
    db.fails("22023", c["priv"], "select public.register_data_request(%s, %s, 'access')", [c["tenant"], str(uuid.uuid4())])
    db.fails("42501", c["pro"], "select public.register_data_request(%s, %s, 'access')", [c["tenant"], c["customer"]])
    db.fails("42501", c["boss"], "select public.register_data_request(%s, %s, 'access')", [c["tenant"], c["customer"]])


def test_counter_request_for_a_merged_customer_is_refused(db, priv):
    c = priv
    other = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Maria Cliente')", [c["tenant"], other])
    db.admin("update public.customers set merged_into = %s, merged_at = now() where id = %s", [other, c["customer"]])
    db.fails("22023", c["priv"], "select public.register_data_request(%s, %s, 'access')", [c["tenant"], c["customer"]])


# ───────────── prazo e alertas ─────────────
def test_alert_states_follow_the_fifteen_day_deadline(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    seen = {}
    for days in (0, 9, 10, 13, 14, 14.9, 16, 40):
        age(db, rid, days)
        seen[days] = inbox(db, c)[0][9]
    assert seen == {0: "ok", 9: "ok", 10: "soon", 13: "soon", 14: "urgent", 14.9: "urgent", 16: "overdue", 40: "overdue"}


def test_deadline_is_exactly_fifteen_days_and_cannot_be_stretched(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid)
    db.admin_fails("23514", "update public.data_requests set due_at = due_at + interval '1 day' where id = %s", [rid])


def test_resolved_requests_have_no_alert_and_leave_the_open_list(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    age(db, rid, 20)
    resolve(db, c, rid, "done", "answered")
    assert inbox(db, c) == []
    assert inbox(db, c, "all")[0][9] is None


def test_inbox_is_ordered_by_reiteration_then_deadline(db, priv):
    c = priv
    lid = started(db, c)
    a = open_request(db, c, lid, "access")
    b = open_request(db, c, lid, "export")
    age(db, a, 5)
    age(db, b, 30)
    assert [str(r[0]) for r in inbox(db, c)] == [b, a]
    age(db, a, 20)
    as_email(db, c["client"], c["email"], "select public.reiterate_my_data_request(%s)", [a])
    assert [str(r[0]) for r in inbox(db, c)] == [a, b]


def test_inbox_scope_and_permission(db, priv):
    c = priv
    db.fails("22023", c["priv"], "select * from public.data_requests_list(%s, 'tudo')", [c["tenant"]])
    db.fails("22023", c["priv"], "select * from public.data_requests_list(%s, null)", [c["tenant"]])
    for who in ("pro", "boss"):
        db.fails("42501", c[who], "select * from public.data_requests_list(%s)", [c["tenant"]])
    db.fails("42501", c["client"], "select * from public.data_requests_list(%s)", [c["tenant"]], email=c["email"])
    db.fails("42501", None, "select * from public.data_requests_list(%s)", [c["tenant"]])
    assert db.run(c["owner"], "select * from public.data_requests_list(%s)", [c["tenant"]]) == []
    read_audit = db.admin(
        "select after from public.audit_events where tenant_id = %s and action = 'data_requests_list_viewed' and entity_id = %s",
        [c["tenant"], c["tenant"]],
    )
    assert read_audit == [({"rows": 0, "scope": "open"},)]


# ───────────── resposta ─────────────
def test_resolution_rules(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "correction")
    for outcome, reason, note in [("done", "legal_hold", None), ("done", None, None), ("done", "erased", None), ("refused", "answered", "x"),
                                  ("refused", "other", None), ("refused", "other", "  "), ("talvez", "answered", None), (None, "answered", None)]:
        db.fails("22023", c["priv"], "select public.resolve_data_request(%s, %s, %s, %s, %s)", [c["tenant"], rid, outcome, reason, note])
    db.fails("22023", c["priv"], "select public.resolve_data_request(%s, %s, 'done', 'corrected', %s)", [c["tenant"], rid, "y" * 501])
    resolve(db, c, rid, "refused", "identity_unconfirmed", "Não confirmamos quem pediu")
    r = inbox(db, c, "all")[0]
    assert r[6] == "refused" and r[12] == "identity_unconfirmed" and r[13] == "Não confirmamos quem pediu" and r[14] is not None
    db.fails("22023", c["priv"], "select public.resolve_data_request(%s, %s, 'done', 'answered', null)", [c["tenant"], rid])  # já respondido
    assert mine(db, c)[0][4] == "refused" and mine(db, c)[0][11] == "Não confirmamos quem pediu"


def test_deletion_is_not_answered_without_erasing(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "deletion")
    db.fails("22023", c["priv"], "select public.resolve_data_request(%s, %s, 'done', 'answered', null)", [c["tenant"], rid])
    resolve(db, c, rid, "refused", "legal_hold", "Há obrigação legal de guarda de tudo")  # recusar é possível, com explicação
    assert inbox(db, c) == []


def test_resolution_is_audited_and_needs_the_permission(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    for who in ("pro", "boss"):
        db.fails("42501", c[who], "select public.resolve_data_request(%s, %s, 'done', 'answered', null)", [c["tenant"], rid])
    db.fails("22023", c["priv"], "select public.resolve_data_request(%s, %s, 'done', 'answered', null)", [c["tenant"], str(uuid.uuid4())])
    resolve(db, c, rid)
    rows = db.admin("select after ->> 'outcome', after ->> 'reason' from public.audit_events where tenant_id = %s and action = 'data_request_resolved'", [c["tenant"]])
    assert rows == [("done", "answered")]
    assert db.admin("select resolved_by from public.data_requests where id = %s", [rid]) == [(c["priv_m"],)]


# ───────────── titular acompanha ─────────────
def test_patient_follows_the_request_and_sees_a_neutral_status_after_the_deadline(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    r = mine(db, c)[0]
    assert str(r[0]) == rid and r[2] == "access" and r[4] == "open" and r[7] is False and r[9] is None
    age(db, rid, 16)
    r = mine(db, c)[0]
    assert r[4] == "overdue" and r[7] is True
    db.run(c["owner"], "select public.set_company_privacy_contact(%s, 'Encarregado@Clinica.exemplo.com ')", [c["tenant"]])
    assert mine(db, c)[0][9] == "encarregado@clinica.exemplo.com"


def test_patient_only_sees_own_requests(db, priv):
    c = priv
    lid = started(db, c)
    open_request(db, c, lid, "access")
    assert as_email(db, uid(762950), "outro@exemplo.com", "select * from public.my_privacy_requests()") == []
    db.fails("42501", None, "select * from public.my_privacy_requests()")
    assert db.run(c["boss"], "select * from public.my_privacy_requests()") == []


def test_reiterating_needs_an_overdue_request_and_only_once_a_day(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    sql = "select public.reiterate_my_data_request(%s)"
    db.fails("22023", c["client"], sql, [rid], email=c["email"])  # ainda no prazo
    age(db, rid, 16)
    as_email(db, c["client"], c["email"], sql, [rid])
    db.fails("22023", c["client"], sql, [rid], email=c["email"])  # uma por dia
    r = mine(db, c)[0]
    assert r[7] is False and r[8] == 1
    db.admin("update public.data_requests set reiterated_at = now() - interval '25 hours' where id = %s", [rid])
    assert mine(db, c)[0][7] is True
    as_email(db, c["client"], c["email"], sql, [rid])
    assert mine(db, c)[0][8] == 2
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'data_request_reiterated'", [c["tenant"]]) == [(2,)]
    assert inbox(db, c)[0][10] == 2


def test_only_the_holder_reiterates_and_closed_requests_do_not(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    age(db, rid, 16)
    sql = "select public.reiterate_my_data_request(%s)"
    db.fails("22023", uid(762960), sql, [rid], email="outro@exemplo.com")
    db.fails("22023", c["priv"], sql, [rid])
    db.fails("22023", c["client"], sql, [str(uuid.uuid4())], email=c["email"])
    resolve(db, c, rid)
    db.fails("22023", c["client"], sql, [rid], email=c["email"])


def test_privacy_contact_is_validated_audited_and_permissioned(db, priv):
    c = priv
    for bad in ("sem-arroba", "a@b", "x@y.z " + "w" * 260):
        db.fails("22023", c["owner"], "select public.set_company_privacy_contact(%s, %s)", [c["tenant"], bad])
    db.fails("42501", c["priv"], "select public.set_company_privacy_contact(%s, 'a@b.co')", [c["tenant"]])
    db.run(c["owner"], "select public.set_company_privacy_contact(%s, 'dpo@empresa.exemplo.com')", [c["tenant"]])
    db.run(c["owner"], "select public.set_company_privacy_contact(%s, 'dpo@empresa.exemplo.com')", [c["tenant"]])
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'company_privacy_contact_set'", [c["tenant"]]) == [(1,)]
    db.run(c["owner"], "select public.set_company_privacy_contact(%s, null)", [c["tenant"]])
    assert db.admin("select privacy_contact from public.tenants where id = %s", [c["tenant"]]) == [(None,)]


def test_requests_are_rate_limited_per_person(db, priv):
    c = priv
    ids = [str(uuid.uuid4()) for _ in range(21)]
    for i in ids:
        db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Cliente')", [c["tenant"], i])
    for i in ids[:20]:
        db.run(c["priv"], "select public.register_data_request(%s, %s, 'access')", [c["tenant"], i])
    db.fails("53400", c["priv"], "select public.register_data_request(%s, %s, 'access')", [c["tenant"], ids[20]])


# ───────────── exportação ─────────────
def test_export_gives_the_holders_own_content_and_nothing_of_the_team(db, priv):
    c = priv
    lid = started(db, c)
    say(db, c, lid, "Estou melhor depois da consulta", "report")
    reply(db, c, lid, "Que bom, até a próxima")
    checkin(db, c, lid)
    db.admin("update public.customers set phone = '11999990000', email = 'maria@exemplo.com', birth_date = date '1990-02-03' where id = %s", [c["customer"]])
    v = db.one(c["priv"], "select public.customer_data_export(%s, %s)", [c["tenant"], c["customer"]])
    assert v["customer"]["birth_date"] == "1990-02-03"
    assert v["customer"]["name"] == "Maria Cliente" and v["customer"]["phone"] == "11999990000" and v["customer"]["email"] == "maria@exemplo.com"
    assert [x["body"] for x in v["reports"]] == ["Estou melhor depois da consulta"]
    assert [x["body"] for x in v["replies"]] == ["Que bom, até a próxima"]
    assert len(v["checkins"]) == 1
    assert set(v) == {"customer", "assets", "consents", "reports", "replies", "checkins", "plans", "tasks", "closures", "automation_tasks"}
    text = str(v)
    assert str(c["boss_m"]) not in text and str(c["boss"]) not in text  # nada que identifique a equipe
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'customer_data_exported'", [c["tenant"]]) == [(1,)]


def test_export_is_closed_to_others_and_to_other_companies(db, priv):
    c = priv
    for who in ("pro", "boss"):
        db.fails("42501", c[who], "select public.customer_data_export(%s, %s)", [c["tenant"], c["customer"]])
    db.fails("22023", c["priv"], "select public.customer_data_export(%s, %s)", [c["tenant"], str(uuid.uuid4())])
    tenant2, owner2 = other_company(db)
    db.fails("22023", owner2, "select public.customer_data_export(%s, %s)", [tenant2, c["customer"]])
    db.fails("42501", owner2, "select public.customer_data_export(%s, %s)", [c["tenant"], c["customer"]])
    db.fails("42501", None, "select public.customer_data_export(%s, %s)", [c["tenant"], c["customer"]])


def test_other_company_cannot_read_or_resolve_these_requests(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid)
    tenant2, owner2 = other_company(db)
    assert db.run(owner2, "select * from public.data_requests_list(%s, 'all')", [tenant2]) == []
    db.fails("42501", owner2, "select * from public.data_requests_list(%s)", [c["tenant"]])
    db.fails("22023", owner2, "select public.resolve_data_request(%s, %s, 'refused', 'other', 'x')", [tenant2, rid])
    db.fails("22023", owner2, "select public.execute_erasure(%s, %s)", [tenant2, rid])


# ───────────── exclusão ─────────────
def populated(db, c):
    """Cliente com vínculo ativo, relato, conversa, check-in, plano, tarefa, compartilhamento e consentimentos."""
    lid = started(db, c)
    db.admin("update public.customers set phone = '11999990000', email = 'maria@exemplo.com' where id = %s", [c["customer"]])
    say(db, c, lid, "Estou melhor", "report")
    reply(db, c, lid, "Que bom", close=False)
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'marketing', true)", [lid])
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'survey', true)", [lid])
    share = str(db.one(c["owner"], "select public.create_customer_share(%s, %s, 'contador@exemplo.com', %s, 7)", [c["tenant"], c["customer"], ["requests", "quotes"]]))
    return lid, share


def test_erasure_clears_the_accessory_ends_access_and_locks_the_rest(db, priv):
    c = priv
    lid, share = populated(db, c)
    task = db.admin("select count(*) from public.care_tasks where customer_id = %s and status = 'open'", [c["customer"]])[0][0]
    assert task >= 0
    rid = open_request(db, c, lid, "deletion", "Quero sair")
    until = erase(db, c, rid)
    row = db.admin("select phone, email, name, erased_at is not null, erasure_request::text, retain_until from public.customers where id = %s", [c["customer"]])[0]
    assert row[0] is None and row[1] is None and row[2] == "Maria Cliente" and row[3] is True and row[4] == rid and row[5] == until
    years = db.admin("select extract(year from age(%s::timestamptz, now()))", [until])[0][0]
    assert 19 <= years <= 20  # empresa da saúde: 20 anos
    link_row = db.admin("select status, ended_at is not null, email, user_id is not null from public.customer_links where id = %s", [lid])[0]
    assert link_row == ("revoked", True, "removido@invalido.test", True)
    assert db.admin("select revoked_at is not null from public.customer_shares where id = %s", [share]) == [(True,)]
    latest = db.admin("select distinct on (purpose, channel) purpose, granted from public.consent_records where customer_id = %s order by purpose, channel, recorded_at desc, id desc", [c["customer"]])
    assert dict(latest)["marketing"] is False and dict(latest)["survey"] is False
    assert db.admin("select count(*) from public.care_tasks where customer_id = %s and status = 'open'", [c["customer"]]) == [(0,)]
    req = db.admin("select status, resolution from public.data_requests where id = %s", [rid])
    assert req == [("done", "erased")]
    a = db.admin("select after ->> 'retain_until' is not null, (after ->> 'links_ended')::int, (after ->> 'shares_revoked')::int from public.audit_events where tenant_id = %s and action = 'customer_erased'", [c["tenant"]])
    assert a == [(True, 1, 1)]


def test_erasure_also_reaches_plans_entry_requests_and_old_invitations(db, priv):
    c = priv
    lid, _ = populated(db, c)
    plan = str(db.admin("insert into public.care_plans (tenant_id, customer_id, title, status, started_on, created_by)"
                        " values (%s, %s, 'Acompanhamento', 'active', current_date, %s) returning id", [c["tenant"], c["customer"], c["boss"]])[0][0])
    entry = db.admin("insert into public.channel_entries (tenant_id, code, label, created_by) values (%s, replace(gen_random_uuid()::text, '-', ''), 'Balcão', %s) returning id",
                     [c["tenant"], c["boss"]])[0][0]
    req = str(db.admin("insert into public.channel_requests (tenant_id, entry_id, user_id, linked_email, name, phone, customer_id)"
                       " values (%s, %s, %s, 'maria@exemplo.com', 'Maria Cliente', '11999990000', %s) returning id", [c["tenant"], entry, c["client"], c["customer"]])[0][0])
    old = str(db.admin("insert into public.customer_links (tenant_id, customer_id, email, token_hash, status, expires_at, ended_at, created_by, created_member)"
                       " values (%s, %s, 'antigo@exemplo.com', gen_random_uuid()::text::bytea, 'revoked', now() + interval '1 day', now(), %s, %s) returning id",
                       [c["tenant"], c["customer"], c["boss"], c["owner_m"] if "owner_m" in c else c["priv_m"]])[0][0])
    rid = open_request(db, c, lid, "deletion")
    erase(db, c, rid)
    assert db.admin("select status, ended_at is not null from public.care_plans where id = %s", [plan]) == [("cancelled", True)]
    assert db.admin("select name, phone, linked_email from public.channel_requests where id = %s", [req]) == [("Titular removido", None, "removido@invalido.test")]
    assert db.admin("select email from public.customer_links where id = %s", [old]) == [("removido@invalido.test",)]


def test_patient_still_sees_the_answer_after_access_ends(db, priv):
    c = priv
    lid, _ = populated(db, c)
    rid = open_request(db, c, lid, "deletion")
    until = erase(db, c, rid)
    r = mine(db, c)[0]
    assert r[4] == "done" and r[10] == "erased" and r[12] == until and r[7] is False
    db.fails("22023", c["client"], "select * from public.my_channel_thread(%s)", [lid], email=c["email"])
    db.fails("22023", c["client"], "select public.send_channel_report(%s, 'report', 'oi')", [lid], email=c["email"])
    assert as_email(db, c["client"], c["email"], "select * from public.my_channel_companies()") == []


def test_retained_history_stays_for_the_company_but_takes_no_new_writes(db, priv):
    c = priv
    lid, _ = populated(db, c)
    erase(db, c, open_request(db, c, lid, "deletion"))
    assert db.admin("select count(*) from public.customer_reports where customer_id = %s", [c["customer"]]) == [(1,)]
    assert db.admin("select count(*) from public.channel_replies where customer_id = %s", [c["customer"]]) == [(1,)]
    # nenhuma escrita nova por nenhum caminho: função, tabela comum ou cadastro
    db.fails("42501", c["boss"], "select public.create_customer_link(%s, %s, 'maria@exemplo.com')", [c["tenant"], c["customer"]])
    db.fails("22023", c["boss"], "select public.reply_channel(%s, %s, 'oi', true)", [c["tenant"], lid])  # o vínculo foi encerrado
    db.fails("42501", c["owner"], "update public.customers set name = 'Outro Nome' where tenant_id = %s and id = %s", [c["tenant"], c["customer"]])
    db.fails("42501", c["owner"], "delete from public.customers where tenant_id = %s and id = %s", [c["tenant"], c["customer"]])
    db.fails("42501", c["owner"], "insert into public.customer_assets (tenant_id, legal_entity_id, customer_id, kind, label) select tenant_id, legal_entity_id, id, 'pet', 'Rex' from public.customers where id = %s", [c["customer"]])
    assert db.admin("select name from public.customers where id = %s", [c["customer"]]) == [("Maria Cliente",)]


def test_viewing_the_locked_file_is_still_logged(db, priv):
    c = priv
    lid, _ = populated(db, c)
    erase(db, c, open_request(db, c, lid, "deletion"))
    before = db.admin("select count(*) from public.customer_accesses where customer_id = %s", [c["customer"]])[0][0]
    db.run(c["owner"], "select public.record_customer_view(%s, %s)", [c["tenant"], c["customer"]])
    assert db.admin("select count(*) from public.customer_accesses where customer_id = %s", [c["customer"]])[0][0] == before + 1
    # a guarda continua pedindo auditoria: o acesso ao arquivo trancado fica registrado e visível ao dono
    assert db.run(c["owner"], "select * from public.customer_access_log(%s, %s)", [c["tenant"], c["customer"]])


def test_the_company_can_still_export_a_locked_file_for_its_defense(db, priv):
    c = priv
    lid, _ = populated(db, c)
    erase(db, c, open_request(db, c, lid, "deletion"))
    v = db.one(c["priv"], "select public.customer_data_export(%s, %s)", [c["tenant"], c["customer"]])
    assert v["customer"]["phone"] is None and len(v["reports"]) == 1


def test_erasure_retention_follows_the_company_type(db, priv):
    c = priv
    db.admin("update public.tenants set care_sector = 'other' where id = %s", [c["tenant"]])
    lid = started(db, c)
    until = erase(db, c, open_request(db, c, lid, "deletion"))
    years = db.admin("select extract(year from age(%s::timestamptz, now()))", [until])[0][0]
    assert 4 <= years <= 5


def test_retention_counts_from_the_last_record_not_from_the_request(db, priv):
    c = priv
    lid = started(db, c)
    say(db, c, lid, "Último relato", "report")
    db.admin("alter table public.customers disable trigger a_immutable")
    db.admin("update public.customers set created_at = now() - interval '3 years' where id = %s", [c["customer"]])
    db.admin("alter table public.customers enable trigger a_immutable")
    db.admin("update public.customer_reports set created_at = now() - interval '2 years' where customer_id = %s", [c["customer"]])
    db.admin("update public.care_tasks set created_at = now() - interval '2 years' where customer_id = %s", [c["customer"]])
    db.admin("update public.channel_replies set created_at = now() - interval '2 years' where customer_id = %s", [c["customer"]])
    until = erase(db, c, open_request(db, c, lid, "deletion"))
    gap = db.admin("select extract(epoch from (%s::timestamptz - (now() - interval '2 years' + interval '20 years'))) / 86400", [until])[0][0]
    assert abs(float(gap)) < 3  # 20 anos depois do último registro (há 2 anos)


def test_erasure_is_refused_while_the_company_still_owes_the_person_something(db, priv):
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "deletion")
    unit = db.admin("select id from public.units where tenant_id = %s limit 1", [c["tenant"]])[0][0]
    entity = db.admin("select legal_entity_id from public.customers where id = %s", [c["customer"]])[0][0]
    db.admin("insert into public.service_requests (tenant_id, unit_id, legal_entity_id, customer_id, summary) values (%s, %s, %s, %s, 'Revisão')",
             [c["tenant"], unit, entity, c["customer"]])
    db.fails("22023", c["priv"], "select public.execute_erasure(%s, %s)", [c["tenant"], rid])
    assert db.admin("select erased_at is null from public.customers where id = %s", [c["customer"]]) == [(True,)]
    assert db.admin("select status from public.customer_links where id = %s", [lid]) == [("active",)]
    db.admin("update public.service_requests set status = 'cancelled' where customer_id = %s", [c["customer"]])
    # orçamento e reserva em aberto também seguram a exclusão
    db.admin("insert into public.quotes (tenant_id, unit_id, legal_entity_id, customer_id, status) values (%s, %s, %s, %s, 'draft')",
             [c["tenant"], unit, entity, c["customer"]])
    db.fails("22023", c["priv"], "select public.execute_erasure(%s, %s)", [c["tenant"], rid])
    db.admin("update public.quotes set status = 'cancelled' where customer_id = %s", [c["customer"]])
    resource = str(uuid.uuid4())
    db.admin("insert into public.resources (tenant_id, unit_id, id, name) values (%s, %s, %s, 'Sala')", [c["tenant"], unit, resource])
    db.admin("insert into public.bookings (tenant_id, unit_id, legal_entity_id, resource_id, customer_id, starts_at, ends_at, status) "
             "values (%s, %s, %s, %s, %s, now() + interval '1 day', now() + interval '1 day 1 hour', 'confirmed')",
             [c["tenant"], unit, entity, resource, c["customer"]])
    db.fails("22023", c["priv"], "select public.execute_erasure(%s, %s)", [c["tenant"], rid])
    db.admin("update public.bookings set status = 'cancelled' where customer_id = %s", [c["customer"]])
    # ordem de serviço em andamento também segura a exclusão
    db.admin("insert into public.work_orders (tenant_id, unit_id, legal_entity_id, customer_id) values (%s, %s, %s, %s)",
             [c["tenant"], unit, entity, c["customer"]])
    db.fails("22023", c["priv"], "select public.execute_erasure(%s, %s)", [c["tenant"], rid])
    assert db.admin("select erased_at is null from public.customers where id = %s", [c["customer"]]) == [(True,)]
    db.admin("update public.work_orders set status = 'cancelled' where customer_id = %s", [c["customer"]])
    erase(db, c, rid)


def test_the_erasure_key_does_not_outlive_the_erasure(db, priv):
    """Na mesma transação, depois de excluir, a chave local da trava volta a ficar desligada."""
    c = priv
    lid = started(db, c)
    rid = open_request(db, c, lid, "deletion")
    with db.session(c["priv"]) as conn:
        conn.execute("select public.execute_erasure(%s, %s)", [c["tenant"], rid])
        key = conn.execute("select coalesce(current_setting('app.erasing', true), '')").fetchone()[0]
    assert key != "on"


def test_only_open_deletion_requests_can_be_executed_once_by_the_right_people(db, priv):
    c = priv
    lid = started(db, c)
    acc = open_request(db, c, lid, "access")
    db.fails("22023", c["priv"], "select public.execute_erasure(%s, %s)", [c["tenant"], acc])
    db.fails("22023", c["priv"], "select public.execute_erasure(%s, %s)", [c["tenant"], str(uuid.uuid4())])
    rid = open_request(db, c, lid, "deletion")
    for who in ("pro", "boss"):
        db.fails("42501", c[who], "select public.execute_erasure(%s, %s)", [c["tenant"], rid])
    db.fails("42501", c["client"], "select public.execute_erasure(%s, %s)", [c["tenant"], rid], email=c["email"])
    db.fails("42501", None, "select public.execute_erasure(%s, %s)", [c["tenant"], rid])
    erase(db, c, rid)
    db.fails("22023", c["priv"], "select public.execute_erasure(%s, %s)", [c["tenant"], rid])


def test_a_customer_cannot_be_erased_twice_through_another_request(db, priv):
    c = priv
    rid1 = str(db.one(c["priv"], "select public.register_data_request(%s, %s, 'deletion')", [c["tenant"], c["customer"]]))
    erase(db, c, rid1)
    rid2 = str(db.admin("insert into public.data_requests (tenant_id, customer_id, kind, source, due_at, created_at) "
                        "values (%s, %s, 'deletion', 'counter', now() + interval '15 days', now()) returning id", [c["tenant"], c["customer"]])[0][0])
    db.fails("22023", c["priv"], "select public.execute_erasure(%s, %s)", [c["tenant"], rid2])


def test_erasure_columns_are_not_for_the_app_to_write(db, priv):
    c = priv
    db.fails("42501", c["owner"], "update public.customers set erased_at = now(), retain_until = now() + interval '1 year', erasure_request = gen_random_uuid() where tenant_id = %s and id = %s", [c["tenant"], c["customer"]])
    entity = db.admin("select legal_entity_id from public.customers where id = %s", [c["customer"]])[0][0]
    db.fails("42501", c["owner"], "insert into public.customers (tenant_id, legal_entity_id, name, erased_at, retain_until, erasure_request) values (%s, %s, 'Novo', now(), now(), gen_random_uuid())", [c["tenant"], entity])


def test_erasure_does_not_touch_other_customers_of_the_company(db, priv):
    c = priv
    other = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name, phone) values (%s, %s, 'Joana', '1133334444')", [c["tenant"], other])
    lid = started(db, c)
    erase(db, c, open_request(db, c, lid, "deletion"))
    assert db.admin("select phone, erased_at is null from public.customers where id = %s", [other]) == [("1133334444", True)]
    db.run(c["pro"], "update public.customers set name = 'Joana Silva' where tenant_id = %s and id = %s", [c["tenant"], other])
    db.run(c["boss"], "select public.create_customer_link(%s, %s, 'joana@exemplo.com')", [c["tenant"], other])


def test_every_table_with_a_customer_has_the_erasure_lock_except_the_access_trail(db):
    rows = db.admin(
        """select c.table_name from information_schema.columns c
           join information_schema.tables x on x.table_schema = c.table_schema and x.table_name = c.table_name
           where c.table_schema = 'public' and c.column_name = 'customer_id' and x.table_type = 'BASE TABLE'
             and exists (select 1 from information_schema.columns k where k.table_schema = 'public' and k.table_name = c.table_name and k.column_name = 'tenant_id')
             and not exists (select 1 from pg_trigger g where g.tgrelid = ('public.' || c.table_name)::regclass and g.tgname = 'b_guard_erased')
           order by 1""")
    assert [r[0] for r in rows] == ["customer_accesses", "data_requests"]


def test_internal_erasure_helpers_are_not_callable_by_clients(db, priv):
    c = priv
    for sql in ("select app.require_privacy(gen_random_uuid())",):
        with pytest.raises(psycopg.Error):
            db.run(c["owner"], sql)


def test_an_erased_customer_leaves_the_queue_and_the_sentinel(db, priv):
    c = priv
    lid, _ = populated(db, c)
    say(db, c, lid, "Mais uma pergunta", "question")
    assert queue(db, c) != []  # antes da exclusão a conversa aberta aparece na fila
    erase(db, c, open_request(db, c, lid, "deletion"))
    assert queue(db, c) == []
    assert [r for r in sentinel(db, c) if str(r[0]) == c["customer"]] == []


def test_a_minor_in_health_is_kept_twenty_years_from_the_eighteenth_birthday(db, priv):
    c = priv
    db.admin("update public.customers set birth_date = (now() - interval '10 years')::date where id = %s", [c["customer"]])
    lid = started(db, c)
    until = erase(db, c, open_request(db, c, lid, "deletion"))
    years = float(db.admin("select extract(epoch from (%s::timestamptz - now())) / 31557600", [until])[0][0])
    assert 27.5 <= years <= 28.5  # 8 anos até os 18 + 20 anos de guarda


def test_the_adult_rule_does_not_shorten_nor_apply_outside_health(db, priv):
    c = priv
    db.admin("update public.customers set birth_date = (now() - interval '10 years')::date where id = %s", [c["customer"]])
    db.admin("update public.tenants set care_sector = 'other' where id = %s", [c["tenant"]])
    lid = started(db, c)
    until = erase(db, c, open_request(db, c, lid, "deletion"))
    years = float(db.admin("select extract(epoch from (%s::timestamptz - now())) / 31557600", [until])[0][0])
    assert 4.5 <= years <= 5.5


def test_an_adult_is_not_pushed_later_by_the_birth_date(db, priv):
    c = priv
    db.admin("update public.customers set birth_date = date '1980-05-05' where id = %s", [c["customer"]])
    lid = started(db, c)
    until = erase(db, c, open_request(db, c, lid, "deletion"))
    years = float(db.admin("select extract(epoch from (%s::timestamptz - now())) / 31557600", [until])[0][0])
    assert 19.5 <= years <= 20.5


def test_birth_date_is_range_checked(db, priv):
    c = priv
    db.admin_fails("23514", "update public.customers set birth_date = date '1800-01-01' where id = %s", [c["customer"]])


# ───────────── limpeza física ao fim da guarda (J2) ─────────────
def purge(db):
    return db.admin("select app.purge_expired()")[0][0]


def content_rows(db, c):
    return db.admin("""select (select count(*) from public.customer_reports where customer_id = %(c)s),
                              (select count(*) from public.conversations where customer_id = %(c)s),
                              (select count(*) from public.channel_replies where customer_id = %(c)s),
                              (select count(*) from public.customer_shares where customer_id = %(c)s),
                              (select count(*) from public.messages m join public.conversations v on v.tenant_id = m.tenant_id and v.id = m.conversation_id where v.customer_id = %(c)s)""", {"c": c["customer"]})[0]


def all_rows(db, c):
    """Linhas de conteúdo do titular em todas as tabelas com `customer_id`, menos as que ficam como prova."""
    total = 0
    for (name,) in db.admin("""select c.table_name from information_schema.columns c where c.table_schema = 'public' and c.column_name = 'customer_id'
                               and exists (select 1 from information_schema.columns k where k.table_schema = 'public' and k.table_name = c.table_name and k.column_name = 'tenant_id')
                               and c.table_name not in ('customer_accesses', 'data_requests', 'consent_records', 'customer_links', 'customer_guardians') order by 1"""):
        total += db.admin(f"select count(*) from public.{name} where customer_id = %s", [c["customer"]])[0][0]
    return total


def test_physical_purge_waits_for_the_deadline_then_deletes_the_content(db, priv):
    c = priv
    lid, _ = populated(db, c)
    unit = db.admin("select id from public.units where tenant_id = %s limit 1", [c["tenant"]])[0][0]
    conv = db.admin("insert into public.conversations (tenant_id, unit_id, customer_id, channel) values (%s, %s, %s, 'phone') returning id", [c["tenant"], unit, c["customer"]])[0][0]
    db.admin("insert into public.messages (tenant_id, unit_id, conversation_id, direction, body) values (%s, %s, %s, 'outbound', 'retorno')", [c["tenant"], unit, conv])
    db.admin("update public.customers set birth_date = '1990-05-01' where id = %s", [c["customer"]])
    rid = open_request(db, c, lid, "deletion")
    erase(db, c, rid)
    # linhas extras, inseridas pelo administrador depois da exclusão, para provar que a limpeza alcança todas as tabelas
    entity = db.admin("select legal_entity_id from public.customers where id = %s", [c["customer"]])[0][0]
    db.admin("insert into public.work_orders (tenant_id, unit_id, legal_entity_id, customer_id) values (%s, %s, %s, %s)", [c["tenant"], unit, entity, c["customer"]])
    db.admin("update public.work_orders set status = 'cancelled' where customer_id = %s", [c["customer"]])
    db.admin("insert into public.care_plans (tenant_id, customer_id, title, status, started_on, ended_at, created_by) values (%s, %s, 'Plano', 'cancelled', current_date, now(), %s)", [c["tenant"], c["customer"], c["boss"]])
    entry = db.admin("insert into public.channel_entries (tenant_id, code, label, created_by) values (%s, replace(gen_random_uuid()::text, '-', ''), 'Balcão', %s) returning id", [c["tenant"], c["boss"]])[0][0]
    db.admin("insert into public.channel_requests (tenant_id, entry_id, user_id, linked_email, name, customer_id) values (%s, %s, %s, 'x@exemplo.com', 'Titular removido', %s)", [c["tenant"], entry, c["client"], c["customer"]])
    assert all(n > 0 for n in content_rows(db, c)), content_rows(db, c)
    assert all_rows(db, c) >= 7
    assert purge(db)["purged"] == 0                      # a guarda ainda não venceu
    assert db.admin("select app.purge_customer(%s, %s)", [c["tenant"], c["customer"]]) == [(None,)]   # nem chamando direto
    assert max(content_rows(db, c)) > 0
    assert max(content_rows(db, c)) > 0
    db.admin("update public.customers set retain_until = now() - interval '1 day' where id = %s", [c["customer"]])
    assert purge(db)["purged"] == 1
    assert content_rows(db, c) == (0, 0, 0, 0, 0)
    assert all_rows(db, c) == 0
    assert db.admin("select name, birth_date is null, purged_at is not null from public.customers where id = %s", [c["customer"]]) == [("Titular removido", True, True)]
    # a prova fica
    assert db.admin("select count(*) > 0 from public.customer_links where customer_id = %s", [c["customer"]]) == [(True,)]
    assert db.admin("select count(*) > 0 from public.consent_records where customer_id = %s", [c["customer"]]) == [(True,)]
    assert db.admin("select count(*) from public.data_requests where customer_id = %s", [c["customer"]]) == [(1,)]
    assert db.admin("select count(*) from public.audit_events where action = 'customer_purged' and entity_id = %s", [str(c["customer"])]) == [(1,)]
    assert purge(db)["purged"] == 0                      # não repete
    assert db.admin("select app.purge_customer(%s, %s)", [c["tenant"], c["customer"]]) == [(None,)]   # nem chamando direto


def test_physical_purge_never_touches_a_customer_that_was_not_erased(db, priv):
    c = priv
    populated(db, c)
    before = content_rows(db, c)
    assert db.admin("select app.purge_customer(%s, %s)", [c["tenant"], c["customer"]]) == [(None,)]
    assert content_rows(db, c) == before
    assert db.admin("select name <> 'Titular removido' from public.customers where id = %s", [c["customer"]]) == [(True,)]


def test_physical_purge_removes_the_guardian_identity_but_keeps_the_declaration_proof(db, priv):
    c = priv
    lid, _ = populated(db, c)
    db.admin("""insert into public.customer_guardians (tenant_id, customer_id, link_id, relation, name, cpf, contact, case_ref,
                declaration_version, declared_ip, declared_by, status, ended_at, ended_reason)
                values (%s, %s, %s, 'curator', 'Joana Responsável', '52998224725', 'joana@exemplo.com', 'Processo 123',
                'v1', '203.0.113.9', %s, 'ended', now(), 'erased')""", [c["tenant"], c["customer"], lid, c["client"]])
    erase(db, c, open_request(db, c, lid, "deletion"))
    db.admin("update public.customers set retain_until = now() - interval '1 day' where id = %s", [c["customer"]])
    purge(db)
    assert db.admin("select name, cpf is null, contact is null, case_ref, declared_at is not null, declared_ip is not null from public.customer_guardians where customer_id = %s",
                    [c["customer"]]) == [("Responsável removido", True, True, "removido", True, True)]


def test_the_proof_is_kept_five_years_after_the_purge_and_then_deleted(db, priv):
    c = priv
    lid, _ = populated(db, c)
    db.run(c["owner"], "select public.record_customer_view(%s, %s)", [c["tenant"], c["customer"]])
    assert db.admin("select count(*) from public.customer_accesses where customer_id = %s", [c["customer"]]) == [(1,)]
    erase(db, c, open_request(db, c, lid, "deletion"))
    db.admin("update public.customers set retain_until = now() - interval '1 day' where id = %s", [c["customer"]])
    purge(db)
    assert db.admin("select count(*) from public.customer_accesses where customer_id = %s", [c["customer"]]) == [(1,)]   # a trilha fica
    db.admin("update public.customers set purged_at = now() - interval '4 years 11 months' where id = %s", [c["customer"]])
    assert purge(db)["evidence_expired"] == 0
    assert db.admin("select app.expire_evidence(%s, %s)", [c["tenant"], c["customer"]]) == [(False,)]   # nem chamando direto
    assert db.admin("select count(*) from public.customer_links where customer_id = %s", [c["customer"]]) != [(0,)]
    db.admin("update public.customers set purged_at = now() - interval '5 years 1 day' where id = %s", [c["customer"]])
    assert purge(db)["evidence_expired"] == 1
    assert db.admin("""select (select count(*) from public.customer_links where customer_id = %(c)s),
                             (select count(*) from public.data_requests where customer_id = %(c)s),
                             (select count(*) from public.customer_accesses where customer_id = %(c)s),
                             (select count(*) from public.channel_events where tenant_id = %(t)s and link_id = %(l)s),
                             (select count(*) from public.customers where id = %(c)s)""", {"c": c["customer"], "t": c["tenant"], "l": lid}) == [(0, 0, 0, 0, 1)]


def test_the_purge_is_closed_to_the_app(db, priv):
    c = priv
    for who in ("priv", "owner", "client"):
        db.fails("42501", c[who], "select app.purge_expired()")
    db.fails("42501", c["priv"], "select app.purge_customer(%s, %s)", [c["tenant"], c["customer"]])
