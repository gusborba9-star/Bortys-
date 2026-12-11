"""Etapa 3 / F3: o que o núcleo já sustenta para segmentos FORA dos presets (farmácia, supermercado, indústria) sem mudar o núcleo,
e onde ele para. Cada asserção de "limite" é a prova do que está escrito em docs/onda-3/21-universalidade-e-segmentos-novos.md;
quando uma especialização fechar a lacuna, o teste do limite muda junto com a documentação."""
import json

import psycopg
import pytest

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


def test_supermarket_unit_of_measure_and_weighed_flag_are_declarative_catalog_fields_but_cash_is_a_gap(db, a):
    # unidade de medida e produto pesável deixam de ser lacuna: são campos configuráveis do item de catálogo (registro de entidades)
    db.one(a["owner"], "select public.save_field_definition(%s,'catalog_item','product','unidade','Unidade','choice',true,%s::jsonb)", [a["tenant"], json.dumps(["kg", "un", "l"])])
    db.one(a["owner"], "select public.save_field_definition(%s,'catalog_item','product','pesavel','Pesável','choice',false,%s::jsonb)", [a["tenant"], json.dumps(["sim", "nao"])])
    ok = insert(db, a["owner"], "catalog_items", {"tenant_id": a["tenant"], "kind": "product", "name": "Banana prata", "price_cents": 790,
                                                  "attributes": json.dumps({"unidade": "kg", "pesavel": "sim"})})
    assert ok
    db.fails("23514", a["owner"], "insert into public.catalog_items (tenant_id,kind,name,price_cents) values (%s,'product','Sem unidade',100)", [a["tenant"]])
    # o que continua fora: operação de caixa (sessão, sangria, fechamento) exige especialização com tabelas próprias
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


def test_segments_outside_presets_keep_tenant_isolation_from_the_same_core(db, a, b):
    item, stock = mk_stock(db, a, "Item de segmento novo", 5)
    assert db.admin("select count(*) from public.stock_items where tenant_id=%s and id=%s", [b["tenant"], stock])[0][0] == 0


SPECIALIZATION_OWNER_SQL = "select proowner::regrole::text from pg_proc where oid = 'app.enable_extensible_entity(text)'::regprocedure"


def _specialization(db, a, table_sql, entity, table, kind_values, as_user_sql):
    """Conecta uma tabela especializada ao núcleo (FK com empresa, registro de campos, evento no outbox) numa transação descartada."""
    with db.pooled() as conn:
        with conn.transaction(force_rollback=True):
            conn.execute(table_sql)
            owner = conn.execute(SPECIALIZATION_OWNER_SQL).fetchone()[0]
            conn.execute(f"alter table public.{table} owner to {owner}")
            conn.execute("insert into app.extensible_entities (entity, table_name, label, kind_column, kind_values, scope_mode, scoped_perms, required_mode, required_statuses) "
                         "values (%s, %s, %s, 'kind', %s, 'none', '{}', 'on_write', '{}')", [entity, table, entity, kind_values])
            conn.execute("select app.enable_extensible_entity(%s)", [entity])
            as_user_sql(conn)


def test_pharmacy_lot_specialization_connects_to_core_with_integrity_fields_and_events(db, a, b):
    _, stock = mk_stock(db, a, "Amoxicilina 500 mg", 0)

    def scenario(conn):
        conn.execute("set local role authenticated")
        conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps({"sub": a["owner"], "aal": "aal1"})])
        conn.execute("select public.save_field_definition(%s,'zz_lot','lote','validade','Validade','date',true,null)", [a["tenant"]])
        conn.execute("select public.save_field_definition(%s,'zz_lot','lote','fabricante','Fabricante','text',false,null)", [a["tenant"]])
        conn.execute("reset role")
        row = conn.execute("insert into public.zz_lot (tenant_id, unit_id, stock_item_id, kind, attributes) values (%s,%s,%s,'lote',%s::jsonb) returning id",
                           [a["tenant"], a["unit"], stock, json.dumps({"validade": "2027-01-31", "fabricante": "Lab X"})]).fetchone()
        assert conn.execute("select attributes_versions->>'validade' from public.zz_lot where id=%s", [row[0]]).fetchone()[0] == "1"
        for bad in ({"validade": "2027-02-30"}, {"validade": "amanhã"}, {"fabricante": "sem validade"}):
            with pytest.raises(psycopg.Error) as err:
                with conn.transaction():
                    conn.execute("insert into public.zz_lot (tenant_id, unit_id, stock_item_id, kind, attributes) values (%s,%s,%s,'lote',%s::jsonb)",
                                 [a["tenant"], a["unit"], stock, json.dumps(bad)])
            assert err.value.sqlstate in ("22023", "23514"), bad
        # integridade: o lote só aponta para estoque da MESMA empresa e unidade (chave composta)
        with pytest.raises(psycopg.Error) as err:
            with conn.transaction():
                conn.execute("insert into public.zz_lot (tenant_id, unit_id, stock_item_id, kind, attributes) values (%s,%s,%s,'lote',%s::jsonb)",
                             [b["tenant"], b["unit"], stock, json.dumps({})])
        assert err.value.sqlstate == "23503"
        # evento no outbox com a empresa certa (rastreabilidade e automações consomem o mesmo canal)
        conn.execute("select app.emit_event(%s,'lots.received','zz_lot',%s,%s::jsonb)", [a["tenant"], row[0], json.dumps({"stock_item_id": str(stock)})])
        assert conn.execute("select count(*) from public.outbox_events where tenant_id=%s and event_type='lots.received' and aggregate_id=%s", [a["tenant"], row[0]]).fetchone()[0] == 1

    _specialization(db, a,
                    "create table public.zz_lot (tenant_id uuid not null references public.tenants(id), unit_id uuid not null, id uuid not null default gen_random_uuid(), "
                    "stock_item_id uuid not null, kind text not null, primary key (tenant_id, id), "
                    "foreign key (tenant_id, unit_id, stock_item_id) references public.stock_items(tenant_id, unit_id, id))",
                    "zz_lot", "zz_lot", ["lote"], scenario)


def test_industry_bom_specialization_connects_components_to_catalog_with_tenant_carrying_keys(db, a, b):
    product = mk_item(db, a, "product", "Conjunto montado")
    component = mk_item(db, a, "product", "Parafuso M6")

    def scenario(conn):
        conn.execute("set local role authenticated")
        conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps({"sub": a["owner"], "aal": "aal1"})])
        conn.execute("select public.save_field_definition(%s,'zz_bom','estrutura','perda_pct','Perda %%','number',false,null)", [a["tenant"]])
        conn.execute("reset role")
        conn.execute("insert into public.zz_bom (tenant_id, product_id, component_id, quantity, kind, attributes) values (%s,%s,%s,4,'estrutura',%s::jsonb)",
                     [a["tenant"], product, component, json.dumps({"perda_pct": 2.5})])
        with pytest.raises(psycopg.Error) as err:
            with conn.transaction():
                conn.execute("insert into public.zz_bom (tenant_id, product_id, component_id, quantity, kind) values (%s,%s,%s,1,'estrutura')", [b["tenant"], product, component])
        assert err.value.sqlstate == "23503"
        with pytest.raises(psycopg.Error) as err:
            with conn.transaction():
                conn.execute("insert into public.zz_bom (tenant_id, product_id, component_id, quantity, kind, attributes) values (%s,%s,%s,1,'estrutura',%s::jsonb)",
                             [a["tenant"], product, component, json.dumps({"perda_pct": "muita"})])
        assert err.value.sqlstate == "22023"

    _specialization(db, a,
                    "create table public.zz_bom (tenant_id uuid not null references public.tenants(id), id uuid not null default gen_random_uuid(), product_id uuid not null, "
                    "component_id uuid not null, quantity numeric(14,3) not null, kind text not null, primary key (tenant_id, id), "
                    "foreign key (tenant_id, product_id) references public.catalog_items(tenant_id, id), "
                    "foreign key (tenant_id, component_id) references public.catalog_items(tenant_id, id))",
                    "zz_bom", "zz_bom", ["estrutura"], scenario)


def test_lot_and_bom_specializations_coexist_in_one_organization_without_conflict(db, a, b):
    """Duas especializações com tabela própria na mesma empresa (lote ligado ao estoque, BOM ligada ao catálogo):
    campos de mesma chave sem colisão, chaves compostas, isolamento, permissão, auditoria, eventos e proteção do núcleo."""
    product = mk_item(db, a, "product", "Xarope composto")
    component, stock = mk_stock(db, a, "Princípio ativo", 0)
    reader, _, _ = db.member(a["tenant"], a["owner"], 785101, ["workorders.read"], role_key="coexist_no_catalog")
    outsider_owner = b["owner"]
    audit_before = db.admin("select count(*) from public.audit_events where tenant_id=%s and entity_type='field_definitions'", [a["tenant"]])[0][0]

    def as_user(conn, user):
        conn.execute("set local role authenticated")
        conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps({"sub": user, "aal": "aal1"})])

    with db.pooled() as conn:
        with conn.transaction(force_rollback=True):
            owner = conn.execute(SPECIALIZATION_OWNER_SQL).fetchone()[0]
            conn.execute("create table public.zz_lot (tenant_id uuid not null references public.tenants(id), unit_id uuid not null, id uuid not null default gen_random_uuid(), "
                         "stock_item_id uuid not null, kind text not null, primary key (tenant_id, id), "
                         "foreign key (tenant_id, unit_id, stock_item_id) references public.stock_items(tenant_id, unit_id, id))")
            conn.execute("create table public.zz_bom (tenant_id uuid not null references public.tenants(id), id uuid not null default gen_random_uuid(), product_id uuid not null, "
                         "component_id uuid not null, quantity numeric(14,3) not null, kind text not null, primary key (tenant_id, id), "
                         "foreign key (tenant_id, product_id) references public.catalog_items(tenant_id, id), "
                         "foreign key (tenant_id, component_id) references public.catalog_items(tenant_id, id))")
            for table in ("zz_lot", "zz_bom"):
                conn.execute(f"alter table public.{table} owner to {owner}")
            for entity, kind in (("zz_lot", "lote"), ("zz_bom", "estrutura")):
                conn.execute("insert into app.extensible_entities (entity, table_name, label, kind_column, kind_values, scope_mode, scoped_perms, required_mode, required_statuses) "
                             "values (%s,%s,%s,'kind',%s,'none','{}','on_write','{}')", [entity, entity, entity, [kind]])
                conn.execute("select app.enable_extensible_entity(%s)", [entity])
            # habilitar a segunda não pode ter alterado a primeira (idempotência e independência)
            conn.execute("select app.enable_extensible_entity('zz_lot')")

            # campos de MESMA chave com tipos diferentes em cada entidade, sem colisão
            as_user(conn, a["owner"])
            conn.execute("select public.save_field_definition(%s,'zz_lot','lote','codigo','Código do lote','text',true,null)", [a["tenant"]])
            conn.execute("select public.save_field_definition(%s,'zz_lot','lote','validade','Validade','date',true,null)", [a["tenant"]])
            conn.execute("select public.save_field_definition(%s,'zz_bom','estrutura','codigo','Revisão','number',true,null)", [a["tenant"]])
            lot_fields = conn.execute("select field_key, field_type from public.field_definitions_list(%s,'zz_lot','lote')", [a["tenant"]]).fetchall()
            bom_fields = conn.execute("select field_key, field_type from public.field_definitions_list(%s,'zz_bom','estrutura')", [a["tenant"]]).fetchall()
            assert dict(lot_fields) == {"codigo": "text", "validade": "date"} and dict(bom_fields) == {"codigo": "number"}
            # permissão: quem só lê ordens não define campos nem lista as definições das duas
            as_user(conn, reader)
            for entity, kind in (("zz_lot", "lote"), ("zz_bom", "estrutura")):
                with pytest.raises(psycopg.Error) as err:
                    with conn.transaction():
                        conn.execute("select public.save_field_definition(%s,%s,%s,'x1','X1','text',false,null)", [a["tenant"], entity, kind])
                assert err.value.sqlstate == "42501", entity
                with pytest.raises(psycopg.Error) as err:
                    with conn.transaction():
                        conn.execute("select * from public.field_definitions_list(%s,%s,%s)", [a["tenant"], entity, kind])
                assert err.value.sqlstate == "42501", entity
            # isolamento: outra empresa não enxerga as definições nem define para a empresa A
            conn.execute("reset role")
            as_user(conn, outsider_owner)
            with pytest.raises(psycopg.Error) as err:
                with conn.transaction():
                    conn.execute("select * from public.field_definitions_list(%s,'zz_lot','lote')", [a["tenant"]])
            assert err.value.sqlstate == "42501"
            with pytest.raises(psycopg.Error) as err:
                with conn.transaction():
                    conn.execute("select public.save_field_definition(%s,'zz_lot','lote','x1','X1','text',false,null)", [a["tenant"]])
            assert err.value.sqlstate == "42501"
            conn.execute("reset role")

            # dados: lote e BOM da mesma empresa, ambos apontando para o MESMO núcleo (estoque e catálogo)
            lot = conn.execute("insert into public.zz_lot (tenant_id, unit_id, stock_item_id, kind, attributes) values (%s,%s,%s,'lote',%s::jsonb) returning id",
                               [a["tenant"], a["unit"], stock, json.dumps({"codigo": "L-1", "validade": "2027-06-30"})]).fetchone()[0]
            conn.execute("insert into public.zz_bom (tenant_id, product_id, component_id, quantity, kind, attributes) values (%s,%s,%s,2,'estrutura',%s::jsonb)",
                         [a["tenant"], product, component, json.dumps({"codigo": 3})])
            assert conn.execute("select attributes_versions->>'codigo' from public.zz_lot where id=%s", [lot]).fetchone()[0] == "1"
            # a chave 'codigo' do lote (texto) não vale na BOM (número) e vice-versa: cada entidade valida pela própria definição
            for table, kind, bad in (("zz_bom", "estrutura", {"codigo": "R-A"}), ("zz_lot", "lote", {"codigo": 7, "validade": "2027-06-30"})):
                with pytest.raises(psycopg.Error) as err:
                    with conn.transaction():
                        conn.execute(f"insert into public.{table} (tenant_id, {'unit_id, stock_item_id' if table == 'zz_lot' else 'product_id, component_id, quantity'}, kind, attributes) "
                                     f"values (%s, {'%s,%s' if table == 'zz_lot' else '%s,%s,1'}, %s, %s::jsonb)",
                                     [a["tenant"], *( [a["unit"], stock] if table == "zz_lot" else [product, component]), kind, json.dumps(bad)])
                assert err.value.sqlstate in ("22023", "23514"), table
            # integridade referencial entre empresas, nas duas
            with pytest.raises(psycopg.Error) as err:
                with conn.transaction():
                    conn.execute("insert into public.zz_lot (tenant_id, unit_id, stock_item_id, kind) values (%s,%s,%s,'lote')", [b["tenant"], b["unit"], stock])
            assert err.value.sqlstate == "23503"
            with pytest.raises(psycopg.Error) as err:
                with conn.transaction():
                    conn.execute("insert into public.zz_bom (tenant_id, product_id, component_id, quantity, kind) values (%s,%s,%s,1,'estrutura')", [b["tenant"], product, component])
            assert err.value.sqlstate == "23503"
            # o núcleo não perde a proteção: o estoque com lote e o item com BOM não somem por baixo das especializações
            for sql, args in (("delete from public.stock_items where tenant_id=%s and id=%s", [a["tenant"], stock]),
                              ("delete from public.catalog_items where tenant_id=%s and id=%s", [a["tenant"], product])):
                with pytest.raises(psycopg.Error) as err:
                    with conn.transaction():
                        conn.execute(sql, args)
                assert err.value.sqlstate in ("23503", "42501", "23514"), sql
            # eventos: tipos distintos, mesma empresa, mesmo canal
            conn.execute("select app.emit_event(%s,'lots.received','zz_lot',%s,%s::jsonb)", [a["tenant"], lot, json.dumps({"stock_item_id": str(stock)})])
            conn.execute("select app.emit_event(%s,'bom.revised','zz_bom',gen_random_uuid(),%s::jsonb)", [a["tenant"], json.dumps({"product_id": str(product)})])
            counts = dict(conn.execute("select event_type, count(*) from public.outbox_events where tenant_id=%s and event_type in ('lots.received','bom.revised') group by 1", [a["tenant"]]).fetchall())
            assert counts == {"lots.received": 1, "bom.revised": 1}
            assert conn.execute("select count(*) from public.outbox_events where tenant_id=%s and event_type in ('lots.received','bom.revised')", [b["tenant"]]).fetchone()[0] == 0
            # auditoria: as três definições deixaram rastro na empresa A
            audited = conn.execute("select count(*) from public.audit_events where tenant_id=%s and entity_type='field_definitions'", [a["tenant"]]).fetchone()[0]
            assert audited - audit_before >= 3
    assert db.admin("select to_regclass('public.zz_lot'), to_regclass('public.zz_bom')")[0] == (None, None)
    assert db.admin("select count(*) from app.extensible_entities where entity in ('zz_lot','zz_bom')")[0][0] == 0
