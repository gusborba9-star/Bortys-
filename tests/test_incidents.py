"""J1d: registro de incidente de segurança, relógio de 24 horas da ciência e avisos às empresas."""
import datetime
import uuid

import psycopg
import pytest

from conftest import PLATFORM, SUPPORT
from test_customer_channel import _n, case  # noqa: F401
from test_data_requests import priv  # noqa: F401

OPEN = "select public.platform_open_incident(%s, %s, %s, %s, %s, %s)"
TITLE, DESC = "Acesso indevido a relatórios", "Um acesso fora do padrão foi encontrado nos registros da plataforma."
SUMMARY = "Identificamos um acesso indevido e estamos investigando; avisaremos novas informações."


def now(db):
    return db.admin("select now()")[0][0]


def open_incident(db, hours_ago=1, **kw):
    aware = now(db) - datetime.timedelta(hours=hours_ago)
    args = [kw.get("title", TITLE), kw.get("desc", DESC), kw.get("severity", "high"), aware, kw.get("occurred"), kw.get("kinds", ["contact"])]
    return str(db.platform(OPEN, args)[0][0])


def send(db, inc, tenant, kind="preliminary", summary=SUMMARY):
    return str(db.platform("select public.platform_send_incident_notice(%s, %s, %s, %s)", [inc, tenant, kind, summary])[0][0])


def fails_platform(db, code, sql, params=None, user=PLATFORM):
    with pytest.raises(psycopg.Error) as err:
        db.run(user, sql, params, aal="aal2")
    assert err.value.sqlstate == code, f"{err.value.sqlstate}: {err.value}"


def listing(db, status=None):
    return db.platform("select * from public.platform_incidents(%s)", [status])


def test_the_clock_starts_at_the_awareness_and_lasts_24_hours(db):
    inc = open_incident(db, hours_ago=3)
    row = db.admin("select aware_at, notice_due_at, retain_until - created_at, status from public.security_incidents where id = %s", [inc])[0]
    assert row[1] - row[0] == datetime.timedelta(hours=24) and row[3] == "open"
    assert db.admin("select retain_until = created_at + interval '5 years' from public.security_incidents where id = %s", [inc]) == [(True,)]
    assert db.admin("select count(*) from public.audit_events where action = 'incident_opened' and entity_id = %s", [inc]) == [(1,)]
    r = [x for x in listing(db) if str(x[0]) == inc][0]
    assert r[3] == "open" and 20 < float(r[9]) < 21.1 and r[8] in ("noticed", "ok")  # sem empresa afetada ainda


def test_deadline_states_follow_the_clock(db, case):
    t = case["tenant"]
    ok = open_incident(db, hours_ago=1)
    soon = open_incident(db, hours_ago=19)
    late = open_incident(db, hours_ago=30)
    for i in (ok, soon, late):
        db.platform("select public.platform_incident_add_tenant(%s, %s)", [i, t])
    states = {str(x[0]): x[8] for x in listing(db)}
    assert (states[ok], states[soon], states[late]) == ("ok", "soon", "overdue")
    send(db, late, t)
    assert {str(x[0]): x[8] for x in listing(db)}[late] == "noticed"
    # o aviso fora do prazo fica marcado
    assert db.admin("select (after ->> 'late')::boolean from public.audit_events where action = 'incident_notice_sent' and entity_id = (select id::text from public.incident_notices where incident_id = %s)", [late]) == [(True,)]
    send(db, ok, t)
    assert db.admin("select (after ->> 'late')::boolean from public.audit_events where action = 'incident_notice_sent' and entity_id = (select id::text from public.incident_notices where incident_id = %s)", [ok]) == [(False,)]


def test_the_awareness_time_is_validated(db):
    now_ = now(db)
    for bad in (None, now_ + datetime.timedelta(hours=1), now_ - datetime.timedelta(days=31)):
        fails_platform(db, "22023", OPEN, [TITLE, DESC, "high", bad, None, ["contact"]])
    fails_platform(db, "22023", OPEN, [TITLE, DESC, "high", now_ - datetime.timedelta(hours=1), now_, ["contact"]])  # ocorreu depois de saber
    for args in (["ab", DESC, "high"], [TITLE, "curto", "high"], [TITLE, DESC, "grave"], [TITLE, DESC, None]):
        with pytest.raises(psycopg.Error) as err:
            db.run(PLATFORM, OPEN, args + [now_ - datetime.timedelta(hours=1), None, ["contact"]], aal="aal2")
        assert err.value.sqlstate in ("23514", "23502", "22023")
    with pytest.raises(psycopg.Error) as err:
        db.run(PLATFORM, OPEN, [TITLE, DESC, "high", now_ - datetime.timedelta(hours=1), None, ["segredo"]], aal="aal2")
    assert err.value.sqlstate == "23514"


def test_notices_follow_the_order_and_reach_only_the_affected_company(db, case):
    t = case["tenant"]
    inc = open_incident(db)
    fails_platform(db, "22023", "select public.platform_send_incident_notice(%s, %s, 'preliminary', %s)", [inc, t, SUMMARY])  # empresa não afetada
    fails_platform(db, "22023", "select public.platform_incident_add_tenant(%s, %s)", [inc, str(uuid.uuid4())])  # empresa que não existe
    fails_platform(db, "22023", "select public.platform_incident_add_tenant(%s, %s)", [str(uuid.uuid4()), t])  # incidente que não existe
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, t])
    fails_platform(db, "22023", "select public.platform_send_incident_notice(%s, %s, 'update', %s)", [inc, t, SUMMARY])  # atualização antes do preliminar
    fails_platform(db, "22023", "select public.platform_send_incident_notice(%s, %s, 'final', %s)", [inc, t, SUMMARY])
    fails_platform(db, "22023", "select public.platform_send_incident_notice(%s, %s, 'outro', %s)", [inc, t, SUMMARY])
    send(db, inc, t)
    fails_platform(db, "22023", "select public.platform_send_incident_notice(%s, %s, 'preliminary', %s)", [inc, t, SUMMARY])  # só um preliminar
    send(db, inc, t, "update", "Atualização: o acesso foi bloqueado e as senhas foram renovadas.")
    send(db, inc, t, "update", "Atualização: nenhum dado clínico foi visto, segue a conferência.")
    send(db, inc, t, "final", "Encerramos a investigação; as medidas foram aplicadas e nada mais é necessário.")
    fails_platform(db, "22023", "select public.platform_send_incident_notice(%s, %s, 'update', %s)", [inc, t, SUMMARY])  # depois do final, nada
    assert db.admin("select count(*) from public.incident_notices where incident_id = %s", [inc]) == [(4,)]


def test_the_notice_text_is_bounded(db, case):
    t = case["tenant"]
    inc = open_incident(db)
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, t])
    for bad in ("curto", "x" * 1501, None):
        with pytest.raises(psycopg.Error) as err:
            send(db, inc, t, summary=bad)
        assert err.value.sqlstate in ("23514", "23502", "22004")


def test_closing_needs_every_company_noticed_and_a_note(db, case):
    t = case["tenant"]
    inc = open_incident(db)
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, t])
    fails_platform(db, "22023", "select public.platform_close_incident(%s, 'Encerrado após conferência')", [inc])
    send(db, inc, t)
    fails_platform(db, "22023", "select public.platform_close_incident(%s, %s)", [inc, "x"])
    fails_platform(db, "22023", "select public.platform_close_incident(%s, null)", [inc])
    db.platform("select public.platform_close_incident(%s, 'Encerrado após conferência')", [inc])
    assert db.admin("select status, closed_at is not null, closed_by is not null from public.security_incidents where id = %s", [inc]) == [("closed", True, True)]
    fails_platform(db, "22023", "select public.platform_close_incident(%s, 'Encerrado após conferência')", [inc])
    fails_platform(db, "22023", "select public.platform_send_incident_notice(%s, %s, 'update', %s)", [inc, t, SUMMARY])
    fails_platform(db, "22023", "select public.platform_incident_add_tenant(%s, %s)", [inc, t])
    assert db.admin("select count(*) from public.audit_events where action = 'incident_closed' and entity_id = %s", [inc]) == [(1,)]
    assert [x[8] for x in listing(db, "closed") if str(x[0]) == inc] == ["closed"]
    assert all(str(x[0]) != inc for x in listing(db, "open"))


def test_the_record_cannot_be_rewritten_or_erased(db, case):
    t = case["tenant"]
    inc = open_incident(db)
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, t])
    n = send(db, inc, t)
    for sql in ("update public.security_incidents set aware_at = aware_at + interval '10 hours' where id = %s",
                "update public.security_incidents set notice_due_at = notice_due_at + interval '10 hours' where id = %s",
                "update public.security_incidents set title = 'Outro título' where id = %s",
                "update public.security_incidents set severity = 'low' where id = %s",
                "update public.security_incidents set retain_until = now() where id = %s",
                "delete from public.security_incidents where id = %s"):
        with pytest.raises(psycopg.Error) as err:
            db.admin(sql, [inc])
        assert err.value.sqlstate in ("42501", "23503"), sql
    for sql in ("update public.incident_notices set summary = 'Outro texto qualquer' where id = %s",
                "update public.incident_notices set sent_at = now() + interval '1 day' where id = %s",
                "delete from public.incident_notices where id = %s"):
        with pytest.raises(psycopg.Error) as err:
            db.admin(sql, [n])
        assert err.value.sqlstate == "42501", sql
    assert db.admin("select count(*) from public.incident_notices where id = %s", [n]) == [(1,)]


def test_the_company_reads_and_confirms_only_its_own_notices(db, priv):
    c = priv
    inc = open_incident(db)
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, c["tenant"]])
    n = send(db, inc, c["tenant"])
    rows = db.run(c["priv"], "select * from public.incident_notices_list(%s)", [c["tenant"]])
    assert len(rows) == 1 and str(rows[0][0]) == n and rows[0][1] == "preliminary" and rows[0][2] == "high" and rows[0][6] is None and rows[0][7] is False
    notice_read_audit = db.admin(
        "select after from public.audit_events where tenant_id = %s and action = 'incident_notices_viewed' and entity_id = %s",
        [c["tenant"], c["tenant"]],
    )
    assert notice_read_audit == [({"rows": 1},)]
    assert db.run(c["priv"], "select public.incident_notices_pending(%s)", [c["tenant"]]) == [(1,)]
    for who in ("client", "pro"):
        db.fails("42501", c[who], "select * from public.incident_notices_list(%s)", [c["tenant"]])
        db.fails("42501", c[who], "select public.acknowledge_incident_notice(%s, %s)", [c["tenant"], n])
        db.fails("42501", c[who], "select public.incident_notices_pending(%s)", [c["tenant"]])
    db.fails("42501", None, "select * from public.incident_notices_list(%s)", [c["tenant"]])
    db.fails("22023", c["priv"], "select public.acknowledge_incident_notice(%s, %s)", [c["tenant"], str(uuid.uuid4())])
    db.run(c["priv"], "select public.acknowledge_incident_notice(%s, %s)", [c["tenant"], n])
    db.fails("22023", c["priv"], "select public.acknowledge_incident_notice(%s, %s)", [c["tenant"], n])
    assert db.run(c["priv"], "select public.incident_notices_pending(%s)", [c["tenant"]]) == [(0,)]
    assert db.run(c["priv"], "select acknowledged_at is not null from public.incident_notices_list(%s)", [c["tenant"]]) == [(True,)]
    assert db.admin(
        "select count(*) from public.audit_events where tenant_id = %s and action = 'incident_notices_viewed' and entity_id = %s",
        [c["tenant"], c["tenant"]],
    ) == [(2,)]
    # um aviso confirmado não muda mais
    with pytest.raises(psycopg.Error) as err:
        db.admin("update public.incident_notices set acknowledged_at = null, acknowledged_by = null where id = %s", [n])
    assert err.value.sqlstate == "42501"
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action in ('incident_notice_sent', 'incident_notice_acknowledged')", [c["tenant"]]) == [(2,)]


def test_another_company_cannot_see_or_confirm_the_notice(db, priv):
    from test_customer_portfolio import provision
    c = priv
    inc = open_incident(db)
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, c["tenant"]])
    n = send(db, inc, c["tenant"])
    tenant2, owner2, _ = provision(db, "shared")
    assert db.run(owner2, "select * from public.incident_notices_list(%s)", [tenant2]) == []
    db.fails("22023", owner2, "select public.acknowledge_incident_notice(%s, %s)", [tenant2, n])
    db.fails("42501", owner2, "select * from public.incident_notices_list(%s)", [c["tenant"]])
    assert db.admin("select acknowledged_at is null from public.incident_notices where id = %s", [n]) == [(True,)]


def test_only_the_platform_with_mfa_handles_incidents(db, case):
    t = case["tenant"]
    inc = open_incident(db)
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, t])
    calls = [("select public.platform_open_incident('Título válido', 'Descrição válida longa', 'low', now() - interval '1 hour', null, '{}')", []),
             ("select public.platform_incident_add_tenant(%s, %s)", [inc, t]),
             ("select public.platform_send_incident_notice(%s, %s, 'preliminary', %s)", [inc, t, SUMMARY]),
             ("select public.platform_close_incident(%s, 'Encerrado após conferência')", [inc])]
    for sql, params in calls:
        for who in (SUPPORT, case["owner"], case["client"]):
            with pytest.raises(psycopg.Error) as err:
                db.run(who, sql, params, aal="aal2")
            assert err.value.sqlstate == "42501", sql
        with pytest.raises(psycopg.Error) as err:  # plataforma sem segundo fator
            db.run(PLATFORM, sql, params, aal="aal1")
        assert err.value.sqlstate == "42501", sql
        with pytest.raises(psycopg.Error) as err:
            db.run(None, sql, params)
        assert err.value.sqlstate == "42501", sql
    # o suporte só lê
    assert db.run(SUPPORT, "select count(*) from public.platform_incidents(null)", aal="aal2")[0][0] >= 1
    assert db.run(SUPPORT, "select count(*) from public.platform_incident_tenants(%s)", [inc], aal="aal2") == [(1,)]
    for who in (case["owner"], case["client"]):
        with pytest.raises(psycopg.Error) as err:
            db.run(who, "select * from public.platform_incidents(null)", aal="aal2")
        assert err.value.sqlstate == "42501"
    fails_platform(db, "22023", "select * from public.platform_incidents('qualquer')")
    fails_platform(db, "22023", "select * from public.platform_incident_tenants(%s)", [str(uuid.uuid4())])


def test_tenant_owner_cannot_list_platform_incidents(db, case):
    open_incident(db)
    assert db.run(
        case["owner"],
        "select app.is_platform(array['owner', 'operator', 'support'])",
        aal="aal2",
    ) == [(False,)]
    with pytest.raises(psycopg.Error) as err:
        db.run(case["owner"], "select * from public.platform_incidents(null)", aal="aal2")
    assert err.value.sqlstate == "42501"


def test_the_tables_are_closed_to_the_app(db, case):
    for table in ("security_incidents", "incident_tenants", "incident_notices"):
        for who in (case["owner"], case["client"], PLATFORM):
            with pytest.raises(psycopg.Error) as err:
                db.run(who, f"select * from public.{table}", aal="aal2")
            assert err.value.sqlstate == "42501", table


def test_the_per_company_view_shows_the_notice_state(db, case):
    t = case["tenant"]
    inc = open_incident(db)
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, t])
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, t])  # repetir é inofensivo
    row = db.platform("select * from public.platform_incident_tenants(%s)", [inc])
    assert len(row) == 1 and row[0][2] is None and row[0][4] == 0 and row[0][5] is False
    send(db, inc, t)
    row = db.platform("select * from public.platform_incident_tenants(%s)", [inc])[0]
    assert row[2] is not None and row[4] == 1 and row[5] is False
    r = [x for x in listing(db) if str(x[0]) == inc][0]
    assert (r[6], r[7]) == (1, 1)


def test_the_company_header_counts_only_for_who_manages_privacy(db, priv):
    c = priv
    inc = open_incident(db)
    db.platform("select public.platform_incident_add_tenant(%s, %s)", [inc, c["tenant"]])
    send(db, inc, c["tenant"])
    row = db.run(c["priv"], "select * from public.company_privacy(%s)", [c["tenant"]])[0]
    assert row[0] == "health" and row[1] is None and row[2] == 0 and row[3] == 0 and row[4] == 1 and row[5] is True
    db.admin("update public.tenants set privacy_contact = 'dpo@exemplo.test' where id = %s", [c["tenant"]])
    assert db.run(c["priv"], "select privacy_contact from public.company_privacy(%s)", [c["tenant"]]) == [("dpo@exemplo.test",)]
    other = db.run(c["pro"], "select * from public.company_privacy(%s)", [c["tenant"]])[0]
    assert other[2:5] == (0, 0, 0) and other[5] is False and other[0] == "health"
    db.fails("42501", c["client"], "select * from public.company_privacy(%s)", [c["tenant"]], email=c["email"])
    db.fails("42501", None, "select * from public.company_privacy(%s)", [c["tenant"]])
