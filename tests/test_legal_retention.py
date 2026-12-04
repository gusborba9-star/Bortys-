"""J1a: tipo da empresa (base legal do canal) e classes de retenção por tipo de dado."""
import uuid

from conftest import uid
from test_channel_sentinel import answer, checkin
from test_customer_channel import _n, accept, as_email, case, link  # noqa: F401

HEALTH = {"clinical": (20, "last_record"), "administrative": (5, "end_of_relationship"), "access_trail": (5, "event"),
          "fiscal": (5, "event"), "accessory": (0, "request"), "marketing": (None, "revocation")}
OTHER = {"attendance": (5, "end_of_relationship"), "administrative": (5, "end_of_relationship"), "access_trail": (5, "event"),
         "fiscal": (5, "event"), "accessory": (0, "request"), "marketing": (None, "revocation")}


def rules(db, c, who="boss"):
    return {r[0]: (r[1], r[2]) for r in db.run(c[who], "select * from public.retention_rules(%s)", [c["tenant"]])}


def sector(db, c, value):
    db.admin("update public.tenants set care_sector = %s where id = %s", [value, c["tenant"]])


def consent(db, c, lid, granted=True):
    as_email(db, c["client"], c["email"], "select public.set_my_channel_basis(%s, %s)", [lid, granted])


def report(db, c, lid):
    return as_email(db, c["client"], c["email"], "select public.send_channel_report(%s, 'report', 'Estou melhor')", [lid])


def test_retention_table_by_sector(db, case):
    c = case
    assert rules(db, c) == HEALTH
    sector(db, c, "other")
    assert rules(db, c) == OTHER


def test_retention_rules_are_for_people_of_the_company_only(db, case):
    c = case
    assert rules(db, c, "pro") == HEALTH
    db.fails("42501", uid(769001), "select * from public.retention_rules(%s)", [c["tenant"]])
    db.fails("42501", c["client"], "select * from public.retention_rules(%s)", [c["tenant"]], email=c["email"])
    db.fails("42501", None, "select * from public.retention_rules(%s)", [c["tenant"]])


def test_retention_function_refuses_unknown_inputs(db):
    for sec, cls in [("health", "tudo"), ("health", None), ("x", "clinical"), (None, "clinical")]:
        db.admin_fails("22023", "select app.retention_years(%s, %s)", [sec, cls])
    assert db.admin("select app.retention_years('health', 'clinical'), app.retention_years('other', 'clinical')") == [(20, None)]
    assert db.admin("select app.retention_years('other', 'attendance'), app.retention_years('health', 'attendance')") == [(5, None)]


def test_set_sector_needs_permission_validates_and_is_audited(db, case):
    c = case
    sector(db, c, "other")
    db.fails("42501", c["boss"], "select public.set_company_sector(%s, 'health')", [c["tenant"]])
    db.fails("42501", c["pro"], "select public.set_company_sector(%s, 'health')", [c["tenant"]])
    db.fails("22023", c["owner"], "select public.set_company_sector(%s, 'clinica')", [c["tenant"]])
    db.fails("22023", c["owner"], "select public.set_company_sector(%s, null)", [c["tenant"]])
    db.run(c["owner"], "select public.set_company_sector(%s, 'health')", [c["tenant"]])
    assert db.admin("select care_sector from public.tenants where id = %s", [c["tenant"]]) == [("health",)]
    rows = db.admin("select before ->> 'sector', after ->> 'sector' from public.audit_events where tenant_id = %s and action = 'company_sector_set'", [c["tenant"]])
    assert rows == [("other", "health")]
    db.run(c["owner"], "select public.set_company_sector(%s, 'health')", [c["tenant"]])  # sem mudança, sem novo registro
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'company_sector_set'", [c["tenant"]]) == [(1,)]


def test_sector_cannot_be_lowered_when_there_are_records(db, case):
    c = case
    db.fails("22023", c["owner"], "select public.set_company_sector(%s, 'other')", [c["tenant"]])
    assert db.admin("select care_sector from public.tenants where id = %s", [c["tenant"]]) == [("health",)]


def test_sector_can_be_lowered_in_an_empty_company(db):
    from test_customer_portfolio import provision
    tenant, owner, _ = provision(db, "shared")
    db.run(owner, "select public.set_company_sector(%s, 'other')", [tenant])
    assert db.admin("select care_sector from public.tenants where id = %s", [tenant]) == [("other",)]


def test_other_company_default_is_the_strict_basis(db):
    tenant = str(db.platform("select public.platform_provision_tenant('Loja', 'loja-pet-j1', %s, 10, 60, 3, 'company', '12345678')", [uid(769100)])[0][0])
    assert db.admin("select care_sector from public.tenants where id = %s", [tenant]) == [("other",)]


def test_health_company_needs_no_consent_to_send(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    assert report(db, c, lid)


def test_other_company_report_needs_specific_consent_and_revocation_blocks_again(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    sector(db, c, "other")
    db.fails("42501", c["client"], "select public.send_channel_report(%s, 'report', 'Estou melhor')", [lid], email=c["email"])
    assert db.admin("select count(*) from public.customer_reports where tenant_id = %s", [c["tenant"]]) == [(0,)]
    consent(db, c, lid, True)
    assert report(db, c, lid)
    consent(db, c, lid, False)
    db.fails("42501", c["client"], "select public.send_channel_report(%s, 'report', 'de novo')", [lid], email=c["email"])
    assert db.admin("select count(*) from public.customer_reports where tenant_id = %s", [c["tenant"]]) == [(1,)]
    consent(db, c, lid, True)
    assert report(db, c, lid)


def test_marketing_consent_does_not_open_the_channel(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    sector(db, c, "other")
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'marketing', true)", [lid])
    as_email(db, c["client"], c["email"], "select public.set_my_consent(%s, 'survey', true)", [lid])
    db.fails("42501", c["client"], "select public.send_channel_report(%s, 'report', 'x')", [lid], email=c["email"])


def test_consent_by_another_channel_or_for_another_customer_does_not_count(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    sector(db, c, "other")
    entity = db.admin("select legal_entity_id from public.customers where tenant_id = %s and id = %s", [c["tenant"], c["customer"]])[0][0]
    db.admin("insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin) "
             "values (%s, %s, %s, 'channel_care', 'email', 'v', true, 'teste')", [c["tenant"], entity, c["customer"]])
    other = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Outra Pessoa')", [c["tenant"], other])
    entity2 = db.admin("select legal_entity_id from public.customers where tenant_id = %s and id = %s", [c["tenant"], other])[0][0]
    db.admin("insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin) "
             "values (%s, %s, %s, 'channel_care', 'portal', 'v', true, 'teste')", [c["tenant"], entity2, other])
    db.fails("42501", c["client"], "select public.send_channel_report(%s, 'report', 'x')", [lid], email=c["email"])


def test_other_company_checkin_answer_needs_consent(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    ck = checkin(db, c, lid)
    sector(db, c, "other")
    db.fails("42501", c["client"], "select public.answer_channel_checkin(%s, %s, 'ok', null)", [lid, ck], email=c["email"])
    assert db.admin("select answered_at is null from public.channel_checkins where id = %s", [ck]) == [(True,)]
    consent(db, c, lid, True)
    answer(db, c, lid, ck, "ok")
    assert db.admin("select answered_at is not null from public.channel_checkins where id = %s", [ck]) == [(True,)]


def test_patient_sees_basis_and_retention(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    q = lambda sql: as_email(db, c["client"], c["email"], sql, [lid])
    assert q("select * from public.my_channel_basis(%s)") == [("health_care", False, True)]
    assert {r[0]: r[1] for r in q("select * from public.my_channel_retention(%s)")} == {k: v[0] for k, v in HEALTH.items()}
    sector(db, c, "other")
    assert q("select * from public.my_channel_basis(%s)") == [("consent", True, False)]
    assert {r[0]: r[1] for r in q("select * from public.my_channel_retention(%s)")} == {k: v[0] for k, v in OTHER.items()}
    consent(db, c, lid, True)
    assert q("select * from public.my_channel_basis(%s)") == [("consent", True, True)]


def test_basis_and_retention_are_closed_to_other_people(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    for fn in ("my_channel_basis", "my_channel_retention"):
        db.fails("22023", uid(769200), f"select * from public.{fn}(%s)", [lid], email="outro@exemplo.com")
        db.fails("42501", None, f"select * from public.{fn}(%s)", [lid])
        db.fails("22023", c["boss"], f"select * from public.{fn}(%s)", [lid])  # quem é da empresa também não entra no lado do paciente


def test_internal_functions_are_not_callable_by_clients(db, case):
    import psycopg
    import pytest
    c = case
    for sql in ("select app.retention_years('health', 'clinical')", "select * from app.retention_rules_for('health')",
                "select app.channel_basis_ok(gen_random_uuid(), gen_random_uuid())"):
        with pytest.raises(psycopg.Error):
            db.run(c["owner"], sql)


def test_basis_consent_is_validated_recorded_and_visible_in_the_trail(db, case):
    c = case
    lid, token = link(db, c)
    accept(db, c, token)
    db.fails("22023", c["client"], "select public.set_my_channel_basis(%s, null)", [lid], email=c["email"])
    db.fails("22023", uid(769300), "select public.set_my_channel_basis(%s, true)", [lid], email="outro@exemplo.com")
    db.fails("42501", None, "select public.set_my_channel_basis(%s, true)", [lid])
    consent(db, c, lid, True)
    consent(db, c, lid, False)
    rows = db.admin("select granted, channel, origin from public.consent_records where tenant_id = %s and purpose = 'channel_care' order by recorded_at, id", [c["tenant"]])
    assert rows == [(True, "portal", "canal do cliente"), (False, "portal", "canal do cliente")]
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'channel_basis_consent_set'", [c["tenant"]]) == [(2,)]
    ev = db.admin("select detail from public.channel_events where tenant_id = %s and kind = 'consent' order by at, id", [c["tenant"]])
    assert ev == [("channel_care:on",), ("channel_care:off",)]
