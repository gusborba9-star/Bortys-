"""I-1: campos personalizados validados, versionados e isolados por empresa/entidade."""
import json

import psycopg
import pytest

from conftest import insert


def define(db, a, entity, kind, key, label=None, field_type="text", required=False, options=None, user=None):
    return db.one(
        user or a["owner"],
        "select public.save_field_definition(%s,%s,%s,%s,%s,%s,%s,%s::jsonb)",
        [a["tenant"], entity, kind, key, label or key.replace("_", " ").title(), field_type, required,
         json.dumps(options) if options is not None else None],
    )


def list_fields(db, a, entity="customer_asset", kind="*", unit=None, legal_entity=None, user=None):
    return db.run(
        user or a["owner"],
        "select id,kind,field_key,label,field_type,required,options,version,active "
        "from public.field_definitions_list(%s,%s,%s,%s,%s)",
        [a["tenant"], entity, kind, unit, legal_entity],
    )


def asset(db, a, kind="animal", attributes=None, user=None):
    return insert(db, user or a["owner"], "customer_assets", {
        "tenant_id": a["tenant"], "customer_id": a["customer"], "kind": kind,
        "label": "Item de teste", "attributes": json.dumps(attributes or {}),
    })


def order(db, a, status="open"):
    owner = a["owner"]
    quote = insert(db, owner, "quotes", {"tenant_id": a["tenant"], "unit_id": a["unit"], "customer_id": a["customer"]})
    insert(db, owner, "quote_lines", {"tenant_id": a["tenant"], "unit_id": a["unit"], "quote_id": quote,
                                      "description": "Serviço", "quantity": 1, "unit_price_cents": 1000})
    db.run(owner, "update public.quotes set status = 'sent', valid_until = now() + interval '1 day' where id = %s", [quote])
    db.run(owner, "update public.quotes set status = 'approved' where id = %s", [quote])
    work_order = insert(db, owner, "work_orders", {"tenant_id": a["tenant"], "unit_id": a["unit"],
                                                    "customer_id": a["customer"], "quote_id": quote})
    if status != "open":
        db.run(owner, "update public.work_orders set status = %s where id = %s", [status, work_order])
    return work_order


def test_customer_asset_fields_are_required_typed_and_versioned(db, a):
    v1 = define(db, a, "customer_asset", "animal", "breed", "Raça", required=True)
    asset_id = asset(db, a, "animal", {"breed": "Labrador"})
    assert db.one(a["owner"], "select attributes_versions->>'breed' from public.customer_assets where id=%s", [asset_id]) == str(v1) == "1"

    v2 = define(db, a, "customer_asset", "animal", "breed", "Raça do animal", required=True)
    assert v2 == 2
    assert db.one(a["owner"], "select attributes_versions->>'breed' from public.customer_assets where id=%s", [asset_id]) == "1"
    db.run(a["owner"], "update public.customer_assets set attributes=%s::jsonb where id=%s",
           [json.dumps({"breed": "Beagle"}), asset_id])
    assert db.one(a["owner"], "select attributes_versions->>'breed' from public.customer_assets where id=%s", [asset_id]) == "2"
    assert max(row[7] for row in list_fields(db, a, kind="animal")) == 2


def test_required_fields_are_scoped_by_asset_kind_and_wildcard(db, a):
    define(db, a, "customer_asset", "animal", "breed", required=True)
    vehicle = asset(db, a, "vehicle", {})
    assert vehicle
    db.fails("23514", a["owner"],
             "insert into public.customer_assets (tenant_id,customer_id,kind,label,attributes) values (%s,%s,'animal','Rex','{}'::jsonb)",
             [a["tenant"], a["customer"]])
    define(db, a, "customer_asset", "*", "serial_number", required=True)
    db.fails("23514", a["owner"],
             "insert into public.customer_assets (tenant_id,customer_id,kind,label,attributes) values (%s,%s,'vehicle','Carro','{}'::jsonb)",
             [a["tenant"], a["customer"]])
    assert asset(db, a, "vehicle", {"serial_number": "VIN-123"})


@pytest.mark.parametrize("bad", [
    {"mileage": "100"},
    {"mileage": 1500000000000},
    {"unknown_field": "x"},
])
def test_new_and_changed_values_must_match_active_definitions(db, a, bad):
    define(db, a, "customer_asset", "vehicle", "mileage", field_type="number")
    db.fails("22023", a["owner"],
             "insert into public.customer_assets (tenant_id,customer_id,kind,label,attributes) values (%s,%s,'vehicle','Carro',%s::jsonb)",
             [a["tenant"], a["customer"], json.dumps(bad)])


def test_choice_options_and_type_changes_are_rejected_when_invalid(db, a):
    define(db, a, "customer_asset", "animal", "temperament", field_type="choice", options=["calmo", "ativo"])
    db.fails("22023", a["owner"],
             "insert into public.customer_assets (tenant_id,customer_id,kind,label,attributes) values (%s,%s,'animal','Rex',%s::jsonb)",
             [a["tenant"], a["customer"], json.dumps({"temperament": "agressivo"})])
    db.fails("22023", a["owner"], "select public.save_field_definition(%s,'customer_asset','animal','temperament','Temperamento','number',false,null)",
             [a["tenant"]])
    db.fails("22023", a["owner"], "select public.save_field_definition(%s,'customer_asset','animal','choices','Escolha','choice',false,'[1,2]'::jsonb)",
             [a["tenant"]])


def test_deactivated_field_preserves_history_but_cannot_be_changed(db, a):
    define(db, a, "customer_asset", "animal", "chip", required=False)
    asset_id = asset(db, a, "animal", {"chip": "123"})
    assert db.one(a["owner"], "select public.deactivate_field_definition(%s,'customer_asset','animal','chip')", [a["tenant"]])
    db.run(a["owner"], "update public.customer_assets set label='Rex atualizado' where id=%s", [asset_id])
    assert db.one(a["owner"], "select attributes->>'chip' from public.customer_assets where id=%s", [asset_id]) == "123"
    # o valor histórico pode ser reenviado igual, mas não alterado nem acompanhado de campo novo/inativo
    db.run(a["owner"], "update public.customer_assets set attributes=%s::jsonb where id=%s", [json.dumps({"chip": "123"}), asset_id])
    db.fails("22023", a["owner"], "update public.customer_assets set attributes=%s::jsonb where id=%s",
             [json.dumps({"chip": "456"}), asset_id])
    db.fails("22023", a["owner"], "update public.customer_assets set attributes=%s::jsonb where id=%s",
             [json.dumps({"chip": "123", "breed": "Beagle"}), asset_id])
    assert db.one(a["owner"], "select attributes->>'chip' from public.customer_assets where id=%s", [asset_id]) == "123"

def test_work_order_required_fields_are_checked_before_execution(db, a):
    define(db, a, "work_order", "*", "inspection", "Inspeção", required=True)
    work_order = order(db, a)
    db.fails("23514", a["owner"], "update public.work_orders set status='in_progress' where id=%s", [work_order])
    db.run(a["owner"], 'update public.work_orders set attributes=$${"inspection":"ok"}$$::jsonb where id=%s', [work_order])
    db.run(a["owner"], "update public.work_orders set status='in_progress' where id=%s", [work_order])
    assert db.one(a["owner"], "select attributes_versions->>'inspection' from public.work_orders where id=%s", [work_order]) == "1"


def test_work_order_fields_reject_invalid_kind_and_type(db, a):
    db.fails("22023", a["owner"],
             "select public.save_field_definition(%s,'work_order','animal','serial','Serial','text',false,null)",
             [a["tenant"]])
    define(db, a, "work_order", "*", "hours", field_type="number")
    work_order = order(db, a)
    db.fails("22023", a["owner"],
             'update public.work_orders set attributes=$${"hours":"2"}$$::jsonb where id=%s', [work_order])



def test_date_fields_reject_impossible_calendar_dates_and_accept_leap_days(db, a):
    define(db, a, "customer_asset", "vehicle", "inspection_date", field_type="date")
    db.fails(
        "22023", a["owner"],
        "insert into public.customer_assets (tenant_id,customer_id,kind,label,attributes) values (%s,%s,'vehicle','Carro',%s::jsonb)",
        [a["tenant"], a["customer"], json.dumps({"inspection_date": "2025-02-29"})],
    )
    valid = asset(db, a, "vehicle", {"inspection_date": "2024-02-29"})
    assert db.one(a["owner"], "select attributes->>'inspection_date' from public.customer_assets where id=%s", [valid]) == "2024-02-29"

def test_field_definitions_require_catalog_write_and_are_not_directly_readable(db, a):
    reader, _, _ = db.member(a["tenant"], a["owner"], 781001, ["catalog.read"], role_key="catalog_reader")
    db.fails("42501", reader,
             "select public.save_field_definition(%s,'customer_asset','animal','breed','Raça','text',false,null)",
             [a["tenant"]])
    define(db, a, "customer_asset", "animal", "breed")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(reader, "select * from public.field_definitions")
    assert list_fields(db, a, kind="__all__", user=reader)


def test_field_definition_reads_follow_customer_and_unit_permissions(db, a):
    legal_entity = db.admin("select legal_entity_id from public.customers where id=%s", [a["customer"]])[0][0]
    customer_reader, _, _ = db.member(a["tenant"], a["owner"], 781002, ["customers.read"], role_key="customer_reader")
    define(db, a, "customer_asset", "animal", "breed")
    assert list_fields(db, a, kind="animal", legal_entity=legal_entity, user=customer_reader)
    db.fails("42501", customer_reader,
             "select * from public.field_definitions_list(%s,'work_order','*',%s,null)", [a["tenant"], a["unit"]])

    order_reader, _, _ = db.member(a["tenant"], a["owner"], 781003, ["workorders.read"], role_key="order_reader")
    define(db, a, "work_order", "*", "inspection")
    assert list_fields(db, a, entity="work_order", unit=a["unit"], user=order_reader)


def test_tenant_isolation_direct_grants_and_function_security(db, a):
    other, other_owner, _ = __import__("test_customer_portfolio").provision(db, "shared")
    define(db, a, "customer_asset", "animal", "breed")
    db.fails("42501", other_owner,
             "select * from public.field_definitions_list(%s,'customer_asset','__all__',null,null)",
             [a["tenant"]])
    checks = db.admin("""
      select
        (select relrowsecurity from pg_class where oid='public.field_definitions'::regclass),
        has_table_privilege('anon','public.field_definitions','select'),
        has_table_privilege('authenticated','public.field_definitions','select'),
        has_function_privilege('anon','public.field_definitions_list(uuid,text,text,uuid,uuid)','execute'),
        has_function_privilege('authenticated','public.field_definitions_list(uuid,text,text,uuid,uuid)','execute'),
        has_function_privilege('anon','public.save_field_definition(uuid,text,text,text,text,text,boolean,jsonb)','execute'),
        has_function_privilege('authenticated','public.save_field_definition(uuid,text,text,text,text,text,boolean,jsonb)','execute'),
        has_function_privilege('authenticated','app.validate_custom_fields()','execute')
    """)[0]
    assert checks == (True, False, False, False, True, False, True, False)
