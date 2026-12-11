"""Etapa 3 / F3: o que o núcleo já sustenta para segmentos FORA dos presets (farmácia, supermercado, indústria) sem mudar o núcleo,
e onde ele para. Cada asserção de "limite" é a prova do que está escrito em docs/onda-3/21-universalidade-e-segmentos-novos.md;
quando uma especialização fechar a lacuna, o teste do limite muda junto com a documentação."""
import json

from conftest import insert
from test_work_order_materials import key, mk_item, mk_stock, on_hand, recipe


def columns(db, table):
    return {r[0] for r in db.admin(
        "select column_name from information_schema.columns where table_schema='public' and table_name=%s", [table])}


def move(db, a, stock, delta, reason):
    insert(db, a["owner"], "stock_movements", {"tenant_id": a["tenant"], "unit_id": a["unit"], "stock_item_id": stock,
                                                "delta": delta, "reason": reason, "source_type": "universality", "source_id": key()})


def test_pharmacy_core_covers_products_stock_suppliers_and_minimums(db, a):
    item, stock = mk_stock(db, a, "Dipirona 500 mg cx", 40, cost=900)
    supplier = db.one(a["owner"], "select public.upsert_supplier(%s,%s,null,'Distribuidora Teste',null,null,30,5,true)",
                      [a["tenant"], a["unit"]])
    db.run(a["owner"], "select public.set_supplier_price(%s,%s,%s,%s,850,1,5)", [a["tenant"], a["unit"], supplier, stock])
    db.run(a["owner"], "select public.set_stock_rule(%s,%s,%s,50,200)", [a["tenant"], a["unit"], stock])
    needs = db.one(a["owner"], "select public.purchase_needs(%s,%s,30)", [a["tenant"], a["unit"]])
    assert str(stock) in json.dumps(needs), "estoque abaixo do mínimo deve aparecer nas necessidades de compra"


def test_pharmacy_lot_expiry_and_traceability_are_a_known_gap_not_faked(db):
    # Lote e validade exigem especialização própria (tabela de lotes ligada a movimentos); o núcleo não finge com campo livre.
    forbidden = {"lot", "lot_code", "batch", "expires_on", "expiry", "expires_at"}
    for table in ("stock_items", "stock_movements", "catalog_items"):
        assert not (columns(db, table) & forbidden), table


def test_supermarket_weighed_goods_losses_and_inventory_count_use_fractional_stock(db, a):
    item, stock = mk_stock(db, a, "Maçã (kg)", 0)
    move(db, a, stock, "20.500", "receipt")
    move(db, a, stock, "-1.250", "sale")           # item pesado: venda fracionada
    move(db, a, stock, "-0.300", "adjustment")      # quebra/perda
    assert on_hand(db, stock) == 18.95
    # contagem de inventário = ajuste para o valor contado, sempre como movimento rastreável
    move(db, a, stock, "-0.450", "adjustment")
    assert on_hand(db, stock) == 18.5
    assert db.admin("select count(*) from public.stock_movements where stock_item_id=%s", [stock])[0][0] == 4


def test_supermarket_unit_of_measure_and_cash_operations_are_gaps(db):
    assert not (columns(db, "catalog_items") & {"uom", "unit_of_measure", "sold_by_weight"})
    assert db.admin("select to_regclass('public.cash_registers'), to_regclass('public.cash_sessions')")[0] == (None, None)


def test_industry_components_are_catalog_items_and_one_level_recipe_composes(db, a):
    component, s1 = mk_stock(db, a, "Parafuso M6", 500, cost=20)
    product = mk_item(db, a, "service", "Montagem de conjunto")   # etapa de processo como serviço com receita de componentes
    recipe(db, a, product, [(component, "4.000")])
    rows = db.one(a["owner"], "select public.service_recipes_list(%s)", [a["tenant"]])
    assert str(component) in json.dumps(rows)


def test_industry_multilevel_bom_production_orders_and_quality_are_gaps(db):
    for table in ("bill_of_materials", "bom_items", "production_orders", "quality_inspections"):
        assert db.admin("select to_regclass(%s)", [f"public.{table}"])[0][0] is None, table


def test_custom_fields_do_not_reach_catalog_items_so_product_attributes_are_a_documented_limit(db):
    entities = db.admin("select pg_get_constraintdef(oid) from pg_constraint where conname like 'field_definitions%%' and pg_get_constraintdef(oid) like '%%entity%%'")
    assert any("customer_asset" in r[0] and "work_order" in r[0] and "catalog_item" not in r[0] for r in entities)


def test_segments_outside_presets_keep_tenant_isolation_from_the_same_core(db, a, b):
    item, stock = mk_stock(db, a, "Item de segmento novo", 5)
    assert db.admin("select count(*) from public.stock_items where tenant_id=%s and id=%s", [b["tenant"], stock])[0][0] == 0
