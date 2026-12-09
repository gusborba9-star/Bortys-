"""Atendimento em campo (T-12): visita agendada, chegada, desfecho, pendência, resposta do cliente e anexos da visita."""
import hashlib
import itertools

import psycopg
import pytest

from conftest import uid
from test_attachments import explicit_revoke_holds  # noqa: F401
from test_customer_channel import accept, as_email, case, link  # noqa: F401

SHA = hashlib.sha256(b"foto").hexdigest()
SET = "select public.platform_set_tenant_feature(%s, %s, %s, %s, 'motivo de teste')"
PERMS = ["customers.read", "customers.write", "schedule.read", "schedule.write"]
_n = itertools.count(1)


def pro(db, c, perms=PERMS, key=None):
    k = next(_n)
    user, membership, _ = db.member(c["tenant"], c["owner"], 780000 + k, perms, role_key=key or f"campo{k}")
    return user, str(membership)


@pytest.fixture
def field(db, case):
    c = case
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [c["tenant"]])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'scheduling', true)", [c["tenant"]])
    db.platform(SET, [c["tenant"], "scheduling.field_visits", True, None])
    c["doc"], c["doc_m"] = pro(db, c)
    c["doc2"], c["doc2_m"] = pro(db, c)
    c["keeper"], _ = pro(db, c, PERMS + ["customers.custody"])
    return c


def schedule(db, c, who="doc", prof=None, hours=2, note="Rua A, 10", customer=None):
    return str(db.one(c[who], "select public.schedule_field_visit(%s, %s, %s, now() + %s * interval '1 hour', %s)",
                      [c["tenant"], customer or c["customer"], prof or c["doc_m"], hours, note]))


def setvisit(db, v, **cols):
    sets = ", ".join(f"{k} = %s" for k in cols)
    db.admin(f"do $$ begin alter table public.field_visits disable trigger field_visits_guard; end $$")
    try:
        db.admin(f"update public.field_visits set {sets} where id = %s", [*cols.values(), v])
    finally:
        db.admin("do $$ begin alter table public.field_visits enable trigger field_visits_guard; end $$")


def row(db, v, cols="status"):
    return db.admin(f"select {cols} from public.field_visits where id = %s", [v])[0]


def test_the_feature_is_off_by_default_and_the_platform_turns_it_on_per_company(db, case):
    c = case
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [c["tenant"]])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'scheduling', true)", [c["tenant"]])
    doc, m = pro(db, c)
    db.fails("0A000", doc, "select public.schedule_field_visit(%s, %s, %s, now() + interval '2 hours')", [c["tenant"], c["customer"], m])
    db.platform(SET, [c["tenant"], "scheduling.field_visits", True, None])
    assert str(db.one(doc, "select public.schedule_field_visit(%s, %s, %s, now() + interval '2 hours')", [c["tenant"], c["customer"], m]))


def test_a_visit_goes_from_scheduled_to_finished_with_arrival_and_audit(db, field):
    c = field
    v = schedule(db, c)
    db.run(c["doc"], "select public.field_visit_checkin(%s, %s)", [c["tenant"], v])
    assert row(db, v, "status, checkin_at is not null, location_consent") == ("in_progress", True, False)
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'done', 'tudo certo', 'Repouso por dois dias')", [c["tenant"], v])
    assert row(db, v, "status, outcome, guidance, followup_due, checkout_at is not null") == (
        "finished", "done", "Repouso por dois dias", None, True)
    actions = {r[0] for r in db.admin("select action from public.audit_events where entity_id = %s", [v])}
    assert {"field_visit_scheduled", "field_visit_checkin", "field_visit_finished"} <= actions


def test_only_the_assigned_professional_checks_in_and_finishes(db, field):
    c = field
    v = schedule(db, c)
    for other in (c["doc2"], c["keeper"], c["owner"]):
        db.fails("22023", other, "select public.field_visit_checkin(%s, %s)", [c["tenant"], v])
        db.fails("22023", other, "select public.field_visit_finish(%s, %s, 'absent')", [c["tenant"], v])
    assert row(db, v)[0] == "scheduled"


def test_the_checkin_window_is_twelve_hours_each_way(db, field):
    c = field
    far = schedule(db, c, hours=48)
    db.fails("22023", c["doc"], "select public.field_visit_checkin(%s, %s)", [c["tenant"], far])
    past = schedule(db, c)
    setvisit(db, past, scheduled_for=db.admin("select now() - interval '13 hours'")[0][0])
    db.fails("22023", c["doc"], "select public.field_visit_checkin(%s, %s)", [c["tenant"], past])
    ok = schedule(db, c)
    setvisit(db, ok, scheduled_for=db.admin("select now() - interval '11 hours'")[0][0])
    db.run(c["doc"], "select public.field_visit_checkin(%s, %s)", [c["tenant"], ok])
    db.fails("22023", c["doc"], "select public.field_visit_checkin(%s, %s)", [c["tenant"], ok])  # só uma vez


def test_scheduling_validates_customer_date_professional_and_note(db, field):
    c = field
    t = c["tenant"]
    bad = [(c["customer"], c["doc_m"], "now() - interval '1 hour'", None), (c["customer"], c["doc_m"], "now() + interval '400 days'", None),
           (c["customer"], c["doc_m"], "now() + interval '1 hour'", "x" * 301),
           ("00000000-0000-0000-0000-000000000001", c["doc_m"], "now() + interval '1 hour'", None),
           (c["customer"], "00000000-0000-0000-0000-000000000001", "now() + interval '1 hour'", None)]
    for customer, prof, when, note in bad:
        db.fails("22023", c["doc"], f"select public.schedule_field_visit(%s, %s, %s, {when}, %s)", [t, customer, prof, note])
    db.fails("22023", c["doc"], "select public.schedule_field_visit(%s, %s, %s, now() + interval '1 hour', null, %s)",
             [t, c["customer"], c["doc_m"], "00000000-0000-0000-0000-000000000001"])
    db.fails("22023", c["doc"], "select public.schedule_field_visit(%s, %s, %s, null)", [t, c["customer"], c["doc_m"]])
    no_schedule, _ = pro(db, c, ["customers.read", "customers.write"])
    db.fails("42501", no_schedule, "select public.schedule_field_visit(%s, %s, %s, now() + interval '1 hour')", [t, c["customer"], c["doc_m"]])
    assert db.admin("select count(*) from public.field_visits where tenant_id = %s", [t])[0][0] == 0


def test_location_needs_consent_both_coordinates_and_is_rounded(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    for lat, lng, consent in ((-23.5, None, True), (None, -46.6, True), (-23.5, -46.6, False), (91, -46.6, True), (-23.5, 181, True)):
        db.fails("22023", c["doc"], "select public.field_visit_checkin(%s, %s, %s::numeric, %s::numeric, %s)", [t, v, lat, lng, consent])
    db.run(c["doc"], "select public.field_visit_checkin(%s, %s, -23.55052, -46.633308, true)", [t, v])
    assert row(db, v, "location_consent, checkin_lat::float, checkin_lng::float") == (True, -23.551, -46.633)
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'done', null, null, -23.55049, -46.63341, true)", [t, v])
    assert row(db, v, "checkout_lat::float, checkout_lng::float") == (-23.55, -46.633)
    rows = db.run(c["doc"], "select * from public.customer_field_visits(%s, %s)", [t, c["customer"]])
    assert len(rows) == 1 and "-23.55" not in str(rows[0]) and rows[0][9] is True  # só diz que houve localização


def test_each_outcome_has_its_rules_and_non_done_ones_open_a_followup(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    for args in (["'nada'"], ["null"], ["'done'"]):  # done sem chegada
        db.fails("22023", c["doc"], f"select public.field_visit_finish(%s, %s, {args[0]})", [t, v])
    db.fails("22023", c["doc"], "select public.field_visit_finish(%s, %s, 'absent', null, 'orientação')", [t, v])
    db.fails("22023", c["doc"], "select public.field_visit_finish(%s, %s, 'absent', %s)", [t, v, "x" * 501])
    db.fails("22023", c["doc"], "select public.field_visit_finish(%s, %s, 'absent', null, null, -23.5, -46.6, true)", [t, v])  # sem chegada
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'absent', 'ninguém atendeu')", [t, v])
    assert row(db, v, "status, followup_due - (now() at time zone 'America/Sao_Paulo')::date") == ("finished", 2)
    pending = db.run(c["doc"], "select * from public.field_visits_pending(%s)", [t])
    assert [str(r[0]) for r in pending] == [v] and pending[0][5] is False
    db.fails("22023", c["doc"], "select public.field_visit_finish(%s, %s, 'refused')", [t, v])  # encerrada não reabre


def test_followup_is_resolved_by_the_professional_or_custody_only(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'address_not_found')", [t, v])
    assert db.run(c["doc2"], "select * from public.field_visits_pending(%s)", [t]) == []
    assert len(db.run(c["keeper"], "select * from public.field_visits_pending(%s)", [t])) == 1
    with pytest.raises(psycopg.Error) as err:
        db.run(c["doc2"], "select public.resolve_field_visit_followup(%s, %s)", [t, v])
    assert err.value.sqlstate == "42501"
    db.run(c["keeper"], "select public.resolve_field_visit_followup(%s, %s, 'reagendado por telefone')", [t, v])
    assert db.run(c["keeper"], "select * from public.field_visits_pending(%s)", [t]) == []
    db.fails("22023", c["doc"], "select public.resolve_field_visit_followup(%s, %s)", [t, v])
    late = schedule(db, c)
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'refused')", [t, late])
    setvisit(db, late, followup_due=db.admin("select (now() at time zone 'America/Sao_Paulo')::date - 1")[0][0])
    assert db.run(c["doc"], "select * from public.field_visits_pending(%s)", [t])[0][5] is True


def test_cancel_needs_a_reason_and_the_professional_or_custody(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    for reason in (None, "", "ab", "x" * 301):
        db.fails("22023", c["doc"], "select public.cancel_field_visit(%s, %s, %s)", [t, v, reason])
    with pytest.raises(psycopg.Error) as err:
        db.run(c["doc2"], "select public.cancel_field_visit(%s, %s, 'sem motivo real')", [t, v])
    assert err.value.sqlstate == "42501"
    db.run(c["keeper"], "select public.cancel_field_visit(%s, %s, 'cliente desistiu')", [t, v])
    assert row(db, v, "status, cancel_reason") == ("canceled", "cliente desistiu")
    db.fails("22023", c["doc"], "select public.field_visit_checkin(%s, %s)", [t, v])
    db.fails("22023", c["keeper"], "select public.cancel_field_visit(%s, %s, 'de novo ok')", [t, v])


def test_the_table_is_closed_and_a_closed_visit_never_changes(db, field):
    c = field
    v = schedule(db, c)
    for role in ("anon", "authenticated", "service_role", "bortys_worker"):
        for right in ("select", "insert", "update", "delete"):
            assert db.admin("select has_table_privilege(%s, 'public.field_visits', %s)", [role, right])[0][0] is False
    for sql in ("update public.field_visits set scheduled_for = scheduled_for + interval '1 day' where id = %s", "delete from public.field_visits where id = %s"):
        with pytest.raises(psycopg.Error) as err:
            db.admin(sql, [v])
        assert err.value.sqlstate == "42501", sql
    with pytest.raises(psycopg.Error):
        db.admin("truncate public.field_visits")
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'absent')", [c["tenant"], v])
    with pytest.raises(psycopg.Error) as err:
        db.admin("update public.field_visits set outcome = 'done' where id = %s", [v])
    assert err.value.sqlstate == "42501"


def test_visits_of_another_company_are_invisible_and_unreachable(db, field):
    c = field
    v = schedule(db, c)
    other_tenant, other_owner, _ = __import__("test_customer_portfolio").provision(db, "shared")
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [other_tenant])
    db.run(other_owner, "select public.set_tenant_module(%s, 'scheduling', true)", [other_tenant])
    spy, _, _ = db.member(other_tenant, other_owner, 781999, PERMS, role_key="espiao")
    db.fails("42501", spy, "select * from public.customer_field_visits(%s, %s)", [c["tenant"], c["customer"]])
    for sql in ("select public.field_visit_checkin(%s, %s)", "select public.field_visit_finish(%s, %s, 'absent')",
                "select public.cancel_field_visit(%s, %s, 'sem motivo real')"):
        db.fails("42501", spy, sql, [c["tenant"], v])
    db.fails("22023", spy, "select public.field_visit_checkin(%s, %s)", [other_tenant, v])  # id de outra empresa
    assert row(db, v)[0] == "scheduled"


def test_the_customer_answers_confirms_guidance_and_sees_only_their_own(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    lid, token = link(db, c)
    accept(db, c, token)
    mine = as_email(db, c["client"], c["email"], "select * from public.my_field_visits(%s)", [lid])
    assert [str(r[0]) for r in mine] == [v] and mine[0][5] is None  # a orientação só aparece após o encerramento
    for bad in (None, "talvez", ""):
        with pytest.raises(psycopg.Error) as err:
            as_email(db, c["client"], c["email"], "select public.answer_field_visit(%s, %s, %s)", [lid, v, bad])
        assert err.value.sqlstate == "22023"
    as_email(db, c["client"], c["email"], "select public.answer_field_visit(%s, %s, 'present')", [lid, v])
    assert row(db, v, "customer_answer, customer_answered_at is not null") == ("present", True)
    db.run(c["doc"], "select public.field_visit_checkin(%s, %s)", [t, v])
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'done', null, 'Não molhar o curativo')", [t, v])
    with pytest.raises(psycopg.Error):  # visita iniciada/encerrada não aceita mais resposta
        as_email(db, c["client"], c["email"], "select public.answer_field_visit(%s, %s, 'absent')", [lid, v])
    as_email(db, c["client"], c["email"], "select public.confirm_field_visit_guidance(%s, %s)", [lid, v])
    assert row(db, v, "guidance_confirmed_at is not null") == (True,)
    with pytest.raises(psycopg.Error):
        as_email(db, c["client"], c["email"], "select public.confirm_field_visit_guidance(%s, %s)", [lid, v])
    assert as_email(db, c["client"], c["email"], "select guidance from public.my_field_visits(%s)", [lid])[0][0] == "Não molhar o curativo"
    # outro cliente da mesma empresa não alcança a visita
    other = uid(781500)
    with pytest.raises(psycopg.Error):
        as_email(db, other, "outro@exemplo.com", "select * from public.my_field_visits(%s)", [lid])


def test_the_customer_cannot_touch_the_visit_of_another_customer(db, field):
    c = field
    other_customer = str(__import__("uuid").uuid4())
    db.run(c["doc"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Outra')", [c["tenant"], other_customer])
    v_other = schedule(db, c, customer=other_customer)
    lid, token = link(db, c)
    accept(db, c, token)
    for sql in ("select public.answer_field_visit(%s, %s, 'present')", "select public.confirm_field_visit_guidance(%s, %s)"):
        with pytest.raises(psycopg.Error) as err:
            as_email(db, c["client"], c["email"], sql, [lid, v_other])
        assert err.value.sqlstate == "22023"
    assert as_email(db, c["client"], c["email"], "select * from public.my_field_visits(%s)", [lid]) == []


def test_attachments_hang_from_a_visit_and_the_visit_feeds_the_same_controls(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    reg = "select * from public.register_attachment(%s, %s, 'field_visit', %s, 'visit_evidence', 'foto.jpg', 'image/jpeg', 2000, %s)"
    att = str(db.run(c["doc"], reg, [t, c["customer"], v, SHA])[0][0])
    db.fails("22023", c["doc"], reg, [t, c["customer"], str(__import__("uuid").uuid4()), SHA])  # visita inexistente
    other_customer = str(__import__("uuid").uuid4())
    db.run(c["doc"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Outra')", [t, other_customer])
    db.fails("22023", c["doc"], reg, [t, other_customer, v, SHA])  # visita de outro cliente
    assert db.admin("select subject_type from public.attachments where id = %s", [att])[0][0] == "field_visit"
    db.run(None, "select public.worker_attachment_scan(%s, %s, true)", [t, att], role="bortys_worker")
    assert db.run(c["doc"], "select * from public.open_attachment(%s, %s)", [t, att])[0][1] == "foto.jpg"
    # a lista da ficha mostra o anexo ligado à visita
    assert any(str(r[0]) == att for r in db.run(c["doc"], "select * from public.customer_attachments(%s, %s)", [t, c["customer"]]))


def test_erasing_the_customer_wipes_visit_text_and_the_purge_removes_the_rows(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c, note="Rua B, 20")
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'absent', 'portão fechado')", [t, v])
    db.admin("update public.customers set erased_at = now(), retain_until = now() + interval '5 years', erasure_request = gen_random_uuid() "
             "where tenant_id = %s and id = %s", [t, c["customer"]])
    assert row(db, v, "address_note, outcome_note, guidance, followup_note") == (None, None, None, None)
    assert row(db, v, "status")[0] == "finished"
    sections = [r[0] for r in db.admin("select section from app.export_sections()")]
    assert "field_visits" in sections


def test_the_physical_purge_removes_visits_and_the_attachments_already_gone_from_storage(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    reg = "select * from public.register_attachment(%s, %s, 'field_visit', %s, 'visit_evidence', 'foto.jpg', 'image/jpeg', 2000, %s)"
    gone = str(db.run(c["doc"], reg, [t, c["customer"], v, SHA])[0][0])
    kept = str(db.run(c["doc"], reg, [t, c["customer"], v, SHA])[0][0])
    db.admin("update public.customers set erased_at = now(), retain_until = now() - interval '1 day', erasure_request = gen_random_uuid() "
             "where tenant_id = %s and id = %s", [t, c["customer"]])
    assert db.run(None, "select public.worker_attachment_purged(%s)", [[gone]], role="bortys_worker")[0][0] == 1
    assert db.admin("select app.purge_customer(%s, %s)", [t, c["customer"]]) == [({},)]
    assert db.admin("select count(*) from public.field_visits where customer_id = %s", [c["customer"]])[0][0] == 0
    left = {str(r[0]) for r in db.admin("select id from public.attachments where customer_id = %s", [c["customer"]])}
    assert left == {kept}  # o que o armazenamento ainda não apagou continua na fila


def test_a_customer_cannot_have_more_than_twenty_open_visits(db, field):
    c = field
    for _ in range(20):
        schedule(db, c)
    db.fails("53400", c["doc"], "select public.schedule_field_visit(%s, %s, %s, now() + interval '3 hours')", [c["tenant"], c["customer"], c["doc_m"]])
    first = db.admin("select id from public.field_visits where customer_id = %s limit 1", [c["customer"]])[0][0]
    db.run(c["doc"], "select public.cancel_field_visit(%s, %s, 'abrir vaga na agenda')", [c["tenant"], first])
    assert schedule(db, c)


def test_visits_follow_the_portfolio_of_the_customer(db):
    from test_customer_portfolio import clinic as _clinic  # noqa: F401
    import test_customer_portfolio as tp
    tenant, owner, unit = tp.provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'scheduling', true)", [tenant])
    db.platform(SET, [tenant, "scheduling.field_visits", True, None])
    perms = tp.WORK + ["schedule.read", "schedule.write"]
    d1, m1, _ = db.member(tenant, owner, 783001, perms, role_key="campo_a")
    d2, m2, _ = db.member(tenant, owner, 783002, perms, role_key="campo_b")
    customer = str(__import__("uuid").uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Minha')", [tenant, customer])
    v = str(db.one(d1, "select public.schedule_field_visit(%s, %s, %s, now() + interval '2 hours')", [tenant, customer, m1]))
    db.fails("22023", d2, "select * from public.customer_field_visits(%s, %s)", [tenant, customer])
    db.fails("22023", d2, "select public.schedule_field_visit(%s, %s, %s, now() + interval '2 hours')", [tenant, customer, m2])
    db.fails("22023", d2, "select public.cancel_field_visit(%s, %s, 'sem acesso à ficha')", [tenant, v])
    assert db.run(d2, "select * from public.field_visits_pending(%s)", [tenant]) == []
    assert len(db.run(d1, "select * from public.customer_field_visits(%s, %s)", [tenant, customer])) == 1


def test_scheduling_needs_the_module_and_an_active_professional(db, field):
    c = field
    t = c["tenant"]
    db.admin("update public.memberships set status = 'suspended' where tenant_id = %s and id = %s", [t, c["doc2_m"]])
    db.fails("22023", c["doc"], "select public.schedule_field_visit(%s, %s, %s, now() + interval '2 hours')", [t, c["customer"], c["doc2_m"]])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'scheduling', false)", [t])
    db.fails("42501", c["doc"], "select public.schedule_field_visit(%s, %s, %s, now() + interval '2 hours')", [t, c["customer"], c["doc_m"]])


def test_identity_and_presence_proof_never_change_by_any_path(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    db.run(c["doc"], "select public.field_visit_checkin(%s, %s, -23.55, -46.63, true)", [t, v])
    for sql in ("update public.field_visits set professional_id = %s where id = %s", "update public.field_visits set customer_id = gen_random_uuid() where id = %s",
                "update public.field_visits set checkin_lat = 10 where id = %s", "update public.field_visits set checkin_at = now() - interval '1 day' where id = %s",
                "update public.field_visits set location_consent = false where id = %s"):
        params = [c["doc2_m"], v] if "%s where id = %s" in sql else [v]
        with pytest.raises(psycopg.Error) as err:
            db.admin(sql, params)
        assert err.value.sqlstate in ("42501", "23503"), sql
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'done', null, null, -23.55, -46.63, true)", [t, v])
    with pytest.raises(psycopg.Error) as err:
        db.admin("update public.field_visits set checkout_lat = 10 where id = %s", [v])
    assert err.value.sqlstate == "42501"


def test_the_customer_answers_only_future_visits_and_confirms_only_real_guidance(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    lid, token = link(db, c)
    accept(db, c, token)
    setvisit(db, v, scheduled_for=db.admin("select now() - interval '1 hour'")[0][0])
    with pytest.raises(psycopg.Error) as err:  # a hora da visita já passou
        as_email(db, c["client"], c["email"], "select public.answer_field_visit(%s, %s, 'present')", [lid, v])
    assert err.value.sqlstate == "22023"
    with pytest.raises(psycopg.Error) as err:  # sem orientação não há o que confirmar
        as_email(db, c["client"], c["email"], "select public.confirm_field_visit_guidance(%s, %s)", [lid, v])
    assert err.value.sqlstate == "22023"


def test_the_explicit_revokes_close_the_visit_table_and_the_anonymous_confirmation(db):
    migration = "20261207110000_field_visits.sql"
    explicit_revoke_holds(db, migration, "public.field_visits", ("anon", "authenticated", "bortys_worker"))
    explicit_revoke_holds(db, migration, "public.confirm_field_visit_guidance(uuid, uuid)", ("anon",), function=True)


def test_scheduling_is_audited_by_row_and_the_customer_list_hides_cancelled_visits(db, field):
    c = field
    t = c["tenant"]
    v = schedule(db, c)
    assert db.admin("select count(*) from public.audit_events where action = 'insert' and entity_type = 'field_visits' and entity_id = %s", [v])[0][0] == 1
    gone = schedule(db, c, hours=3)
    db.run(c["doc"], "select public.cancel_field_visit(%s, %s, 'cliente pediu outro dia')", [t, gone])
    lid, token = link(db, c)
    accept(db, c, token)
    assert [str(r[0]) for r in as_email(db, c["client"], c["email"], "select * from public.my_field_visits(%s)", [lid])] == [v]


def test_a_customer_confirms_only_the_guidance_of_their_own_visit(db, field):
    c = field
    t = c["tenant"]
    other = str(__import__("uuid").uuid4())
    db.run(c["doc"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Outra')", [t, other])
    v_other = schedule(db, c, customer=other)
    db.run(c["doc"], "select public.field_visit_checkin(%s, %s)", [t, v_other])
    db.run(c["doc"], "select public.field_visit_finish(%s, %s, 'done', null, 'Orientação da outra cliente')", [t, v_other])
    lid, token = link(db, c)
    accept(db, c, token)
    with pytest.raises(psycopg.Error) as err:  # a orientação existe e está pendente: só a dona pode confirmar
        as_email(db, c["client"], c["email"], "select public.confirm_field_visit_guidance(%s, %s)", [lid, v_other])
    assert err.value.sqlstate == "22023"
    assert row(db, v_other, "guidance_confirmed_at is null") == (True,)


def test_the_pending_queue_never_shows_a_customer_outside_the_callers_portfolio(db):
    import test_customer_portfolio as tp
    tenant, owner, _ = tp.provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'scheduling', true)", [tenant])
    db.platform(SET, [tenant, "scheduling.field_visits", True, None])
    perms = tp.WORK + ["schedule.read", "schedule.write"]
    d1, m1, _ = db.member(tenant, owner, 784001, perms, role_key="campo_c")
    keeper, _, _ = db.member(tenant, owner, 784002, perms + ["customers.custody"], role_key="guarda_c")
    customer = str(__import__("uuid").uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Da carteira de outro')", [tenant, customer])
    v = str(db.one(d1, "select public.schedule_field_visit(%s, %s, %s, now() + interval '2 hours')", [tenant, customer, m1]))
    db.run(d1, "select public.field_visit_finish(%s, %s, 'absent')", [tenant, v])
    assert len(db.run(d1, "select * from public.field_visits_pending(%s)", [tenant])) == 1
    # quem tem a guarda lista as pendências de todos, mas só dos clientes que enxerga: este não é dele
    assert db.run(keeper, "select * from public.field_visits_pending(%s)", [tenant]) == []
