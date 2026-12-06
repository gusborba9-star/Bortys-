"""Origem do dado: sistema de origem e código anterior guardados, reimportação por código, origem imutável."""
import json

import psycopg
import pytest

from test_customer_import import IMPORT, count, provision, shop  # noqa: F401


def start(db, user, tenant, system="Sistema Antigo", total=10):
    return db.one(user, "select public.start_customer_import(%s, 'clientes.csv', %s, %s)", [tenant, total, system])


def coded(*items):
    return json.dumps([{"name": n, "phone": p, "email": e, "code": c} for n, p, e, c in items])


def load(db, user, tenant, batch, data, fill=False):
    return db.run(user, "select * from public.import_customers(%s, %s, null, %s::jsonb, %s)", [tenant, batch, data, fill])[0]


def test_origin_and_code_are_kept_on_the_record(db, shop):
    s = shop
    batch = start(db, s["importer"], s["tenant"])
    assert tuple(load(db, s["importer"], s["tenant"], batch, coded(("Maria", "", "", "A-1"), ("João", "", "", None)))[:2]) == (2, 0)
    rows = db.run(s["owner"], "select name, source_system, source_code from public.customers where import_id = %s order by name", [batch])
    assert [tuple(r) for r in rows] == [("João", "Sistema Antigo", None), ("Maria", "Sistema Antigo", "A-1")]


def test_a_code_needs_a_source_system(db, shop):
    s = shop
    batch = start(db, s["importer"], s["tenant"], system=None)
    with pytest.raises(psycopg.Error) as err:
        load(db, s["importer"], s["tenant"], batch, coded(("Maria", "", "", "A-1")))
    assert err.value.sqlstate == "22023"
    # sem código, a importação sem sistema segue como sempre
    assert tuple(load(db, s["importer"], s["tenant"], batch, coded(("Maria", "", "", None)))[:2]) == (1, 0)


def test_reimport_recognizes_by_code_even_when_name_phone_and_email_changed(db, shop):
    s = shop
    first = start(db, s["importer"], s["tenant"])
    load(db, s["importer"], s["tenant"], first, coded(("Maria Souza", "11 91234-5678", "maria@exemplo.test", "A-1")))
    second = start(db, s["importer"], s["tenant"])
    data = coded(("Maria S. Lima", "11 98888-0000", "outra@exemplo.test", " a-1 "))  # caixa e espaços diferentes
    found = db.run(s["importer"], "select ord, matched_by from public.customer_match(%s, %s::jsonb, 'sistema antigo')", [s["tenant"], data])
    assert [tuple(r) for r in found] == [(1, "code")]
    assert tuple(load(db, s["importer"], s["tenant"], second, data)[:2]) == (0, 1)
    assert count(db, s["owner"], "customers", "name = 'Maria S. Lima'") == 0


def test_the_same_code_in_another_system_is_another_customer(db, shop):
    s = shop
    first = start(db, s["importer"], s["tenant"], system="Sistema A")
    load(db, s["importer"], s["tenant"], first, coded(("Maria", "", "", "1")))
    second = start(db, s["importer"], s["tenant"], system="Sistema B")
    assert tuple(load(db, s["importer"], s["tenant"], second, coded(("Pedro", "", "", "1")))[:2]) == (1, 0)


def test_a_repeated_code_inside_the_sheet_keeps_the_first(db, shop):
    s = shop
    batch = start(db, s["importer"], s["tenant"])
    assert tuple(load(db, s["importer"], s["tenant"], batch, coded(("Maria", "", "", "7"), ("Mariana", "", "", "7")))[:2]) == (1, 1)


def test_fill_completes_empty_fields_of_who_was_recognized_by_code(db, shop):
    s = shop
    first = start(db, s["importer"], s["tenant"])
    load(db, s["importer"], s["tenant"], first, coded(("Maria", "", "", "A-1")))
    second = start(db, s["importer"], s["tenant"])
    created, skipped, filled = load(db, s["importer"], s["tenant"], second,
                                    coded(("Maria", "11 91234-5678", "maria@exemplo.test", "A-1")), fill=True)
    assert (created, skipped, filled) == (0, 0, 1)
    assert db.one(s["owner"], "select email from public.customers where source_code = 'A-1'", []) == "maria@exemplo.test"


def test_a_merged_customer_is_not_a_target_of_the_code(db, shop):
    s = shop
    batch = start(db, s["importer"], s["tenant"])
    load(db, s["importer"], s["tenant"], batch, coded(("Maria", "", "", "A-1"), ("Pedro", "", "", "B-2")))
    keep = db.one(s["owner"], "select id::text from public.customers where source_code = 'A-1'", [])
    gone = db.one(s["owner"], "select id::text from public.customers where source_code = 'B-2'", [])
    db.run(s["owner"], "select public.merge_customers(%s, %s, %s, null)", [s["tenant"], keep, gone])
    data = coded(("Pedro Novo", "", "", "B-2"))
    assert db.run(s["importer"], "select * from public.customer_match(%s, %s::jsonb, 'Sistema Antigo')", [s["tenant"], data]) == []


def test_origin_cannot_be_changed_or_erased(db, shop):
    s = shop
    batch = start(db, s["importer"], s["tenant"])
    load(db, s["importer"], s["tenant"], batch, coded(("Maria", "", "", "A-1")))
    for sql in ("update public.customers set source_code = 'X' where source_code = 'A-1'",
                "update public.customers set source_system = null, source_code = null where source_code = 'A-1'",
                "update public.customers set source_system = 'Outro' where source_code = 'A-1'"):
        with pytest.raises(psycopg.Error) as err:
            db.run(s["owner"], sql, [])
        assert err.value.sqlstate == "23514"


def test_the_origin_is_stored_with_the_import_and_undo_removes_the_customers(db, shop):
    s = shop
    batch = start(db, s["importer"], s["tenant"], system="  Sistema Antigo ")
    assert db.one(s["importer"], "select source_system from public.customer_imports where id = %s", [batch]) == "Sistema Antigo"
    load(db, s["importer"], s["tenant"], batch, coded(("Maria", "", "", "A-1")))
    db.run(s["importer"], "select * from public.undo_customer_import(%s, %s)", [s["tenant"], batch])
    assert count(db, s["owner"], "customers", "source_code = 'A-1'") == 0


def test_an_overlong_system_or_code_is_refused(db, shop):
    s = shop
    with pytest.raises(psycopg.Error) as err:
        start(db, s["importer"], s["tenant"], system="x" * 81)
    assert err.value.sqlstate == "22023"
    batch = start(db, s["importer"], s["tenant"])
    with pytest.raises(psycopg.Error) as err:
        load(db, s["importer"], s["tenant"], batch, coded(("Maria", "", "", "c" * 121)))
    assert err.value.sqlstate == "22023"
