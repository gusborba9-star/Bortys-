"""Canal do cliente, fatia C4: conversa em duas vias, histórico único, leitura e baixa automática da tarefa."""
import uuid

from conftest import uid
from test_customer_channel import CH, _n, accept, as_email, case, link, provision  # noqa: F401


def started(db, c):
    lid, token = link(db, c)
    assert accept(db, c, token) == lid
    return lid


def say(db, c, lid, body="Estou com dúvida", kind="question"):
    return str(as_email(db, c["client"], c["email"], "select public.send_channel_report(%s, %s, %s)", [lid, kind, body])[0][0])


def reply(db, c, lid, body="Pode vir amanhã", who="boss", close=True):
    return str(db.run(c[who], "select public.reply_channel(%s, %s, %s, %s)", [c["tenant"], lid, body, close])[0][0])


def open_tasks(db, c):
    return db.admin("select count(*) from public.care_tasks where customer_id = %s and status = 'open'", [c["customer"]])[0][0]


def test_reply_closes_the_task_and_the_patient_reads_the_whole_conversation(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid, "Posso levar o pet amanhã?")
    assert open_tasks(db, c) == 1
    reply(db, c, lid, "Pode sim, às 9h")
    assert open_tasks(db, c) == 0
    out = db.admin("select outcome, status from public.care_tasks where customer_id = %s", [c["customer"]])[0]
    assert out == ("reached", "done")
    mine = as_email(db, c["client"], c["email"], "select msg_direction, msg_body, msg_author, msg_read_at, msg_state from public.my_channel_thread(%s)", [lid])
    assert [r[0] for r in mine] == ["out", "in"]
    assert mine[0][1] == "Pode sim, às 9h" and mine[0][3] is None and mine[1][4] == "handled"
    # a equipe vê a conversa inteira e que o paciente ainda não leu
    thread = db.run(c["boss"], "select msg_direction, msg_body, msg_read_at from public.channel_thread(%s, %s)", [c["tenant"], c["customer"]])
    assert [t[0] for t in thread] == ["out", "in"] and thread[0][2] is None
    unread = as_email(db, c["client"], c["email"], "select link_id::text, unread from public.my_channel_unread()")
    assert unread == [(lid, 1)]
    as_email(db, c["client"], c["email"], "select public.mark_channel_read(%s)", [lid])
    assert as_email(db, c["client"], c["email"], "select * from public.my_channel_unread()") == []
    thread = db.run(c["boss"], "select msg_read_at from public.channel_thread(%s, %s)", [c["tenant"], c["customer"]])
    assert thread[0][0] is not None


def test_one_conversation_one_task_and_a_new_task_after_the_reply(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid, "Primeira")
    say(db, c, lid, "Segunda", "request")
    assert open_tasks(db, c) == 1
    reply(db, c, lid)
    assert open_tasks(db, c) == 0
    say(db, c, lid, "Terceira")
    assert open_tasks(db, c) == 1


def test_reply_can_keep_the_task_open(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    reply(db, c, lid, "Estamos vendo", close=False)
    assert open_tasks(db, c) == 1


def test_reply_does_not_touch_tasks_of_other_customers_or_plans(db, case):
    c = case
    lid = started(db, c)
    other = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Outro')", [c["tenant"], other])
    say(db, c, lid)
    reply(db, c, lid)
    assert db.admin("select count(*) from public.care_tasks where customer_id = %s", [other])[0][0] == 0


def test_only_people_who_work_with_the_customer_can_reply(db, case):
    c = case
    lid = started(db, c)
    db.fails("42501", c["client"], "select public.reply_channel(%s, %s, 'oi', true)", [c["tenant"], lid], email=c["email"])
    stranger = uid(769001 + next(_n))
    db.fails("42501", stranger, "select public.reply_channel(%s, %s, 'oi', true)", [c["tenant"], lid])
    db.fails("42501", stranger, "select * from public.channel_thread(%s, %s)", [c["tenant"], c["customer"]])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("42501", c["boss"], "select public.reply_channel(%s, %s, 'oi', true)", [c["tenant"], lid])
    db.fails("22023", c["client"], "select * from public.my_channel_thread(%s)", [lid], email=c["email"])


def test_clinic_visibility_hides_the_conversation_from_other_professionals(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_n) * 10
    d1, _, _ = db.member(tenant, owner, 764001 + k, CH, role_key=f"thr1{k}")
    d2, _, _ = db.member(tenant, owner, 764002 + k, CH, role_key=f"thr2{k}")
    customer = str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Paciente do 1')", [tenant, customer])
    row = db.run(d1, "select * from public.create_customer_link(%s, %s, 'q@exemplo.com')", [tenant, customer])[0]
    lid, token = str(row[0]), row[1]
    as_email(db, uid(764900 + k), "q@exemplo.com", "select public.accept_customer_link(%s)", [token])
    db.fails("22023", d2, "select public.reply_channel(%s, %s, 'oi', true)", [tenant, lid])
    db.fails("22023", d2, "select * from public.channel_thread(%s, %s)", [tenant, customer])
    assert db.run(d1, "select public.reply_channel(%s, %s, 'oi', true)", [tenant, lid])


def test_reply_validation_and_daily_cap(db, case):
    c = case
    lid = started(db, c)
    for body in ("", "   ", "x" * 1001):
        db.fails("22023", c["boss"], "select public.reply_channel(%s, %s, %s, true)", [c["tenant"], lid, body])
    db.fails("22023", c["boss"], "select public.reply_channel(%s, %s, 'oi', true)", [c["tenant"], str(uuid.uuid4())])
    for i in range(30):
        reply(db, c, lid, f"r{i}")
    db.fails("53400", c["boss"], "select public.reply_channel(%s, %s, 'mais', true)", [c["tenant"], lid])


def test_reply_refused_after_the_link_ends_or_the_customer_is_merged(db, case):
    c = case
    lid = started(db, c)
    other = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Destino')", [c["tenant"], other])
    db.admin("update public.customers set merged_into = %s, merged_at = now() where id = %s", [other, c["customer"]])
    db.fails("22023", c["boss"], "select public.reply_channel(%s, %s, 'oi', true)", [c["tenant"], lid])
    db.admin("update public.customers set merged_into = null, merged_at = null where id = %s", [c["customer"]])
    db.run(c["boss"], "select public.revoke_customer_link(%s, %s)", [c["tenant"], lid])
    db.fails("22023", c["boss"], "select public.reply_channel(%s, %s, 'oi', true)", [c["tenant"], lid])


def test_the_conversation_belongs_to_the_patient_who_holds_the_link(db, case):
    c = case
    lid = started(db, c)
    say(db, c, lid)
    reply(db, c, lid)
    other = uid(769500 + next(_n))
    db.fails("22023", other, "select * from public.my_channel_thread(%s)", [lid], email="outra@exemplo.com")
    db.fails("22023", other, "select public.mark_channel_read(%s)", [lid], email="outra@exemplo.com")
    assert as_email(db, other, "outra@exemplo.com", "select * from public.my_channel_unread()") == []
    # quem tentou marcar como lida não leu nada pelo dono
    assert db.admin("select count(*) from public.channel_replies where read_at is not null")[0][0] == 0


def test_no_direct_table_access_and_event_is_recorded(db, case):
    c = case
    lid = started(db, c)
    rid = reply(db, c, lid)
    db.fails("42501", c["boss"], "select * from public.channel_replies")
    assert db.admin("select count(*) from public.channel_events where link_id = %s and kind = 'reply'", [lid])[0][0] == 1
    assert db.admin("select count(*) from public.audit_events where entity_id = %s", [rid])[0][0] >= 1


def second_patient(db, c, n):
    other = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, %s)", [c["tenant"], other, f"Segundo {n}"])
    row = db.run(c["boss"], "select * from public.create_customer_link(%s, %s, %s)", [c["tenant"], other, f"seg{n}@exemplo.com"])[0]
    user = uid(769700 + next(_n))
    as_email(db, user, f"seg{n}@exemplo.com", "select public.accept_customer_link(%s)", [row[1]])
    return other, str(row[0]), user, f"seg{n}@exemplo.com"


def test_conversations_of_two_patients_never_mix(db, case):
    c = case
    a = started(db, c)
    b_customer, b, b_user, b_email = second_patient(db, c, 1)
    say(db, c, a, "Do primeiro")
    as_email(db, b_user, b_email, "select public.send_channel_report(%s, 'question', 'Do segundo')", [b])
    # cada paciente tem a própria tarefa
    assert db.admin("select count(*) from public.care_tasks where status = 'open' and customer_id in (%s, %s)", [c["customer"], b_customer])[0][0] == 2
    reply(db, c, a, "Resposta ao primeiro")
    # responder ao primeiro não baixa a tarefa do segundo
    assert db.admin("select count(*) from public.care_tasks where status = 'open' and customer_id = %s", [b_customer])[0][0] == 1
    reply(db, c, b, "Resposta ao segundo")
    mine_b = as_email(db, b_user, b_email, "select msg_body from public.my_channel_thread(%s)", [b])
    assert sorted(r[0] for r in mine_b) == ["Do segundo", "Resposta ao segundo"]
    mine_a = as_email(db, c["client"], c["email"], "select msg_body from public.my_channel_thread(%s)", [a])
    assert sorted(r[0] for r in mine_a) == ["Do primeiro", "Resposta ao primeiro"]
    # ler a conversa de um não marca como lida a do outro, e cada um só conta as suas
    as_email(db, c["client"], c["email"], "select public.mark_channel_read(%s)", [a])
    assert db.admin("select count(*) from public.channel_replies where read_at is not null")[0][0] == 1
    assert as_email(db, c["client"], c["email"], "select * from public.my_channel_unread()") == []
    assert [(str(r[0]), r[1]) for r in as_email(db, b_user, b_email, "select * from public.my_channel_unread()")] == [(b, 1)]
    # equipe: a conversa de um cliente não traz mensagens do outro
    assert all(r[0] in ("Do primeiro", "Resposta ao primeiro")
               for r in db.run(c["boss"], "select msg_body from public.channel_thread(%s, %s)", [c["tenant"], c["customer"]]))


def test_unread_goes_quiet_when_the_module_is_off(db, case):
    c = case
    a = started(db, c)
    say(db, c, a)
    reply(db, c, a)
    assert len(as_email(db, c["client"], c["email"], "select * from public.my_channel_unread()")) == 1
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    assert as_email(db, c["client"], c["email"], "select * from public.my_channel_unread()") == []
