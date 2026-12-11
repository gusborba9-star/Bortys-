"""F3: registro declarativo de entidades extensíveis. Habilitar uma entidade é uma linha no registro, sem reescrever os campos."""
import json

import psycopg
import pytest

from conftest import insert
from test_custom_fields import define, list_fields


def item(db, a, kind="product", name="Item", attributes=None, user=None):
    return insert(db, user or a["owner"], "catalog_items", {
        "tenant_id": a["tenant"], "kind": kind, "name": name, "price_cents": 1000, "attributes": json.dumps(attributes or {})})


def test_registry_lists_the_three_entities_and_is_closed_to_clients(db, a):
    rows = db.run(a["owner"], "select entity, registry_version, scope_mode, required_mode from public.extensible_entities_list(%s)", [a["tenant"]])
    assert {r[0] for r in rows} == {"customer_asset", "work_order", "catalog_item"}
    assert all(r[1] == 1 for r in rows)
    with pytest.raises(psycopg.Error):
        db.run(a["owner"], "select * from app.extensible_entities")
    with pytest.raises(psycopg.Error):
        db.run(a["owner"], "update app.extensible_entities set label = 'x'")
    db.fails("42501", a["owner"], "select * from public.extensible_entities_list(%s)", [None])
    reader, _, _ = db.member(a["tenant"], a["owner"], 785001, ["workorders.read"], role_key="entity_no_catalog")
    db.fails("42501", reader, "select * from public.extensible_entities_list(%s)", [a["tenant"]])


def test_unknown_entity_and_invalid_scope_are_rejected_for_every_operation(db, a):
    db.fails("22023", a["owner"], "select public.save_field_definition(%s,'invoice','*','sku','SKU','text',false,null)", [a["tenant"]])
    db.fails("22023", a["owner"], "select * from public.field_definitions_list(%s,'invoice','*',null,null)", [a["tenant"]])
    db.fails("22023", a["owner"], "select public.deactivate_field_definition(%s,'invoice','*','sku')", [a["tenant"]])
    # tipo fora dos valores do registro, e entidade sem coluna de tipo só aceita o escopo global
    db.fails("22023", a["owner"], "select public.save_field_definition(%s,'catalog_item','drug','sku','SKU','text',false,null)", [a["tenant"]])
    db.fails("22023", a["owner"], "select public.save_field_definition(%s,'work_order','product','sku','SKU','text',false,null)", [a["tenant"]])


def test_catalog_item_fields_are_validated_versioned_and_scoped_by_kind(db, a):
    v1 = define(db, a, "catalog_item", "product", "registro", "Registro sanitário", required=True)
    define(db, a, "catalog_item", "*", "observacao", field_type="text")
    define(db, a, "catalog_item", "product", "pesavel", field_type="choice", options=["sim", "nao"])
    db.fails("23514", a["owner"], "insert into public.catalog_items (tenant_id,kind,name,price_cents) values (%s,'product','Sem registro',100)", [a["tenant"]])
    good = item(db, a, "product", "Dipirona", {"registro": "MS-123", "pesavel": "nao"})
    assert db.one(a["owner"], "select attributes_versions->>'registro' from public.catalog_items where id=%s", [good]) == str(v1) == "1"
    db.fails("22023", a["owner"], "insert into public.catalog_items (tenant_id,kind,name,price_cents,attributes) values (%s,'product','Opção ruim',100,%s::jsonb)",
             [a["tenant"], json.dumps({"registro": "x", "pesavel": "talvez"})])
    # o campo do produto não vale para serviço; o global vale para os dois
    svc = item(db, a, "service", "Consulta", {"observacao": "ok"})
    assert svc
    db.fails("22023", a["owner"], "insert into public.catalog_items (tenant_id,kind,name,price_cents,attributes) values (%s,'service','Serviço',100,%s::jsonb)",
             [a["tenant"], json.dumps({"registro": "x"})])
    # nova versão não reescreve o histórico; desativar preserva o valor
    assert define(db, a, "catalog_item", "product", "registro", "Registro ANVISA", required=True) == 2
    assert db.one(a["owner"], "select attributes_versions->>'registro' from public.catalog_items where id=%s", [good]) == "1"
    assert db.one(a["owner"], "select public.deactivate_field_definition(%s,'catalog_item','product','registro')", [a["tenant"]])
    db.run(a["owner"], "update public.catalog_items set price_cents = 1500 where id=%s", [good])
    assert db.one(a["owner"], "select attributes->>'registro' from public.catalog_items where id=%s", [good]) == "MS-123"


def test_catalog_item_fields_follow_permissions_and_tenant_isolation(db, a, b):
    define(db, a, "catalog_item", "product", "lote_padrao", "Lote padrão")
    reader, _, _ = db.member(a["tenant"], a["owner"], 785002, ["catalog.read"], role_key="entity_catalog_reader")
    assert [r[2] for r in list_fields(db, a, "catalog_item", "__all__", user=reader)] == ["lote_padrao"]
    db.fails("42501", reader, "select public.save_field_definition(%s,'catalog_item','product','x1','X1','text',false,null)", [a["tenant"]])
    db.fails("42501", b["owner"], "select * from public.field_definitions_list(%s,'catalog_item','__all__',null,null)", [a["tenant"]])
    assert list_fields(db, b, "catalog_item", "__all__", user=b["owner"]) == []
    # a mesma chave em outra empresa é independente
    define(db, b, "catalog_item", "product", "lote_padrao", "Outro rótulo", user=b["owner"])
    assert db.admin("select count(*) from public.field_definitions where field_key='lote_padrao' and entity='catalog_item'")[0][0] == 2


def test_registry_declares_events_the_automation_engine_consumes(db):
    handled = {r[0] for r in db.admin("select event_type from app.event_handlers where consumer = 'automation_rules'")}
    declared = {e for (events,) in db.admin("select events from app.extensible_entities") for e in events}
    assert declared and declared <= handled


def test_core_does_not_depend_on_the_four_initial_presets(db, a):
    assert db.admin("select count(*) from public.applied_activity_presets where tenant_id=%s", [a["tenant"]])[0][0] == 0
    define(db, a, "catalog_item", "product", "ean", "EAN")
    assert item(db, a, "product", "Sem preset", {"ean": "789"})


def test_presets_and_custom_entity_fields_compose_and_preserve_each_other(db, a):
    define(db, a, "catalog_item", "product", "controlado", field_type="choice", options=["sim", "nao"])
    own = item(db, a, "product", "Item da empresa", {"controlado": "sim"})
    db.one(a["owner"], "select public.apply_activity_preset(%s,'pet_shop')", [a["tenant"]])
    db.one(a["owner"], "select public.apply_activity_preset(%s,'workshop')", [a["tenant"]])
    assert db.admin("select count(*) from public.applied_activity_presets where tenant_id=%s", [a["tenant"]])[0][0] == 2
    assert [r[2] for r in list_fields(db, a, "catalog_item", "__all__") if r[8]] == ["controlado"]
    assert db.one(a["owner"], "select attributes->>'controlado' from public.catalog_items where id=%s", [own]) == "sim"


def test_new_entity_is_enabled_by_registry_row_alone_without_rewriting_field_functions(db, a):
    """Entidade de teste (candidata a fornecedor/contrato) habilitada numa transação descartada: nada do núcleo muda."""
    user = a["owner"]
    with db.pooled() as conn:
        with conn.transaction(force_rollback=True):
            conn.execute("create table public.zz_extension_probe (tenant_id uuid not null references public.tenants(id), id uuid not null default gen_random_uuid(), "
                         "kind text not null, status text not null default 'open', primary key (tenant_id, id))")
            owner = conn.execute("select proowner::regrole::text from pg_proc where oid = 'app.enable_extensible_entity(text)'::regprocedure").fetchone()[0]
            conn.execute(f"alter table public.zz_extension_probe owner to {owner}")
            conn.execute("insert into app.extensible_entities (entity, table_name, label, kind_column, kind_values, scope_mode, scoped_perms, required_mode, required_statuses) "
                         "values ('probe', 'zz_extension_probe', 'Entidade de teste', 'kind', '{aa,bb}', 'unit', '{workorders.read}', 'on_status', '{closed}')")
            conn.execute("select app.enable_extensible_entity('probe')")
            conn.execute("select app.enable_extensible_entity('probe')")  # idempotente
            conn.execute("set local role authenticated")
            conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps({"sub": user, "aal": "aal1"})])
            version = conn.execute("select public.save_field_definition(%s,'probe','aa','codigo','Código','text',true,null)", [a["tenant"]]).fetchone()[0]
            assert version == 1
            conn.execute("reset role")
            conn.execute("insert into public.zz_extension_probe (tenant_id, kind) values (%s,'aa')", [a["tenant"]])  # obrigatório só no status 'closed'
            with pytest.raises(psycopg.Error) as err:
                with conn.transaction():
                    conn.execute("update public.zz_extension_probe set status='closed' where tenant_id=%s", [a["tenant"]])
            assert err.value.sqlstate == "23514"
            with pytest.raises(psycopg.Error) as err:
                with conn.transaction():
                    conn.execute("update public.zz_extension_probe set attributes = %s::jsonb where tenant_id=%s", [json.dumps({"inexistente": 1}), a["tenant"]])
            assert err.value.sqlstate == "22023"
            conn.execute("update public.zz_extension_probe set attributes = %s::jsonb, status='closed' where tenant_id=%s", [json.dumps({"codigo": "A-1"}), a["tenant"]])
            assert conn.execute("select attributes_versions->>'codigo' from public.zz_extension_probe").fetchone()[0] == "1"
    assert db.admin("select count(*) from app.extensible_entities where entity='probe'")[0][0] == 0
    assert db.admin("select to_regclass('public.zz_extension_probe')")[0][0] is None


def test_json_null_options_are_treated_as_absent(db, a):
    """Um cliente web envia p_options como JSON null (jsonb 'null'); em campo que não é lista isso equivale a ausente."""
    assert db.run(a["owner"], "select public.save_field_definition(%s,'catalog_item','product','json_nulo','JSON nulo','text',false,'null'::jsonb)", [a["tenant"]])[0][0] == 1
