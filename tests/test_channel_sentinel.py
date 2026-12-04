"""Canal do cliente, fatia C6: Sentinela de continuidade e check-in respondido pelo paciente."""
import uuid

from conftest import uid
from test_channel_sla import set_policy
from test_channel_thread import reply, say, started
from test_customer_channel import CH, _n, as_email, case, provision  # noqa: F401


def sentinel(db, c, who="boss"):
    return db.run(c[who], "select * from public.channel_sentinel(%s)", [c["tenant"]])


def rule(db, c, who="boss"):
    rows = sentinel(db, c, who)
    return rows[0][2] if rows else None


def old_customer(db, c, days=100):
    db.admin("alter table public.customers disable trigger a_immutable")
    db.admin("update public.customers set created_at = now() - make_interval(days => %s) where id = %s", [days, c["customer"]])
    db.admin("alter table public.customers enable trigger a_immutable")


def done_task(db, c, days_ago, outcome="reached"):
    db.admin("insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, status, outcome, done_at, done_by, created_by)"
             " values (%s, %s, 'Contato', 'contact', current_date, %s, 'done', %s, now() - make_interval(days => %s), %s, %s)",
             [c["tenant"], c["customer"], c["boss_m"], outcome, days_ago, c["boss"], c["boss"]])


def open_task(db, c):
    db.admin("insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by)"
             " values (%s, %s, 'Aberta', 'contact', current_date, %s, %s)", [c["tenant"], c["customer"], c["boss_m"], c["boss"]])


def checkin(db, c, lid, purpose="checkin", note=None, task=None, who="boss"):
    return str(db.run(c[who], "select public.send_channel_checkin(%s, %s, %s, %s, %s)", [c["tenant"], lid, purpose, note, task])[0][0])


def answer(db, c, lid, ck, ans, note=None):
    return as_email(db, c["client"], c["email"], "select public.answer_channel_checkin(%s, %s, %s, %s)", [lid, ck, ans, note])


def pending(db, c, lid):
    return as_email(db, c["client"], c["email"], "select * from public.my_channel_checkins(%s)", [lid])


# ───────────── Sentinela ─────────────
def test_no_signal_for_a_fresh_or_unfollowed_customer(db, case):
    c = case
    assert sentinel(db, c) == []
    old_customer(db, c)
    assert sentinel(db, c) == []          # cliente sem vínculo, plano nem contato concluído: fora do acompanhamento
    started(db, c)
    row = sentinel(db, c)[0]
    assert row[2] == "no_return" and row[1] == "Maria Cliente" and row[4] >= 99


def test_no_return_uses_the_company_window_and_any_patient_activity_clears_it(db, case):
    c = case
    lid = started(db, c)
    old_customer(db, c, 100)
    assert rule(db, c) == "no_return"
    db.run(c["boss"], "select public.set_sentinel_policy(%s, 200, 3)", [c["tenant"]])
    assert rule(db, c) is None
    db.run(c["boss"], "select public.set_sentinel_policy(%s, 30, 3)", [c["tenant"]])
    assert rule(db, c) == "no_return"
    say(db, c, lid, "Voltei")
    reply(db, c, lid)
    assert rule(db, c) is None


def test_any_other_activity_with_the_company_clears_the_return_signal(db, case):
    c = case
    started(db, c)
    old_customer(db, c, 200)
    assert rule(db, c) == "no_return"
    le, = db.admin("select legal_entity_id from public.customers where id = %s", [c["customer"]])[0]
    unit, = db.admin("select id from public.units where tenant_id = %s and legal_entity_id = %s limit 1", [c["tenant"], le])[0]
    base = [c["tenant"], unit, le, c["customer"]]
    inserts = {
        "service_requests": "insert into public.service_requests (tenant_id, unit_id, legal_entity_id, customer_id, summary) values (%s, %s, %s, %s, 'Pedido')",
        "work_orders": "insert into public.work_orders (tenant_id, unit_id, legal_entity_id, customer_id) values (%s, %s, %s, %s)",
        "conversations": "insert into public.conversations (tenant_id, unit_id, legal_entity_id, customer_id, channel) values (%s, %s, %s, %s, 'phone')",
    }
    for table, sql in inserts.items():
        db.admin(sql, base)
        assert rule(db, c) is None, table
        db.admin(f"delete from public.{table} where customer_id = %s", [c["customer"]])
        assert rule(db, c) == "no_return", table


def test_a_patient_message_counts_even_when_its_task_was_closed_long_ago(db, case):
    c = case
    lid = started(db, c)
    old_customer(db, c, 200)
    say(db, c, lid, "Voltei a procurar")
    db.admin("update public.care_tasks set status = 'done', outcome = 'reached', done_at = now() - interval '150 days', done_by = %s where customer_id = %s", [c["boss"], c["customer"]])
    db.admin("update public.customer_reports set created_at = now() - interval '5 days' where customer_id = %s", [c["customer"]])
    assert rule(db, c) is None          # a mensagem de 5 dias é atividade, mesmo com a tarefa baixada há 150
    db.admin("update public.customer_reports set created_at = now() - interval '120 days' where customer_id = %s", [c["customer"]])
    assert rule(db, c) == "no_return"


def test_inactive_and_merged_customers_do_not_raise_signals(db, case):
    c = case
    started(db, c)
    old_customer(db, c, 200)
    assert rule(db, c) == "no_return"
    db.admin("update public.customers set status = 'inactive' where id = %s", [c["customer"]])
    assert sentinel(db, c) == []
    db.admin("update public.customers set status = 'active' where id = %s", [c["customer"]])
    assert rule(db, c) == "no_return"
    other = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Sobrevivente')", [c["tenant"], other])
    db.admin("update public.customers set merged_into = %s, merged_at = now() where id = %s", [other, c["customer"]])
    assert sentinel(db, c) == []


def test_open_task_means_the_work_is_already_charged(db, case):
    c = case
    started(db, c)
    old_customer(db, c)
    open_task(db, c)
    assert rule(db, c) is None


def test_priority_checkin_over_contact_failed_over_no_return(db, case):
    c = case
    lid = started(db, c)
    old_customer(db, c, 200)
    done_task(db, c, 20, "no_answer")
    assert rule(db, c) == "contact_failed"
    ck = checkin(db, c, lid)
    assert rule(db, c) == "contact_failed"            # check-in ainda dentro da espera
    db.admin("update public.channel_checkins set asked_at = now() - interval '5 days' where id = %s", [ck])
    assert rule(db, c) == "checkin_unanswered"
    answer(db, c, lid, ck, "ok")
    assert rule(db, c) is None                        # o paciente respondeu: houve atividade depois da tentativa


def test_contact_failed_needs_the_last_attempt_and_no_activity_after(db, case):
    c = case
    started(db, c)
    old_customer(db, c, 10)
    done_task(db, c, 1, "no_answer")
    assert rule(db, c) is None                         # dentro da espera
    db.admin("update public.care_tasks set done_at = now() - interval '6 days'")
    assert rule(db, c) == "contact_failed"
    done_task(db, c, 4, "reached")                     # tentativa mais recente atendida
    assert rule(db, c) is None


def test_plan_review_after_a_completed_plan_without_next_step(db, case):
    c = case
    started(db, c)
    old_customer(db, c, 100)
    pid = str(uuid.uuid4())
    db.admin("insert into public.care_plans (tenant_id, id, customer_id, title, status, started_on, created_by, ended_at)"
             " values (%s, %s, %s, 'Pós-operatório', 'completed', current_date - 60, %s, now() - interval '40 days')",
             [c["tenant"], pid, c["customer"], c["boss"]])
    assert rule(db, c) == "plan_review"
    db.admin("update public.care_plans set ended_at = now() - interval '5 days' where id = %s", [pid])
    assert rule(db, c) is None                         # recém-concluído: ainda não é esquecimento
    db.admin("update public.care_plans set ended_at = now() - interval '40 days' where id = %s", [pid])
    db.admin("insert into public.care_plans (tenant_id, customer_id, title, status, started_on, created_by)"
             " values (%s, %s, 'Novo', 'active', current_date - 60, %s)", [c["tenant"], c["customer"], c["boss"]])
    assert rule(db, c) is None                         # já existe plano ativo (mesmo iniciado antes do fim do outro)


def test_resolve_snoozes_by_fixed_window_and_never_erases(db, case):
    c = case
    started(db, c)
    old_customer(db, c)
    for outcome, days in (("contacted", 30), ("scheduled", 30), ("not_needed", 90)):
        db.run(c["boss"], "select public.resolve_sentinel(%s, %s, 'no_return', %s)", [c["tenant"], c["customer"], outcome])
        assert sentinel(db, c) == []
        got = db.admin("select outcome, round(extract(epoch from until_at - decided_at) / 86400)::int from public.sentinel_decisions")[0]
        assert got == (outcome, days)
    db.admin("update public.sentinel_decisions set decided_at = now() - interval '100 days', until_at = now() - interval '10 days'")
    assert rule(db, c) == "no_return"                  # o adiamento venceu: o sinal volta
    assert db.admin("select count(*) from public.audit_events where action = 'sentinel_resolved'")[0][0] == 3


def test_resolve_with_task_creates_work_for_the_decider(db, case):
    c = case
    started(db, c)
    old_customer(db, c)
    db.run(c["boss"], "select public.resolve_sentinel(%s, %s, 'no_return', 'task')", [c["tenant"], c["customer"]])
    t = db.admin("select title, status, assignee_id from public.care_tasks where customer_id = %s", [c["customer"]])
    assert len(t) == 1 and t[0][1] == "open" and str(t[0][2]) == str(c["boss_m"])
    assert sentinel(db, c) == []


def test_resolve_rejects_invented_signals_and_bad_codes(db, case):
    c = case
    started(db, c)
    for rule_, outcome in (("no_return", "contacted"), ("plan_review", "contacted")):       # nenhum sinal existe ainda
        db.fails("22023", c["boss"], "select public.resolve_sentinel(%s, %s, %s, %s)", [c["tenant"], c["customer"], rule_, outcome])
    old_customer(db, c)
    for rule_, outcome in (("nada", "contacted"), ("no_return", "ignorar"), (None, "contacted"), ("no_return", None), ("plan_review", "contacted")):
        db.fails("22023", c["boss"], "select public.resolve_sentinel(%s, %s, %s, %s)", [c["tenant"], c["customer"], rule_, outcome])
    db.fails("22023", c["boss"], "select public.resolve_sentinel(%s, %s, 'no_return', 'contacted')", [c["tenant"], str(uuid.uuid4())])
    assert db.admin("select count(*) from public.sentinel_decisions")[0][0] == 0


def test_sentinel_is_closed_to_outsiders_clients_and_other_companies(db, case):
    c = case
    started(db, c)
    old_customer(db, c)
    stranger = uid(773000 + next(_n))
    for who in (stranger,):
        db.fails("42501", who, "select * from public.channel_sentinel(%s)", [c["tenant"]])
        db.fails("42501", who, "select public.resolve_sentinel(%s, %s, 'no_return', 'contacted')", [c["tenant"], c["customer"]])
        db.fails("42501", who, "select * from public.sentinel_policy(%s)", [c["tenant"]])
    db.fails("42501", c["client"], "select * from public.channel_sentinel(%s)", [c["tenant"]], email=c["email"])
    tenant2, owner2, _ = provision(db, "shared")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant2])
    db.run(owner2, "select public.set_tenant_module(%s, 'channel', true)", [tenant2])
    assert db.run(owner2, "select * from public.channel_sentinel(%s)", [tenant2]) == []
    db.fails("42501", owner2, "select * from public.channel_sentinel(%s)", [c["tenant"]])
    db.fails("22023", owner2, "select public.resolve_sentinel(%s, %s, 'no_return', 'contacted')", [tenant2, c["customer"]])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("42501", c["boss"], "select * from public.channel_sentinel(%s)", [c["tenant"]])


def test_sentinel_policy_validation_and_permission(db, case):
    c = case
    assert tuple(db.run(c["pro"], "select * from public.sentinel_policy(%s)", [c["tenant"]])[0]) == (90, 3)
    for a, b in ((29, 3), (731, 3), (90, 0), (90, 31), (None, 3), (90, None)):
        db.fails("22023", c["boss"], "select public.set_sentinel_policy(%s, %s, %s)", [c["tenant"], a, b])
    db.fails("42501", c["pro"], "select public.set_sentinel_policy(%s, 60, 5)", [c["tenant"]])
    db.run(c["boss"], "select public.set_sentinel_policy(%s, 60, 5)", [c["tenant"]])
    assert tuple(db.run(c["pro"], "select * from public.sentinel_policy(%s)", [c["tenant"]])[0]) == (60, 5)
    set_policy(db, c, 12)                              # política de prazo não apaga a da sentinela
    assert tuple(db.run(c["pro"], "select * from public.sentinel_policy(%s)", [c["tenant"]])[0]) == (60, 5)


def test_sentinel_respects_the_portfolio(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    d1, _, _ = db.member(tenant, owner, 774001 + k, CH, role_key=f"s1{k}")
    d2, _, _ = db.member(tenant, owner, 774002 + k, CH, role_key=f"s2{k}")
    customer = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Do 1')", [tenant, customer])
    row = db.run(d1, "select * from public.create_customer_link(%s, %s, 'sen@exemplo.com')", [tenant, customer])[0]
    patient = uid(774900 + k)
    as_email(db, patient, "sen@exemplo.com", "select public.accept_customer_link(%s)", [row[1]])
    db.admin("alter table public.customers disable trigger a_immutable")
    db.admin("update public.customers set created_at = now() - interval '200 days' where id = %s", [customer])
    db.admin("alter table public.customers enable trigger a_immutable")
    assert len(db.run(d1, "select * from public.channel_sentinel(%s)", [tenant])) == 1
    assert db.run(d2, "select * from public.channel_sentinel(%s)", [tenant]) == []
    db.fails("22023", d2, "select public.resolve_sentinel(%s, %s, 'no_return', 'contacted')", [tenant, customer])
    # quem não é da carteira (nem o dono) não vê o sinal nem recebe a tarefa de retomada
    db.fails("22023", owner, "select public.resolve_sentinel(%s, %s, 'no_return', 'task')", [tenant, customer])
    # o check-in também respeita a carteira: quem não enxerga o cliente não pergunta nem lê as respostas
    db.fails("22023", d2, "select public.send_channel_checkin(%s, %s, 'checkin', null, null)", [tenant, str(row[0])])
    db.fails("22023", d2, "select * from public.channel_checkins(%s, %s)", [tenant, customer])
    ck = db.run(d1, "select public.send_channel_checkin(%s, %s, 'checkin', null, null)", [tenant, str(row[0])])[0][0]
    assert len(db.run(d1, "select * from public.channel_checkins(%s, %s)", [tenant, customer])) == 1 and ck


# ───────────── check-in ─────────────
def test_checkin_roundtrip_closes_the_origin_task(db, case):
    c = case
    lid = started(db, c)
    open_task(db, c)
    tid = str(db.admin("select id from public.care_tasks where customer_id = %s", [c["customer"]])[0][0])
    ck = checkin(db, c, lid, note="Como foi a semana?", task=tid)
    p = pending(db, c, lid)
    assert len(p) == 1 and str(p[0][0]) == ck and p[0][1] == "checkin" and p[0][2] == "Como foi a semana?"
    answer(db, c, lid, ck, "ok", "Tudo certo")
    assert pending(db, c, lid) == []
    assert db.admin("select status, outcome from public.care_tasks where id = %s", [tid])[0] == ("done", "reached")
    rows = db.run(c["pro"], "select ck_answer, ck_answer_note, ck_answered_at is not null from public.channel_checkins(%s, %s)", [c["tenant"], c["customer"]])
    assert rows[0] == ("ok", "Tudo certo", True)
    db.fails("22023", c["client"], "select public.answer_channel_checkin(%s, %s, 'ok', null)", [lid, ck], email=c["email"])


def test_checkin_help_enters_the_queue_and_later_keeps_the_task(db, case):
    c = case
    lid = started(db, c)
    open_task(db, c)
    tid = str(db.admin("select id from public.care_tasks where customer_id = %s", [c["customer"]])[0][0])
    ck = checkin(db, c, lid, task=tid)
    answer(db, c, lid, ck, "later")
    assert db.admin("select status from public.care_tasks where id = %s", [tid])[0][0] == "open"
    assert db.run(c["boss"], "select * from public.channel_queue(%s)", [c["tenant"]]) == []
    ck2 = checkin(db, c, lid)
    answer(db, c, lid, ck2, "help", "Estou com dor")
    q = db.run(c["boss"], "select * from public.channel_queue(%s)", [c["tenant"]])
    assert len(q) == 1 and q[0][7] == 1
    body = db.admin("select body from public.customer_reports where customer_id = %s", [c["customer"]])[0][0]
    assert body.startswith("Respondi ao check-in") and "Estou com dor" in body


def test_presence_checkin_hook(db, case):
    c = case
    lid = started(db, c)
    open_task(db, c)
    tid = str(db.admin("select id from public.care_tasks where customer_id = %s", [c["customer"]])[0][0])
    ck = checkin(db, c, lid, "presence", "Visita amanhã às 9h", tid)
    db.fails("22023", c["client"], "select public.answer_channel_checkin(%s, %s, 'ok', null)", [lid, ck], email=c["email"])
    answer(db, c, lid, ck, "no")
    assert db.admin("select status, outcome from public.care_tasks where id = %s", [tid])[0] == ("done", "rescheduled")


def test_checkin_validation_limits_and_one_open_at_a_time(db, case):
    c = case
    lid = started(db, c)
    db.fails("22023", c["boss"], "select public.send_channel_checkin(%s, %s, 'outro', null, null)", [c["tenant"], lid])
    db.fails("22023", c["boss"], "select public.send_channel_checkin(%s, %s, 'checkin', %s, null)", [c["tenant"], lid, "x" * 201])
    db.fails("22023", c["boss"], "select public.send_channel_checkin(%s, %s, 'checkin', null, %s)", [c["tenant"], lid, str(uuid.uuid4())])
    db.fails("22023", c["boss"], "select public.send_channel_checkin(%s, %s, 'checkin', null, null)", [c["tenant"], str(uuid.uuid4())])
    ck = checkin(db, c, lid)
    db.fails("22023", c["boss"], "select public.send_channel_checkin(%s, %s, 'checkin', null, null)", [c["tenant"], lid])
    checkin(db, c, lid, "presence")                     # tipo diferente pode coexistir
    for ans in ("sim", "yes", "", None):
        db.fails("22023", c["client"], "select public.answer_channel_checkin(%s, %s, %s, null)", [lid, ck, ans], email=c["email"])
    db.fails("22023", c["client"], "select public.answer_channel_checkin(%s, %s, 'ok', %s)", [lid, ck, "x" * 501], email=c["email"])
    assert len(pending(db, c, lid)) == 2


def test_checkin_rate_limit_and_expiry_replacement(db, case):
    c = case
    lid = started(db, c)
    ck = checkin(db, c, lid)
    db.admin("update public.channel_checkins set asked_at = now() - interval '15 days' where id = %s", [ck])
    assert pending(db, c, lid) == []                    # vencido: o paciente não vê
    db.fails("22023", c["client"], "select public.answer_channel_checkin(%s, %s, 'ok', null)", [lid, ck], email=c["email"])
    ck2 = checkin(db, c, lid)                            # a nova substitui a vencida
    assert [str(r[0]) for r in pending(db, c, lid)] == [ck2]
    rows = db.run(c["boss"], "select ck_id, ck_expired from public.channel_checkins(%s, %s)", [c["tenant"], c["customer"]])
    assert {str(r[0]): r[1] for r in rows} == {ck: True, ck2: False}
    for _ in range(4):
        answer(db, c, lid, checkin(db, c, lid, "presence") if False else ck2, "ok")
        ck2 = checkin(db, c, lid)
    db.fails("53400", c["boss"], "select public.send_channel_checkin(%s, %s, 'checkin', null, null)", [c["tenant"], lid])


def test_checkin_is_closed_to_other_patients_staff_and_after_unlink(db, case):
    c = case
    lid = started(db, c)
    ck = checkin(db, c, lid)
    other = uid(775000 + next(_n))
    db.fails("22023", other, "select public.answer_channel_checkin(%s, %s, 'ok', null)", [lid, ck], email="outra@exemplo.com")
    db.fails("22023", c["boss"], "select * from public.my_channel_checkins(%s)", [lid])
    db.fails("42501", c["client"], "select public.send_channel_checkin(%s, %s, 'checkin', null, null)", [c["tenant"], lid], email=c["email"])
    db.fails("42501", other, "select public.send_channel_checkin(%s, %s, 'checkin', null, null)", [c["tenant"], lid])
    db.fails("42501", other, "select * from public.channel_checkins(%s, %s)", [c["tenant"], c["customer"]])
    as_email(db, c["client"], c["email"], "select public.unlink_channel(%s)", [lid])
    db.fails("22023", c["client"], "select public.answer_channel_checkin(%s, %s, 'ok', null)", [lid, ck], email=c["email"])
    db.fails("22023", c["boss"], "select public.send_channel_checkin(%s, %s, 'checkin', null, null)", [c["tenant"], lid])


# ───────────── o que o paciente enxerga ─────────────
def test_patient_events_never_carry_internal_hold_or_transfer_reasons(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid, "Oi")
    db.run(c["boss"], "select public.hold_channel(%s, %s, 'awaiting_exam', 2)", [c["tenant"], lid])
    reply(db, c, lid, "Ok", close=True)
    checkin(db, c, lid)
    ev = as_email(db, c["client"], c["email"], "select event_kind, event_detail from public.my_channel_events(%s)", [lid])
    kinds = {r[0] for r in ev}
    assert "hold" not in kinds and "transfer" not in kinds and {"checkin", "reply"} <= kinds
    assert all(r[1] is None or r[0] == "reply" for r in ev)
    assert not any("awaiting" in (r[1] or "") for r in ev)


def test_a_patient_cannot_answer_the_checkin_of_another_of_their_own_links(db, case):
    c = case
    lid_a = started(db, c)
    customer_b = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Pet da Maria')", [c["tenant"], customer_b])
    row = db.run(c["boss"], "select * from public.create_customer_link(%s, %s, %s)", [c["tenant"], customer_b, c["email"]])[0]
    lid_b = str(row[0])
    as_email(db, c["client"], c["email"], "select public.accept_customer_link(%s)", [row[1]])
    # o check-in não aceita tarefa de outro cliente como origem
    db.admin("insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by)"
             " values (%s, %s, 'Do outro', 'contact', current_date, %s, %s)", [c["tenant"], customer_b, c["boss_m"], c["boss"]])
    other_task = str(db.admin("select id from public.care_tasks where customer_id = %s", [customer_b])[0][0])
    db.fails("22023", c["boss"], "select public.send_channel_checkin(%s, %s, 'checkin', null, %s)", [c["tenant"], lid_a, other_task])
    ck_b = str(db.run(c["boss"], "select public.send_channel_checkin(%s, %s, 'checkin', null, %s)", [c["tenant"], lid_b, other_task])[0][0])
    # o mesmo paciente, pelo vínculo A, não responde a pergunta do vínculo B
    db.fails("22023", c["client"], "select public.answer_channel_checkin(%s, %s, 'ok', null)", [lid_a, ck_b], email=c["email"])
    assert pending(db, c, lid_a) == [] and len(pending(db, c, lid_b)) == 1
    answer(db, c, lid_b, ck_b, "ok")
    assert pending(db, c, lid_b) == []
