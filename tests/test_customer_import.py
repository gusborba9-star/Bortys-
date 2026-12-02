"""Importação de clientes por planilha: confere, não repete, respeita a carteira e se desfaz."""
import json

import psycopg
import pytest

from conftest import uid
from test_customer_portfolio import WORK, count, patient, provision  # noqa: F401

IMPORT = WORK + ["customers.import"]


def rows(*items):
    return json.dumps([{"name": n, "phone": p, "email": e} for n, p, e in items])


def begin(db, user, tenant, total=10, source="clientes.csv"):
    return db.one(user, "select public.start_customer_import(%s, %s, %s)", [tenant, source, total])


def load(db, user, tenant, batch, data):
    return db.run(user, "select * from public.import_customers(%s, %s, null, %s::jsonb)", [tenant, batch, data])[0]


def match(db, user, tenant, data):
    return db.run(user, "select ord, customer_name, matched_by from public.customer_match(%s, %s::jsonb)", [tenant, data])


@pytest.fixture
def shop(db):
    """Empresa que compartilha clientes, com uma pessoa que importa e outra que só atende."""
    tenant, owner, _ = provision(db, "shared")
    importer, _, _ = db.member(tenant, owner, 701001, IMPORT, role_key="importa")
    clerk, _, _ = db.member(tenant, owner, 701002, WORK, role_key="atende")
    return {"tenant": tenant, "owner": owner, "importer": importer, "clerk": clerk}


def test_a_spreadsheet_is_imported_and_the_repeated_rows_are_not(db, shop):
    s = shop
    batch = begin(db, s["importer"], s["tenant"])
    data = rows(("Maria Souza", "(11) 91234-5678", "maria@exemplo.test"), ("João Lima", "", ""),
                ("Maria S.", "", "MARIA@exemplo.test"),  # mesmo e-mail em outra linha
                ("Ana", "+55 11 93333-4444", None))
    assert tuple(load(db, s["importer"], s["tenant"], batch, data)) == (3, 1)
    assert count(db, s["owner"], "customers", "import_id = %s", [batch]) == 3
    # a mesma planilha de novo não cadastra ninguém, nem a linha que só tem nome
    assert tuple(load(db, s["importer"], s["tenant"], batch, data)) == (0, 4)
    assert count(db, s["owner"], "customers", "import_id = %s", [batch]) == 3
    # nome igual mas com contato diferente é outra pessoa
    assert tuple(load(db, s["importer"], s["tenant"], batch, rows(("João Lima", "11 97777-0000", "")))) == (1, 0)


def test_the_match_rules_email_phone_with_name_and_phone_alone(db, shop):
    s = shop
    batch = begin(db, s["importer"], s["tenant"])
    load(db, s["importer"], s["tenant"], batch, rows(("Maria Souza", "(11) 91234-5678", "maria@exemplo.test")))
    found = match(db, s["importer"], s["tenant"], rows(
        ("Outra", "", " Maria@Exemplo.test "),             # e-mail igual, caixa e espaços diferentes
        ("maria  souza", "+55 11 91234-5678", ""),          # telefone igual (com país) e mesmo nome
        ("Mãe da Maria", "11912345678", ""),                 # só o telefone coincide: família, avisa e não bloqueia
        ("Pessoa nova", "11 98888-7777", "nova@exemplo.test"),
        ("Telefone curto", "123", "")))
    assert [(r[0], r[2]) for r in found] == [(1, "email"), (2, "phone_same_name"), (3, "phone")]
    assert [r[2] for r in match(db, s["importer"], s["tenant"], rows(("Maria Souza", "", "")))] == []  # a Maria tem contato
    # telefone curto demais não serve de chave
    load(db, s["importer"], s["tenant"], batch, rows(("Linha Fixa", "1234567", "")))
    assert match(db, s["importer"], s["tenant"], rows(("Outro Nome", "1234567", ""))) == []
    assert load(db, s["importer"], s["tenant"], batch, rows(
        ("Mãe da Maria", "11912345678", ""), ("Pessoa nova", "", "nova@exemplo.test"))) == (2, 0)


def test_repeated_rows_inside_one_file_and_across_parts_count_once(db, shop):
    s = shop
    batch = begin(db, s["importer"], s["tenant"])
    same = ("Rui", "11 95555-1111", "rui@exemplo.test")
    assert tuple(load(db, s["importer"], s["tenant"], batch, rows(same, same, ("Rui", "11 95555-1111", "")))) == (1, 2)
    assert tuple(load(db, s["importer"], s["tenant"], batch, rows(same))) == (0, 1)
    assert count(db, s["owner"], "customers", "import_id = %s", [batch]) == 1
    # linhas só com nome: a segunda, na mesma parte, é a mesma pessoa
    assert tuple(load(db, s["importer"], s["tenant"], batch, rows(("Solo", "", ""), ("  SOLO ", "", ""), ("Solo", "", "")))) == (1, 2)


def test_only_who_may_import_imports_and_only_in_their_own_company(db, shop):
    s = shop
    other, other_owner, _ = provision(db, "shared")
    batch = begin(db, s["importer"], s["tenant"])
    data = rows(("X", "", ""))
    for sql, params in [
        ("select public.start_customer_import(%s, 'a.csv', 1)", [s["tenant"]]),
        ("select * from public.import_customers(%s, %s, null, %s::jsonb)", [s["tenant"], batch, data]),
        ("select * from public.customer_match(%s, %s::jsonb)", [s["tenant"], data]),
        ("select public.finish_customer_import(%s, %s, 0)", [s["tenant"], batch]),
        ("select * from public.undo_customer_import(%s, %s)", [s["tenant"], batch]),
    ]:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.run(s["clerk"], sql, params)  # atende, mas não importa
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.run(other_owner, sql, params)  # de outra empresa
    # uma importação aberta por uma pessoa não aceita linhas de outra
    second, _, _ = db.member(s["tenant"], s["owner"], 701003, IMPORT, role_key="importa2")
    with pytest.raises(psycopg.errors.InvalidParameterValue, match="unknown or finished import"):
        load(db, second, s["tenant"], batch, data)
    # quem audita enxerga a importação de outra pessoa, mas também não grava nela
    with pytest.raises(psycopg.errors.InvalidParameterValue, match="unknown or finished import"):
        load(db, s["owner"], s["tenant"], batch, data)
    assert count(db, s["owner"], "customers", "import_id = %s", [batch]) == 0


def test_the_limits_and_the_bad_rows_are_refused(db, shop):
    s = shop
    batch = begin(db, s["importer"], s["tenant"])
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        load(db, s["importer"], s["tenant"], batch, json.dumps([{"name": "x"}] * 501))
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        match(db, s["importer"], s["tenant"], json.dumps([{"name": "x"}] * 1001))
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        load(db, s["importer"], s["tenant"], batch, rows(("   ", "1", "")))  # sem nome
    for bad in (0, 100001):
        with pytest.raises(psycopg.errors.InvalidParameterValue):
            begin(db, s["importer"], s["tenant"], total=bad)
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        begin(db, s["importer"], s["tenant"], source="  ")
    with pytest.raises(psycopg.Error):
        load(db, s["importer"], s["tenant"], batch, rows(("Fulano", "1" * 41, "")))  # telefone grande demais
    db.run(s["importer"], "select public.finish_customer_import(%s, %s, 2)", [s["tenant"], batch])
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        load(db, s["importer"], s["tenant"], batch, rows(("Depois", "", "")))  # importação já fechada


def test_in_a_clinic_the_importer_owns_what_was_imported_and_never_learns_about_other_portfolios(db):
    tenant, owner, _ = provision(db, "by_professional")
    d1, _, _ = db.member(tenant, owner, 701101, IMPORT, role_key="m1")
    d2, _, _ = db.member(tenant, owner, 701102, IMPORT, role_key="m2")
    db.run(d1, "insert into public.customers (tenant_id, id, name, email) values (%s, gen_random_uuid(), 'Paciente do 1', 'paciente@exemplo.test')", [tenant])
    b2 = begin(db, d2, tenant)
    # o profissional 2 não enxerga o paciente do 1: nada coincide e o cadastro dele é novo
    assert match(db, d2, tenant, rows(("Paciente do 1", "", "paciente@exemplo.test"))) == []
    assert tuple(load(db, d2, tenant, b2, rows(("Paciente do 1", "", "paciente@exemplo.test"), ("Outro", "", "")))) == (2, 0)
    assert count(db, d2, "customers") == 2 and count(db, d1, "customers") == 1
    assert count(db, d2, "customer_relationships") == 2
    # o profissional 1 só vê o que é dele
    assert count(db, d1, "customers", "import_id is not null") == 0


def test_undoing_removes_what_nobody_touched_and_keeps_the_rest(db, shop):
    s = shop
    batch = begin(db, s["importer"], s["tenant"])
    load(db, s["importer"], s["tenant"], batch, rows(("A", "", "a@x.test"), ("B", "", "b@x.test"), ("C", "", "c@x.test")))
    b = db.one(s["owner"], "select id from public.customers where import_id = %s and name = 'B'", [batch])
    db.run(s["owner"], "insert into public.customer_assets (tenant_id, customer_id, kind, label) values (%s, %s, 'animal', 'Rex')", [s["tenant"], b])
    other_batch = begin(db, s["importer"], s["tenant"])
    load(db, s["importer"], s["tenant"], other_batch, rows(("De outra planilha", "", "o@x.test")))
    # quem atende não desfaz; quem importou, sim
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(s["clerk"], "select * from public.undo_customer_import(%s, %s)", [s["tenant"], batch])
    assert tuple(db.run(s["importer"], "select * from public.undo_customer_import(%s, %s)", [s["tenant"], batch])[0]) == (2, 1)
    assert [r[0] for r in db.run(s["owner"], "select name from public.customers where import_id = %s", [batch])] == ["B"]
    assert count(db, s["owner"], "customers", "import_id = %s", [other_batch]) == 1  # a outra importação fica
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        db.run(s["importer"], "select * from public.undo_customer_import(%s, %s)", [s["tenant"], batch])
    audit = db.run(s["owner"], "select after from public.audit_events where tenant_id = %s "
                               "and action = 'customer_import_undone'", [s["tenant"]])
    assert len(audit) == 1 and audit[0][0] == {"removed": 2, "kept": 1}


def test_who_audits_sees_and_undoes_anothers_import_but_a_plain_importer_does_not(db, shop):
    s = shop
    batch = begin(db, s["importer"], s["tenant"])
    load(db, s["importer"], s["tenant"], batch, rows(("Z", "", "z@x.test")))
    plain, _, _ = db.member(s["tenant"], s["owner"], 701004, IMPORT, role_key="importa3")
    assert count(db, plain, "customer_imports") == 0
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        db.run(plain, "select * from public.undo_customer_import(%s, %s)", [s["tenant"], batch])
    assert count(db, s["importer"], "customer_imports") == 1
    assert count(db, s["owner"], "customer_imports") == 1  # a dona audita
    assert tuple(db.run(s["owner"], "select * from public.undo_customer_import(%s, %s)", [s["tenant"], batch])[0]) == (1, 0)
