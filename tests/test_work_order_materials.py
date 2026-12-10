"""Etapa 3: materiais da ordem de serviço, baixa de estoque, custo real e margem (receita de serviço genérica por segmento)."""
import json
import secrets
import threading

import psycopg
import pytest

from conftest import insert, uid


def key():
    return secrets.token_urlsafe(16)


def mk_item(db, a, kind, name, price=1000):
    return insert(db, a["owner"], "catalog_items", {"tenant_id": a["tenant"], "kind": kind, "name": name, "price_cents": price})


def mk_stock(db, a, name, qty, cost=None):
    item = mk_item(db, a, "product", name)
    stock = insert(db, a["owner"], "stock_items", {"tenant_id": a["tenant"], "unit_id": a["unit"], "catalog_item_id": item})
    if qty:
        insert(db, a["owner"], "stock_movements", {"tenant_id": a["tenant"], "unit_id": a["unit"], "stock_item_id": stock,
                                                    "delta": qty, "reason": "receipt", "source_type": "seed", "source_id": key()})
    if cost is not None:
        db.admin("insert into public.stock_rules (tenant_id, unit_id, stock_item_id, avg_cost_cents) values (%s,%s,%s,%s)",
                 [a["tenant"], a["unit"], stock, cost])
    return item, stock


def on_hand(db, stock):
    return float(db.admin("select on_hand from public.stock_items where id = %s", [stock])[0][0])


def mk_order(db, a, service=None, qty=1, price=10000, status="in_progress"):
    """Ordem com orçamento aprovado (uma linha do serviço do catálogo) e já em execução."""
    t, u, o = a["tenant"], a["unit"], a["owner"]
    quote = insert(db, o, "quotes", {"tenant_id": t, "unit_id": u, "customer_id": a["customer"]})
    insert(db, o, "quote_lines", {"tenant_id": t, "unit_id": u, "quote_id": quote, "catalog_item_id": service,
                                  "description": "Serviço", "quantity": qty, "unit_price_cents": price})
    db.run(o, "update public.quotes set status = 'sent', valid_until = now() + interval '1 day' where id = %s", [quote])
    db.run(o, "update public.quotes set status = 'approved' where id = %s", [quote])
    order = insert(db, o, "work_orders", {"tenant_id": t, "unit_id": u, "customer_id": a["customer"], "quote_id": quote})
    if status != "open":
        db.run(o, "update public.work_orders set status = 'in_progress' where id = %s", [order])
    if status in ("done", "cancelled", "waiting"):
        db.run(o, "update public.work_orders set status = %s where id = %s", [status, order])
    return order, quote


def record(db, a, order, items=None, recipe=False, k=None, user=None, unit=None):
    return db.one(user or a["owner"], "select public.record_work_order_materials(%s,%s,%s,%s::jsonb,%s,%s)",
                  [a["tenant"], unit or a["unit"], order, json.dumps(items or []), recipe, k or key()])


def costing(db, a, order, user=None):
    return db.one(user or a["owner"], "select public.work_order_costing(%s,%s,%s)", [a["tenant"], a["unit"], order])


def recipe(db, a, service, mats, user=None):
    return db.one(user or a["owner"], "select public.set_service_recipe(%s,%s,%s::jsonb)",
                  [a["tenant"], service, json.dumps([{"material": m, "qty": str(q)} for m, q in mats])])


@pytest.fixture
def shop(db, a):
    """Um serviço com receita de dois materiais, estoque com custo conhecido e uma ordem em execução (2 unidades do serviço)."""
    service = mk_item(db, a, "service", "Banho completo")
    shampoo, s1 = mk_stock(db, a, "Shampoo (L)", 10, cost=2000)
    perfume, s2 = mk_stock(db, a, "Perfume (L)", 3, cost=5000)
    recipe(db, a, service, [(shampoo, "0.250"), (perfume, "0.100")])
    order, quote = mk_order(db, a, service, qty=2, price=8000)
    return {"service": service, "s1": s1, "s2": s2, "shampoo": shampoo, "perfume": perfume, "order": order, "quote": quote}


# ───────────────────────── receita ─────────────────────────

def test_recipe_is_replaced_whole_and_listed(db, a, shop):
    listed = db.one(a["owner"], "select public.service_recipes_list(%s)", [a["tenant"]])
    assert sorted(float(m["qty"]) for m in listed[0]["materials"]) == [0.1, 0.25]
    assert recipe(db, a, shop["service"], [(shop["shampoo"], "0.5")]) == 1
    assert len(db.one(a["owner"], "select public.service_recipes_list(%s)", [a["tenant"]])[0]["materials"]) == 1
    assert recipe(db, a, shop["service"], []) == 0
    assert db.one(a["owner"], "select public.service_recipes_list(%s)", [a["tenant"]]) == []


@pytest.mark.parametrize("bad", ["service_as_material", "repeated", "zero", "text", "unknown"])
def test_invalid_recipes_are_refused(db, a, shop, bad):
    mats = {"service_as_material": [(shop["service"], "1")], "repeated": [(shop["shampoo"], "1"), (shop["shampoo"], "2")],
            "zero": [(shop["shampoo"], "0")], "text": [(shop["shampoo"], "abc")],
            "unknown": [("00000000-0000-0000-0000-000000000000", "1")]}[bad]
    db.fails("22023", a["owner"], "select public.set_service_recipe(%s,%s,%s::jsonb)",
             [a["tenant"], shop["service"], json.dumps([{"material": m, "qty": q} for m, q in mats])])


def test_recipe_needs_catalog_write_and_a_real_service(db, a, shop):
    reader, _, _ = db.member(a["tenant"], a["owner"], 610, ["catalog.read"])
    db.fails("42501", reader, "select public.set_service_recipe(%s,%s,'[]'::jsonb)", [a["tenant"], shop["service"]])
    assert len(db.one(reader, "select public.service_recipes_list(%s)", [a["tenant"]])) == 1
    db.fails("22023", a["owner"], "select public.set_service_recipe(%s,%s,'[]'::jsonb)", [a["tenant"], shop["shampoo"]])


# ───────────────────────── lançar materiais ─────────────────────────

def test_recipe_consumes_stock_freezes_the_cost_and_feeds_the_margin(db, a, shop):
    r = record(db, a, shop["order"], recipe=True)
    # 2 unidades do serviço × (0,25 L de shampoo a 2000 + 0,1 L de perfume a 5000) = 2 × (500 + 500)
    assert r["lines"] == 2 and r["cost_cents"] == 2000 and r["replayed"] is False
    assert on_hand(db, shop["s1"]) == 9.5 and on_hand(db, shop["s2"]) == 2.8
    c = costing(db, a, shop["order"])
    assert c["materials_cost_cents"] == 2000 and c["finance"]["revenue_cents"] == 16000
    assert c["finance"]["margin_cents"] == 14000 and c["finance"]["margin_pct"] == 87.5 and c["finance"]["basis"] == "quote"
    # o custo é congelado: mudança posterior do custo médio não reescreve a ordem
    db.admin("update public.stock_rules set avg_cost_cents = 9999 where stock_item_id = %s", [shop["s1"]])
    assert costing(db, a, shop["order"])["materials_cost_cents"] == 2000
    mv = db.admin("select reason, source_type, delta::float from public.stock_movements where source_type = 'work_order_material' order by delta")
    assert mv == [("consumption", "work_order_material", -0.5), ("consumption", "work_order_material", -0.2)]


def test_manual_lines_work_without_a_recipe_and_the_recipe_cannot_be_applied_twice(db, a, shop):
    r = record(db, a, shop["order"], items=[{"stock_item": shop["s1"], "qty": "1"}])
    assert r["cost_cents"] == 2000 and on_hand(db, shop["s1"]) == 9
    record(db, a, shop["order"], recipe=True)
    db.fails("23514", a["owner"], "select public.record_work_order_materials(%s,%s,%s,'[]'::jsonb,true,%s)",
             [a["tenant"], a["unit"], shop["order"], key()])
    assert costing(db, a, shop["order"])["lines_without_cost"] == 0


def test_same_key_is_one_effect_and_cannot_be_reused_elsewhere(db, a, shop):
    k = key()
    record(db, a, shop["order"], recipe=True, k=k)
    again = record(db, a, shop["order"], recipe=True, k=k)
    assert again["replayed"] is True and on_hand(db, shop["s1"]) == 9.5
    assert db.admin("select count(*) from public.work_order_materials")[0][0] == 2
    other, _ = mk_order(db, a, shop["service"])
    db.fails("22023", a["owner"], "select public.record_work_order_materials(%s,%s,%s,%s::jsonb,true,%s)",
             [a["tenant"], a["unit"], other, "[]", k])


def test_idempotency_key_is_bound_to_the_complete_material_payload(db, a, shop):
    k = key()
    items = [{"stock_item": shop["s1"], "qty": "1"}]
    assert record(db, a, shop["order"], items=items, k=k)["replayed"] is False
    assert record(db, a, shop["order"], items=items, k=k)["replayed"] is True
    db.fails("22023", a["owner"], "select public.record_work_order_materials(%s,%s,%s,%s::jsonb,false,%s)",
             [a["tenant"], a["unit"], shop["order"], json.dumps([{"stock_item": shop["s1"], "qty": "2"}]), k])
    db.fails("22023", a["owner"], "select public.record_work_order_materials(%s,%s,%s,%s::jsonb,false,%s)",
             [a["tenant"], a["unit"], shop["order"], json.dumps([{"stock_item": shop["s2"], "qty": "1"}]), k])
    assert on_hand(db, shop["s1"]) == 9 and on_hand(db, shop["s2"]) == 3
    assert db.admin("select count(*) from public.work_order_materials")[0][0] == 1


def test_same_idempotency_key_cannot_race_across_different_orders(db, a, shop):
    other, _ = mk_order(db, a, shop["service"])
    k = key()
    barrier, results = threading.Barrier(3), []

    def go(order, item):
        barrier.wait()
        try:
            results.append(record(db, a, order, items=[{"stock_item": item, "qty": "1"}], k=k)["replayed"])
        except psycopg.Error as err:
            results.append(err.sqlstate)

    threads = [
        threading.Thread(target=go, args=(shop["order"], shop["s1"])),
        threading.Thread(target=go, args=(other, shop["s2"])),
    ]
    [x.start() for x in threads]
    barrier.wait()
    [x.join() for x in threads]
    assert results.count(False) == 1 and results.count("22023") == 1, results
    assert db.admin("select count(*) from public.work_order_materials")[0][0] == 1
    assert (on_hand(db, shop["s1"]) == 9) != (on_hand(db, shop["s2"]) == 2)


def test_insufficient_stock_writes_nothing_even_for_the_lines_before_it(db, a, shop):
    items = [{"stock_item": shop["s1"], "qty": "1"}, {"stock_item": shop["s2"], "qty": "50"}]
    db.fails("23514", a["owner"], "select public.record_work_order_materials(%s,%s,%s,%s::jsonb,false,%s)",
             [a["tenant"], a["unit"], shop["order"], json.dumps(items), key()])
    assert on_hand(db, shop["s1"]) == 10 and db.admin("select count(*) from public.work_order_materials")[0][0] == 0


@pytest.mark.parametrize("status,ok", [("open", False), ("in_progress", True), ("waiting", True), ("done", True), ("cancelled", False)])
def test_materials_follow_the_order_state(db, a, shop, status, ok):
    order, _ = mk_order(db, a, shop["service"], status=status)
    sql = "select public.record_work_order_materials(%s,%s,%s,%s::jsonb,false,%s)"
    args = [a["tenant"], a["unit"], order, json.dumps([{"stock_item": shop["s1"], "qty": "1"}]), key()]
    if ok:
        db.run(a["owner"], sql, args)
    else:
        db.fails("23514", a["owner"], sql, args)


@pytest.mark.parametrize("items,recipe_flag", [
    ([], False), ([{"stock_item": "x", "qty": "1"}], False), ([{"stock_item": "s1", "qty": "0"}], False),
    ([{"stock_item": "s1", "qty": "1"}, {"stock_item": "s1", "qty": "2"}], False)])
def test_malformed_requests_are_refused(db, a, shop, items, recipe_flag):
    items = [{**i, "stock_item": shop["s1"] if i["stock_item"] == "s1" else i["stock_item"]} for i in items]
    db.fails("22023", a["owner"], "select public.record_work_order_materials(%s,%s,%s,%s::jsonb,%s,%s)",
             [a["tenant"], a["unit"], shop["order"], json.dumps(items), recipe_flag, key()])
    db.fails("22023", a["owner"], "select public.record_work_order_materials(%s,%s,%s,'[]'::jsonb,false,'curta')",
             [a["tenant"], a["unit"], shop["order"]])


def test_recipe_needs_a_quote_a_recipe_and_stock_in_the_unit(db, a, shop):
    t, u, o = a["tenant"], a["unit"], a["owner"]
    plain = insert(db, o, "work_orders", {"tenant_id": t, "unit_id": u, "customer_id": a["customer"]})
    db.run(o, "update public.work_orders set status = 'in_progress' where id = %s", [plain])
    db.fails("22023", o, "select public.record_work_order_materials(%s,%s,%s,'[]'::jsonb,true,%s)", [t, u, plain, key()])
    nr = mk_item(db, a, "service", "Sem receita")
    order, _ = mk_order(db, a, nr)
    db.fails("22023", o, "select public.record_work_order_materials(%s,%s,%s,'[]'::jsonb,true,%s)", [t, u, order, key()])
    extra = mk_item(db, a, "product", "Sem estoque na unidade")
    recipe(db, a, nr, [(extra, "1")])
    db.fails("22023", o, "select public.record_work_order_materials(%s,%s,%s,'[]'::jsonb,true,%s)", [t, u, order, key()])


# ───────────────────────── devolução ─────────────────────────

def test_return_restores_stock_removes_the_cost_and_cannot_repeat(db, a, shop):
    record(db, a, shop["order"], recipe=True)
    line = costing(db, a, shop["order"])["lines"][0]["id"]
    db.fails("22023", a["owner"], "select public.return_work_order_material(%s,%s,%s,'')", [a["tenant"], a["unit"], line])
    db.run(a["owner"], "select public.return_work_order_material(%s,%s,%s,'sobrou na bancada')", [a["tenant"], a["unit"], line])
    c = costing(db, a, shop["order"])
    assert c["materials_cost_cents"] == 1000 and [x["status"] for x in c["lines"]].count("returned") == 1
    returned = db.admin("select s.id, count(*) from public.work_order_materials m join public.stock_items s on s.id = m.stock_item_id where m.id = %s group by s.id", [line])
    assert on_hand(db, returned[0][0]) in (10, 3)
    db.fails("23514", a["owner"], "select public.return_work_order_material(%s,%s,%s,'de novo')", [a["tenant"], a["unit"], line])
    assert db.admin("select count(*) from public.stock_movements where reason = 'return' and source_type = 'work_order_material_return'")[0][0] == 1


def test_cancelling_the_order_keeps_the_cost_until_someone_returns_the_material(db, a, shop):
    record(db, a, shop["order"], recipe=True)
    db.run(a["owner"], "update public.work_orders set status = 'cancelled' where id = %s", [shop["order"]])
    assert costing(db, a, shop["order"])["materials_cost_cents"] == 2000
    assert on_hand(db, shop["s1"]) == 9.5


# ───────────────────────── permissões e isolamento ─────────────────────────

def test_each_step_needs_its_own_permission(db, a, shop):
    only_stock, _, _ = db.member(a["tenant"], a["owner"], 620, ["stock.read", "stock.write"])
    only_work, _, _ = db.member(a["tenant"], a["owner"], 621, ["workorders.write", "stock.read"])
    worker, _, _ = db.member(a["tenant"], a["owner"], 622, ["workorders.write", "stock.read", "stock.write"])
    sql = "select public.record_work_order_materials(%s,%s,%s,%s::jsonb,true,%s)"
    for u in (only_stock, only_work):
        db.fails("42501", u, sql, [a["tenant"], a["unit"], shop["order"], "[]", key()])
    db.run(worker, sql, [a["tenant"], a["unit"], shop["order"], "[]", key()])
    # quem lança material não vê custo nem margem sem permissão financeira
    assert costing(db, a, shop["order"], user=only_stock)["can_write_materials"] is False
    assert costing(db, a, shop["order"], user=only_work)["can_write_materials"] is False
    c = costing(db, a, shop["order"], user=worker)
    assert c["can_write_materials"] is True
    assert c["finance"] is None and c["materials_cost_cents"] is None and all(l["unit_cost_cents"] is None for l in c["lines"])
    assert len(c["lines"]) == 2
    line = c["lines"][0]["id"]
    for u in (only_stock, only_work):
        db.fails("42501", u, "select public.return_work_order_material(%s,%s,%s,'teste')", [a["tenant"], a["unit"], line])
    reader, _, _ = db.member(a["tenant"], a["owner"], 623, ["finance.read", "stock.read"])
    assert costing(db, a, shop["order"], user=reader)["finance"]["margin_cents"] == 14000


def test_unit_scope_and_other_companies_are_isolated(db, a, b, shop):
    elsewhere, _, _ = db.member(a["tenant"], a["owner"], 630, ["workorders.write", "stock.read", "stock.write", "finance.read"], unit=a["unit2"])
    sql = "select public.record_work_order_materials(%s,%s,%s,%s::jsonb,true,%s)"
    db.fails("42501", elsewhere, sql, [a["tenant"], a["unit"], shop["order"], "[]", key()])
    db.fails("42501", elsewhere, "select public.work_order_costing(%s,%s,%s)", [a["tenant"], a["unit"], shop["order"]])
    db.fails("42501", b["owner"], sql, [a["tenant"], a["unit"], shop["order"], "[]", key()])
    db.fails("42501", b["owner"], "select public.work_order_costing(%s,%s,%s)", [a["tenant"], a["unit"], shop["order"]])
    db.fails("42501", b["owner"], "select public.service_recipes_list(%s)", [a["tenant"]])
    # a ordem de uma unidade não aceita estoque de outra
    _, other_stock = mk_stock(db, a, "Item da filial", 5)
    db.admin("update public.stock_items set unit_id = unit_id where id = %s", [other_stock])
    db.fails("22023", a["owner"], sql, [a["tenant"], a["unit"], "00000000-0000-0000-0000-000000000000", "[]", key()])


def test_tables_are_closed_to_clients(db, a, shop):
    for table in ("service_recipes", "work_order_recipe_snapshots", "work_order_materials"):
        db.fails("42501", a["owner"], f"select count(*) from public.{table}")
        db.fails("42501", None, f"select count(*) from public.{table}", role="anon")
    record(db, a, shop["order"], recipe=True)


# ───────────────────────── concorrência e eventos ─────────────────────────

def test_two_orders_competing_for_the_last_stock_never_oversell(db, a, shop):
    _, tight = mk_stock(db, a, "Item escasso", 3)
    orders = [mk_order(db, a, shop["service"])[0] for _ in range(4)]
    barrier, results = threading.Barrier(4), []

    def go(order):
        barrier.wait()
        try:
            record(db, a, order, items=[{"stock_item": tight, "qty": "1.5"}])
            results.append("ok")
        except psycopg.Error as err:
            results.append(err.sqlstate)

    threads = [threading.Thread(target=go, args=(o,)) for o in orders]
    [x.start() for x in threads]
    [x.join() for x in threads]
    assert results.count("ok") == 2 and results.count("23514") == 2, results
    assert on_hand(db, tight) == 0


def test_same_key_at_once_has_one_effect(db, a, shop):
    k = key()
    barrier, results = threading.Barrier(3), []

    def go():
        barrier.wait()
        try:
            results.append(record(db, a, shop["order"], recipe=True, k=k)["replayed"])
        except psycopg.Error as err:
            results.append(err.sqlstate)

    threads = [threading.Thread(target=go) for _ in range(3)]
    [x.start() for x in threads]
    [x.join() for x in threads]
    assert results.count(False) == 1 and results.count(True) == 2, results
    assert on_hand(db, shop["s1"]) == 9.5 and db.admin("select count(*) from public.work_order_materials")[0][0] == 2


def test_audit_and_events_are_written_with_the_change(db, a, shop):
    record(db, a, shop["order"], recipe=True)
    line = costing(db, a, shop["order"])["lines"][0]["id"]
    db.run(a["owner"], "select public.return_work_order_material(%s,%s,%s,'teste de evento')", [a["tenant"], a["unit"], line])
    ev = db.admin("select event_type, aggregate_seq from public.outbox_events where aggregate_id = %s and event_type like 'work_order.%%' order by aggregate_seq",
                  [shop["order"]])
    assert [e[0] for e in ev][-2:] == ["work_order.materials_recorded", "work_order.material_returned"]
    assert db.admin("select count(*) from public.audit_events where entity_id = %s and action in ('work_order_materials','work_order_material_returned')",
                    [shop["order"]])[0][0] == 2


def test_a_closed_unit_takes_no_new_consumption(db, a, shop):
    db.run(a["owner"], "select public.start_unit_closing(%s,%s)", [a["tenant"], a["unit"]])
    db.platform("select public.platform_close_unit(%s,%s,%s)", [a["tenant"], a["unit"], "teste de encerramento"])
    with pytest.raises(psycopg.Error):
        record(db, a, shop["order"], items=[{"stock_item": shop["s1"], "qty": "1"}])


# ───────────────────────── o mesmo mecanismo em segmentos diferentes ─────────────────────────

SEGMENTS = {
    # segmento: (serviço, preço por unidade, unidades do serviço, [(material, qtd por unidade, saldo, custo médio)], custo esperado, margem esperada)
    "pet shop": ("Banho e tosa", 7000, 3, [("Shampoo (L)", "0.200", 5, 3000), ("Laço", "1", 20, 150)], 3 * (600 + 150), 21000 - 2250),
    "oficina": ("Troca de pastilhas", 25000, 1, [("Jogo de pastilhas", "1", 4, 9000), ("Fluido de freio (L)", "0.5", 6, 4000)], 9000 + 2000, 25000 - 11000),
    "clínica": ("Curativo", 4500, 2, [("Gaze (pacote)", "2", 50, 300), ("Soro (frasco)", "0.5", 10, 800)], 2 * (600 + 400), 9000 - 2000),
    "lavanderia": ("Lavagem de edredom", 6000, 4, [("Detergente (L)", "0.125", 8, 2400)], 4 * 300, 24000 - 1200),
}


@pytest.mark.parametrize("segment", list(SEGMENTS))
def test_the_same_recipe_and_costing_serve_different_businesses(db, a, segment):
    name, price, units, mats, cost, margin = SEGMENTS[segment]
    service = mk_item(db, a, "service", name)
    stocks, ingredients = [], []
    for label, per_unit, balance, avg in mats:
        item, stock = mk_stock(db, a, label, balance, cost=avg)
        stocks.append((stock, float(per_unit) * units, balance))
        ingredients.append((str(item), per_unit))
    recipe(db, a, service, ingredients)
    order, _ = mk_order(db, a, service, qty=units, price=price)
    result = record(db, a, order, recipe=True)
    assert result["cost_cents"] == cost
    for stock, used, balance in stocks:
        assert on_hand(db, stock) == pytest.approx(balance - used)
    fin = costing(db, a, order)["finance"]
    assert fin["revenue_cents"] == price * units and fin["margin_cents"] == margin


def test_a_service_without_materials_costs_nothing_and_is_not_forced_into_a_recipe(db, a):
    consulting = mk_item(db, a, "service", "Consultoria")
    order, _ = mk_order(db, a, consulting, qty=1, price=30000)
    c = costing(db, a, order)
    assert c["materials_cost_cents"] == 0 and c["finance"]["margin_cents"] == 30000 and c["finance"]["margin_pct"] == 100
    db.fails("22023", a["owner"], "select public.record_work_order_materials(%s,%s,%s,'[]'::jsonb,true,%s)", [a["tenant"], a["unit"], order, key()])


# ───────────────────────── consistência entre módulos ─────────────────────────

def test_every_line_has_exactly_its_stock_movements_and_the_costs_add_up(db, a, shop):
    """Depois de lançar, devolver e lançar de novo: cada linha tem 1 saída (e 1 devolução se devolvida), o saldo do
    estoque é a soma dos movimentos e o custo da ordem é a soma das linhas ainda consumidas."""
    record(db, a, shop["order"], recipe=True)
    first = costing(db, a, shop["order"])["lines"][0]["id"]
    db.run(a["owner"], "select public.return_work_order_material(%s,%s,%s,'conferido na bancada')", [a["tenant"], a["unit"], first])
    record(db, a, shop["order"], items=[{"stock_item": shop["s1"], "qty": "1"}])
    c = costing(db, a, shop["order"])
    for line in c["lines"]:
        out = db.admin("select count(*), coalesce(sum(delta),0)::float from public.stock_movements where source_type = 'work_order_material' and source_id = %s", [line["id"]])[0]
        back = db.admin("select count(*), coalesce(sum(delta),0)::float from public.stock_movements where source_type = 'work_order_material_return' and source_id = %s", [line["id"]])[0]
        assert out == (1, -float(line["qty"]))
        assert back == ((1, float(line["qty"])) if line["status"] == "returned" else (0, 0))
    live = sum(float(l["qty"]) * float(l["unit_cost_cents"]) for l in c["lines"] if l["status"] == "consumed")
    assert c["materials_cost_cents"] == round(live)
    for stock in (shop["s1"], shop["s2"]):
        assert on_hand(db, stock) == float(db.admin("select coalesce(sum(delta),0) from public.stock_movements where stock_item_id = %s", [stock])[0][0])
    integ = db.one(a["owner"], "select public.payables_integrity(%s,%s)", [a["tenant"], a["unit"]])
    assert integ["stock_mismatches"] == 0


def test_recipe_is_frozen_when_the_work_order_is_created(db, a):
    service = mk_item(db, a, "service", "Troca de óleo")
    old_item, old_stock = mk_stock(db, a, "Óleo original", 10, cost=1000)
    new_item, new_stock = mk_stock(db, a, "Óleo atualizado", 10, cost=2000)
    recipe(db, a, service, [(old_item, "1")])
    order, _ = mk_order(db, a, service, qty=1, price=5000)
    recipe(db, a, service, [(new_item, "2")])
    record(db, a, order, recipe=True)
    assert on_hand(db, old_stock) == 9
    assert on_hand(db, new_stock) == 10
    c = costing(db, a, order)
    assert [(x["item"], float(x["qty"])) for x in c["expected_from_recipe"]] == [("Óleo original", 1.0)]


def test_finance_read_without_stock_read_can_see_financial_totals_only(db, a, shop):
    finance_only, _, _ = db.member(a["tenant"], a["owner"], 624, ["finance.read"])
    c = costing(db, a, shop["order"], user=finance_only)
    assert c["finance"] is not None
    assert c["stock_access"] is False and c["can_write_materials"] is False
    assert c["lines"] == [] and c["expected_from_recipe"] == []
    assert c["materials_cost_cents"] == 0
    neither, _, _ = db.member(a["tenant"], a["owner"], 625, [])
    db.fails("42501", neither, "select public.work_order_costing(%s,%s,%s)", [a["tenant"], a["unit"], shop["order"]])


def test_zero_cost_is_known_but_missing_cost_makes_margin_unavailable(db, a):
    service = mk_item(db, a, "service", "Serviço com custo misto")
    zero_item, zero_stock = mk_stock(db, a, "Material gratuito", 5, cost=0)
    missing_item, missing_stock = mk_stock(db, a, "Material sem custo", 5, cost=None)
    recipe(db, a, service, [(zero_item, "1"), (missing_item, "1")])
    order, _ = mk_order(db, a, service, qty=1, price=10000)
    record(db, a, order, recipe=True)
    c = costing(db, a, order)
    assert c["lines_without_cost"] == 1
    assert c["materials_cost_cents"] == 0
    assert c["finance"]["margin_cents"] is None and c["finance"]["margin_pct"] is None
    known = next(x for x in c["lines"] if x["stock_item_id"] == zero_stock)
    unknown = next(x for x in c["lines"] if x["stock_item_id"] == missing_stock)
    assert known["unit_cost_cents"] == 0
    assert unknown["unit_cost_cents"] is None
