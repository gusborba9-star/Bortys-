"""Compras e contas a pagar (A5): necessidade, cotação, alçada, recebimento→estoque, pagar, caixa, concorrência."""
import datetime
import json
import secrets
import threading
import zoneinfo

import psycopg
import pytest

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date()


def key():
    return secrets.token_urlsafe(16)


def supplier(db, a, name="Fornecedor X", terms=30, lead=5, user=None):
    return str(db.one(user or a["owner"], "select public.upsert_supplier(%s,%s,null,%s,null,null,%s,%s,true)",
                      [a["tenant"], a["unit"], name, terms, lead]))


def price(db, a, sup, cost, item=None, min_qty=1, lead=None):
    db.run(a["owner"], "select public.set_supplier_price(%s,%s,%s,%s,%s,%s,%s)",
           [a["tenant"], a["unit"], sup, item or a["stock"], cost, min_qty, lead])


def order(db, a, sup, qty=10, cost=1000, user=None, item=None):
    items = json.dumps([{"stock_item": item or a["stock"], "qty": str(qty), "unit_cost_cents": str(cost)}])
    return str(db.one(user or a["owner"], "select public.create_purchase_order(%s,%s,%s,%s::jsonb,null,%s)",
                      [a["tenant"], a["unit"], sup, items, key()]))


def receive(db, a, o, qty, k=None, cost=None, invoice=None, total=None, user=None):
    oi = db.admin("select id from public.purchase_order_items where order_id = %s", [o])[0][0]
    item = {"order_item": str(oi), "qty": str(qty)}
    if cost:
        item["unit_cost_cents"] = str(cost)
    return db.one(user or a["owner"], "select public.receive_purchase_order(%s,%s,%s,%s::jsonb,%s,%s,%s,%s,null)",
                  [a["tenant"], a["unit"], o, json.dumps([item]), TODAY, invoice, total, k or key()])


def on_hand(db, a):
    return float(db.admin("select on_hand from public.stock_items where id = %s", [a["stock"]])[0][0])


def test_needs_from_real_consumption_and_open_orders(db, a):
    sup = supplier(db, a, lead=10)
    price(db, a, sup, 700, min_qty=3)
    # consumo de 3 nos últimos 60 dias; mínimo 4 e saldo 2 → precisa comprar
    db.run(a["owner"], "insert into public.stock_movements (tenant_id, unit_id, stock_item_id, delta, reason, source_type, source_id) "
           "values (%s,%s,%s,-3,'sale','t','c1')", [a["tenant"], a["unit"], a["stock"]])
    db.run(a["owner"], "select public.set_stock_rule(%s,%s,%s,4,null)", [a["tenant"], a["unit"], a["stock"]])
    needs = db.one(a["owner"], "select public.purchase_needs(%s,%s,30)", [a["tenant"], a["unit"]])
    n = next(x for x in needs if x["stock_item_id"] == a["stock"])
    assert n["status"] == "needs" and n["on_hand"] == 2 and n["best_cost_cents"] == 700 and n["lead_days"] == 10
    assert n["suggested_qty"] >= 6
    # o que já está pedido conta na posição: pedido cobrindo a necessidade tira o item da lista
    order(db, a, sup, qty=10, cost=700)
    needs = db.one(a["owner"], "select public.purchase_needs(%s,%s,30)", [a["tenant"], a["unit"]])
    assert next(x for x in needs if x["stock_item_id"] == a["stock"])["status"] != "needs"


def test_excess_stock_is_flagged(db, a):
    db.run(a["owner"], "insert into public.stock_movements (tenant_id, unit_id, stock_item_id, delta, reason, source_type, source_id) "
           "values (%s,%s,%s,60,'receipt','t','big'), (%s,%s,%s,-1,'sale','t','s1')",
           [a["tenant"], a["unit"], a["stock"]] * 2)
    needs = db.one(a["owner"], "select public.purchase_needs(%s,%s,30)", [a["tenant"], a["unit"]])
    n = next(x for x in needs if x["stock_item_id"] == a["stock"])
    assert n["status"] == "excess" and n["excess_cents"] is not None


def test_full_cycle_request_quote_award_receive_bill_pay_cash(db, a):
    s1, s2 = supplier(db, a, "Barato", lead=9), supplier(db, a, "Rápido", lead=2)
    req = str(db.one(a["owner"], "select public.create_purchase_request(%s,%s,%s::jsonb,'repor',%s)",
                     [a["tenant"], a["unit"], json.dumps([{"stock_item": a["stock"], "qty": "10"}]), key()]))
    ri = db.admin("select id from public.purchase_request_items where request_id = %s", [req])[0][0]
    for sup, cost, lead in [(s1, 800, 9), (s2, 950, 2)]:
        db.run(a["owner"], "select public.add_purchase_quote(%s,%s,%s,%s,%s,null,null,%s::jsonb)",
               [a["tenant"], a["unit"], req, sup, lead, json.dumps([{"request_item": str(ri), "unit_cost_cents": str(cost)}])])
    cmp = db.one(a["owner"], "select public.compare_purchase_quotes(%s,%s,%s)", [a["tenant"], a["unit"], req])
    assert cmp["best_combination_cents"] == 8000 and cmp["savings_vs_worst_cents"] == 1500 and cmp["all_covered"]
    res = db.one(a["owner"], "select public.award_purchase_request(%s,%s,%s,null,null)", [a["tenant"], a["unit"], req])
    assert len(res["orders"]) == 1
    o = res["orders"][0]
    assert db.admin("select status, total_cents from public.purchase_orders where id = %s", [o])[0] == ("approved", 8000)
    db.fails("23514", a["owner"], "select public.award_purchase_request(%s,%s,%s,null,null)", [a["tenant"], a["unit"], req])
    # recebimento parcial entra no estoque e fixa o custo médio
    r1 = receive(db, a, o, 4, invoice="NF1")
    assert r1["order_status"] == "partial" and r1["goods_cents"] == 3200 and on_hand(db, a) == 9
    avg = db.admin("select avg_cost_cents, last_cost_cents from public.stock_rules where stock_item_id = %s", [a["stock"]])[0]
    assert avg == (800 + 0, 800) or avg[1] == 800
    # não recebe acima do saldo do pedido
    db.fails("23514", a["owner"], "select public.receive_purchase_order(%s,%s,%s,%s::jsonb,%s,null,null,%s,null)",
             [a["tenant"], a["unit"], o, json.dumps([{"order_item": str(db.admin("select id from public.purchase_order_items where order_id=%s", [o])[0][0]), "qty": "7"}]), TODAY, key()])
    r2 = receive(db, a, o, 6, invoice="NF2", total=4900)  # nota com R$ 1,00 a mais que as mercadorias
    assert r2["order_status"] == "received" and r2["invoice_diff_cents"] == 100 and on_hand(db, a) == 15
    db.fails("23514", a["owner"], "select public.receive_purchase_order(%s,%s,%s,%s::jsonb,%s,null,null,%s,null)",
             [a["tenant"], a["unit"], o, json.dumps([{"order_item": "00000000-0000-0000-0000-000000000000", "qty": "1"}]), TODAY, key()])
    # contas a pagar: 2 parcelas do recebimento com nota
    billed = db.one(a["owner"], "select public.bill_purchase_receipt(%s,%s,%s,2,null)", [a["tenant"], a["unit"], r2["receipt"]])
    assert billed["total_cents"] == 4900 and len(billed["payables"]) == 2
    db.fails("23514", a["owner"], "select public.bill_purchase_receipt(%s,%s,%s,1,null)", [a["tenant"], a["unit"], r2["receipt"]])
    pid = billed["payables"][0]
    k = key()
    p = db.one(a["owner"], "select public.pay_payable(%s,%s,%s,2450,'pix',%s,%s,null)", [a["tenant"], a["unit"], pid, TODAY, k])
    assert p["status"] == "paid" and not p["replayed"]
    assert db.one(a["owner"], "select public.pay_payable(%s,%s,%s,2450,'pix',%s,%s,null)", [a["tenant"], a["unit"], pid, TODAY, k])["replayed"]
    db.fails("22023", a["owner"], "select public.pay_payable(%s,%s,%s,1,'pix',%s,%s,null)", [a["tenant"], a["unit"], pid, TODAY, k])
    db.fails("23514", a["owner"], "select public.pay_payable(%s,%s,%s,1,'pix',%s,%s,null)", [a["tenant"], a["unit"], pid, TODAY, key()])
    cash = db.one(a["owner"], "select public.cash_report(%s,%s,null,null)", [a["tenant"], a["unit"]])
    assert cash["paid_cents"] == 2450 and cash["net_cents"] == cash["received_cents"] - cash["reversed_cents"] - 2450
    assert cash["outflow_forecast"] == []  # a 2ª parcela vence além das 8 semanas previstas
    # estorno devolve o saldo e espelha o lançamento
    rev = db.one(a["owner"], "select public.reverse_payable_payment(%s,%s,%s,%s,null)", [a["tenant"], a["unit"], p["payment"], key()])
    assert rev["status"] == "open" and rev["paid_cents"] == 0
    assert db.admin("select direction, source_type from public.ledger_entries where source_type like 'payable_%%' order by created_at") \
        == [("out", "payable_payment"), ("in", "payable_reversal")]
    db.fails("23514", a["owner"], "select public.reverse_payable_payment(%s,%s,%s,%s,null)", [a["tenant"], a["unit"], p["payment"], key()])
    integ = db.one(a["owner"], "select public.payables_integrity(%s,%s)", [a["tenant"], a["unit"]])
    assert integ == {"balance_mismatches": 0, "ledger_mismatches": 0, "stock_mismatches": 0}
    ov = db.one(a["owner"], "select public.payables_overview(%s,%s,null,100)", [a["tenant"], a["unit"]])
    assert ov["summary"]["to_pay_cents"] == 4900 and len(ov["unbilled"]) == 1  # o 1º recebimento ainda sem conta a pagar
    cp = db.one(a["owner"], "select public.purchasing_overview(%s,%s)", [a["tenant"], a["unit"]])
    assert cp["savings_cents"] == 0 and len(cp["orders"]) == 1


def test_moving_average_cost_and_price_variance(db, a):
    sup = supplier(db, a)
    o1 = order(db, a, sup, qty=10, cost=1000)
    receive(db, a, o1, 10)          # saldo 5 + 10, custo médio parte de 1000 (sem custo anterior)
    o2 = order(db, a, sup, qty=15, cost=1000)
    r = receive(db, a, o2, 15, cost=1200)   # chegou mais caro que o pedido
    assert r["variance_cents"] == 3000
    avg = db.admin("select avg_cost_cents from public.stock_rules where stock_item_id = %s", [a["stock"]])[0][0]
    assert avg == round((15 * 1000 + 15 * 1200) / 30)


def test_approval_threshold_needs_a_second_person(db, a):
    sup = supplier(db, a)
    db.run(a["owner"], "select public.set_purchase_settings(%s,%s,5000)", [a["tenant"], a["unit"]])
    buyer, _, _ = db.member(a["tenant"], a["owner"], 301, ["stock.read", "stock.write", "finance.write", "finance.read"], a["unit"])
    o = order(db, a, sup, qty=10, cost=1000, user=buyer)   # 10.000 > 5.000
    assert db.admin("select status from public.purchase_orders where id = %s", [o])[0][0] == "pending_approval"
    db.fails("23514", a["owner"], "select public.receive_purchase_order(%s,%s,%s,%s::jsonb,%s,null,null,%s,null)",
             [a["tenant"], a["unit"], o, json.dumps([{"order_item": "00000000-0000-0000-0000-000000000001", "qty": "1"}]), TODAY, key()])
    db.fails("23514", buyer, "select public.approve_purchase_order(%s,%s,%s)", [a["tenant"], a["unit"], o])
    db.run(a["owner"], "select public.approve_purchase_order(%s,%s,%s)", [a["tenant"], a["unit"], o])
    assert db.admin("select status from public.purchase_orders where id = %s", [o])[0][0] == "approved"
    # abaixo do limite aprova sozinho
    assert db.admin("select status from public.purchase_orders where id = %s", [order(db, a, sup, qty=1, cost=1000, user=buyer)])[0][0] == "approved"
    # só quem tem a permissão mais alta muda a alçada
    db.fails("42501", buyer, "select public.set_purchase_settings(%s,%s,null)", [a["tenant"], a["unit"]])


def test_close_and_cancel_orders(db, a):
    sup = supplier(db, a)
    o = order(db, a, sup, qty=10)
    db.run(a["owner"], "select public.send_purchase_order(%s,%s,%s)", [a["tenant"], a["unit"], o])
    db.fails("22023", a["owner"], "select public.close_purchase_order(%s,%s,%s,'')", [a["tenant"], a["unit"], o])
    receive(db, a, o, 4)
    assert db.one(a["owner"], "select public.close_purchase_order(%s,%s,%s,'resto não vem')", [a["tenant"], a["unit"], o]) == "closed"
    db.fails("23514", a["owner"], "select public.receive_purchase_order(%s,%s,%s,%s::jsonb,%s,null,null,%s,null)",
             [a["tenant"], a["unit"], o, json.dumps([{"order_item": "00000000-0000-0000-0000-000000000001", "qty": "1"}]), TODAY, key()])
    o2 = order(db, a, sup)
    assert db.one(a["owner"], "select public.close_purchase_order(%s,%s,%s,'desistência')", [a["tenant"], a["unit"], o2]) == "cancelled"


def test_permissions_isolation_and_module_gates(db, a, b):
    reader, _, _ = db.member(a["tenant"], a["owner"], 302, ["stock.read"], a["unit"])
    fin, _, _ = db.member(a["tenant"], a["owner"], 303, ["finance.read", "finance.write"], a["unit"])
    sup = supplier(db, a)
    db.fails("42501", reader, "select public.upsert_supplier(%s,%s,null,'Y',null,null,1,1,true)", [a["tenant"], a["unit"]])
    db.run(reader, "select public.purchase_needs(%s,%s,30)", [a["tenant"], a["unit"]])
    db.fails("42501", reader, "select public.payables_overview(%s,%s,null,10)", [a["tenant"], a["unit"]])
    db.fails("42501", fin, "select public.purchasing_overview(%s,%s)", [a["tenant"], a["unit"]])
    db.fails("42501", fin, "select public.create_purchase_order(%s,%s,%s,'[]'::jsonb,null,%s)", [a["tenant"], a["unit"], sup, key()])
    # outra empresa nunca enxerga nem altera
    for sql in ["select public.purchasing_overview(%s,%s)", "select public.payables_overview(%s,%s,null,10)", "select public.cash_report(%s,%s,null,null)"]:
        db.fails("42501", b["owner"], sql, [a["tenant"], a["unit"]])
    db.fails("42501", b["owner"], "select public.upsert_supplier(%s,%s,null,'Z',null,null,1,1,true)", [a["tenant"], a["unit"]])
    # tabelas não têm acesso direto
    for t in ["suppliers", "payables", "payable_payments", "purchase_orders", "purchase_receipts", "stock_rules"]:
        db.fails("42501", a["owner"], f"select * from public.{t}")
    # sem o módulo de estoque, as funções recusam
    db.run(a["owner"], "select public.set_tenant_module(%s, 'inventory', false)", [a["tenant"]])
    db.fails("42501", a["owner"], "select public.purchasing_overview(%s,%s)", [a["tenant"], a["unit"]])


def test_ledger_payable_sources_are_reserved_and_not_reversible_by_hand(db, a):
    sup = supplier(db, a)
    o = order(db, a, sup, qty=1, cost=500)
    r = receive(db, a, o, 1)
    pid = db.one(a["owner"], "select public.bill_purchase_receipt(%s,%s,%s,1,null)", [a["tenant"], a["unit"], r["receipt"]])["payables"][0]
    p = db.one(a["owner"], "select public.pay_payable(%s,%s,%s,500,'cash',%s,%s,null)", [a["tenant"], a["unit"], pid, TODAY, key()])
    ins = "insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents, source_type, source_id) values (%s,%s,%s,5,%s,'x')"
    db.fails("23514", a["owner"], ins, [a["tenant"], a["unit"], "out", "payable_payment"])
    db.fails("23514", a["owner"], ins, [a["tenant"], a["unit"], "in", "payable_reversal"])
    lid = db.admin("select ledger_entry_id from public.payable_payments where id = %s", [p["payment"]])[0][0]
    db.fails("23514", a["owner"], "insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents, source_type, source_id, reverses_id) "
             "values (%s,%s,'in',500,'manual','x',%s)", [a["tenant"], a["unit"], lid])
    # recebimento e pagamento não se editam nem se apagam
    db.admin_fails("42501", "update public.payable_payments set note = 'x'")
    db.admin_fails("42501", "delete from public.purchase_receipts")
    db.admin_fails("42501", "update public.purchase_receipt_items set qty = 99")


def test_concurrent_receipts_never_exceed_the_order(db, a):
    sup = supplier(db, a)
    o = order(db, a, sup, qty=10)
    oi = str(db.admin("select id from public.purchase_order_items where order_id = %s", [o])[0][0])
    out = []

    def work(barrier):
        with db.session(a["owner"]) as conn:
            barrier.wait()
            try:
                conn.execute("select public.receive_purchase_order(%s,%s,%s,%s::jsonb,%s,null,null,%s,null)",
                             [a["tenant"], a["unit"], o, json.dumps([{"order_item": oi, "qty": "4"}]), TODAY, key()])
                out.append("ok")
            except psycopg.Error as err:
                out.append(err.sqlstate)

    barrier = threading.Barrier(5, timeout=60)
    ts = [threading.Thread(target=work, args=(barrier,)) for _ in range(5)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(out) == ["23514"] * 3 + ["ok"] * 2, out
    assert on_hand(db, a) == 13
    assert db.one(a["owner"], "select public.payables_integrity(%s,%s)", [a["tenant"], a["unit"]])["stock_mismatches"] == 0


def test_concurrent_payments_never_exceed_the_balance_and_same_key_applies_once(db, a):
    pid = str(db.one(a["owner"], "select public.open_payable(%s,%s,null,'Aluguel',1000,%s)", [a["tenant"], a["unit"], TODAY]))
    out, k = [], key()

    def work(barrier, same):
        with db.session(a["owner"]) as conn:
            barrier.wait()
            try:
                conn.execute("select public.pay_payable(%s,%s,%s,300,'pix',%s,%s,null)",
                             [a["tenant"], a["unit"], pid, TODAY, k if same else key()])
                out.append("ok")
            except psycopg.Error as err:
                out.append(err.sqlstate)

    barrier = threading.Barrier(8, timeout=60)
    ts = [threading.Thread(target=work, args=(barrier, False)) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(out) == ["23514"] * 5 + ["ok"] * 3, out
    assert db.admin("select status, paid_cents from public.payables where id = %s", [pid])[0] == ("partial", 900)
    pid2 = str(db.one(a["owner"], "select public.open_payable(%s,%s,null,'Luz',1000,%s)", [a["tenant"], a["unit"], TODAY]))
    pid = pid2
    out.clear()
    barrier = threading.Barrier(6, timeout=60)
    ts = [threading.Thread(target=work, args=(barrier, True)) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert out == ["ok"] * 6
    assert db.admin("select paid_cents from public.payables where id = %s", [pid2])[0][0] == 300


def test_validation_and_cancel_payable(db, a, b):
    sup = supplier(db, a)
    db.fails("22023", a["owner"], "select public.create_purchase_order(%s,%s,%s,%s::jsonb,null,%s)",
             [a["tenant"], a["unit"], sup, json.dumps([{"stock_item": a["stock"], "qty": "-1", "unit_cost_cents": "5"}]), key()])
    db.fails("22023", a["owner"], "select public.create_purchase_order(%s,%s,%s,%s::jsonb,null,%s)",
             [a["tenant"], a["unit"], sup, json.dumps([{"stock_item": b["stock"], "qty": "1", "unit_cost_cents": "5"}]), key()])
    db.fails("22023", a["owner"], "select public.open_payable(%s,%s,null,'x',10,%s)", [a["tenant"], a["unit"], TODAY])
    db.fails("22023", a["owner"], "select public.pay_payable(%s,%s,%s,10,'pix',%s,'curta',null)", [a["tenant"], a["unit"], a["stock"], TODAY])
    pid = str(db.one(a["owner"], "select public.open_payable(%s,%s,%s,'Frete',1000,%s)", [a["tenant"], a["unit"], sup, TODAY]))
    db.run(a["owner"], "select public.pay_payable(%s,%s,%s,100,'boleto',%s,%s,null)", [a["tenant"], a["unit"], pid, TODAY, key()])
    db.fails("23514", a["owner"], "select public.cancel_payable(%s,%s,%s,'engano')", [a["tenant"], a["unit"], pid])
    pid2 = str(db.one(a["owner"], "select public.open_payable(%s,%s,null,'Outro',1000,%s)", [a["tenant"], a["unit"], TODAY]))
    db.run(a["owner"], "select public.cancel_payable(%s,%s,%s,'engano')", [a["tenant"], a["unit"], pid2])
    db.fails("23514", a["owner"], "select public.pay_payable(%s,%s,%s,10,'pix',%s,%s,null)", [a["tenant"], a["unit"], pid2, TODAY, key()])

