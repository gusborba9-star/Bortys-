"""I-2: presets versionados, aditivos e idempotentes para atividades distintas."""
import json


def preset_rows(db, a, user=None):
    return db.run(
        user or a["owner"],
        "select preset_key,version,title,applied_version,fields_count,services_count,has_update,can_apply "
        "from public.activity_presets_list(%s)",
        [a["tenant"]],
    )


def apply(db, a, key, user=None):
    return db.one(
        user or a["owner"],
        "select public.apply_activity_preset(%s,%s)",
        [a["tenant"], key],
    )


def test_catalog_contains_four_versioned_activity_presets(db, a):
    rows = preset_rows(db, a)
    assert {row[0] for row in rows} == {"clinic", "pet_shop", "workshop", "laundry"}
    assert all(row[1] == 1 and row[3] == 0 and row[6] is True and row[7] is True for row in rows)
    assert all(row[4] > 0 and row[5] == 3 for row in rows)


def test_all_presets_share_the_same_core_without_duplicate_items(db, a):
    for key in ("clinic", "pet_shop", "workshop", "laundry"):
        result = apply(db, a, key)
        assert result["version"] == 1
        assert result["items_added"] == 3

    assert db.admin( "select count(*) from public.applied_activity_presets where tenant_id=%s", [a["tenant"]]) [0][0] == 4
    assert db.admin( "select count(*) from public.activity_preset_items where tenant_id=%s", [a["tenant"]]) [0][0] == 12
    assert db.admin( "select count(*) from public.catalog_items where tenant_id=%s and kind='service'", [a["tenant"]]) [0][0] == 12
    assert db.admin( "select count(*) from public.field_definitions where tenant_id=%s", [a["tenant"]])[0][0] > 15


def test_applying_the_same_preset_twice_is_idempotent_and_keeps_customizations(db, a):
    first = apply(db, a, "pet_shop")
    assert first["fields_added"] > 0 and first["items_added"] == 3

    db.run(a["owner"],
           "update public.catalog_items set price_cents=8750 where tenant_id=%s and name='Banho'",
           [a["tenant"]])
    db.run(a["owner"],
           "select public.save_field_definition(%s,'customer_asset','animal','breed','Raça preferida','text',false,null)",
           [a["tenant"]])

    applied_at_before = db.admin(
        "select applied_at from public.applied_activity_presets where tenant_id=%s and preset_key='pet_shop'",
        [a["tenant"]],
    )[0][0]
    second = apply(db, a, "pet_shop")
    applied_at_after = db.admin(
        "select applied_at from public.applied_activity_presets where tenant_id=%s and preset_key='pet_shop'",
        [a["tenant"]],
    )[0][0]
    assert applied_at_after == applied_at_before
    assert second["already_current"] is True
    assert second["fields_added"] == 0 and second["items_added"] == 0
    assert db.one(a["owner"], "select price_cents from public.catalog_items where tenant_id=%s and name='Banho'", [a["tenant"]]) == 8750
    assert db.admin(
                  "select label from public.field_definitions where tenant_id=%s and entity='customer_asset' and field_key='breed' and active",
                  [a["tenant"]])[0][0] == "Raça preferida"
    assert db.admin( "select applied_version from public.applied_activity_presets where tenant_id=%s and preset_key='pet_shop'", [a["tenant"]]) [0][0] == 1


def test_existing_catalog_items_are_linked_not_overwritten(db, a):
    item = db.one(
        a["owner"],
        "insert into public.catalog_items (tenant_id,kind,name,price_cents,duration_min,active) "
        "values (%s,'service','Consulta',9900,50,false) returning id",
        [a["tenant"]],
    )
    result = apply(db, a, "clinic")
    assert result["items_added"] == 2 and result["items_preserved"] == 1
    assert db.one(a["owner"], "select count(*) from public.catalog_items where tenant_id=%s and name='Consulta'", [a["tenant"]]) == 1
    assert db.run(a["owner"], "select price_cents,duration_min,active from public.catalog_items where tenant_id=%s and id=%s",
                  [a["tenant"], item]) == [(9900, 50, False)]


def test_new_preset_version_adds_only_missing_items_and_never_rewrites_existing_ones(db, a):
    apply(db, a, "pet_shop")
    db.run(a["owner"], "update public.catalog_items set price_cents=6400 where tenant_id=%s and name='Banho'", [a["tenant"]])
    db.run(a["owner"],
           "select public.save_field_definition(%s,'customer_asset','animal','breed','Raça personalizada','text',false,null)",
           [a["tenant"]])

    payload = {
        "fields": [
            {"entity": "customer_asset", "kind": "animal", "field_key": "coat", "label": "Pelagem",
             "field_type": "text", "required": False, "options": None},
            {"entity": "customer_asset", "kind": "animal", "field_key": "breed", "label": "Raça oficial",
             "field_type": "text", "required": False, "options": None},
        ],
        "catalog": [
            {"key": "bath", "kind": "service", "name": "Banho", "price_cents": 12000, "duration_min": 80},
            {"key": "hydration", "kind": "service", "name": "Hidratação", "price_cents": 0, "duration_min": 30},
        ],
        "recipes": [],
        "stock_rules": [],
    }
    db.admin(
        "insert into app.activity_presets (preset_key,version,title,description,sort_order,payload,published) "
        "values ('pet_shop',2,'Pet shop','Atualização aditiva de teste.',20,%s::jsonb,true)",
        [json.dumps(payload)],
    )
    assert any(row[0] == "pet_shop" and row[1] == 2 and row[6] is True for row in preset_rows(db, a))

    result = apply(db, a, "pet_shop")
    assert result["version"] == 2 and result["fields_added"] == 1
    assert result["items_added"] == 1 and result["items_preserved"] == 1
    assert db.admin( "select price_cents from public.catalog_items where tenant_id=%s and name='Banho'", [a["tenant"]]) [0][0] == 6400
    assert db.admin( "select label from public.field_definitions where tenant_id=%s and entity='customer_asset' and field_key='breed' and active",
                  [a["tenant"]])[0][0] == "Raça personalizada"
    assert db.one(a["owner"], "select count(*) from public.catalog_items where tenant_id=%s and name='Hidratação'", [a["tenant"]]) == 1
    assert db.admin( "select applied_version from public.applied_activity_presets where tenant_id=%s and preset_key='pet_shop'", [a["tenant"]]) [0][0] == 2


def test_preset_read_and_apply_permissions_are_separate_and_tenant_scoped(db, a, b):
    reader, _, _ = db.member(a["tenant"], a["owner"], 782101, ["catalog.read"], role_key="preset-reader")
    rows = preset_rows(db, a, reader)
    assert rows and all(row[7] is False for row in rows)
    db.fails("42501", reader, "select public.apply_activity_preset(%s,'clinic')", [a["tenant"]])
    db.fails("42501", b["owner"], "select public.apply_activity_preset(%s,'clinic')", [a["tenant"]])
    assert db.admin( "select count(*) from public.applied_activity_presets where tenant_id=%s", [a["tenant"]]) [0][0] == 0
