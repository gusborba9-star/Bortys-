"""Canal do cliente, fatia C7: indicadores de resposta, abandono e carga; encerramento do vínculo com aviso."""
import time
import uuid

from conftest import uid
from test_channel_sentinel import answer, checkin, old_customer, pending
from test_channel_sla import age, queue
from test_channel_thread import reply, say, started
from test_customer_channel import CH, FOLLOW, _n, as_email, case, provision  # noqa: F401


def ind(db, c, days=30, who="boss"):
    return {r[0]: float(r[1]) for r in db.run(c[who], "select * from public.channel_indicators(%s, %s)", [c["tenant"], days])}


def announce(db, c, lid, reason="care_completed", days=0, continuity=None, who="boss"):
    return str(db.run(c[who], "select public.announce_care_closure(%s, %s, %s, %s, %s)", [c["tenant"], lid, reason, days, continuity])[0][0])


def closures(db, c, who="boss"):
    return db.run(c[who], "select * from public.customer_closures(%s, %s)", [c["tenant"], c["customer"]])


def mature(db, closure):
    """Faz o aviso vencer sem esperar os dias."""
    db.admin("update public.care_closures set announced_at = now() - interval '40 days', notice_until = now() - interval '1 day' where id = %s", [closure])


# ───────────── indicadores ─────────────
def test_indicators_start_at_zero_and_validate_the_window(db, case):
    c = case
    got = ind(db, c)
    assert got["received"] == 0 and got["answered"] == 0 and got["waiting"] == 0 and got["median_hours"] == 0
    for days in (0, 1, 8, 365, None):
        db.fails("22023", c["boss"], "select * from public.channel_indicators(%s, %s)", [c["tenant"], days])


def test_response_time_batches_and_the_company_deadline(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid, "Primeira")
    say(db, c, lid, "Segunda")
    db.admin("update public.customer_reports set created_at = now() - interval '30 hours' where customer_id = %s", [c["customer"]])
    reply(db, c, lid, "Resposta tardia")                     # lote de 2 mensagens, respondido em ~30 h (fora das 24 h)
    say(db, c, lid, "Terceira")
    db.admin("update public.customer_reports set created_at = now() - interval '2 hours' where body = 'Terceira'")
    db.admin("update public.channel_replies set created_at = now() - interval '3 hours' where body = 'Resposta tardia'")
    got = ind(db, c)
    assert got["received"] == 3 and got["answered"] == 1 and got["in_time"] == 0
    assert 26.5 < got["median_hours"] < 27.5
    reply(db, c, lid, "Rápida")
    got = ind(db, c)
    assert got["answered"] == 2 and got["in_time"] == 1
    assert got["waiting"] == 0 and got["overdue"] == 0
    db.run(c["boss"], "select public.set_channel_policy(%s, 1, null, null)", [c["tenant"]])
    assert ind(db, c)["in_time"] == 0                        # prazo menor: a resposta de 2 h já não está no prazo


def test_median_and_p90_use_the_right_percentiles(db, case):
    c = case
    lid = started(db, c)
    for i, hours in enumerate((1, 2, 10)):
        days = 20 - 5 * i
        say(db, c, lid, f"M{i}")
        db.admin("update public.customer_reports set created_at = now() - make_interval(days => %s, hours => %s) where body = %s", [days, hours, f"M{i}"])
        reply(db, c, lid, f"R{i}")
        db.admin("update public.channel_replies set created_at = now() - make_interval(days => %s) where body = %s", [days, f"R{i}"])
    got = ind(db, c)
    assert got["answered"] == 3 and got["median_hours"] == 2.0
    assert ind(db, c, 7)["answered"] == 0 and ind(db, c, 30)["answered"] == 3
    assert 8.0 < got["p90_hours"] < 8.8


def test_window_waiting_and_overdue_follow_the_queue(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid, "Antiga")
    age(db, c, 24 * 20)
    assert ind(db, c, 7)["received"] == 0 and ind(db, c, 30)["received"] == 1
    got = ind(db, c, 90)
    assert got["waiting"] == 1 and got["overdue"] == 1 and got["escalated"] == 1
    assert queue(db, c)[0][5] == "escalated"
    # atrasada e escalada são níveis diferentes: 30 h está atrasada, não escalada
    age(db, c, 30)
    got = ind(db, c, 90)
    assert got["waiting"] == 1 and got["overdue"] == 1 and got["escalated"] == 0


def test_indicators_count_signals_checkins_and_closures(db, case):
    c = case
    lid = started(db, c)
    old_customer(db, c, 200)
    ck = checkin(db, c, lid)
    answer(db, c, lid, ck, "ok")
    got = ind(db, c)
    assert got["checkins_sent"] == 1 and got["checkins_answered"] == 1
    checkin(db, c, lid, "presence")                        # sem resposta: conta como enviado, não como respondido
    got = ind(db, c)
    assert got["checkins_sent"] == 2 and got["checkins_answered"] == 1
    db.admin("update public.channel_checkins set asked_at = now() - interval '60 days' where id = %s", [ck])
    assert ind(db, c, 30)["checkins_sent"] == 1 and ind(db, c, 90)["checkins_sent"] == 2
    assert ind(db, c, 30)["checkins_answered"] == 0 and ind(db, c, 90)["checkins_answered"] == 1
    db.admin("update public.channel_checkins set asked_at = now() where id = %s", [ck])
    old_customer(db, c, 200)
    db.admin("update public.channel_checkins set answered_at = now() - interval '200 days' where id = %s", [ck])
    assert ind(db, c).get("sig_no_return") == 1.0
    # o indicador mostra o problema inteiro: adiar o sinal na sentinela não o apaga do número
    db.run(c["boss"], "select public.resolve_sentinel(%s, %s, 'no_return', 'not_needed')", [c["tenant"], c["customer"]])
    assert db.run(c["boss"], "select * from public.channel_sentinel(%s)", [c["tenant"]]) == []
    assert ind(db, c).get("sig_no_return") == 1.0
    cl = announce(db, c, lid, "company_closing", 30, "Procure outra clínica")
    got = ind(db, c)
    assert got["closures_announced"] == 1 and got["closures_due"] == 0
    mature(db, cl)
    assert ind(db, c)["closures_due"] == 1


def test_indicators_are_closed_to_outsiders_and_follow_the_portfolio(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    d1, _, _ = db.member(tenant, owner, 776001 + k, CH, role_key=f"i1{k}")
    d2, _, _ = db.member(tenant, owner, 776002 + k, CH, role_key=f"i2{k}")
    customer = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Do 1')", [tenant, customer])
    row = db.run(d1, "select * from public.create_customer_link(%s, %s, 'ind@exemplo.com')", [tenant, customer])[0]
    patient = uid(776900 + k)
    as_email(db, patient, "ind@exemplo.com", "select public.accept_customer_link(%s)", [row[1]])
    as_email(db, patient, "ind@exemplo.com", "select public.send_channel_report(%s, 'question', 'Oi')", [str(row[0])])
    mine = {r[0]: float(r[1]) for r in db.run(d1, "select * from public.channel_indicators(%s, 30)", [tenant])}
    theirs = {r[0]: float(r[1]) for r in db.run(d2, "select * from public.channel_indicators(%s, 30)", [tenant])}
    assert mine["received"] == 1 and mine["waiting"] == 1
    assert theirs["received"] == 0 and theirs["waiting"] == 0
    stranger = uid(776800 + k)
    db.fails("42501", stranger, "select * from public.channel_indicators(%s, 30)", [tenant])
    db.fails("42501", stranger, "select * from public.channel_capacity(%s)", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', false)", [tenant])
    db.fails("42501", d1, "select * from public.channel_indicators(%s, 30)", [tenant])


def test_capacity_is_for_managers_only_and_counts_open_load(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid, "Preciso")
    db.admin("insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by)"
             " values (%s, %s, 'Atrasada', 'contact', current_date - 3, %s, %s)", [c["tenant"], c["customer"], c["boss_m"], c["boss"]])
    rows = db.run(c["boss"], "select * from public.channel_capacity(%s)", [c["tenant"]])
    mine = [r for r in rows if str(r[0]) == str(c["boss_m"])]
    assert len(mine) == 1 and mine[0][1] == 2 and mine[0][2] == 1 and mine[0][3] == 1
    # tarefa já feita não é carga
    db.admin("insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by, status, outcome, done_at, done_by)"
             " values (%s, %s, 'Feita', 'contact', current_date - 9, %s, %s, 'done', 'reached', now(), %s)", [c["tenant"], c["customer"], c["boss_m"], c["boss"], c["boss_m"]])
    mine = [r for r in db.run(c["boss"], "select * from public.channel_capacity(%s)", [c["tenant"]]) if str(r[0]) == str(c["boss_m"])]
    assert mine[0][1] == 2 and mine[0][2] == 1
    # tarefa para hoje ainda não está atrasada
    db.admin("insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by)"
             " values (%s, %s, 'Hoje', 'contact', current_date, %s, %s)", [c["tenant"], c["customer"], c["boss_m"], c["boss"]])
    mine = [r for r in db.run(c["boss"], "select * from public.channel_capacity(%s)", [c["tenant"]]) if str(r[0]) == str(c["boss_m"])]
    assert mine[0][1] == 3 and mine[0][2] == 1
    db.fails("42501", c["pro"], "select * from public.channel_capacity(%s)", [c["tenant"]])
    db.fails("42501", c["client"], "select * from public.channel_capacity(%s)", [c["tenant"]], email=c["email"])


# ───────────── encerramento com aviso ─────────────
def test_announce_validation_and_rules_for_company_decisions(db, case):
    c = case
    lid = started(db, c)
    for reason, days in (("nada", 5), (None, 5), ("care_completed", -1), ("care_completed", 91), ("care_completed", None)):
        db.fails("22023", c["boss"], "select public.announce_care_closure(%s, %s, %s, %s, null)", [c["tenant"], lid, reason, days])
    # decisão da empresa: aviso mínimo de 30 dias e plano de continuidade
    for reason in ("moved_away", "company_closing", "team_change"):
        db.fails("22023", c["boss"], "select public.announce_care_closure(%s, %s, %s, 29, 'Procure a UBS')", [c["tenant"], lid, reason])
        db.fails("22023", c["boss"], "select public.announce_care_closure(%s, %s, %s, 30, null)", [c["tenant"], lid, reason])
        db.fails("22023", c["boss"], "select public.announce_care_closure(%s, %s, %s, 30, '   ')", [c["tenant"], lid, reason])
    db.fails("22023", c["boss"], "select public.announce_care_closure(%s, %s, 'care_completed', 0, %s)", [c["tenant"], lid, "x" * 301])
    assert closures(db, c) == []
    announce(db, c, lid, "company_closing", 30, "Procure a UBS do bairro; seus registros ficam disponíveis")
    db.fails("22023", c["boss"], "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [c["tenant"], lid])   # só um aviso aberto


def test_the_patient_sees_the_notice_and_the_plan_but_nothing_internal(db, case):
    c = case
    lid = started(db, c)
    assert as_email(db, c["client"], c["email"], "select * from public.my_channel_closure(%s)", [lid]) == []
    announce(db, c, lid, "team_change", 45, "Passamos o acompanhamento para a Dra. Ana")
    row = as_email(db, c["client"], c["email"], "select * from public.my_channel_closure(%s)", [lid])[0]
    assert row[0] == "team_change" and row[1] == "Passamos o acompanhamento para a Dra. Ana"
    ev = as_email(db, c["client"], c["email"], "select event_kind, event_detail from public.my_channel_events(%s)", [lid])
    assert ("closure", None) in [tuple(r) for r in ev]
    db.fails("22023", c["boss"], "select * from public.my_channel_closure(%s)", [lid])


def test_completion_waits_for_the_notice_then_ends_the_bond(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid, "Oi")
    cl = announce(db, c, lid, "company_closing", 30, "Procure outra clínica")
    db.run(c["boss"], "select public.hold_channel(%s, %s, 'awaiting_patient', 3)", [c["tenant"], lid])
    assert db.admin("select count(*) from public.channel_holds where link_id = %s", [lid])[0][0] == 1
    row = closures(db, c)[0]
    assert row[6] == "announced" and row[8] is False and row[9] is True
    db.fails("22023", c["boss"], "select public.complete_care_closure(%s, %s)", [c["tenant"], cl])     # aviso ainda correndo
    assert db.run(c["boss"], "select * from public.due_care_closures(%s)", [c["tenant"]]) == []
    mature(db, cl)
    due = db.run(c["boss"], "select * from public.due_care_closures(%s)", [c["tenant"]])
    assert len(due) == 1 and str(due[0][0]) == cl and closures(db, c)[0][8] is True
    db.run(c["boss"], "select public.complete_care_closure(%s, %s)", [c["tenant"], cl])
    assert db.admin("select status from public.customer_links where id = %s", [lid])[0][0] == "revoked"
    assert db.admin("select count(*) from public.channel_holds where link_id = %s", [lid])[0][0] == 0
    assert closures(db, c)[0][6] == "completed"
    assert db.run(c["boss"], "select * from public.due_care_closures(%s)", [c["tenant"]]) == []
    db.fails("22023", c["client"], "select * from public.my_channel_thread(%s)", [lid], email=c["email"])
    db.fails("22023", c["boss"], "select public.complete_care_closure(%s, %s)", [c["tenant"], cl])     # já concluído
    db.fails("22023", c["boss"], "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [c["tenant"], lid])  # vínculo encerrado
    kinds = [r[0] for r in db.admin("select kind from public.channel_events where link_id = %s", [lid])]
    assert "closure" in kinds and "revoked" in kinds
    for action in ("care_closure_announced", "care_closure_completed"):
        assert db.admin("select count(*) from public.audit_events where action = %s", [action])[0][0] >= 1


def test_cancel_returns_the_bond_to_normal_and_allows_a_new_notice(db, case):
    c = case
    lid = started(db, c)
    cl = announce(db, c, lid, "patient_request", 0)
    assert db.admin("select count(*) from public.audit_events where action = 'care_closure_announced'")[0][0] >= 1
    db.run(c["owner"], "select public.cancel_care_closure(%s, %s)", [c["tenant"], cl])     # quem cancela fica registrado, não quem anunciou
    ended_by = db.admin("select ended_by from public.care_closures where id = %s", [cl])[0][0]
    assert str(ended_by) != str(c["boss_m"]) and ended_by is not None
    assert db.admin("select count(*) from public.audit_events where action = 'care_closure_cancelled'")[0][0] >= 1
    assert closures(db, c)[0][6] == "cancelled"
    assert as_email(db, c["client"], c["email"], "select * from public.my_channel_closure(%s)", [lid]) == []
    db.fails("22023", c["boss"], "select public.complete_care_closure(%s, %s)", [c["tenant"], cl])
    db.fails("22023", c["boss"], "select public.cancel_care_closure(%s, %s)", [c["tenant"], cl])
    announce(db, c, lid, "care_completed", 0)
    assert len(closures(db, c)) == 2


def test_closure_is_closed_to_outsiders_clients_and_other_companies(db, case):
    c = case
    lid = started(db, c)
    cl = announce(db, c, lid, "care_completed", 0)
    stranger = uid(777000 + next(_n))
    for sql, params in (("select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [c["tenant"], lid]),
                        ("select public.cancel_care_closure(%s, %s)", [c["tenant"], cl]),
                        ("select public.complete_care_closure(%s, %s)", [c["tenant"], cl]),
                        ("select * from public.customer_closures(%s, %s)", [c["tenant"], c["customer"]]),
                        ("select * from public.due_care_closures(%s)", [c["tenant"]])):
        db.fails("42501", stranger, sql, params)
        db.fails("42501", c["client"], sql, params, email=c["email"])
    tenant2, owner2, _ = provision(db, "shared")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant2])
    db.run(owner2, "select public.set_tenant_module(%s, 'channel', true)", [tenant2])
    db.fails("22023", owner2, "select public.cancel_care_closure(%s, %s)", [tenant2, cl])
    db.fails("22023", owner2, "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [tenant2, lid])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("42501", c["boss"], "select public.complete_care_closure(%s, %s)", [c["tenant"], cl])


def test_only_the_manager_or_the_responsible_can_end_the_care(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    d1, _, _ = db.member(tenant, owner, 778001 + k, CH, role_key=f"e1{k}")
    d2, _, _ = db.member(tenant, owner, 778002 + k, CH, role_key=f"e2{k}")
    customer = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Do 1')", [tenant, customer])
    row = db.run(d1, "select * from public.create_customer_link(%s, %s, 'enc@exemplo.com')", [tenant, customer])[0]
    patient = uid(778900 + k)
    as_email(db, patient, "enc@exemplo.com", "select public.accept_customer_link(%s)", [row[1]])
    lid = str(row[0])
    db.fails("22023", d2, "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [tenant, lid])   # não enxerga o cliente
    cl = db.run(d1, "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [tenant, lid])[0][0]
    db.fails("22023", d2, "select public.cancel_care_closure(%s, %s)", [tenant, str(cl)])
    # o aviso vencido só aparece para quem enxerga o cliente
    mature(db, str(cl))
    assert len(db.run(d1, "select * from public.due_care_closures(%s)", [tenant])) == 1
    assert db.run(d2, "select * from public.due_care_closures(%s)", [tenant]) == []
    assert db.run(owner, "select * from public.due_care_closures(%s)", [tenant]) == []
    db.run(d1, "select public.cancel_care_closure(%s, %s)", [tenant, str(cl)])


def test_capacity_ignores_customers_the_manager_cannot_see(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    d1, m1, _ = db.member(tenant, owner, 779001 + k, CH, role_key=f"k1{k}")
    customer = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Do 1')", [tenant, customer])
    db.admin("insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by)"
             " values (%s, %s, 'Do 1', 'contact', current_date, %s, %s)", [tenant, customer, m1, d1])
    assert db.run(owner, "select * from public.channel_capacity(%s)", [tenant]) == []


def test_a_unit_scoped_member_who_sees_the_customer_does_not_end_the_care(db):
    tenant, owner, unit = provision(db, "shared")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    boss, _, _ = db.member(tenant, owner, 780001 + k, CH, role_key=f"u1{k}")
    scoped, _, _ = db.member(tenant, owner, 780002 + k, FOLLOW, unit=unit, role_key=f"u2{k}")
    customer = str(uuid.uuid4())
    db.run(boss, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Compartilhado')", [tenant, customer])
    row = db.run(boss, "select * from public.create_customer_link(%s, %s, 'uni@exemplo.com')", [tenant, customer])[0]
    as_email(db, uid(780900 + k), "uni@exemplo.com", "select public.accept_customer_link(%s)", [row[1]])
    cl = str(db.run(boss, "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [tenant, str(row[0])])[0][0])
    db.fails("42501", scoped, "select public.cancel_care_closure(%s, %s)", [tenant, cl])
    assert db.admin("select status from public.care_closures where id = %s", [cl])[0][0] == "announced"


def test_a_merged_customer_cannot_receive_a_closure(db, case):
    c = case
    lid = started(db, c)
    other = str(uuid.uuid4())
    db.admin("insert into public.customers (tenant_id, id, name) values (%s, %s, 'Principal')", [c["tenant"], other])
    db.admin("update public.customers set merged_into = %s, merged_at = now() where id = %s", [other, c["customer"]])
    db.fails("22023", c["boss"], "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [c["tenant"], lid])


def test_rate_guard_limits_creation_per_person_per_minute(db, case):
    c = case
    lid = started(db, c)
    # o limite conta por minuto: se as 20 chamadas atravessassem a virada do minuto, a contagem recomeçava e a 21ª passava
    # (reprovava ao acaso em máquina lenta). Começa cedo no minuto para caber nele.
    seconds = float(db.admin("select extract(second from clock_timestamp())")[0][0])
    if seconds > 20:
        time.sleep(61 - seconds)
    before = db.admin("select coalesce(sum(hits), 0) from app.rate_hits")[0][0]
    for _ in range(20):
        cl = announce(db, c, lid, "care_completed", 0)
        db.run(c["boss"], "select public.cancel_care_closure(%s, %s)", [c["tenant"], cl])
    db.fails("53400", c["boss"], "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [c["tenant"], lid])
    assert db.admin("select sum(hits) from app.rate_hits")[0][0] - before == 20   # a 21ª foi recusada e desfeita
    # outra pessoa não é afetada pelo limite da primeira
    db.run(c["owner"], "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [c["tenant"], lid])
    # a janela seguinte volta a aceitar
    db.admin("update app.rate_hits set window_start = window_start - interval '2 minutes'")
    db.run(c["owner"], "select public.cancel_care_closure(%s, %s)", [c["tenant"], db.admin("select id from public.care_closures where status = 'announced'")[0][0]])
    db.run(c["boss"], "select public.announce_care_closure(%s, %s, 'care_completed', 0, null)", [c["tenant"], lid])
    # a contagem fica no balde da tabela e janelas antigas da própria pessoa são limpas na próxima escrita
    assert db.admin("select count(*) from app.rate_hits where bucket = 'care_closures'")[0][0] >= 1
    db.admin("update app.rate_hits set window_start = window_start - interval '3 hours' where bucket = 'care_closures'")
    db.run(c["boss"], "select public.cancel_care_closure(%s, %s)", [c["tenant"], db.admin("select id from public.care_closures where status = 'announced' limit 1")[0][0]])
    announce(db, c, lid, "care_completed", 0)
    assert db.admin("select count(*) from app.rate_hits where bucket = 'care_closures' and actor = %s and window_start < now() - interval '1 hour'", [c["boss"]])[0][0] == 0


def test_rate_table_is_closed_to_clients_and_admin_writes_are_not_counted(db, case):
    c = case
    started(db, c)
    for role in ("anon", "authenticated", "public"):
        assert db.admin("select count(*) from information_schema.role_table_grants where table_schema = 'app' and table_name = 'rate_hits' and grantee = %s", [role])[0][0] == 0
    before = db.admin("select coalesce(sum(hits), 0) from app.rate_hits")[0][0]
    db.admin("update public.customers set name = name where id = %s", [c["customer"]])
    assert db.admin("select coalesce(sum(hits), 0) from app.rate_hits")[0][0] == before
