"""Compras: exceções do ciclo (recebimento divergente, fornecedor substituto, pagamento parcial, repetição,
falha no meio, simultaneidade e permissão por etapa). O caminho feliz fica em test_purchasing.py."""
import json
import threading

import psycopg
import pytest

from test_purchasing import TODAY, key, on_hand, order, price, receive, supplier


def rules(db, a):
    return db.admin("select avg_cost_cents, last_cost_cents from public.stock_rules where stock_item_id = %s", [a["stock"]])[0]


def sent(db, a, o):
    db.run(a["owner"], "select public.send_purchase_order(%s,%s,%s)", [a["tenant"], a["unit"], o])
    return o


RECEIVE = "select public.receive_purchase_order(%s,%s,%s,%s::jsonb,%s,%s,%s,%s,null)"


def test_receiving_less_and_at_another_price_moves_stock_and_cost_by_what_arrived(db, a):
    sup = supplier(db, a)
    o = sent(db, a, order(db, a, sup, qty=10, cost=1000))
    base = on_hand(db, a)
    r = receive(db, a, o, 3, cost=1400)  # chegaram 3 de 10, a R$ 14,00 em vez de R$ 10,00
    assert r["order_status"] == "partial" and r["goods_cents"] == 4200 and on_hand(db, a) == base + 3
    avg, last = rules(db, a)
    assert last == 1400 and 0 < avg <= 1400
    pending = db.admin("select sum(o.qty - o.received_qty) from public.purchase_order_items o where o.order_id = %s", [o])[0][0]
    assert float(pending) == 7  # o saldo do pedido continua aberto na quantidade pedida, não no preço novo
    r2 = receive(db, a, o, 7)
    assert r2["order_status"] == "received" and on_hand(db, a) == base + 10


def test_a_receipt_that_fails_in_its_second_line_leaves_nothing_behind(db, a):
    sup = supplier(db, a)
    o = sent(db, a, order(db, a, sup, qty=10))
    oi = str(db.admin("select id from public.purchase_order_items where order_id = %s", [o])[0][0])
    items = [{"order_item": oi, "qty": "2"}, {"order_item": "00000000-0000-0000-0000-000000000000", "qty": "1"}]
    base = on_hand(db, a)
    db.fails("22023", a["owner"], RECEIVE, [a["tenant"], a["unit"], o, json.dumps(items), TODAY, None, None, key()])
    assert on_hand(db, a) == base
    assert db.admin("select count(*) from public.purchase_receipts where order_id = %s", [o])[0][0] == 0
    assert float(db.admin("select received_qty from public.purchase_order_items where id = %s", [oi])[0][0]) == 0


def test_the_same_receipt_key_is_one_effect_in_sequence_and_at_once(db, a):
    sup = supplier(db, a)
    o = sent(db, a, order(db, a, sup, qty=10))
    base, k = on_hand(db, a), key()
    first = receive(db, a, o, 4, k=k)
    again = receive(db, a, o, 4, k=k)
    assert again["replayed"] is True and again["receipt"] == first["receipt"] and on_hand(db, a) == base + 4
    k2, results, barrier = key(), [], threading.Barrier(3)

    def go():
        barrier.wait()
        try:
            results.append(receive(db, a, o, 2, k=k2)["replayed"])
        except psycopg.Error as err:
            results.append(err.sqlstate)

    threads = [threading.Thread(target=go) for _ in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert results.count(False) == 1 and results.count(True) == 2, results
    assert on_hand(db, a) == base + 6
    db.fails("22023", a["owner"], RECEIVE, [a["tenant"], a["unit"], order(db, a, sup, qty=1), json.dumps([{"order_item": "x", "qty": "1"}]), TODAY, None, None, k])


def test_a_substitute_supplier_replaces_a_cancelled_order_without_double_counting_the_need(db, a):
    first, second = supplier(db, a, "Principal"), supplier(db, a, "Substituto")
    o1 = sent(db, a, order(db, a, first, qty=20, cost=900))
    assert db.one(a["owner"], "select public.close_purchase_order(%s,%s,%s,'fornecedor sem estoque')", [a["tenant"], a["unit"], o1]) == "cancelled"
    needs = lambda: next(n for n in db.one(a["owner"], "select public.purchase_needs(%s,%s,30)", [a["tenant"], a["unit"]]) if n["stock_item_id"] == a["stock"])
    open_before = float(needs().get("on_order") or 0)
    assert open_before == 0  # o pedido cancelado não conta como "a caminho"
    o2 = sent(db, a, order(db, a, second, qty=20, cost=950))
    assert float(needs().get("on_order") or 0) == 20
    receive(db, a, o2, 20)
    assert db.admin("select status from public.purchase_orders where id = %s", [o1])[0][0] == "cancelled"
    db.fails("23514", a["owner"], RECEIVE, [a["tenant"], a["unit"], o1, json.dumps([{"order_item": "00000000-0000-0000-0000-000000000001", "qty": "1"}]), TODAY, None, None, key()])


def test_partial_payments_reversal_and_overpayment_keep_one_consistent_balance(db, a):
    sup = supplier(db, a)
    o = sent(db, a, order(db, a, sup, qty=10, cost=1000))
    rec = receive(db, a, o, 10, invoice="NF9", total=10000)
    pid = db.one(a["owner"], "select public.bill_purchase_receipt(%s,%s,%s,1,null)", [a["tenant"], a["unit"], rec["receipt"]])["payables"][0]
    pay = lambda amount, k=None: db.one(a["owner"], "select public.pay_payable(%s,%s,%s,%s,'pix',%s,%s,null)", [a["tenant"], a["unit"], pid, amount, TODAY, k or key()])
    p1 = pay(3000)
    assert p1["status"] == "partial" and p1["paid_cents"] == 3000
    db.fails("23514", a["owner"], "select public.pay_payable(%s,%s,%s,7001,'pix',%s,%s,null)", [a["tenant"], a["unit"], pid, TODAY, key()])
    p2 = pay(7000)
    assert p2["status"] == "paid"
    db.fails("23514", a["owner"], "select public.pay_payable(%s,%s,%s,1,'pix',%s,%s,null)", [a["tenant"], a["unit"], pid, TODAY, key()])
    db.fails("23514", a["owner"], "select public.cancel_payable(%s,%s,%s,'engano do lançamento')", [a["tenant"], a["unit"], pid])
    rev = db.one(a["owner"], "select public.reverse_payable_payment(%s,%s,%s,%s,'valor errado')", [a["tenant"], a["unit"], p2["payment"], key()])
    assert rev["status"] == "partial" and rev["paid_cents"] == 3000
    integ = db.one(a["owner"], "select public.payables_integrity(%s,%s)", [a["tenant"], a["unit"]])
    assert integ == {"balance_mismatches": 0, "ledger_mismatches": 0, "stock_mismatches": 0}
    out = db.admin("select coalesce(sum(case direction when 'out' then amount_cents else -amount_cents end),0) from public.ledger_entries where source_type like 'payable_%%'")[0][0]
    assert out == 3000


def test_two_people_billing_the_same_receipt_create_one_set_of_payables(db, a):
    sup = supplier(db, a)
    o = sent(db, a, order(db, a, sup, qty=10, cost=1000))
    rec = receive(db, a, o, 10, invoice="NF7", total=10000)
    results, barrier = [], threading.Barrier(3)

    def go():
        barrier.wait()
        try:
            results.append(len(db.one(a["owner"], "select public.bill_purchase_receipt(%s,%s,%s,2,null)", [a["tenant"], a["unit"], rec["receipt"]])["payables"]))
        except psycopg.Error as err:
            results.append(err.sqlstate)

    threads = [threading.Thread(target=go) for _ in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert results.count(2) == 1 and results.count("23514") == 2, results
    assert db.admin("select count(*), coalesce(sum(total_cents),0) from public.payables where receipt_id = %s", [rec["receipt"]])[0] == (2, 10000)


def test_cancelling_a_billed_receipt_payables_allows_billing_again_without_double_debt(db, a):
    sup = supplier(db, a)
    o = sent(db, a, order(db, a, sup, qty=10, cost=1000))
    rec = receive(db, a, o, 10, invoice="NF8", total=10000)
    bill = lambda n: db.one(a["owner"], "select public.bill_purchase_receipt(%s,%s,%s,%s,null)", [a["tenant"], a["unit"], rec["receipt"], n])["payables"]
    first = bill(2)
    for pid in first:
        db.run(a["owner"], "select public.cancel_payable(%s,%s,%s,'parcelamento errado')", [a["tenant"], a["unit"], pid])
    second = bill(1)
    assert len(second) == 1
    live = db.admin("select count(*), sum(total_cents) from public.payables where receipt_id = %s and status <> 'cancelled'", [rec["receipt"]])[0]
    assert live == (1, 10000)


@pytest.mark.parametrize("perms,step,allowed", [
    (["stock.read", "stock.write"], "receive", True), (["stock.read", "stock.write"], "pay", False), (["stock.read", "stock.write"], "bill", False),
    (["stock.read", "finance.read", "finance.write"], "receive", False), (["stock.read", "finance.read", "finance.write"], "pay", True),
    (["stock.read", "finance.read", "finance.write"], "bill", True), (["stock.read"], "receive", False), (["finance.read"], "pay", False)])
def test_each_step_of_the_cycle_asks_for_its_own_permission(db, a, perms, step, allowed):
    sup = supplier(db, a)
    o = sent(db, a, order(db, a, sup, qty=10, cost=1000))
    rec = receive(db, a, o, 5, invoice="NF5", total=5000)
    pid = db.one(a["owner"], "select public.bill_purchase_receipt(%s,%s,%s,1,null)", [a["tenant"], a["unit"], rec["receipt"]])["payables"][0] if step == "pay" else None
    rec2 = receive(db, a, o, 5, invoice="NF6", total=5000) if step == "bill" else None
    user, _, _ = db.member(a["tenant"], a["owner"], 700 + len(perms) * 10 + hash(step) % 7, perms, a["unit"])
    oi = str(db.admin("select id from public.purchase_order_items where order_id = %s", [o])[0][0])
    calls = {
        "receive": ("select public.receive_purchase_order(%s,%s,%s,%s::jsonb,%s,null,null,%s,null)", [a["tenant"], a["unit"], o, json.dumps([{"order_item": oi, "qty": "1"}]), TODAY, key()]),
        "pay": ("select public.pay_payable(%s,%s,%s,100,'pix',%s,%s,null)", [a["tenant"], a["unit"], pid, TODAY, key()]),
        "bill": ("select public.bill_purchase_receipt(%s,%s,%s,1,null)", [a["tenant"], a["unit"], rec2["receipt"] if rec2 else None]),
    }
    sql, args = calls[step]
    if allowed:
        db.run(user, sql, args)
    else:
        db.fails("42501", user, sql, args)
