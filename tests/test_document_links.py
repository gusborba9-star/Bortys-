"""Central de Links e Documentos: contrato comum, poder por tipo, cobrança por link, acompanhamento da ordem."""
import pytest

from test_closing import UNAVAILABLE, j, key
from test_custom_fields import order
from test_payments_a2 import CLAIM, CREATED, W, account, ingest, process
from test_receivables import open_manual

CREATE = "select public.create_document_link(%s, %s, %s, %s, %s, %s)::text"
LIST = "select public.document_links_list(%s, %s, %s, %s)::text"
TIMELINE = "select public.document_link_timeline(%s, %s, %s)::text"
SHARE = "select public.mark_document_link_shared(%s, %s, %s, %s)"
REVOKE = "select public.revoke_document_link(%s, %s, %s, %s)"
OVERVIEW = "select public.links_overview(%s, %s, %s)::text"
VIEW = "select public.link_view(%s)::text"
PAY = "select public.link_pay(%s, %s)::text"
MSG = "select public.link_message(%s, %s, %s)::text"
RECEIVE = "select public.receive_receivable(%s, %s, %s, %s, 'pix', %s::date, %s, null)"


def make(db, a, kind, subject, days=None, amount=None, who=None):
    return j(db.one(who or a["owner"], CREATE, [a["tenant"], a["unit"], kind, subject, days, amount]))


def see(db, token):
    return j(db.one(None, VIEW, [token], role="anon"))


def pay(db, token, k=None):
    return j(db.one(None, PAY, [token, k or key()], role="anon"))


def message(db, token, text, k=None):
    return j(db.one(None, MSG, [token, text, k or key()], role="anon"))


def expire(db, link_id):
    db.admin("alter table public.document_links disable trigger user")
    db.admin("update public.document_links set expires_at = now() - interval '1 second' where id = %s", [link_id])
    db.admin("alter table public.document_links enable trigger user")


def attempts(db, rec):
    return db.admin("select id::text, method, amount_cents, status from public.payment_attempts "
                    "where receivable_id = %s order by created_at", [rec])


def receive(db, a, rec, cents):
    today = db.admin("select app.tenant_today(%s)", [a["tenant"]])[0][0]
    db.run(a["owner"], RECEIVE, [a["tenant"], a["unit"], rec, cents, today, key()])


def test_a_charge_link_shows_only_the_receivable_and_never_pays_by_itself(db, a):
    rec = open_manual(db, a, 5000)
    lk = make(db, a, "charge_payment", rec)
    assert len(lk["token"]) == 64
    assert db.admin("select count(*) from public.document_links where token_hash = %s", [lk["token"]])[0][0] == 0
    v = see(db, lk["token"])
    assert (v["kind"], v["balance_cents"], v["pay_cents"], v["partial"], v["provider"], v["attempt"]) == \
        ("charge_payment", 5000, 5000, False, "missing", None)
    assert not set(v) & {"tenant_id", "unit_id", "customer", "cost", "margin"}
    assert pay(db, lk["token"]) == {"ok": False, "error": "no_provider"}
    assert attempts(db, rec) == []
    assert db.admin("select status, paid_cents from public.receivables where id = %s", [rec]) == [("open", 0)]


def test_partial_link_charges_the_fixed_amount_and_only_a_signed_event_pays(db, a):
    rec = open_manual(db, a, 5000)
    acc = account(db, a)
    lk = make(db, a, "charge_payment", rec, amount=2000)
    v = see(db, lk["token"])
    assert (v["pay_cents"], v["partial"]) == (2000, True)
    k = key()
    assert pay(db, lk["token"], k)["state"] == "requested"
    assert pay(db, lk["token"], k)["state"] == "already_requested"
    (att, method, cents, st), = attempts(db, rec)
    assert (method, cents, st) == ("link", 2000, "created")
    got = db.run(None, CLAIM, [10, 60], **W)
    tok = [r[-1] for r in got if str(r[0]) == att][0]
    assert db.one(None, CREATED, [att, tok, "sim_l1", None], **W) is True
    assert db.admin("select status, paid_cents from public.receivables where id = %s", [rec]) == [("open", 0)]
    ingest(db, acc, "e_forged", "payment.confirmed", {"attempt": "sim_l1", "amount_cents": 2000}, ok=False)
    process(db)
    assert db.admin("select paid_cents from public.receivables where id = %s", [rec]) == [(0,)]
    ingest(db, acc, "e_ok", "payment.confirmed", {"attempt": "sim_l1", "amount_cents": 2000, "fee_cents": 50})
    assert process(db)["applied"] == 1
    ingest(db, acc, "e_ok", "payment.confirmed", {"attempt": "sim_l1", "amount_cents": 2000, "fee_cents": 50})
    process(db)
    assert db.admin("select status, paid_cents from public.receivables where id = %s", [rec]) == [("partial", 2000)]
    rest = make(db, a, "charge_payment", rec)
    v = see(db, rest["token"])
    assert (v["balance_cents"], v["pay_cents"], v["partial"]) == (3000, 3000, False)
    assert pay(db, rest["token"])["state"] == "requested"
    assert [r[2] for r in attempts(db, rec)][-1] == 3000


def test_an_amount_above_the_balance_is_refused_and_a_stale_partial_is_clamped(db, a):
    rec = open_manual(db, a, 5000)
    with pytest.raises(Exception, match="exceeds the balance"):
        make(db, a, "charge_payment", rec, amount=5001)
    for bad in (0, -5):
        with pytest.raises(Exception):
            make(db, a, "charge_payment", rec, amount=bad)
    lk = make(db, a, "charge_payment", rec, amount=4000)
    receive(db, a, rec, 3000)
    account(db, a)
    assert see(db, lk["token"])["pay_cents"] == 2000
    pay(db, lk["token"])
    assert [r[2] for r in attempts(db, rec)] == [2000]


def test_a_view_link_never_pays_and_a_pay_link_never_takes_messages(db, a):
    rec = open_manual(db, a, 3000)
    account(db, a)
    ord_ = make(db, a, "order_tracking", order(db, a))
    assert pay(db, ord_["token"]) == UNAVAILABLE
    assert attempts(db, rec) == []
    chg = make(db, a, "charge_payment", rec)
    assert message(db, chg["token"], "olá, tudo bem") == UNAVAILABLE
    assert see(db, chg["token"])["kind"] == "charge_payment" and see(db, ord_["token"])["kind"] == "order_tracking"
    with pytest.raises(Exception):
        db.admin("update public.document_links set power = 'pay' where id = %s", [ord_["link_id"]])
    with pytest.raises(Exception):
        db.admin("insert into public.document_links (tenant_id, unit_id, kind, power, subject_type, subject_id, token_hash, expires_at) "
                 "select tenant_id, unit_id, 'order_tracking', 'pay', 'receivable', subject_id, repeat('b', 64), now() + interval '1 day' "
                 "from public.document_links limit 1")


def test_invalid_expired_revoked_and_unknown_links_answer_the_same(db, a):
    rec = open_manual(db, a, 3000)
    lk = make(db, a, "charge_payment", rec)
    gone = make(db, a, "charge_payment", rec)
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], gone["link_id"], "enviado ao cliente errado"])
    old = make(db, a, "charge_payment", rec)
    expire(db, old["link_id"])
    for t in (gone["token"], old["token"], "0" * 64, "xyz", ""):
        assert see(db, t) == UNAVAILABLE
    assert pay(db, gone["token"]) == UNAVAILABLE
    rows = {r["id"]: r for r in j(db.one(a["owner"], LIST, [a["tenant"], a["unit"], "charge_payment", rec]))}
    assert rows[gone["link_id"]]["state"] == "revoked" and rows[gone["link_id"]]["blocked_count"] >= 1
    assert rows[old["link_id"]]["state"] == "expired" and rows[lk["link_id"]]["state"] == "active"
    kinds = [e["kind"] for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], gone["link_id"]]))]
    assert kinds == ["link_created", "link_revoked", "link_unavailable"]


def test_company_isolation_and_permissions(db, a, b):
    rec = open_manual(db, a, 3000)
    ord_ = order(db, a)
    lk = make(db, a, "charge_payment", rec)
    ol = make(db, a, "order_tracking", ord_)
    for fn, args in ((CREATE, [a["tenant"], a["unit"], "charge_payment", rec, None, None]),
                     (LIST, [a["tenant"], a["unit"], None, None]),
                     (REVOKE, [a["tenant"], a["unit"], lk["link_id"], "tentativa indevida"]),
                     (TIMELINE, [a["tenant"], a["unit"], lk["link_id"]]),
                     (OVERVIEW, [a["tenant"], a["unit"], 50]),
                     (SHARE, [a["tenant"], a["unit"], lk["link_id"], "copy"])):
        with pytest.raises(Exception):
            db.one(b["owner"], fn, args)
    with pytest.raises(Exception, match="unknown receivable"):
        db.one(b["owner"], CREATE, [b["tenant"], b["unit"], "charge_payment", rec, None, None])
    with pytest.raises(Exception, match="unknown or cancelled work order"):
        db.one(b["owner"], CREATE, [b["tenant"], b["unit"], "order_tracking", ord_, None, None])
    for fn, args in ((CREATE, [a["tenant"], a["unit"], "charge_payment", rec, None, None]),
                     (LIST, [a["tenant"], a["unit"], None, None]), (OVERVIEW, [a["tenant"], a["unit"], 5])):
        with pytest.raises(Exception):
            db.one(None, fn, args, role="anon")
    raw = db.one(a["owner"], LIST, [a["tenant"], a["unit"], None, None])
    assert lk["token"] not in raw and "token" not in raw
    assert {r["kind"] for r in j(raw)} == {"charge_payment", "order_tracking"}
    assert ol["link_id"] in raw


def test_expiry_revocation_share_and_the_unified_overview(db, a):
    rec = open_manual(db, a, 3000)
    lk = make(db, a, "charge_payment", rec, days=3)
    for d in (0, 91):
        with pytest.raises(Exception, match="invalid link"):
            make(db, a, "charge_payment", rec, days=d)
    for how in ("whatsapp_link", "email_link", "sms_link", "copy"):
        db.run(a["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], how])
    with pytest.raises(Exception, match="invalid sharing method"):
        db.run(a["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], "enviado"])
    row = [r for r in j(db.one(a["owner"], LIST, [a["tenant"], a["unit"], None, rec])) if r["id"] == lk["link_id"]][0]
    assert (row["shares"], row["last_shared_how"]) == (4, "copy")
    ev = j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], lk["link_id"]]))
    assert all(e["data"].get("declared") for e in ev if e["kind"] == "link_shared")
    assert [r["kind"] for r in j(db.one(a["owner"], OVERVIEW, [a["tenant"], a["unit"], 50]))].count("charge_payment") >= 1
    with pytest.raises(Exception):
        db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], lk["link_id"], "x"])
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], lk["link_id"], "cobrança refeita"])
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], lk["link_id"], "cobrança refeita"])
    assert see(db, lk["token"]) == UNAVAILABLE
    with pytest.raises(Exception, match="unknown or closed link"):
        db.run(a["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], "copy"])
    with pytest.raises(Exception):
        db.admin("delete from public.document_link_events")
    with pytest.raises(Exception):
        db.admin("update public.document_links set expires_at = now() + interval '1000 days' where id = %s", [lk["link_id"]])
    with pytest.raises(Exception):
        db.admin("truncate public.document_links cascade")


def test_a_closed_receivable_cannot_get_a_link_and_a_paid_one_stops_charging(db, a):
    rec = open_manual(db, a, 3000)
    lk = make(db, a, "charge_payment", rec)
    receive(db, a, rec, 3000)
    account(db, a)
    v = see(db, lk["token"])
    assert (v["state"], v["pay_cents"]) == ("paid", 0)
    assert pay(db, lk["token"]) == {"ok": False, "error": "paid"}
    with pytest.raises(Exception, match="receivable is closed"):
        make(db, a, "charge_payment", rec)
    assert attempts(db, rec) == []


def test_limit_of_active_links_per_subject(db, a):
    rec = open_manual(db, a, 3000)
    for _ in range(5):
        make(db, a, "charge_payment", rec)
    with pytest.raises(Exception, match="too many active links"):
        make(db, a, "charge_payment", rec)


def test_order_tracking_shows_progress_and_nothing_internal(db, a):
    o = order(db, a)
    lk = make(db, a, "order_tracking", o)
    v = see(db, lk["token"])
    assert v["ok"] and v["kind"] == "order_tracking" and v["status"] == "open"
    assert set(v) <= {"ok", "kind", "company", "expires_at", "status", "created_at", "hired", "lines", "schedule", "finance", "messages", "timeline", "requests", "documents"}
    db.run(a["owner"], "update public.work_orders set status = 'in_progress' where id = %s", [o])
    assert see(db, lk["token"])["status"] == "in_progress"
    k = key()
    assert message(db, lk["token"], "posso trocar o horário?", k) == {"ok": True, "state": "sent"}
    assert message(db, lk["token"], "posso trocar o horário?", k)["state"] == "already_sent"
    for bad in ("", "oi", "x" * 501, "a\x01bcd"):
        assert message(db, lk["token"], bad) == {"ok": False, "error": "invalid"}
    assert see(db, lk["token"])["messages"] == 1
    assert db.admin("select status from public.work_orders where id = %s", [o]) == [("in_progress",)]
    assert j(db.one(a["owner"], LIST, [a["tenant"], a["unit"], "order_tracking", o]))[0]["messages"] == 1
    db.run(a["owner"], "update public.work_orders set status = 'cancelled' where id = %s", [o])
    with pytest.raises(Exception):
        make(db, a, "order_tracking", o)


def test_order_tracking_never_crosses_companies(db, a, b):
    mine, theirs = order(db, a), order(db, b)
    lk = make(db, a, "order_tracking", mine)
    other = make(db, b, "order_tracking", theirs)
    assert see(db, lk["token"])["ok"] and see(db, other["token"])["ok"]
    with pytest.raises(Exception):
        db.one(a["owner"], CREATE, [a["tenant"], a["unit"], "order_tracking", theirs, None, None])


def test_a_feature_switch_hides_every_link_of_the_kind(db, a):
    rec = open_manual(db, a, 3000)
    lk = make(db, a, "charge_payment", rec)
    db.admin("insert into public.tenant_features (tenant_id, feature_key, granted, reason) "
             "values (%s, 'finance.charge_link', false, 'teste de recurso')", [a["tenant"]])
    assert see(db, lk["token"]) == UNAVAILABLE
    with pytest.raises(Exception, match="not available"):
        make(db, a, "charge_payment", rec)


def test_a_blocked_account_or_unit_hides_the_links_without_saying_why(db, a):
    rec = open_manual(db, a, 3000)
    lk = make(db, a, "charge_payment", rec)
    ord_ = make(db, a, "order_tracking", order(db, a))
    assert see(db, lk["token"])["ok"] and see(db, ord_["token"])["ok"]
    db.admin("alter table public.units disable trigger user")
    db.admin("update public.units set account_blocked = true where tenant_id = %s", [a["tenant"]])
    db.admin("alter table public.units enable trigger user")
    assert see(db, lk["token"]) == UNAVAILABLE and see(db, ord_["token"]) == UNAVAILABLE
    assert pay(db, lk["token"]) == UNAVAILABLE
    assert message(db, ord_["token"], "alguém aí?") == UNAVAILABLE
    db.admin("alter table public.units disable trigger user")
    db.admin("update public.units set account_blocked = false where tenant_id = %s", [a["tenant"]])
    db.admin("alter table public.units enable trigger user")
    assert see(db, lk["token"])["ok"]


def test_the_message_limit_per_link_is_ten(db, a):
    ord_ = make(db, a, "order_tracking", order(db, a))
    for i in range(10):
        assert message(db, ord_["token"], f"recado número {i}")["ok"] is True
    assert message(db, ord_["token"], "recado onze") == {"ok": False, "error": "limit"}
    assert see(db, ord_["token"])["messages"] == 10


def test_the_rate_limit_per_link_stops_a_flood_of_attempts(db, a):
    ord_ = make(db, a, "order_tracking", order(db, a))
    sent = 0
    with pytest.raises(Exception, match="rate|limit|too many|53400|exceeded"):
        for i in range(80):
            message(db, ord_["token"], f"tentativa {i}")
            sent += 1
    assert 15 <= sent < 80


CHECKOUT = "select public.worker_payments_checkout(%s, %s, %s)"
CANCEL = "select public.cancel_receivable(%s, %s, %s, %s)"


def test_a_cancelled_charge_stops_answering(db, a):
    rec = open_manual(db, a, 3000)
    lk = make(db, a, "charge_payment", rec)
    assert see(db, lk["token"])["ok"]
    db.run(a["owner"], CANCEL, [a["tenant"], a["unit"], rec, "cobrança lançada por engano"])
    assert see(db, lk["token"]) == UNAVAILABLE
    account(db, a)
    assert pay(db, lk["token"]) == UNAVAILABLE or pay(db, lk["token"]) == {"ok": False, "error": "no_deposit"}
    assert attempts(db, rec) == []


def test_the_payment_address_appears_only_after_the_provider_created_the_charge(db, a):
    rec = open_manual(db, a, 3000)
    account(db, a)
    lk = make(db, a, "charge_payment", rec)
    assert pay(db, lk["token"])["state"] == "requested"
    (att, *_), = attempts(db, rec)
    tok = [r[-1] for r in db.run(None, CLAIM, [10, 60], **W) if str(r[0]) == att][0]
    assert db.one(None, CHECKOUT, [att, tok, "https://pagamento.simulado.invalid/z"], **W) is True
    v = see(db, lk["token"])
    assert v["attempt"]["live"] is True and v["attempt"]["checkout_url"] is None
    assert db.one(None, CREATED, [att, tok, "sim_z1", None], **W) is True
    assert see(db, lk["token"])["attempt"]["checkout_url"] == "https://pagamento.simulado.invalid/z"


def test_rate_limits_per_link_on_payment_and_reading(db, a):
    rec = open_manual(db, a, 3000)
    account(db, a)
    lk = make(db, a, "charge_payment", rec)
    with pytest.raises(Exception, match="rate|limit|too many|53400|exceeded"):
        for _ in range(60):
            pay(db, lk["token"])
    other = make(db, a, "charge_payment", rec)
    with pytest.raises(Exception, match="rate|limit|too many|53400|exceeded"):
        for _ in range(400):
            see(db, other["token"])


def test_the_message_count_of_one_link_never_includes_another_links_messages(db, a):
    o1, o2 = order(db, a), order(db, a)
    first, second = make(db, a, "order_tracking", o1), make(db, a, "order_tracking", o2)
    assert message(db, first["token"], "recado para a primeira")["ok"]
    assert see(db, first["token"])["messages"] == 1
    assert see(db, second["token"])["messages"] == 0


def test_each_kind_follows_its_own_permission_in_lists_overview_create_and_revoke(db, a):
    rec = open_manual(db, a, 3000)
    ord_ = order(db, a)
    charge = make(db, a, "charge_payment", rec)
    track = make(db, a, "order_tracking", ord_)
    money, _, _ = db.member(a["tenant"], a["owner"], 821, ["finance.read"])
    orders, _, _ = db.member(a["tenant"], a["owner"], 822, ["workorders.read"])
    writer, _, _ = db.member(a["tenant"], a["owner"], 823, ["finance.read", "finance.write"])
    nobody, _, _ = db.member(a["tenant"], a["owner"], 824, ["customers.read"])

    def kinds(user):
        return {r["kind"] for r in j(db.one(user, OVERVIEW, [a["tenant"], a["unit"], 50]))}

    assert kinds(money) == {"charge_payment"}
    assert kinds(orders) == {"order_tracking"}
    assert kinds(a["owner"]) >= {"charge_payment", "order_tracking"}
    with pytest.raises(Exception):
        db.one(nobody, OVERVIEW, [a["tenant"], a["unit"], 50])
    # a lista por tipo: quem não lê o tipo pedido é recusado; sem filtro vê só o que lê
    assert {r["kind"] for r in j(db.one(money, LIST, [a["tenant"], a["unit"], None, None]))} == {"charge_payment"}
    with pytest.raises(Exception):
        db.one(money, LIST, [a["tenant"], a["unit"], "order_tracking", None])
    with pytest.raises(Exception):
        db.one(money, TIMELINE, [a["tenant"], a["unit"], track["link_id"]])
    # só ler não cria, não compartilha, não revoga
    with pytest.raises(Exception):
        db.one(money, CREATE, [a["tenant"], a["unit"], "charge_payment", rec, None, None])
    with pytest.raises(Exception):
        db.run(money, SHARE, [a["tenant"], a["unit"], charge["link_id"], "copy"])
    with pytest.raises(Exception):
        db.run(money, REVOKE, [a["tenant"], a["unit"], charge["link_id"], "motivo qualquer"])
    # escrever num tipo não dá poder sobre o outro
    assert j(db.one(writer, CREATE, [a["tenant"], a["unit"], "charge_payment", rec, None, None]))["kind"] == "charge_payment"
    with pytest.raises(Exception):
        db.one(writer, CREATE, [a["tenant"], a["unit"], "order_tracking", ord_, None, None])
    with pytest.raises(Exception):
        db.run(writer, REVOKE, [a["tenant"], a["unit"], track["link_id"], "motivo qualquer"])
    db.run(writer, REVOKE, [a["tenant"], a["unit"], charge["link_id"], "motivo qualquer"])


def test_the_overview_and_lists_show_only_the_asked_unit(db, a):
    rec = open_manual(db, a, 3000)
    mine = make(db, a, "charge_payment", rec)
    listed = j(db.one(a["owner"], OVERVIEW, [a["tenant"], a["unit"], 50]))
    assert mine["link_id"] in {r["id"] for r in listed}
    # a outra unidade da mesma empresa não vê o link da primeira, nem lista, nem histórico, nem revoga
    other = j(db.one(a["owner"], OVERVIEW, [a["tenant"], a["unit2"], 50]))
    assert mine["link_id"] not in {r["id"] for r in other}
    assert j(db.one(a["owner"], LIST, [a["tenant"], a["unit2"], None, None])) == []
    with pytest.raises(Exception):
        db.one(a["owner"], TIMELINE, [a["tenant"], a["unit2"], mine["link_id"]])
    with pytest.raises(Exception):
        db.run(a["owner"], REVOKE, [a["tenant"], a["unit2"], mine["link_id"], "unidade errada"])
    with pytest.raises(Exception, match="unknown receivable"):
        db.one(a["owner"], CREATE, [a["tenant"], a["unit2"], "charge_payment", rec, None, None])


def test_the_table_itself_refuses_a_kind_with_the_wrong_power_or_subject(db, a):
    """Camada única do vínculo tipo↔poder↔assunto: nem quem escreve direto no banco monta um link misto."""
    rec = open_manual(db, a, 5000)
    lk = make(db, a, "charge_payment", rec)
    db.admin("alter table public.document_links disable trigger user")
    try:
        db.admin_fails("23514", "update public.document_links set power = 'view' where id = %s", [lk["link_id"]])
        db.admin_fails("23514", "update public.document_links set kind = 'order_tracking' where id = %s", [lk["link_id"]])
    finally:
        db.admin("alter table public.document_links enable trigger user")
