"""J1c: responsável por menor e por adulto sob curatela, declaração, maioridade e exclusão."""
import datetime
import uuid

import psycopg
import pytest

from test_channel_sentinel import checkin
from test_channel_thread import say, started
from test_customer_channel import _n, as_email, case  # noqa: F401
from test_customer_portfolio import provision
from test_data_requests import open_request

CPF = "52998224725"
CPF2 = "11144477735"
IP = "203.0.113.9"
STAFF = ["customers.read", "customers.write", "privacy.manage"]
DESK = ["customers.read", "customers.write"]


@pytest.fixture
def g(db, case):
    k = next(_n) * 10
    user, membership, _ = db.member(case["tenant"], case["owner"], 763001 + k, STAFF, role_key=f"gs{k}")
    desk, desk_m, _ = db.member(case["tenant"], case["owner"], 763002 + k, DESK, role_key=f"gd{k}")
    case["staff"], case["desk"], case["desk_m"] = user, desk, desk_m
    return case


def today(db):
    return db.admin("select (now() at time zone 'America/Sao_Paulo')::date")[0][0]


def years_ago(db, years, days=0):
    return db.admin("select ((now() at time zone 'America/Sao_Paulo')::date - make_interval(years => %s) - make_interval(days => %s))::date", [years, days])[0][0]


def birth(db, c, d):
    db.admin("update public.customers set birth_date = %s where id = %s", [d, c["customer"]])


def declare(db, c, lid, relation="parent", name="Ana Responsável", cpf=CPF, contact="ana@exemplo.test", ip=IP, born=None, case_ref=None):
    return str(as_email(db, c["client"], c["email"],
                        "select public.declare_guardian(%s, %s, %s, %s, %s, %s::inet, %s, %s)",
                        [lid, name, cpf, contact, relation, ip, born, case_ref])[0][0])


def declare_fails(db, c, lid, code="22023", **kw):
    with pytest.raises(psycopg.Error) as err:
        declare(db, c, lid, **kw)
    assert err.value.sqlstate == code, f"{err.value.sqlstate}: {err.value}"


def run_adulthood(db, c):
    return db.run(c["staff"], "select public.run_adulthood(%s)", [c["tenant"]])[0][0]


def guardian_rows(db, c):
    return db.admin("select relation, status, ended_reason, cpf, contact from public.customer_guardians where customer_id = %s order by declared_at", [c["customer"]])


def test_cpf_check_digits(db):
    ok = db.admin("select app.cpf_valid(%s), app.cpf_valid(%s)", [CPF, CPF2])[0]
    assert ok == (True, True)
    for bad in ("12345678900", "11111111111", "5299822472", "529982247250", "abcdefghijk", "52998224724", "52998224733", ""):
        assert db.admin("select app.cpf_valid(%s)", [bad])[0][0] is False
    assert db.admin("select app.cpf_valid(null)")[0][0] is False


def test_a_minor_needs_the_guardian_declaration_before_writing(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 10))
    db.fails("42501", c["client"], "select public.send_channel_report(%s, 'question', 'oi')", [lid], email=c["email"])
    gs = as_email(db, c["client"], c["email"], "select * from public.my_channel_guardianship(%s)", [lid])[0]
    assert gs[0] is True and gs[1] is False and gs[7] is True  # dependente, sem responsável, precisa declarar
    gid = declare(db, c, lid)
    assert say(db, c, lid)
    gs = as_email(db, c["client"], c["email"], "select * from public.my_channel_guardianship(%s)", [lid])[0]
    assert gs[0] is True and gs[1] is True and gs[2] == "parent" and gs[7] is False
    row = db.admin("select host(declared_ip), declared_by = %s::uuid, declared_at is not null, declaration_version, link_id = %s::uuid from public.customer_guardians where id = %s",
                   [c["client"], lid, gid])[0]
    assert row == (IP, True, True, "decl-1", True)


def test_the_checkin_answer_also_waits_for_the_declaration(db, g):
    c = g
    lid = started(db, c)
    cid = checkin(db, c, lid)
    birth(db, c, years_ago(db, 9))
    db.fails("42501", c["client"], "select public.answer_channel_checkin(%s, %s, 'ok', null)", [lid, cid], email=c["email"])
    declare(db, c, lid)
    as_email(db, c["client"], c["email"], "select public.answer_channel_checkin(%s, %s, 'ok', null)", [lid, cid])


def test_an_adult_without_curatorship_decides_for_themselves(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 40))
    assert say(db, c, lid)
    declare_fails(db, c, lid)
    declare_fails(db, c, lid, relation="curator", case_ref="Processo 123")
    gs = as_email(db, c["client"], c["email"], "select * from public.my_channel_guardianship(%s)", [lid])[0]
    assert gs[0] is False and gs[1] is False and gs[7] is False
    assert guardian_rows(db, c) == []


def test_the_declaration_is_validated(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 8))
    declare_fails(db, c, lid, cpf="12345678900")
    declare_fails(db, c, lid, cpf="11111111111")
    declare_fails(db, c, lid, name="Ab")
    declare_fails(db, c, lid, name="   ")
    declare_fails(db, c, lid, contact="x")
    declare_fails(db, c, lid, relation="tio")
    declare_fails(db, c, lid, relation=None)
    declare_fails(db, c, lid, ip=None)
    declare_fails(db, c, lid, relation="curator")  # curador sem número do processo
    declare_fails(db, c, lid, case_ref="ab", relation="curator")
    declare_fails(db, c, lid, name="x" * 121)
    assert guardian_rows(db, c) == []
    declare(db, c, lid, cpf="529.982.247-25")  # pontuação é aceita
    assert guardian_rows(db, c)[0][3] == CPF


def test_birth_date_is_required_to_declare_for_a_minor_and_is_set_once(db, g):
    c = g
    lid = started(db, c)
    declare_fails(db, c, lid)  # sem data de nascimento não há como provar que é menor
    declare_fails(db, c, lid, born=today(db) + datetime.timedelta(days=1))
    declare_fails(db, c, lid, born=years_ago(db, 30))  # adulto
    born = years_ago(db, 12)
    declare(db, c, lid, born=born)
    assert db.admin("select birth_date from public.customers where id = %s", [c["customer"]]) == [(born,)]
    # a data já registrada não é trocada por quem declara
    declare_fails(db, c, lid, born=years_ago(db, 14))
    declare(db, c, lid, born=born, name="Ana Responsável 2", cpf=CPF2)


def test_a_company_can_set_the_birth_date_and_only_privacy_corrects_it(db, g):
    c = g
    d = years_ago(db, 15)
    db.run(c["desk"], "select public.set_customer_birth_date(%s, %s, %s)", [c["tenant"], c["customer"], d])
    assert db.admin("select birth_date from public.customers where id = %s", [c["customer"]]) == [(d,)]
    db.run(c["desk"], "select public.set_customer_birth_date(%s, %s, %s)", [c["tenant"], c["customer"], d])  # igual: sem efeito
    db.fails("42501", c["desk"], "select public.set_customer_birth_date(%s, %s, %s)", [c["tenant"], c["customer"], years_ago(db, 16)])
    db.run(c["staff"], "select public.set_customer_birth_date(%s, %s, %s)", [c["tenant"], c["customer"], years_ago(db, 16)])
    n = db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'customer_birth_date_set'", [c["tenant"]])[0][0]
    assert n == 2
    for bad in (today(db) + datetime.timedelta(days=1), datetime.date(1899, 12, 31), None):
        db.fails("22023", c["staff"], "select public.set_customer_birth_date(%s, %s, %s)", [c["tenant"], c["customer"], bad])
    db.fails("22023", c["staff"], "select public.set_customer_birth_date(%s, %s, %s)", [c["tenant"], str(uuid.uuid4()), d])
    for who in ("client",):
        db.fails("42501", c[who], "select public.set_customer_birth_date(%s, %s, %s)", [c["tenant"], c["customer"], d])


def test_an_adult_under_curatorship_keeps_the_guardian_after_18(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 30))
    db.run(c["desk"], "select public.mark_legal_representation(%s, %s, true)", [c["tenant"], c["customer"]])
    db.fails("42501", c["client"], "select public.send_channel_report(%s, 'question', 'oi')", [lid], email=c["email"])
    declare_fails(db, c, lid, relation="parent")  # adulto: só curador
    declare_fails(db, c, lid, relation="curator")  # curador precisa do número do processo
    declare(db, c, lid, relation="curator", case_ref="Processo 0001234-56.2024")
    assert say(db, c, lid)
    assert run_adulthood(db, c) == 0
    assert guardian_rows(db, c)[0][:3] == ("curator", "active", None)
    gs = as_email(db, c["client"], c["email"], "select * from public.my_channel_guardianship(%s)", [lid])[0]
    assert gs[0] is True and gs[4] is None and gs[6] is False  # sem aviso de maioridade


def test_curatorship_can_be_ended_only_by_privacy_and_cuts_the_guardian(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 30))
    db.run(c["desk"], "select public.mark_legal_representation(%s, %s, true)", [c["tenant"], c["customer"]])
    declare(db, c, lid, relation="curator", case_ref="Processo 99")
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'survey', true)", [lid])
    db.fails("42501", c["desk"], "select public.mark_legal_representation(%s, %s, false)", [c["tenant"], c["customer"]])
    db.run(c["staff"], "select public.mark_legal_representation(%s, %s, false)", [c["tenant"], c["customer"]])
    assert guardian_rows(db, c)[0][1:3] == ("ended", "revoked")
    assert db.admin("select status from public.customer_links where id = %s", [lid]) == [("revoked",)]
    assert db.admin("select granted from public.consent_records where customer_id = %s and purpose = 'survey' order by recorded_at desc, id desc limit 1", [c["customer"]]) == [(False,)]
    # repetir não muda nada
    db.run(c["staff"], "select public.mark_legal_representation(%s, %s, false)", [c["tenant"], c["customer"]])
    assert len(guardian_rows(db, c)) == 1


def test_at_18_the_guardian_is_cut_the_history_stays_and_consents_must_be_given_again(db, g):
    c = g
    lid = started(db, c)
    b = years_ago(db, 17, -1)  # faz 18 anos amanhã
    birth(db, c, b)
    declare(db, c, lid)
    say(db, c, lid, "mensagem da mãe")
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'marketing', true)", [lid])
    assert run_adulthood(db, c) == 0
    assert db.admin("select status from public.customer_links where id = %s", [lid]) == [("active",)]
    birth(db, c, years_ago(db, 18, -1))  # faz 18 anos amanhã: ainda é menor
    assert run_adulthood(db, c) == 0
    assert guardian_rows(db, c)[0][1] == "active"
    birth(db, c, years_ago(db, 18))  # faz 18 anos hoje
    assert run_adulthood(db, c) == 1
    assert guardian_rows(db, c)[0][1:3] == ("ended", "adult")
    assert db.admin("select status from public.customer_links where id = %s", [lid]) == [("revoked",)]
    assert db.admin("select count(*) from public.customer_reports where customer_id = %s", [c["customer"]]) == [(1,)]
    assert db.admin("select granted from public.consent_records where customer_id = %s and purpose = 'marketing' order by recorded_at desc, id desc limit 1", [c["customer"]]) == [(False,)]
    db.fails("22023", c["client"], "select public.send_channel_report(%s, 'question', 'ainda sou eu')", [lid], email=c["email"])
    assert run_adulthood(db, c) == 0
    n = db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'guardian_ended' and after ->> 'reason' = 'adult'", [c["tenant"]])[0][0]
    assert n == 1


def test_adulthood_is_closed_to_people_without_the_permission_and_to_other_companies(db, g):
    c = g
    for who in ("desk", "client"):
        db.fails("42501", c[who], "select public.run_adulthood(%s)", [c["tenant"]])
    db.fails("42501", None, "select public.run_adulthood(%s)", [c["tenant"]])
    # quem atende os titulares de outra empresa não roda a rotina desta
    tenant2, owner2, _ = provision(db, "shared")
    db.fails("42501", owner2, "select public.run_adulthood(%s)", [c["tenant"]])


def test_the_notice_comes_30_days_before_18(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 18, -20))  # faz 18 anos em 20 dias
    declare(db, c, lid)
    rows = db.run(c["desk"], "select * from public.adulthood_notices(%s)", [c["tenant"]])
    assert len(rows) == 1 and str(rows[0][0]) == str(c["customer"]) and rows[0][3] == 20
    gs = as_email(db, c["client"], c["email"], "select * from public.my_channel_guardianship(%s)", [lid])[0]
    assert gs[5] == 20 and gs[6] is True and gs[4] == today(db) + datetime.timedelta(days=20)
    birth(db, c, years_ago(db, 18, -40))
    assert db.run(c["desk"], "select * from public.adulthood_notices(%s)", [c["tenant"]]) == []
    gs = as_email(db, c["client"], c["email"], "select * from public.my_channel_guardianship(%s)", [lid])[0]
    assert gs[6] is False and gs[5] == 40
    db.fails("42501", c["client"], "select * from public.adulthood_notices(%s)", [c["tenant"]])


def test_a_new_declaration_replaces_the_old_one(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 6))
    declare(db, c, lid)
    declare(db, c, lid, relation="legal_guardian", name="Outra Pessoa", cpf=CPF2)
    rows = guardian_rows(db, c)
    assert [r[1:3] for r in rows] == [("ended", "replaced"), ("active", None)]
    assert db.admin("select status from public.customer_links where id = %s", [lid]) == [("active",)]
    assert say(db, c, lid)


def test_the_front_desk_confirms_the_document_and_sees_only_a_masked_cpf(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 7))
    gid = declare(db, c, lid)
    rows = db.run(c["desk"], "select * from public.customer_guardians_list(%s, %s)", [c["tenant"], c["customer"]])
    assert len(rows) == 1 and rows[0][2] == "Ana Responsável" and rows[0][3] == "***.***.***-25" and rows[0][8] is None
    assert CPF not in str(rows)
    read_audit = db.admin(
        "select after from public.audit_events where tenant_id = %s and action = 'guardian_list_viewed' and entity_id = %s",
        [c["tenant"], c["customer"]],
    )
    assert read_audit == [({"rows": 1},)]
    assert "Ana Responsável" not in str(read_audit) and CPF not in str(read_audit)
    db.run(c["desk"], "select public.confirm_guardian_document(%s, %s)", [c["tenant"], gid])
    row = db.admin("select checked_at is not null, checked_by = %s::uuid from public.customer_guardians where id = %s", [c["desk_m"], gid])[0]
    assert row == (True, True)
    for who in ("client",):
        db.fails("42501", c[who], "select public.confirm_guardian_document(%s, %s)", [c["tenant"], gid])
    db.fails("22023", c["desk"], "select public.confirm_guardian_document(%s, %s)", [c["tenant"], str(uuid.uuid4())])
    db.fails("42501", c["client"], "select * from public.customer_guardians_list(%s, %s)", [c["tenant"], c["customer"]])
    db.fails("22023", c["desk"], "select * from public.customer_guardians_list(%s, %s)", [c["tenant"], str(uuid.uuid4())])
    n = db.admin("select count(*) from public.audit_events where tenant_id = %s and action in ('guardian_declared', 'guardian_document_checked')", [c["tenant"]])[0][0]
    assert n == 2
    assert CPF not in str(db.admin("select before::text, after::text from public.audit_events where tenant_id = %s and action like 'guardian%%'", [c["tenant"]]))


def test_an_ended_declaration_does_not_count_for_a_minor_with_an_active_link(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 9))
    declare(db, c, lid)
    assert say(db, c, lid)
    db.admin("update public.customer_guardians set status = 'ended', ended_reason = 'revoked', ended_at = now() where customer_id = %s", [c["customer"]])
    db.fails("42501", c["client"], "select public.send_channel_report(%s, 'question', 'oi')", [lid], email=c["email"])


def test_only_privacy_ends_a_guardianship_by_hand(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 7))
    declare(db, c, lid)
    for who in ("desk", "client"):
        db.fails("42501", c[who], "select public.end_guardianship(%s, %s)", [c["tenant"], c["customer"]])
    db.run(c["staff"], "select public.end_guardianship(%s, %s)", [c["tenant"], c["customer"]])
    assert guardian_rows(db, c)[0][1:3] == ("ended", "revoked")
    db.fails("22023", c["staff"], "select public.end_guardianship(%s, %s)", [c["tenant"], c["customer"]])
    db.fails("22023", c["staff"], "select public.end_guardianship(%s, %s)", [c["tenant"], str(uuid.uuid4())])


def test_erasure_removes_the_guardian_personal_data_but_keeps_the_proof(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 11))
    declare(db, c, lid)
    rid = open_request(db, c, lid, "deletion")
    db.run(c["staff"], "select public.execute_erasure(%s, %s)", [c["tenant"], rid])
    row = db.admin("select cpf, contact, case_ref, status, ended_reason, name, host(declared_ip), declared_at is not null from public.customer_guardians where customer_id = %s", [c["customer"]])[0]
    assert row == (None, None, None, "ended", "erased", "Ana Responsável", IP, True)


def test_the_guardian_table_is_closed_to_the_app_and_to_edits(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 11))
    declare(db, c, lid)
    for who in ("staff", "desk", "owner", "client"):
        db.fails("42501", c[who], "select * from public.customer_guardians", email=c["email"] if who == "client" else None)
    db.fails("42501", c["staff"], "update public.customers set legal_representation = true where id = %s", [c["customer"]])
    db.fails("42501", c["staff"], "update public.customers set birth_date = date '2001-01-01' where id = %s", [c["customer"]])
    # só uma declaração ativa por cadastro, mesmo por baixo dos panos
    with pytest.raises(psycopg.Error) as err:
        db.admin("insert into public.customer_guardians (tenant_id, customer_id, link_id, relation, name, cpf, contact, declaration_version, declared_ip, declared_by) "
                 "values (%s, %s, %s, 'parent', 'Fulano Teste', %s, 'x@y.test', 'decl-1', '203.0.113.1', %s)", [c["tenant"], c["customer"], lid, CPF2, c["client"]])
    assert err.value.sqlstate == "23505"


def test_other_people_cannot_declare_or_read_for_a_customer_they_do_not_have(db, g):
    c = g
    lid = started(db, c)
    birth(db, c, years_ago(db, 11))
    stranger = str(uuid.uuid4())
    db.fails("22023", c["client"], "select public.declare_guardian(%s, 'Ana Responsável', %s, 'a@b.test', 'parent', '203.0.113.9'::inet)", [stranger, CPF], email=c["email"])
    db.fails("42501", None, "select public.declare_guardian(%s, 'Ana Responsável', %s, 'a@b.test', 'parent', '203.0.113.9'::inet)", [lid, CPF])
    for fn in ("my_channel_guardianship(%s)",):
        db.fails("22023", c["client"], f"select * from public.{fn}", [stranger], email=c["email"])
    db.fails("42501", None, "select * from public.my_channel_guardianship(%s)", [lid])
    for sql in ("select public.mark_legal_representation(%s, %s, true)",):
        db.fails("42501", c["client"], sql, [c["tenant"], c["customer"]], email=c["email"])
    assert guardian_rows(db, c) == []


def test_marking_and_declaring_are_audited(db, g):
    c = g
    lid = started(db, c)
    db.run(c["desk"], "select public.mark_legal_representation(%s, %s, true)", [c["tenant"], c["customer"]])
    db.run(c["desk"], "select public.mark_legal_representation(%s, %s, true)", [c["tenant"], c["customer"]])  # repetido não registra de novo
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'legal_representation_set'", [c["tenant"]]) == [(1,)]
    declare(db, c, lid, relation="curator", case_ref="Processo 77")
    assert db.admin("select count(*) from public.channel_events where link_id = %s and kind = 'guardian'", [lid]) == [(1,)]


def test_mark_is_refused_for_an_unknown_customer(db, g):
    c = g
    db.fails("22023", c["desk"], "select public.mark_legal_representation(%s, %s, true)", [c["tenant"], str(uuid.uuid4())])
    db.fails("22023", c["desk"], "select public.mark_legal_representation(%s, %s, null)", [c["tenant"], c["customer"]])
