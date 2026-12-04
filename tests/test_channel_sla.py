"""Canal do cliente, fatia C5: prazo da primeira resposta, fila com escalonamento, pausa, transferência, silenciar,
orientação com confirmação."""
import uuid

from conftest import uid
from test_care_followups import MANAGE
from test_channel_thread import reply, say, started
from test_customer_channel import CH, _n, as_email, case, provision  # noqa: F401

TENANT_LEVELS = ("ok", "due_soon", "overdue", "escalated", "paused")


def queue(db, c, who="boss"):
    return db.run(c[who], "select * from public.channel_queue(%s)", [c["tenant"]])


def age(db, c, hours):
    """Envelhece as mensagens do paciente para testar o prazo sem esperar."""
    db.admin("update public.customer_reports set created_at = now() - make_interval(hours => %s) where customer_id = %s",
             [hours, c["customer"]])


def level(db, c, who="boss"):
    rows = queue(db, c, who)
    return rows[0][5] if rows else None


def set_policy(db, c, hours=24, hours_text=None, urgency=None, who="boss"):
    return db.run(c[who], "select public.set_channel_policy(%s, %s, %s, %s)", [c["tenant"], hours, hours_text, urgency])


# ───────────── política ─────────────
def test_policy_defaults_validation_and_who_can_set(db, case):
    c = case
    assert tuple(db.run(c["boss"], "select * from public.channel_policy(%s)", [c["tenant"]])[0]) == (24, None, None)
    set_policy(db, c, 8, "Seg a sex, 8h às 18h", "Emergência: procure o pronto atendimento")
    assert tuple(db.run(c["pro"], "select * from public.channel_policy(%s)", [c["tenant"]])[0]) == (
        8, "Seg a sex, 8h às 18h", "Emergência: procure o pronto atendimento")
    for hours in (0, 169, -1):
        db.fails("22023", c["boss"], "select public.set_channel_policy(%s, %s, null, null)", [c["tenant"], hours])
    db.fails("22023", c["boss"], "select public.set_channel_policy(%s, null, null, null)", [c["tenant"]])
    db.fails("22023", c["boss"], "select public.set_channel_policy(%s, 24, %s, null)", [c["tenant"], "x" * 201])
    db.fails("22023", c["boss"], "select public.set_channel_policy(%s, 24, null, %s)", [c["tenant"], "x" * 301])
    # quem só acompanha lê, mas não altera; estranho não lê nada; cliente não chama
    db.fails("42501", c["pro"], "select public.set_channel_policy(%s, 48, null, null)", [c["tenant"]])
    stranger = uid(771000 + next(_n))
    db.fails("42501", stranger, "select * from public.channel_policy(%s)", [c["tenant"]])
    db.fails("42501", stranger, "select public.set_channel_policy(%s, 48, null, null)", [c["tenant"]])
    db.fails("42501", c["client"], "select public.set_channel_policy(%s, 48, null, null)", [c["tenant"]], email=c["email"])
    assert db.admin("select first_response_hours from public.channel_policies")[0][0] == 8
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("42501", c["boss"], "select public.set_channel_policy(%s, 12, null, null)", [c["tenant"]])


def test_policy_is_per_company(db, case):
    c = case
    set_policy(db, c, 6)
    tenant2, owner2, _ = provision(db, "shared")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant2])
    db.run(owner2, "select public.set_tenant_module(%s, 'channel', true)", [tenant2])
    assert db.run(owner2, "select first_response_hours from public.channel_policy(%s)", [tenant2])[0][0] == 24
    db.fails("42501", owner2, "select * from public.channel_policy(%s)", [c["tenant"]])


# ───────────── fila e prazo ─────────────
def test_queue_levels_follow_the_deadline_and_a_reply_clears_it(db, case):
    c = case
    lid = started(db, c)
    assert queue(db, c) == []
    say(db, c, lid, "Preciso de ajuda")
    rows = queue(db, c)
    assert len(rows) == 1 and rows[0][1] == uuid.UUID(c["customer"]) and rows[0][2] == "Maria Cliente" and rows[0][7] == 1
    assert rows[0][5] == "ok" and rows[0][6] is not None
    for hours, expected in ((10, "ok"), (19, "due_soon"), (25, "overdue"), (47, "overdue"), (49, "escalated")):
        age(db, c, hours)
        assert level(db, c) == expected, hours
    reply(db, c, lid, "Pode vir")
    assert queue(db, c) == []
    say(db, c, lid, "Outra dúvida")
    assert level(db, c) == "ok"


def test_the_deadline_comes_from_the_company_policy(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    age(db, c, 5)
    assert level(db, c) == "ok"
    set_policy(db, c, 4)
    assert level(db, c) == "overdue"
    set_policy(db, c, 2)
    assert level(db, c) == "escalated"
    set_policy(db, c, 168)
    assert level(db, c) == "ok"


def test_waiting_count_and_since_use_the_oldest_unanswered_message(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid, "Primeira")
    say(db, c, lid, "Segunda")
    say(db, c, lid, "Terceira")
    db.admin("update public.customer_reports set created_at = now() - interval '30 hours' where body = 'Primeira'")
    rows = queue(db, c)
    assert rows[0][7] == 3 and rows[0][5] == "overdue"
    reply(db, c, lid)
    say(db, c, lid, "Quarta")
    rows = queue(db, c)
    assert rows[0][7] == 1 and rows[0][5] == "ok"


def test_queue_is_ordered_by_deadline_with_paused_last(db, case):
    c = case
    a = started(db, c)
    say(db, c, a, "Do primeiro")
    from test_channel_thread import second_patient
    b_customer, b, b_user, b_email = second_patient(db, c, 7)
    as_email(db, b_user, b_email, "select public.send_channel_report(%s, 'question', 'Do segundo')", [b])
    db.admin("update public.customer_reports set created_at = now() - interval '30 hours' where customer_id = %s", [b_customer])
    rows = queue(db, c)
    assert [str(r[1]) for r in rows] == [b_customer, c["customer"]]
    db.run(c["boss"], "select public.hold_channel(%s, %s, 'awaiting_exam', 2)", [c["tenant"], b])
    rows = queue(db, c)
    assert [str(r[1]) for r in rows] == [c["customer"], b_customer] and rows[1][5] == "paused"


def test_queue_respects_visibility_isolation_and_the_module(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    d1, _, _ = db.member(tenant, owner, 772001 + k, CH, role_key=f"q1{k}")
    d2, _, _ = db.member(tenant, owner, 772002 + k, CH, role_key=f"q2{k}")
    customer = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Do 1')", [tenant, customer])
    row = db.run(d1, "select * from public.create_customer_link(%s, %s, 'z@exemplo.com')", [tenant, customer])[0]
    patient = uid(772900 + k)
    as_email(db, patient, "z@exemplo.com", "select public.accept_customer_link(%s)", [row[1]])
    as_email(db, patient, "z@exemplo.com", "select public.send_channel_report(%s, 'question', 'Oi')", [str(row[0])])
    assert len(db.run(d1, "select * from public.channel_queue(%s)", [tenant])) == 1
    assert db.run(d2, "select * from public.channel_queue(%s)", [tenant]) == []
    stranger = uid(772950 + k)
    db.fails("42501", stranger, "select * from public.channel_queue(%s)", [tenant])
    db.fails("42501", patient, "select * from public.channel_queue(%s)", [tenant], email="z@exemplo.com")
    db.run(owner, "select public.set_tenant_module(%s, 'channel', false)", [tenant])
    db.fails("42501", d1, "select * from public.channel_queue(%s)", [tenant])


# ───────────── pausa ─────────────
def test_hold_pauses_the_deadline_with_a_coded_reason_and_a_cap(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    age(db, c, 60)
    assert level(db, c) == "escalated"
    db.run(c["boss"], "select public.hold_channel(%s, %s, 'awaiting_patient', 3)", [c["tenant"], lid])
    rows = queue(db, c)
    assert rows[0][5] == "paused" and rows[0][10] is not None and rows[0][11] == "awaiting_patient"
    db.run(c["boss"], "select public.hold_channel(%s, %s, null, 0)", [c["tenant"], lid])
    assert level(db, c) == "escalated"
    for days in (-1, 8, None):
        db.fails("22023", c["boss"], "select public.hold_channel(%s, %s, 'other', %s)", [c["tenant"], lid, days])
    for reason in (None, "", "porque sim"):
        db.fails("22023", c["boss"], "select public.hold_channel(%s, %s, %s, 2)", [c["tenant"], lid, reason])
    db.fails("22023", c["boss"], "select public.hold_channel(%s, %s, 'other', 2)", [c["tenant"], str(uuid.uuid4())])
    db.fails("42501", c["client"], "select public.hold_channel(%s, %s, 'other', 2)", [c["tenant"], lid], email=c["email"])
    # a pausa vence sozinha
    db.run(c["boss"], "select public.hold_channel(%s, %s, 'other', 1)", [c["tenant"], lid])
    assert level(db, c) == "paused"
    db.admin("update public.channel_holds set until_at = now() - interval '1 minute', created_at = now() - interval '2 days'")
    assert level(db, c) == "escalated"
    assert db.admin("select count(*) from public.channel_events where kind = 'hold'")[0][0] == 3


def test_reply_ends_the_hold(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    db.run(c["boss"], "select public.hold_channel(%s, %s, 'awaiting_team', 5)", [c["tenant"], lid])
    reply(db, c, lid)
    assert db.admin("select count(*) from public.channel_holds")[0][0] == 0
    say(db, c, lid, "De novo")
    assert level(db, c) == "ok"


def test_hold_is_limited_to_seven_days_by_the_table_too(db, case):
    c = case
    lid = started(db, c)
    boss_m = c["boss_m"]
    try:
        db.admin("insert into public.channel_holds (tenant_id, link_id, until_at, reason, created_by) "
                 "values (%s, %s, now() + interval '9 days', 'other', %s)", [c["tenant"], lid, boss_m])
        assert False, "a pausa de nove dias deveria ser barrada"
    except Exception as e:  # noqa: BLE001
        assert "channel_holds_window" in str(e)


# ───────────── silenciar ─────────────
def test_mute_only_quiets_my_alert_and_never_hides_what_is_late(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    assert queue(db, c)[0][8] is True
    db.run(c["boss"], "select public.set_channel_mute(%s, %s, true)", [c["tenant"], lid])
    row = queue(db, c)[0]
    assert row[8] is False and row[9] is True      # sem aviso, mas continua na fila
    # outra pessoa não é afetada
    assert queue(db, c, "pro")[0][8] is True and queue(db, c, "pro")[0][9] is False
    for hours, notify in ((19, False), (25, True), (49, True)):
        age(db, c, hours)
        assert queue(db, c)[0][8] is notify, hours
    db.run(c["boss"], "select public.set_channel_mute(%s, %s, false)", [c["tenant"], lid])
    assert queue(db, c)[0][9] is False
    db.fails("22023", c["boss"], "select public.set_channel_mute(%s, %s, true)", [c["tenant"], str(uuid.uuid4())])
    db.fails("42501", c["client"], "select public.set_channel_mute(%s, %s, true)", [c["tenant"], lid], email=c["email"])


def test_mute_does_not_stop_the_patient_from_being_served(db, case):
    c = case
    lid = started(db, c)
    db.run(c["boss"], "select public.set_channel_mute(%s, %s, true)", [c["tenant"], lid])
    say(db, c, lid, "Urgente")
    assert len(queue(db, c)) == 1 and len(queue(db, c, "pro")) == 1
    assert db.admin("select count(*) from public.care_tasks where status = 'open' and customer_id = %s", [c["customer"]])[0][0] == 1


# ───────────── transferir ─────────────
def test_transfer_moves_the_open_task_and_records_the_reason(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    pro_m = db.admin("select id from public.memberships where user_id = %s and tenant_id = %s", [c["pro"], c["tenant"]])[0][0]
    assert db.run(c["boss"], "select public.transfer_channel(%s, %s, %s, 'workload')", [c["tenant"], lid, pro_m])[0][0] == 1
    assert queue(db, c)[0][6] == pro_m
    assert db.admin("select assignee_id from public.care_tasks where customer_id = %s and status = 'open'", [c["customer"]])[0][0] == pro_m
    assert db.admin("select detail from public.channel_events where kind = 'transfer'")[0][0] == "workload"
    assert db.admin("select count(*) from public.audit_events where action = 'channel_transferred'")[0][0] == 1
    # quem recebeu agora é o responsável; quem não é e não gere, não leva a conversa de volta
    db.fails("42501", c["boss"], "select public.transfer_channel(%s, %s, %s, 'other')", [c["tenant"], lid, c["boss_m"]])


def test_transfer_rules(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    pro_m = db.admin("select id from public.memberships where user_id = %s and tenant_id = %s", [c["pro"], c["tenant"]])[0][0]
    for reason in (None, "", "gosto"):
        db.fails("22023", c["boss"], "select public.transfer_channel(%s, %s, %s, %s)", [c["tenant"], lid, pro_m, reason])
    db.fails("22023", c["boss"], "select public.transfer_channel(%s, %s, %s, 'other')", [c["tenant"], lid, str(uuid.uuid4())])
    db.fails("22023", c["boss"], "select public.transfer_channel(%s, %s, %s, 'other')", [c["tenant"], str(uuid.uuid4()), pro_m])
    # quem não tem a permissão de acompanhar não recebe (a pessoa existe, mas não trabalha com isso)
    k = next(_n) * 10
    _, nobody_m, _ = db.member(c["tenant"], c["owner"], 773001 + k, ["customers.read"], role_key=f"sem{k}")
    db.fails("22023", c["boss"], "select public.transfer_channel(%s, %s, %s, 'other')", [c["tenant"], lid, nobody_m])
    # quem não é o responsável nem gere não transfere
    db.fails("42501", c["pro"], "select public.transfer_channel(%s, %s, %s, 'other')", [c["tenant"], lid, pro_m])
    # a gestão do acompanhamento transfere qualquer conversa
    mgr, mgr_m, _ = db.member(c["tenant"], c["owner"], 773002 + k, MANAGE, role_key=f"ger{k}")
    assert db.run(mgr, "select public.transfer_channel(%s, %s, %s, 'absence')", [c["tenant"], lid, pro_m])[0][0] == 1
    db.fails("42501", c["client"], "select public.transfer_channel(%s, %s, %s, 'other')", [c["tenant"], lid, pro_m], email=c["email"])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("42501", mgr, "select public.transfer_channel(%s, %s, %s, 'other')", [c["tenant"], lid, pro_m])


def test_transfer_respects_the_portfolio_of_a_clinic(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    d1, d1m, _ = db.member(tenant, owner, 774001 + k, CH, role_key=f"t1{k}")
    d2, d2m, _ = db.member(tenant, owner, 774002 + k, CH, role_key=f"t2{k}")
    customer = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Do 1')", [tenant, customer])
    row = db.run(d1, "select * from public.create_customer_link(%s, %s, 'w@exemplo.com')", [tenant, customer])[0]
    lid = str(row[0])
    patient = uid(774900 + k)
    as_email(db, patient, "w@exemplo.com", "select public.accept_customer_link(%s)", [row[1]])
    as_email(db, patient, "w@exemplo.com", "select public.send_channel_report(%s, 'question', 'Oi')", [lid])
    # o 2 não está na carteira desse paciente: não pode receber a conversa
    db.fails("22023", d1, "select public.transfer_channel(%s, %s, %s, 'other')", [tenant, lid, d2m])
    db.run(d1, "select public.add_customer_professional(%s, %s, %s)", [tenant, customer, d2m])
    assert db.run(d1, "select public.transfer_channel(%s, %s, %s, 'specialty')", [tenant, lid, d2m])[0][0] == 1


# ───────────── tipos de mensagem e orientação ─────────────
def test_guidance_asks_for_confirmation_and_only_the_patient_gives_it(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    gid = str(db.run(c["boss"], "select public.reply_channel(%s, %s, 'Tome com água', true, 'guidance')", [c["tenant"], lid])[0][0])
    rows = as_email(db, c["client"], c["email"], "select msg_kind, msg_confirmed_at from public.my_channel_thread(%s)", [lid])
    assert rows[0][0] == "guidance" and rows[0][1] is None
    team = db.run(c["boss"], "select msg_kind, msg_confirmed_at from public.channel_thread(%s, %s)", [c["tenant"], c["customer"]])
    assert team[0][0] == "guidance" and team[0][1] is None
    as_email(db, c["client"], c["email"], "select public.confirm_channel_guidance(%s, %s)", [lid, gid])
    rows = as_email(db, c["client"], c["email"], "select msg_confirmed_at from public.my_channel_thread(%s)", [lid])
    assert rows[0][0] is not None
    assert db.run(c["boss"], "select msg_confirmed_at from public.channel_thread(%s, %s)", [c["tenant"], c["customer"]])[0][0] is not None
    # confirmar duas vezes, ou algo que não é orientação, ou de outro paciente, é barrado
    db.fails("22023", c["client"], "select public.confirm_channel_guidance(%s, %s)", [lid, gid], email=c["email"])
    aid = reply(db, c, lid, "Resposta comum")
    db.fails("22023", c["client"], "select public.confirm_channel_guidance(%s, %s)", [lid, aid], email=c["email"])
    other = uid(775001 + next(_n))
    db.fails("22023", other, "select public.confirm_channel_guidance(%s, %s)", [lid, gid], email="outra@exemplo.com")
    db.fails("22023", c["boss"], "select public.confirm_channel_guidance(%s, %s)", [lid, gid])
    assert db.admin("select count(*) from public.channel_events where kind = 'confirm'")[0][0] == 1


def test_reply_kinds_are_validated_and_recorded(db, case):
    c = case
    lid = started(db, c)
    for kind in (None, "", "diagnosis", "prescription"):
        db.fails("22023", c["boss"], "select public.reply_channel(%s, %s, 'oi', true, %s)", [c["tenant"], lid, kind])
    rid = str(db.run(c["boss"], "select public.reply_channel(%s, %s, 'Recebido', true, 'confirmation')", [c["tenant"], lid])[0][0])
    assert db.admin("select kind from public.channel_replies where id = %s", [rid])[0][0] == "confirmation"
    assert db.admin("select detail from public.channel_events where kind = 'reply'")[0][0] == "confirmation"
    # a tabela também barra confirmação de quem não é orientação
    try:
        db.admin("update public.channel_replies set confirmed_at = now() where id = %s", [rid])
        assert False
    except Exception as e:  # noqa: BLE001
        assert "channel_replies_confirm_check" in str(e)
    # o formato antigo (quatro parâmetros) continua valendo e vira resposta comum
    rid2 = str(db.run(c["boss"], "select public.reply_channel(%s, %s, 'Sem tipo', true)", [c["tenant"], lid])[0][0])
    assert db.admin("select kind from public.channel_replies where id = %s", [rid2])[0][0] == "answer"


# ───────────── o que o paciente vê ─────────────
def test_patient_sees_the_deadline_the_notice_and_never_the_internal_reason(db, case):
    c = case
    lid = started(db, c)
    set_policy(db, c, 12, "Seg a sex, 8h às 18h", "Emergência: procure o pronto atendimento")
    sla = as_email(db, c["client"], c["email"], "select * from public.my_channel_sla(%s)", [lid])[0]
    assert sla[0] is False and sla[3] == "none" and sla[4] == 12 and sla[5] == "Seg a sex, 8h às 18h" and sla[6].startswith("Emergência")
    say(db, c, lid)
    sla = as_email(db, c["client"], c["email"], "select * from public.my_channel_sla(%s)", [lid])[0]
    assert sla[0] is True and sla[3] == "within" and (sla[2] - sla[1]).total_seconds() == 12 * 3600
    age(db, c, 13)
    assert as_email(db, c["client"], c["email"], "select sla_state from public.my_channel_sla(%s)", [lid])[0][0] == "late"
    db.run(c["boss"], "select public.hold_channel(%s, %s, 'awaiting_exam', 2)", [c["tenant"], lid])
    cols = as_email(db, c["client"], c["email"], "select * from public.my_channel_sla(%s)", [lid])
    assert cols[0][3] == "paused" and len(cols[0]) == 7        # sem motivo interno entre as colunas
    reply(db, c, lid)
    assert as_email(db, c["client"], c["email"], "select sla_state from public.my_channel_sla(%s)", [lid])[0][0] == "none"


def test_sla_is_private_to_the_patient_and_gone_when_the_module_is_off(db, case):
    c = case
    lid = started(db, c)
    other = uid(776001 + next(_n))
    db.fails("22023", other, "select * from public.my_channel_sla(%s)", [lid], email="outra@exemplo.com")
    db.fails("22023", c["boss"], "select * from public.my_channel_sla(%s)", [lid])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("22023", c["client"], "select * from public.my_channel_sla(%s)", [lid], email=c["email"])


def test_no_direct_table_access_for_the_new_tables(db, case):
    c = case
    lid = started(db, c)
    set_policy(db, c, 10)
    db.run(c["boss"], "select public.set_channel_mute(%s, %s, true)", [c["tenant"], lid])
    for table in ("channel_policies", "channel_holds", "channel_mutes"):
        db.fails("42501", c["boss"], f"select * from public.{table}")
        db.fails("42501", c["client"], f"select * from public.{table}", email=c["email"])


# ───────────── casos de borda ─────────────
def test_queue_drops_ended_links_merged_customers_and_unpaused_after_reply(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    assert len(queue(db, c)) == 1
    other = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Destino')", [c["tenant"], other])
    db.admin("update public.customers set merged_into = %s, merged_at = now() where id = %s", [other, c["customer"]])
    assert queue(db, c) == []
    db.admin("update public.customers set merged_into = null, merged_at = null where id = %s", [c["customer"]])
    assert len(queue(db, c)) == 1
    db.run(c["boss"], "select public.revoke_customer_link(%s, %s)", [c["tenant"], lid])
    assert queue(db, c) == []


def test_hold_mute_and_confirm_never_cross_to_someone_elses_conversation(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    d1, d1m, _ = db.member(tenant, owner, 777001 + k, CH, role_key=f"x1{k}")
    d2, d2m, _ = db.member(tenant, owner, 777002 + k, CH, role_key=f"x2{k}")
    customer = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Do 1')", [tenant, customer])
    row = db.run(d1, "select * from public.create_customer_link(%s, %s, 'v@exemplo.com')", [tenant, customer])[0]
    lid = str(row[0])
    patient = uid(777900 + k)
    as_email(db, patient, "v@exemplo.com", "select public.accept_customer_link(%s)", [row[1]])
    as_email(db, patient, "v@exemplo.com", "select public.send_channel_report(%s, 'question', 'Oi')", [lid])
    db.fails("22023", d2, "select public.hold_channel(%s, %s, 'other', 2)", [tenant, lid])
    db.fails("22023", d2, "select public.set_channel_mute(%s, %s, true)", [tenant, lid])
    db.fails("22023", d2, "select public.transfer_channel(%s, %s, %s, 'other')", [tenant, lid, d2m])
    assert db.admin("select count(*) from public.channel_holds")[0][0] == 0
    assert db.admin("select count(*) from public.channel_mutes")[0][0] == 0
    # nem silenciar, nem pausar, nem passar mexe nas conversas de outra pessoa
    gid = str(db.run(d1, "select public.reply_channel(%s, %s, 'Orientação', true, 'guidance')", [tenant, lid])[0][0])
    # um segundo paciente não confirma a orientação do primeiro, mesmo conhecendo o código da mensagem
    customer2 = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Outro do 1')", [tenant, customer2])
    row2 = db.run(d1, "select * from public.create_customer_link(%s, %s, 'u@exemplo.com')", [tenant, customer2])[0]
    patient2 = uid(777950 + k)
    as_email(db, patient2, "u@exemplo.com", "select public.accept_customer_link(%s)", [row2[1]])
    db.fails("22023", patient2, "select public.confirm_channel_guidance(%s, %s)", [str(row2[0]), gid], email="u@exemplo.com")
    assert db.admin("select confirmed_at from public.channel_replies where id = %s", [gid])[0][0] is None


def test_policy_can_be_cleared_back_to_empty_texts(db, case):
    c = case
    set_policy(db, c, 12, "Seg a sex", "Aviso")
    set_policy(db, c, 12, "   ", "")
    assert tuple(db.run(c["boss"], "select * from public.channel_policy(%s)", [c["tenant"]])[0]) == (12, None, None)
    assert db.admin("select count(*) from public.audit_events where action = 'channel_policy_set'")[0][0] == 2
