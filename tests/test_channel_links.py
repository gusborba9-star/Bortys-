"""Canal operacional do cliente por link: andamento, pedidos com link próprio, documentos, remarcação sobre a agenda real
e fila de mensagens independente de provedor."""
import datetime as dt
import json
import threading
import uuid
import zoneinfo

import psycopg
import pytest

from conftest import insert
from test_closing import UNAVAILABLE, j, key
from test_custom_fields import order
from test_document_links import expire, make, message, pay, see
from test_payments_a2 import W
from test_modules import lifecycle, rollout, toggle
from test_public_profile import service

UPDATE = "select public.publish_order_update(%s, %s, %s, %s, %s, %s)"
REQUEST = "select public.create_order_request(%s, %s, %s, %s, %s, %s, %s, %s)::text"
CANCEL_REQ = "select public.cancel_order_request(%s, %s, %s, %s)"
SHARE = "select public.share_order_item(%s, %s, %s, %s)"
UNSHARE = "select public.unshare_order_item(%s, %s, %s, %s)"
CHANNEL = "select public.order_channel(%s, %s, %s)::text"
ANSWER = "select public.link_answer(%s, %s, %s, %s)::text"
BK_LINK = "select public.create_booking_link(%s, %s, %s, %s)::text"
BK_SLOTS = "select public.link_booking_slots(%s, %s, %s)::text"
BK_CHANGE = "select public.link_booking_change(%s, %s, %s)::text"
BK_CANCEL = "select public.link_booking_cancel(%s, %s, %s)::text"
POLICY = "select public.set_booking_change_policy(%s, %s, %s, %s, %s)"
QUEUE = "select public.queue_customer_message(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)::text"
OUTBOX = "select public.outbox_list(%s, %s, %s, %s, %s)::text"
O_CLAIM = "select * from public.worker_outbox_claim(%s, %s)"
O_REPORT = "select public.worker_outbox_report(%s, %s, %s, %s, %s)"
O_DELIVERY = "select public.worker_outbox_delivery(%s, %s, %s)"
REQUEUE = "select public.requeue_outbound_message(%s, %s, %s, %s)::text"
CANCEL_MSG = "select public.cancel_outbound_message(%s, %s, %s, %s)"
HOURS = [{"weekday": d, "opens": "09:00", "closes": "12:00"} for d in range(7)]


def req(db, a, o, kind="approval", title="Aprovar peça extra", body="Precisamos trocar uma peça a mais.", amount=None, days=7, who=None):
    return j(db.one(who or a["owner"], REQUEST, [a["tenant"], a["unit"], o, kind, title, body, amount, days]))


def answer(db, token, decision, text=None, k=None):
    return j(db.one(None, ANSWER, [token, decision, text, k or key()], role="anon"))


def channel(db, a, o):
    return j(db.one(a["owner"], CHANNEL, [a["tenant"], a["unit"], o]))


# ───────────────────────── andamento e pedidos ─────────────────────────

def test_updates_reach_the_customer_timeline_without_anything_internal(db, a):
    o = order(db, a, "in_progress")
    lk = make(db, a, "order_tracking", o)
    db.run(a["owner"], UPDATE, [a["tenant"], a["unit"], o, "status", "Peça pedida ao fornecedor.", "waiting"])
    db.run(a["owner"], UPDATE, [a["tenant"], a["unit"], o, "note", "Chegamos às 9h, diagnóstico em andamento.", None])
    v = see(db, lk["token"])
    kinds = [t["kind"] for t in v["timeline"]]
    assert kinds == ["note", "status"] and v["timeline"][1]["detail"] == "waiting"
    dumped = json.dumps(v)
    for secret in (a["tenant"], a["unit"], a["owner"], "created_by", "cost", "margin"):
        assert str(secret) not in dumped
    db.fails("55000", a["owner"], UPDATE, [a["tenant"], a["unit"], o, "completion", "Serviço concluído.", None])
    db.run(a["owner"], "update public.work_orders set status = 'done' where id = %s", [o])
    db.run(a["owner"], UPDATE, [a["tenant"], a["unit"], o, "completion", "Serviço concluído, pode retirar.", None])
    assert see(db, lk["token"])["timeline"][0]["kind"] == "completion"
    for bad in ("x", "a" * 1001, "texto\x07ruim"):
        db.fails("22023", a["owner"], UPDATE, [a["tenant"], a["unit"], o, "note", bad, None])


def test_an_approval_has_its_own_link_that_answers_only_that_request_once(db, a):
    o = order(db, a, "in_progress")
    track = make(db, a, "order_tracking", o)
    r = req(db, a, o, amount=18000)
    v = see(db, r["token"])
    assert v["kind"] == "order_response" and v["request"]["state"] == "open" and v["request"]["amount_cents"] == 18000
    # o link de acompanhamento só lê: nunca responde; o de resposta nunca paga nem escreve recado
    assert answer(db, track["token"], "approve") == UNAVAILABLE
    assert pay(db, r["token"]) == UNAVAILABLE and message(db, r["token"], "texto qualquer") == UNAVAILABLE
    k = key()
    assert answer(db, r["token"], "approve", None, k)["request_state"] == "approved"
    assert answer(db, r["token"], "approve", None, k)["state"] == "already_answered"
    assert answer(db, r["token"], "decline") == {"ok": False, "error": "already_answered"}
    assert see(db, r["token"])["request"]["state"] == "approved"
    assert [x["state"] for x in see(db, track["token"])["requests"]] == ["approved"]
    ev = [e["kind"] for e in j(db.one(a["owner"], "select public.document_link_timeline(%s, %s, %s)::text", [a["tenant"], a["unit"], r["link_id"]]))]
    assert ev.count("request_answered") == 1
    db.fails("55000", a["owner"], CANCEL_REQ, [a["tenant"], a["unit"], r["request_id"], "mudei de ideia"])


def test_information_requests_need_text_and_approvals_never_take_it_as_reply(db, a):
    o = order(db, a, "in_progress")
    info = req(db, a, o, kind="information", title="Qual a cor do veículo?", body="Precisamos da cor para a ficha.")
    assert answer(db, info["token"], "approve") == {"ok": False, "error": "invalid"}
    assert answer(db, info["token"], "reply", "") == {"ok": False, "error": "invalid"}
    assert answer(db, info["token"], "reply", "azul")["request_state"] == "answered"
    assert channel(db, a, o)["requests"][0]["answer"] == "azul"
    appr = req(db, a, o)
    assert answer(db, appr["token"], "reply", "sim") == {"ok": False, "error": "invalid"}
    assert answer(db, appr["token"], "approve", "pode fazer")["request_state"] == "approved"
    assert answer(db, "0" * 64, "approve") == UNAVAILABLE and answer(db, "nope", "approve")["error"] == "invalid"


def test_concurrent_answers_to_one_request_record_exactly_one(db, a):
    o = order(db, a, "in_progress")
    r = req(db, a, o)
    out, barrier = [], threading.Barrier(6)

    def go(i):
        barrier.wait()
        try:
            out.append(answer(db, r["token"], "approve" if i % 2 else "decline"))
        except psycopg.Error as e:
            out.append({"err": e.sqlstate})
    threads = [threading.Thread(target=go, args=(i,)) for i in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sum(1 for x in out if x.get("state") == "recorded") == 1, out
    assert all(x.get("error") == "already_answered" for x in out if x.get("state") != "recorded"), out
    assert db.admin("select count(*) from public.document_link_events where link_id = %s and kind = 'request_answered'", [r["link_id"]])[0][0] == 1


def test_expired_cancelled_and_closed_orders_answer_nothing(db, a):
    o = order(db, a, "in_progress")
    r1 = req(db, a, o)
    expire(db, r1["link_id"])
    assert answer(db, r1["token"], "approve") == UNAVAILABLE
    r2 = req(db, a, o)
    db.run(a["owner"], CANCEL_REQ, [a["tenant"], a["unit"], r2["request_id"], "pedido duplicado"])
    assert answer(db, r2["token"], "approve") == UNAVAILABLE and see(db, r2["token"]) == UNAVAILABLE
    r3 = req(db, a, o)
    db.run(a["owner"], "update public.work_orders set status = 'cancelled' where id = %s", [o])
    assert answer(db, r3["token"], "approve") == UNAVAILABLE and see(db, r3["token"]) == UNAVAILABLE
    db.admin("alter table public.order_requests disable trigger user")
    try:
        db.admin("update public.order_requests set expires_at = now() - interval '1 second' where id = %s", [r3["request_id"]])
    finally:
        db.admin("alter table public.order_requests enable trigger user")


def test_open_requests_per_order_are_limited_and_an_invalid_request_is_refused(db, a):
    o = order(db, a, "in_progress")
    for _ in range(5):
        req(db, a, o)
    db.fails("53400", a["owner"], REQUEST, [a["tenant"], a["unit"], o, "approval", "Mais um pedido", "Texto do pedido", None, 7])
    o2 = order(db, a, "in_progress")
    for args in (("approval", "ab", "Texto do pedido", None, 7), ("information", "Titulo ok", "Texto do pedido", 100, 7),
                 ("approval", "Titulo ok", "Texto do pedido", 0, 7), ("approval", "Titulo ok", "Texto do pedido", None, 31),
                 ("other", "Titulo ok", "Texto do pedido", None, 7), ("approval", "Titulo ok", "x" * 1501, None, 7)):
        db.fails("22023", a["owner"], REQUEST, [a["tenant"], a["unit"], o2, *args])


def test_nobody_reads_or_writes_the_channel_of_another_company_or_without_permission(db, a, b):
    o = order(db, a, "in_progress")
    r = req(db, a, o)
    db.fails("42501", b["owner"], CHANNEL, [a["tenant"], a["unit"], o])
    db.fails("42501", b["owner"], REQUEST, [a["tenant"], a["unit"], o, "approval", "Aprovar algo", "Texto do pedido", None, 7])
    db.fails("42501", b["owner"], UPDATE, [a["tenant"], a["unit"], o, "note", "Texto qualquer", None])
    reader, _, _ = db.member(a["tenant"], a["owner"], 831, ["workorders.read"])
    assert channel(db, {**a, "owner": reader}, o)["requests"][0]["id"] == r["request_id"]
    db.fails("42501", reader, REQUEST, [a["tenant"], a["unit"], o, "approval", "Aprovar algo", "Texto do pedido", None, 7])
    db.fails("42501", reader, UPDATE, [a["tenant"], a["unit"], o, "note", "Texto qualquer", None])
    nobody, _, _ = db.member(a["tenant"], a["owner"], 832, ["customers.read"])
    db.fails("42501", nobody, CHANNEL, [a["tenant"], a["unit"], o])
    # o link de resposta de uma ordem não responde pedido de outra, e a tabela não aceita escrita direta
    other = order(db, a, "in_progress")
    r2 = req(db, a, other)
    assert see(db, r2["token"])["request"]["title"] == "Aprovar peça extra"
    db.fails("42501", a["owner"], "update public.order_requests set state = 'approved' where id = %s", [r["request_id"]])
    db.admin_fails("42501", "update public.order_requests set title = 'trocado' where id = %s", [r["request_id"]])
    db.run(a["owner"], UPDATE, [a["tenant"], a["unit"], other, "note", "Texto qualquer", None])
    db.admin_fails("42501", "delete from public.order_updates where order_id = %s", [other])
    db.admin_fails("42501", "update public.order_updates set body = 'trocado aqui' where order_id = %s", [other])


def test_shared_documents_are_clean_attachments_of_the_same_customer_and_show_no_file_access(db, a):
    o = order(db, a, "in_progress")
    lk = make(db, a, "order_tracking", o)

    def attach(status="clean", customer=None, name="laudo.pdf"):
        att = str(uuid.uuid4())
        db.admin("insert into public.attachments (tenant_id, id, customer_id, subject_type, subject_id, kind, file_name, mime, size_bytes, sha256, storage_key, "
                 "status, scanned_at, retain_until, created_by) values (%s, %s, %s, 'customer', %s, 'document', %s, 'application/pdf', 100, %s, %s, %s, "
                 "case when %s = 'pending' then null else now() end, current_date + 100, %s)",
                 [a["tenant"], att, customer or a["customer"], customer or a["customer"], name, "a" * 64, f"{a['tenant']}/{att}", status, status, a["owner"]])
        return att
    clean, dirty = attach(), attach("pending", name="suspeito.pdf")
    other = str(uuid.uuid4())
    db.admin("insert into public.customers (tenant_id, id, name) values (%s, %s, 'Outro cliente do mesmo balcão')", [a["tenant"], other])
    foreign = attach(customer=other, name="alheio.pdf")                                                   # limpo, mas de outro cliente
    db.fails("22023", a["owner"], SHARE, [a["tenant"], a["unit"], o, foreign])
    db.fails("22023", a["owner"], SHARE, [a["tenant"], a["unit"], o, dirty])
    db.fails("22023", a["owner"], SHARE, [a["tenant"], a["unit"], o, str(uuid.uuid4())])
    item = db.one(a["owner"], SHARE, [a["tenant"], a["unit"], o, clean])
    assert db.one(a["owner"], SHARE, [a["tenant"], a["unit"], o, clean]) == item
    v = see(db, lk["token"])
    assert v["documents"] == [{"name": "laudo.pdf", "kind": "document", "shared_at": v["documents"][0]["shared_at"], "download": False}]
    assert "storage_key" not in json.dumps(v) and "sha256" not in json.dumps(v)
    assert [t["kind"] for t in v["timeline"]] == ["document"]
    db.run(a["owner"], UNSHARE, [a["tenant"], a["unit"], item, "enviado por engano"])
    assert see(db, lk["token"])["documents"] == []
    item2 = db.one(a["owner"], SHARE, [a["tenant"], a["unit"], o, clean])
    assert item2 != item
    db.run(a["owner"], "select public.remove_attachment(%s, %s, %s)", [a["tenant"], clean, "arquivo retirado"])
    assert see(db, lk["token"])["documents"] == []


def test_the_features_switch_hides_every_new_kind_of_link(db, a):
    o = order(db, a, "in_progress")
    r = req(db, a, o)
    db.platform("select public.platform_set_tenant_feature(%s, %s, false, null, 'teste')", [a["tenant"], "service.order_channel"])
    assert see(db, r["token"]) == UNAVAILABLE and answer(db, r["token"], "approve") == UNAVAILABLE
    db.fails("0A000", a["owner"], UPDATE, [a["tenant"], a["unit"], o, "note", "Texto qualquer", None])
    db.fails("0A000", a["owner"], REQUEST, [a["tenant"], a["unit"], o, "approval", "Aprovar algo", "Texto do pedido", None, 7])
    db.platform("select public.platform_set_tenant_feature(%s, %s, true, null, 'teste')", [a["tenant"], "service.order_channel"])
    assert see(db, r["token"])["kind"] == "order_response"


def test_a_customer_erasure_wipes_what_the_customer_wrote(db, a):
    o = order(db, a, "in_progress")
    track = make(db, a, "order_tracking", o)
    message(db, track["token"], "meu telefone é esse e aquele")
    info = req(db, a, o, kind="information", title="Qual a cor do veículo?", body="Precisamos da cor para a ficha.")
    answer(db, info["token"], "reply", "resposta com dado pessoal")
    db.admin("update public.customers set erased_at = now(), retain_until = now() + interval '5 years', erasure_request = gen_random_uuid() where id = %s",
             [a["customer"]])
    assert channel(db, a, o)["requests"][0]["answer"] == "[apagado]"
    assert db.admin("select count(*) from public.document_link_events where kind = 'customer_message' and data ->> 'message' <> '[apagado]'")[0][0] == 0
    # o resto do histórico continua imutável
    db.admin_fails("42501", "update public.document_link_events set kind = 'link_opened' where link_id = %s", [track["link_id"]])


# ───────────────────────── agendamento por link ─────────────────────────

def tz(db, a):
    return zoneinfo.ZoneInfo(db.admin("select timezone from public.tenants where id = %s", [a["tenant"]])[0][0])


def local(db, a, days, hh, mm=0):
    d = (dt.datetime.now(tz(db, a)) + dt.timedelta(days=days)).date()
    return dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=tz(db, a))


def agenda(db, a, n=1):
    """Um serviço de 30 min, `n` profissionais com escala 09–12 todos os dias e uma função para marcar."""
    item = service(db, a, name="Consulta")
    res = []
    for i in range(n):
        rid = str(uuid.uuid4())
        db.admin("insert into public.resources (tenant_id, unit_id, id, name, public_label) values (%s, %s, %s, %s, %s)",
                 [a["tenant"], a["unit"], rid, f"Sala {i}", f"Dra. {i}"])
        db.run(a["owner"], "select public.set_resource_booking(%s, %s, %s, %s, %s)", [a["tenant"], a["unit"], rid, [item], f"Dra. {i}"])
        db.run(a["owner"], "select public.set_agenda_hours(%s, %s, %s, %s)", [a["tenant"], a["unit"], rid, json.dumps(HOURS)])
        res.append(rid)
    return item, res


def book(db, a, item, resource, start, customer=None):
    bid = str(db.admin("insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at, status) "
                       "values (%s, %s, %s, %s, %s, %s, 'confirmed') returning id",
                       [a["tenant"], a["unit"], resource, customer or a["customer"], start, start + dt.timedelta(minutes=30)])[0][0])
    db.run(a["owner"], "select public.set_booking_services(%s, %s, %s, %s, null)", [a["tenant"], a["unit"], bid, [item]])
    return bid


def blink(db, a, bid, days=14, who=None):
    return j(db.one(who or a["owner"], BK_LINK, [a["tenant"], a["unit"], bid, days]))


def slots(db, token, frm=None, days=1):
    return j(db.one(None, BK_SLOTS, [token, frm, days], role="anon"))


def change(db, token, start, k=None):
    return j(db.one(None, BK_CHANGE, [token, start, k or key()], role="anon"))


def cancel(db, token, k=None, reason=None):
    return j(db.one(None, BK_CANCEL, [token, k or key(), reason], role="anon"))


@pytest.fixture
def ag(db, a):
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [a["tenant"]])
    db.run(a["owner"], "select public.set_tenant_module(%s, 'scheduling', true)", [a["tenant"]])
    item, res = agenda(db, a, 2)
    return item, res


def test_the_customer_sees_only_their_own_appointment_and_the_rules(db, a, ag):
    item, res = ag
    bid = book(db, a, item, res[0], local(db, a, 3, 10))
    lk = blink(db, a, bid)
    v = see(db, lk["token"])
    assert v["kind"] == "booking_change" and v["booking"]["service"] == "Consulta" and v["booking"]["resource"] == "Dra. 0"
    assert v["policy"] == {"notice_min": 0, "reschedules_left": 3, "can_reschedule": True, "can_cancel": True}
    dumped = json.dumps(v)
    for secret in (a["tenant"], a["unit"], a["customer"], res[0], res[1], bid):
        assert str(secret) not in dumped
    # poder `manage`: não paga, não escreve recado, não responde pedido
    assert pay(db, lk["token"]) == UNAVAILABLE and message(db, lk["token"], "texto qualquer") == UNAVAILABLE
    assert answer(db, lk["token"], "approve") == UNAVAILABLE


def test_the_internal_resource_name_never_reaches_the_customer_whatever_the_public_label_is(db, a, ag):
    """Sem rótulo público o recurso não aparece (nunca o nome interno); rótulo vazio, curto, longo ou só de espaços nem entra no banco."""
    item, res = ag
    bid = book(db, a, item, res[0], local(db, a, 3, 10))
    lk = blink(db, a, bid)
    assert see(db, lk["token"])["booking"]["resource"] == "Dra. 0"
    db.admin("update public.resources set public_label = null where id = %s", [res[0]])
    v = see(db, lk["token"])
    assert v["ok"] is True and v["booking"]["resource"] is None and "Sala 0" not in json.dumps(v)
    for bad in ("", "   ", "a", "x" * 61):
        with pytest.raises(psycopg.Error) as err:
            db.admin("update public.resources set public_label = %s where id = %s", [bad, res[0]])
        assert err.value.sqlstate == "23514", (bad, err.value)
    db.admin("update public.resources set public_label = %s where id = %s", ["  Dra. Ana  ", res[0]])
    assert see(db, lk["token"])["booking"]["resource"] == "Dra. Ana"
    assert "Sala 0" not in json.dumps(see(db, lk["token"]))


def test_a_link_only_exists_for_a_confirmed_future_booking_with_a_customer(db, a, ag):
    item, res = ag
    past = book(db, a, item, res[0], local(db, a, -2, 10))
    db.fails("22023", a["owner"], BK_LINK, [a["tenant"], a["unit"], past, 14])
    held = book(db, a, item, res[0], local(db, a, 4, 10))
    db.admin("alter table public.bookings disable trigger user")
    db.admin("update public.bookings set status = 'held', hold_expires_at = now() + interval '1 hour' where id = %s", [held])
    db.admin("alter table public.bookings enable trigger user")
    db.fails("22023", a["owner"], BK_LINK, [a["tenant"], a["unit"], held, 14])
    ok = book(db, a, item, res[0], local(db, a, 5, 10))
    lk = blink(db, a, ok, 60)
    assert dt.datetime.fromisoformat(lk["expires_at"]) <= local(db, a, 5, 10)  # nunca vale depois do horário
    db.fails("22023", a["owner"], BK_LINK, [a["tenant"], a["unit"], ok, 0])


def test_reschedule_moves_the_same_booking_to_an_offered_slot_and_keeps_history(db, a, ag):
    item, res = ag
    start = local(db, a, 3, 10)
    bid = book(db, a, item, res[0], start)
    other = book(db, a, item, res[0], local(db, a, 3, 11))
    lk = blink(db, a, bid)
    offered = slots(db, lk["token"], local(db, a, 3, 0).date().isoformat())["slots"]
    got = [dt.datetime.fromisoformat(x) for x in offered]
    assert local(db, a, 3, 9) in got
    assert local(db, a, 3, 11) not in got  # ocupado por outra reserva
    assert local(db, a, 3, 10) in got      # o próprio horário não conta como conflito
    new = local(db, a, 3, 9, 30)
    assert new in got
    k = key()
    out = change(db, lk["token"], new, k)
    assert out["state"] == "changed"
    assert change(db, lk["token"], new, k)["state"] == "already_changed"
    row = db.admin("select starts_at, ends_at, status from public.bookings where id = %s", [bid])[0]
    assert (row[0], row[1], row[2]) == (new, new + dt.timedelta(minutes=30), "confirmed")
    assert db.admin("select kind, actor_kind, from_start, to_start from public.booking_changes where booking_id = %s", [bid]) == [("rescheduled", "customer", start, new)]
    # a reserva ao lado continua intacta e o horário antigo ficou livre para outros
    assert db.admin("select starts_at from public.bookings where id = %s", [other])[0][0] == local(db, a, 3, 11)
    got2 = [dt.datetime.fromisoformat(x) for x in slots(db, lk["token"], local(db, a, 3, 0).date().isoformat())["slots"]]
    assert local(db, a, 3, 11) not in got2


def test_a_taken_unoffered_or_same_time_slot_is_refused_and_the_booking_does_not_move(db, a, ag):
    item, res = ag
    start = local(db, a, 3, 10)
    bid = book(db, a, item, res[0], start)
    book(db, a, item, res[0], local(db, a, 3, 11))
    lk = blink(db, a, bid)
    assert change(db, lk["token"], local(db, a, 3, 11))["error"] == "slot_unavailable"
    assert change(db, lk["token"], local(db, a, 3, 10, 7))["error"] == "slot_unavailable"      # fora da grade
    assert change(db, lk["token"], local(db, a, 3, 13))["error"] == "slot_unavailable"         # fora do expediente
    assert change(db, lk["token"], local(db, a, -1, 10))["error"] == "slot_unavailable"        # passado
    assert change(db, lk["token"], start)["error"] == "same_time"
    assert db.admin("select starts_at from public.bookings where id = %s", [bid])[0][0] == start
    assert db.admin("select count(*) from public.booking_changes where booking_id = %s", [bid])[0][0] == 0


def test_two_customers_racing_for_the_same_slot_get_exactly_one(db, a, ag):
    item, res = ag
    target = local(db, a, 3, 9, 30)
    links = [blink(db, a, book(db, a, item, res[0], local(db, a, 3, 10 + i))) for i in range(2)]
    out, barrier = [], threading.Barrier(2)

    def go(lk):
        barrier.wait()
        try:
            out.append(change(db, lk["token"], target))
        except psycopg.Error as e:
            out.append({"err": e.sqlstate})
    threads = [threading.Thread(target=go, args=(lk,)) for lk in links]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(x.get("state") or x.get("error") for x in out) == ["changed", "slot_unavailable"], out
    assert db.admin("select count(*) from public.bookings where tenant_id = %s and starts_at = %s", [a["tenant"], target])[0][0] == 1


def test_notice_and_reschedule_limits_follow_the_unit_policy(db, a, ag):
    item, res = ag
    bid = book(db, a, item, res[0], local(db, a, 3, 10))
    lk = blink(db, a, bid)
    db.run(a["owner"], POLICY, [a["tenant"], a["unit"], 60 * 24 * 5, 3, True])  # 5 dias de antecedência: já passou
    v = see(db, lk["token"])["policy"]
    assert not v["can_reschedule"] and not v["can_cancel"]
    assert change(db, lk["token"], local(db, a, 3, 9))["error"] == "too_late"
    assert cancel(db, lk["token"])["error"] == "too_late"
    db.run(a["owner"], POLICY, [a["tenant"], a["unit"], 0, 1, False])
    assert see(db, lk["token"])["policy"] == {"notice_min": 0, "reschedules_left": 1, "can_reschedule": True, "can_cancel": False}
    assert cancel(db, lk["token"])["error"] == "not_allowed"
    assert change(db, lk["token"], local(db, a, 3, 9))["state"] == "changed"
    assert see(db, lk["token"])["policy"]["reschedules_left"] == 0
    assert change(db, lk["token"], local(db, a, 3, 9, 30))["error"] == "limit"
    for bad in ((-1, 1, True), (0, 21, True), (20161, 1, True), (0, 1, None)):
        db.fails("22023", a["owner"], POLICY, [a["tenant"], a["unit"], *bad])
    reader, _, _ = db.member(a["tenant"], a["owner"], 833, ["schedule.read"])
    db.fails("42501", reader, POLICY, [a["tenant"], a["unit"], 0, 1, True])
    assert j(db.one(reader, "select public.booking_change_policy_get(%s, %s)::text", [a["tenant"], a["unit"]]))["max_reschedules"] == 1


def test_cancelling_frees_the_slot_once_and_the_link_stops_working(db, a, ag):
    item, res = ag
    start = local(db, a, 3, 10)
    bid = book(db, a, item, res[0], start)
    lk = blink(db, a, bid)
    mine = blink(db, a, book(db, a, item, res[0], local(db, a, 3, 11)))
    assert start not in [dt.datetime.fromisoformat(x) for x in slots(db, mine["token"], start.date().isoformat())["slots"]]
    k = key()
    assert cancel(db, lk["token"], k, "não vou poder ir") == {"ok": True, "state": "cancelled"}
    assert cancel(db, lk["token"], k)["state"] == "already_cancelled"
    assert db.admin("select status from public.bookings where id = %s", [bid])[0][0] == "cancelled"
    assert db.admin("select kind, reason from public.booking_changes where booking_id = %s", [bid]) == [("cancelled", "não vou poder ir")]
    assert start in [dt.datetime.fromisoformat(x) for x in slots(db, mine["token"], start.date().isoformat())["slots"]]
    assert see(db, lk["token"])["booking"]["state"] == "cancelled" and not see(db, lk["token"])["policy"]["can_cancel"]
    assert change(db, lk["token"], local(db, a, 3, 9))["ok"] is False and slots(db, lk["token"]) == UNAVAILABLE
    for bad in ("x", "texto\x07"):
        assert cancel(db, mine["token"], None, bad)["error"] == "invalid"


def test_the_link_cannot_move_anything_but_time_and_cancellation(db, a, ag):
    item, res = ag
    bid = book(db, a, item, res[0], local(db, a, 3, 10))
    lk = blink(db, a, bid)
    # direto no banco, sem a função do link, ninguém de fora mexe na reserva
    db.fails("42501", None, "update public.bookings set starts_at = starts_at + interval '1 hour' where id = %s", [bid], role="anon")
    out = see(db, lk["token"])
    assert out["booking"]["resource"] == "Dra. 0"
    assert db.admin("select resource_id from public.bookings where id = %s", [bid])[0][0] == uuid.UUID(res[0])
    # com a chave do link ligada, a guarda só deixa passar horário ou cancelamento puro: cancelar E mexer no horário junto é recusado
    # (a sonda roda com o papel do chamador anônimo, como as funções do link, e some ao fim)
    db.admin("""create function public.zz_probe(p_id uuid, p_cancel boolean, p_move boolean) returns void language plpgsql security definer set search_path = '' as
                $$ begin
                  perform pg_catalog.set_config('app.booking_link', 'on', true);
                  perform pg_catalog.set_config('app.public_booking', 'on', true);
                  update public.bookings set status = case when p_cancel then 'cancelled' else status end,
                         starts_at = case when p_move then starts_at + interval '1 hour' else starts_at end,
                         ends_at = case when p_move then ends_at + interval '1 hour' else ends_at end where id = p_id;
                end $$""")
    db.admin("grant execute on function public.zz_probe(uuid, boolean, boolean) to anon")
    try:
        db.fails("42501", None, "select public.zz_probe(%s, true, true)", [bid], role="anon")
        assert db.admin("select status, starts_at = %s from public.bookings where id = %s", [local(db, a, 3, 10), bid]) == [("confirmed", True)]
        db.run(None, "select public.zz_probe(%s, false, true)", [bid], role="anon")       # só o horário: passa
        assert db.admin("select starts_at = %s from public.bookings where id = %s", [local(db, a, 3, 10), bid])[0][0] is False
    finally:
        db.admin("drop function if exists public.zz_probe(uuid, boolean, boolean)")


def test_booking_links_respect_company_unit_permission_and_the_feature_switch(db, a, b, ag):
    item, res = ag
    bid = book(db, a, item, res[0], local(db, a, 3, 10))
    db.fails("42501", b["owner"], BK_LINK, [a["tenant"], a["unit"], bid, 14])
    nobody, _, _ = db.member(a["tenant"], a["owner"], 834, ["customers.read"])
    db.fails("42501", nobody, BK_LINK, [a["tenant"], a["unit"], bid, 14])
    reader, _, _ = db.member(a["tenant"], a["owner"], 835, ["schedule.read"])
    db.fails("42501", reader, BK_LINK, [a["tenant"], a["unit"], bid, 14])
    lk = blink(db, a, bid)
    db.platform("select public.platform_set_tenant_feature(%s, 'service.booking_link', false, null, 'teste')", [a["tenant"]])
    assert see(db, lk["token"]) == UNAVAILABLE and change(db, lk["token"], local(db, a, 3, 9)) == UNAVAILABLE and cancel(db, lk["token"]) == UNAVAILABLE
    db.fails("0A000", a["owner"], BK_LINK, [a["tenant"], a["unit"], bid, 14])
    db.platform("select public.platform_set_tenant_feature(%s, 'service.booking_link', true, null, 'teste')", [a["tenant"]])
    expire(db, lk["link_id"])
    assert see(db, lk["token"]) == UNAVAILABLE and slots(db, lk["token"]) == UNAVAILABLE and change(db, lk["token"], local(db, a, 3, 9)) == UNAVAILABLE
    for bad in ("zz", None):
        assert slots(db, bad)["error"] in ("unavailable",)


def test_a_booking_with_two_services_or_none_is_not_changeable_by_link(db, a, ag):
    item, res = ag
    bid = book(db, a, item, res[0], local(db, a, 3, 10))
    lk = blink(db, a, bid)
    item2 = service(db, a, name="Retorno")
    db.run(a["owner"], "select public.set_resource_booking(%s, %s, %s, %s, %s)", [a["tenant"], a["unit"], res[0], [item, item2], "Dra. 0"])
    db.run(a["owner"], "select public.set_booking_services(%s, %s, %s, %s, null)", [a["tenant"], a["unit"], bid, [item, item2]])
    assert not see(db, lk["token"])["policy"]["can_reschedule"]
    assert change(db, lk["token"], local(db, a, 3, 9))["error"] == "not_supported" and slots(db, lk["token"])["slots"] == []
    assert see(db, lk["token"])["policy"]["can_cancel"] is True


# ───────────────────────── fila de mensagens ─────────────────────────

def contact(db, a, email="cliente@exemplo.com.br", phone="(11) 91234-5678"):
    db.admin("update public.customers set email = %s, phone = %s where id = %s", [email, phone, a["customer"]])


def link_body(token):
    return f"Olá! Acompanhe seu serviço: https://bortys.example/link/{token}"


def queue(db, a, channel="whatsapp", template="link_tracking", lk=None, body=None, subject=None, k=None, who=None, customer=None):
    token = lk["token"] if lk else None
    return j(db.one(who or a["owner"], QUEUE, [a["tenant"], a["unit"], customer or a["customer"], channel, template, subject,
                                              body or (link_body(token) if token else "Seu serviço foi atualizado."),
                                              lk["link_id"] if lk else None, token, k or f"msg:{uuid.uuid4().hex[:20]}"]))


def claim(db, n=10, lease=120):
    return db.run(None, O_CLAIM, [n, lease], **W)


def report(db, mid, lease, outcome, ref=None, err=None):
    return db.one(None, O_REPORT, [mid, lease, outcome, ref, err], **W)


def status(db, mid):
    return db.admin("select status, attempts, body is not null, last_error from public.outbound_messages where id = %s", [mid])[0]


def drain(db):
    db.admin("update public.outbound_messages set status = 'cancelled', body = null where status in ('queued', 'sending')")


def test_generating_or_copying_a_link_never_queues_or_marks_a_message(db, a):
    o = order(db, a, "in_progress")
    lk = make(db, a, "order_tracking", o)
    db.run(a["owner"], "select public.mark_document_link_shared(%s, %s, %s, 'copy')", [a["tenant"], a["unit"], lk["link_id"]])
    assert db.admin("select count(*) from public.outbound_messages where link_id = %s", [lk["link_id"]])[0][0] == 0


def test_a_message_carrying_a_link_must_match_the_link_the_customer_and_the_channel_rules(db, a, b):
    contact(db, a)
    o = order(db, a, "in_progress")
    lk = make(db, a, "order_tracking", o)
    ok = queue(db, a, "whatsapp", "link_tracking", lk)
    assert ok["state"] == "queued" and ok["status"] == "queued"
    ev = [e["kind"] for e in j(db.one(a["owner"], "select public.document_link_timeline(%s, %s, %s)::text", [a["tenant"], a["unit"], lk["link_id"]]))]
    assert ev.count("message_queued") == 1 and "link_shared" not in ev   # na fila não é enviado
    for bad in (dict(template="link_charge"), dict(template="link_approval"), dict(template="order_update"),
                dict(body="Sem o código do link aqui."), dict(channel="email", subject=None), dict(channel="sms", subject="não é e-mail"),
                dict(body="x"), dict(body="ruim\x07")):
        with pytest_raises_22023():
            queue(db, a, **{"channel": "whatsapp", "template": "link_tracking", "lk": lk, **bad})
    with pytest_raises_22023():
        queue(db, a, "whatsapp", "link_tracking", {**lk, "token": "f" * 64})                        # código errado
    other = make(db, a, "order_tracking", order(db, a, "in_progress"))
    with pytest_raises_22023():
        queue(db, a, "whatsapp", "link_tracking", {**lk, "link_id": other["link_id"]})              # link de outro assunto
    db.run(a["owner"], "select public.revoke_document_link(%s, %s, %s, 'teste')", [a["tenant"], a["unit"], other["link_id"]])
    with pytest_raises_22023():
        queue(db, a, "whatsapp", "link_tracking", other)                                             # link revogado
    with pytest_raises_22023():
        queue(db, a, "whatsapp", "order_update", lk)                                                 # modelo sem link não leva link
    db.fails("42501", b["owner"], QUEUE, [a["tenant"], a["unit"], a["customer"], "sms", "receipt", None, "Recibo disponível.", None, None, "k" * 12])
    listed = j(db.one(a["owner"], OUTBOX, [a["tenant"], a["unit"], None, lk["link_id"], 10]))
    assert [m["status"] for m in listed] == ["queued"]
    dumped = json.dumps(listed)
    assert lk["token"] not in dumped and "body" not in dumped and "cliente@" not in dumped and "91234" not in dumped


class pytest_raises_22023:
    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        assert et is not None and issubclass(et, psycopg.Error) and ev.sqlstate == "22023", (et, ev)
        return True


def test_the_worker_claims_resolves_the_address_and_only_the_provider_report_changes_the_state(db, a):
    drain(db)
    contact(db, a)
    m = queue(db, a, "email", "order_update", None, "Sua ordem foi atualizada.", "Atualização da sua ordem")
    got = claim(db)
    (row,) = [r for r in got if str(r[0]) == m["id"]]
    assert row[2:7] == ("email", "cliente@exemplo.com.br", "Atualização da sua ordem", "Sua ordem foi atualizada.", 1)
    lease = row[7]
    assert status(db, m["id"])[0] == "sending" and claim(db) == []                                    # ninguém mais reivindica
    assert report(db, m["id"], str(uuid.uuid4()), "sent", "prov-1") is False                          # lease errada
    assert status(db, m["id"])[0] == "sending"
    assert report(db, m["id"], lease, "sent", "prov-1") is True
    assert status(db, m["id"]) == ("sent", 1, False, None)                                            # corpo some quando sai
    assert report(db, m["id"], lease, "sent", "prov-1") is False                                      # repetir o relato não faz nada
    assert db.one(None, O_DELIVERY, [m["id"], "outro", "delivered"], **W) is False
    assert db.one(None, O_DELIVERY, [m["id"], "prov-1", "delivered"], **W) is True
    assert db.one(None, O_DELIVERY, [m["id"], "prov-1", "delivered"], **W) is True                    # repetido
    assert db.one(None, O_DELIVERY, [m["id"], "prov-1", "bounced"], **W) is False                     # não desfaz entrega
    assert status(db, m["id"])[0] == "delivered"
    kinds = [r[0] for r in db.admin("select kind from public.outbound_message_events where message_id = %s order by seq", [m["id"]])]
    assert kinds == ["queued", "claimed", "sent", "delivered"]


def test_failures_retry_with_backoff_then_die_and_only_staff_can_reprocess(db, a):
    drain(db)
    contact(db, a)
    m = queue(db, a, "sms", "receipt", None, "Recibo disponível na sua conta.")
    db.admin("update public.outbound_messages set max_attempts = 2 where id = %s", [m["id"]])
    (row,) = [r for r in claim(db) if str(r[0]) == m["id"]]
    assert report(db, m["id"], row[7], "retry", None, "timeout") is True
    assert status(db, m["id"]) == ("queued", 1, True, "timeout")
    assert claim(db) == []                                                                              # recuo: ainda não é a hora
    db.admin("update public.outbound_messages set next_attempt_at = now() where id = %s", [m["id"]])
    (row,) = [r for r in claim(db) if str(r[0]) == m["id"]]
    assert row[6] == 2 and report(db, m["id"], row[7], "retry", None, "timeout") is True
    assert status(db, m["id"]) == ("dead", 2, False, "timeout")
    for bad in ("sent", "x"):
        with pytest.raises(psycopg.Error):
            db.one(None, O_REPORT, [m["id"], str(uuid.uuid4()), bad, None, None], **W)
    assert j(db.one(a["owner"], REQUEUE, [a["tenant"], a["unit"], m["id"], "Recibo disponível, tente de novo."]))["state"] == "queued"
    assert status(db, m["id"]) == ("queued", 0, True, None)
    def kill():
        (r,) = [r for r in claim(db) if str(r[0]) == m["id"]]
        assert report(db, m["id"], r[7], "permanent", None, "rejected") is True
    for _ in range(2):
        kill()
        assert status(db, m["id"])[0] == "dead"
        assert j(db.one(a["owner"], REQUEUE, [a["tenant"], a["unit"], m["id"], "Recibo disponível, tente de novo."]))["state"] == "queued"
    kill()
    assert j(db.one(a["owner"], REQUEUE, [a["tenant"], a["unit"], m["id"], "Mais uma tentativa de recibo."]))["error"] == "limit"
    assert j(db.one(a["owner"], REQUEUE, [a["tenant"], a["unit"], str(uuid.uuid4()), "Texto do reenvio aqui."]))["error"] == "not_dead"
    # só `dead` volta: uma mensagem que ainda está na fila ou já saiu não é reenfileirada
    live = queue(db, a, "sms", "receipt", None, "Outro recibo disponível agora.")
    assert j(db.one(a["owner"], REQUEUE, [a["tenant"], a["unit"], live["id"], "Texto novo do reenvio."]))["error"] == "not_dead"
    assert status(db, live["id"])[0] == "queued"
    # a tabela só aceita as transições declaradas: ninguém pula da fila direto para "enviada"
    db.admin_fails("55000", "update public.outbound_messages set status = 'sent', provider_ref = 'x', sent_at = now(), body = null where id = %s", [live["id"]])
    db.admin_fails("55000", "update public.outbound_messages set status = 'delivered', provider_ref = 'x', delivered_at = now(), body = null where id = %s", [live["id"]])


def test_an_expired_lease_returns_the_message_to_the_queue_and_late_reports_are_ignored(db, a):
    drain(db)
    contact(db, a)
    m = queue(db, a, "sms", "receipt", None, "Recibo disponível na sua conta.")
    (row,) = [r for r in claim(db) if str(r[0]) == m["id"]]
    db.admin("update public.outbound_messages set lease_until = now() - interval '1 second' where id = %s", [m["id"]])
    (again,) = [r for r in claim(db) if str(r[0]) == m["id"]]
    assert again[6] == 2 and again[7] != row[7]
    assert report(db, m["id"], row[7], "sent", "late") is False                                        # lease antiga não vale
    assert report(db, m["id"], again[7], "sent", "ok-1") is True
    assert db.admin("select provider_ref from public.outbound_messages where id = %s", [m["id"]])[0][0] == "ok-1"


def test_opt_out_missing_address_duplicates_and_the_daily_cap_protect_the_customer(db, a):
    drain(db)
    contact(db, a, email=None, phone=None)
    assert queue(db, a, "sms", "receipt", None, "Recibo disponível na sua conta.") == {"ok": False, "error": "no_address"}
    contact(db, a, phone="(11) 91234-5678")
    k = "dup:" + uuid.uuid4().hex[:16]
    first = queue(db, a, "sms", "receipt", None, "Recibo disponível na sua conta.", k=k)
    again = queue(db, a, "sms", "receipt", None, "Recibo disponível na sua conta.", k=k)
    assert again["state"] == "duplicate" and again["id"] == first["id"]
    assert db.admin("select count(*) from public.outbound_messages where dedupe_key = %s", [k])[0][0] == 1
    db.admin("insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin) "
             "select tenant_id, legal_entity_id, id, 'transactional', 'sms', 'v1', false, 'teste' from public.customers where id = %s", [a["customer"]])
    blocked = queue(db, a, "sms", "receipt", None, "Recibo disponível na sua conta.")
    assert blocked["state"] == "blocked_opt_out" and status(db, blocked["id"])[:3] == ("blocked", 0, False)
    # o opt-out chegou DEPOIS de a mensagem entrar na fila: a reivindicação respeita
    contact(db, a)
    other = queue(db, a, "whatsapp", "receipt", None, "Recibo disponível na sua conta.")
    db.admin("insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin) "
             "select tenant_id, legal_entity_id, id, 'transactional', 'whatsapp', 'v1', false, 'teste' from public.customers where id = %s", [a["customer"]])
    assert [r for r in claim(db) if str(r[0]) == other["id"]] == [] and status(db, other["id"])[:2] == ("blocked", 0)
    db.admin("insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin) "
             "select tenant_id, legal_entity_id, id, 'transactional', 'whatsapp', 'v2', true, 'teste' from public.customers where id = %s", [a["customer"]])
    assert queue(db, a, "whatsapp", "receipt", None, "Recibo disponível na sua conta.")["state"] == "queued"
    drain(db)
    for i in range(30):
        db.admin("insert into public.outbound_messages (tenant_id, unit_id, customer_id, channel, template, status, dedupe_key) "
                 "values (%s, %s, %s, 'sms', 'receipt', 'cancelled', %s)", [a["tenant"], a["unit"], a["customer"], f"cap:{i:04d}{uuid.uuid4().hex[:6]}"])
    db.fails("53400", a["owner"], QUEUE, [a["tenant"], a["unit"], a["customer"], "sms", "receipt", None, "Recibo disponível na sua conta.", None, None, "cap:final0001"])


def test_a_link_closed_before_sending_cancels_the_message_and_the_secret_goes_away(db, a):
    drain(db)
    contact(db, a)
    lk = make(db, a, "order_tracking", order(db, a, "in_progress"))
    m = queue(db, a, "whatsapp", "link_tracking", lk)
    assert status(db, m["id"])[2] is True
    db.run(a["owner"], "select public.revoke_document_link(%s, %s, %s, 'enviado errado')", [a["tenant"], a["unit"], lk["link_id"]])
    assert [r for r in claim(db) if str(r[0]) == m["id"]] == []
    assert status(db, m["id"]) == ("cancelled", 0, False, "link_closed")
    # cancelar à mão também apaga o corpo; mensagem em envio não se cancela
    lk2 = make(db, a, "order_tracking", order(db, a, "in_progress"))
    m2 = queue(db, a, "whatsapp", "link_tracking", lk2)
    assert db.one(a["owner"], CANCEL_MSG, [a["tenant"], a["unit"], m2["id"], "cancelada pela equipe"]) is True
    assert status(db, m2["id"])[:3] == ("cancelled", 0, False) and db.one(a["owner"], CANCEL_MSG, [a["tenant"], a["unit"], m2["id"], "cancelada pela equipe"]) is False
    assert db.admin("select count(*) from public.outbound_messages where body like %s", [f"%{lk['token']}%"])[0][0] == 0


def test_the_queue_is_closed_to_everyone_but_the_staff_functions_and_the_worker(db, a, b):
    drain(db)
    contact(db, a)
    m = queue(db, a, "sms", "receipt", None, "Recibo disponível na sua conta.")
    for table in ("outbound_messages", "outbound_message_events", "order_updates", "order_requests", "order_shared_items", "booking_changes", "booking_change_policy"):
        db.fails("42501", a["owner"], f"select * from public.{table}")
        db.fails("42501", None, f"select * from public.{table}", role="anon")
    for fn, args in (("worker_outbox_claim", "10, 60"), ("worker_outbox_report", f"'{m['id']}', gen_random_uuid(), 'sent', 'x', null"),
                     ("worker_outbox_delivery", f"'{m['id']}', 'x', 'delivered'")):
        db.fails("42501", a["owner"], f"select * from public.{fn}({args})")
        db.fails("42501", None, f"select * from public.{fn}({args})", role="anon")
    db.fails("42501", b["owner"], OUTBOX, [a["tenant"], a["unit"], None, None, 10])
    db.fails("42501", b["owner"], CANCEL_MSG, [a["tenant"], a["unit"], m["id"], "motivo de teste"])
    reader, _, _ = db.member(a["tenant"], a["owner"], 836, ["customers.read"])
    db.fails("42501", reader, OUTBOX, [a["tenant"], a["unit"], None, None, 10])
    db.admin_fails("42501", "delete from public.outbound_messages where id = %s", [m["id"]])
    db.admin_fails("42501", "update public.outbound_messages set channel = 'email' where id = %s", [m["id"]])
    db.admin_fails("55000", "update public.outbound_messages set status = 'delivered', delivered_at = now(), provider_ref = 'x' where id = %s", [m["id"]])
    db.platform("select public.platform_set_tenant_feature(%s, 'service.customer_messages', false, null, 'teste')", [a["tenant"]])
    db.fails("0A000", a["owner"], QUEUE, [a["tenant"], a["unit"], a["customer"], "sms", "receipt", None, "Recibo disponível na sua conta.", None, None, "off:" + "k" * 10])
    db.platform("select public.platform_set_tenant_feature(%s, 'service.customer_messages', true, null, 'teste')", [a["tenant"]])


def test_erasing_a_customer_leaves_nothing_queued_or_in_flight_and_scrubs_the_subject(db, a):
    drain(db)
    contact(db, a)
    waiting = queue(db, a, "email", "order_update", None, "Sua ordem foi atualizada.", "Ordem do João atualizada")
    flying = queue(db, a, "whatsapp", "order_update", None, "Chegamos ao seu endereço.")
    sent = queue(db, a, "whatsapp", "order_update", None, "Orçamento pronto.")
    got = {str(r[0]): r for r in claim(db, 1)}                                  # só um sai da fila: o mais antigo
    first = next(iter(got))
    others = [m["id"] for m in (waiting, flying, sent) if m["id"] != first]
    lease = got[first][7]
    assert report(db, first, lease, "sent", "prov-z") is True
    second = next(str(r[0]) for r in claim(db, 1))                              # este fica em voo (sending)
    db.admin("update public.customers set erased_at = now(), retain_until = now() + interval '5 years', erasure_request = gen_random_uuid() where id = %s",
             [a["customer"]])
    assert status(db, second)[0] == "cancelled"                                 # o que estava em voo foi cancelado
    assert all(status(db, m)[0] in ("cancelled", "sent") for m in [first] + others)
    assert claim(db) == []                                                      # o trabalhador não encontra nada dele
    assert db.admin("select count(*) from public.outbound_messages where customer_id = %s and subject is not null and subject <> '[apagado]'", [a["customer"]])[0][0] == 0
    assert db.one(None, O_DELIVERY, [first, "prov-z", "delivered"], **W) is False   # relato tardio de quem foi apagado não derruba o trabalhador
    assert status(db, first)[0] == "sent"


# ───────────────────────── módulos, direitos e suspensão ─────────────────────────

def _gated(db, a, module, attempt):
    """`attempt()` cria algo novo pela equipe; precisa ser recusado enquanto o módulo estiver indisponível por qualquer motivo."""
    def blocked():
        with pytest.raises(psycopg.Error) as err:
            attempt()
        assert err.value.sqlstate == "42501", err.value
    state = lambda: (db.admin("select count(*) from public.document_links where tenant_id = %s", [a["tenant"]])[0][0],
                     db.admin("select count(*) from public.bookings where tenant_id = %s", [a["tenant"]])[0][0],
                     db.admin("select count(*) from public.order_requests where tenant_id = %s", [a["tenant"]])[0][0])
    before = state()
    # 1) suspenso pela plataforma: bloqueia o novo e não destrói nada
    rollout(db, module, "general", suspended=True)
    blocked()
    assert state() == before
    rollout(db, module, "general")
    # 2) direito vencido
    db.platform("select public.platform_set_entitlement(%s, %s, now() - interval '1 minute', 'motivo de teste')", [a["tenant"], module])
    blocked()
    assert state() == before
    db.platform("select public.platform_set_entitlement(%s, %s, null, 'motivo de teste')", [a["tenant"], module])
    # 3) módulo regredido para `designed` (não liberado): some para a empresa, dados ficam
    lifecycle(db, module, "designed")
    blocked()
    assert state() == before
    for step in ("implemented", "tested", "security_reviewed", "homologated", "released"):
        lifecycle(db, module, step)
    rollout(db, module, "general")
    # 4) a empresa desliga o módulo
    toggle(db, a, module, False)
    blocked()
    assert state() == before
    toggle(db, a, module, True)
    # de volta ao normal, a criação funciona de novo
    attempt()
    assert state() != before


def test_booking_links_follow_the_scheduling_module_entitlement_suspension_and_lifecycle(db, a, ag):
    item, res = ag
    bid = book(db, a, item, res[0], local(db, a, 3, 10))
    _gated(db, a, "scheduling", lambda: blink(db, a, bid))


def test_order_requests_follow_the_service_module_entitlement_suspension_and_lifecycle(db, a):
    o = order(db, a, "in_progress")
    _gated(db, a, "service", lambda: req(db, a, o))


def test_without_the_entitlement_the_module_cannot_even_be_switched_on(db, a):
    """Sem direito: bloqueado. O módulo liberado mas sem direito não liga (23514), e o que não está liberado nem aparece."""
    o = order(db, a, "in_progress")
    db.platform("select public.platform_set_entitlement(%s, 'service', now() - interval '1 minute', 'motivo de teste')", [a["tenant"]])
    toggle(db, a, "service", False)
    db.fails("23514", a["owner"], "select public.set_tenant_module(%s, 'service', true)", [a["tenant"]])
    with pytest.raises(psycopg.Error) as err:
        req(db, a, o)
    assert err.value.sqlstate == "42501"
