"""Unir cadastros duplicados: por vínculo, sem reescrever histórico, respeitando carteira e empresa legal, e reversível."""
import itertools
import uuid

import psycopg
import pytest

from conftest import insert, uid
from test_customer_portfolio import WORK, provision  # noqa: F401

MERGER = WORK + ["customers.merge", "followups.work", "followups.manage"]
_n = itertools.count(1)
MERGE = "select public.merge_customers(%s, %s, %s, %s)"


def add(db, who, tenant, name, email=None, phone=None):
    cid = str(uuid.uuid4())
    db.run(who, "insert into public.customers (tenant_id, id, name, email, phone) values (%s, %s, %s, %s, %s)",
           [tenant, cid, name, email, phone])
    return cid


@pytest.fixture
def case(db):
    tenant, owner, unit = provision(db, "shared")
    k = next(_n) * 10
    who, _, _ = db.member(tenant, owner, 760001 + k, MERGER, role_key=f"uniao{k}")
    a = add(db, who, tenant, "Maria Silva", "maria@exemplo.test", None)
    b = add(db, who, tenant, "Maria S.", "MARIA@exemplo.test", "11 98888-7777")
    return dict(tenant=tenant, owner=owner, unit=unit, who=who, a=a, b=b)


def row(db, c, cid):
    return db.admin("select merged_into, name, email, phone from public.customers where id = %s", [cid])[0]


def test_candidates_find_pairs_by_email_and_phone_with_same_name(db, case):
    c = case
    d = add(db, c["who"], c["tenant"], "João Pereira", None, "(11) 97777-1111")
    e = add(db, c["who"], c["tenant"], "joão pereira", None, "11977771111")
    add(db, c["who"], c["tenant"], "Outro", None, "11977771111")  # mesmo telefone, outro nome: não é par
    rows = db.run(c["who"], "select a_id::text, b_id::text, reason from public.merge_candidates(%s)", [c["tenant"]])
    assert {frozenset(r[:2]) for r in rows} == {frozenset({c["a"], c["b"]}), frozenset({d, e})}
    assert {r[2] for r in rows} == {"email", "phone_same_name"}


def test_merge_links_keeps_everything_and_fills_blanks(db, case):
    c = case
    db.run(c["who"], MERGE, [c["tenant"], c["a"], c["b"], "mesma pessoa"])
    assert row(db, c, c["b"])[0] == uuid.UUID(c["a"])
    assert row(db, c, c["b"])[1:] == ("Maria S.", "MARIA@exemplo.test", "11 98888-7777")  # nada reescrito no repetido
    assert row(db, c, c["a"])[0] is None
    assert row(db, c, c["a"])[3] == "11 98888-7777"  # telefone que faltava
    assert row(db, c, c["a"])[2] == "maria@exemplo.test"  # o que já havia não é sobrescrito
    assert db.run(c["who"], "select 1 from public.merge_candidates(%s)", [c["tenant"]]) == []
    assert db.run(c["who"], "select name from public.customer_merged_records(%s, %s)", [c["tenant"], c["a"]]) == [("Maria S.",)]


def test_survivor_timeline_includes_history_of_the_merged_record(db, case):
    c = case
    base = {"tenant_id": c["tenant"]}
    insert(db, c["who"], "consent_records", {**base, "customer_id": c["b"], "purpose": "marketing", "channel": "email",
                                              "version": "1", "granted": True, "origin": "balcao"})
    insert(db, c["who"], "service_requests", {**base, "unit_id": c["unit"], "customer_id": c["b"], "summary": "Pedido do repetido"})
    db.run(c["who"], MERGE, [c["tenant"], c["a"], c["b"], None])
    rows = db.run(c["who"], "select kind, detail from public.customer_timeline(%s, %s)", [c["tenant"], c["a"]])
    assert ("request", "Pedido do repetido") in rows
    assert any(r[0] == "consent" for r in rows)
    own = db.run(c["who"], "select kind from public.customer_timeline(%s, %s)", [c["tenant"], c["b"]])
    assert ("request",) in own  # o cadastro guardado continua com o histórico dele


def test_unmerge_restores_and_is_audited(db, case):
    c = case
    db.run(c["who"], MERGE, [c["tenant"], c["a"], c["b"], None])
    db.run(c["who"], "select public.unmerge_customer(%s, %s)", [c["tenant"], c["b"]])
    assert row(db, c, c["b"])[0] is None
    assert len(db.run(c["who"], "select 1 from public.merge_candidates(%s)", [c["tenant"]])) == 1
    db.fails("22023", c["who"], "select public.unmerge_customer(%s, %s)", [c["tenant"], c["b"]])
    actions = {r[0] for r in db.admin("select action from public.audit_events where tenant_id = %s and action like 'customers_%%merged'",
                                      [c["tenant"]])}
    assert actions == {"customers_merged", "customers_unmerged"}


def test_invalid_merges_are_refused(db, case):
    c = case
    db.fails("22023", c["who"], MERGE, [c["tenant"], c["a"], c["a"], None])
    db.fails("22023", c["who"], MERGE, [c["tenant"], c["a"], str(uuid.uuid4()), None])
    db.fails("22023", c["who"], MERGE, [c["tenant"], c["a"], c["b"], "x" * 201])
    db.run(c["who"], MERGE, [c["tenant"], c["a"], c["b"], None])
    db.fails("22023", c["who"], MERGE, [c["tenant"], c["a"], c["b"], None])  # já unido
    third = add(db, c["who"], c["tenant"], "Terceira")
    db.fails("22023", c["who"], MERGE, [c["tenant"], c["b"], third, None])  # quem já foi unido não fica
    db.fails("22023", c["who"], MERGE, [c["tenant"], third, c["b"], None])


def test_chain_merge_repoints_earlier_merges(db, case):
    c = case
    third = add(db, c["who"], c["tenant"], "Maria Silva Santos")
    db.run(c["who"], MERGE, [c["tenant"], c["b"], third, None])
    db.run(c["who"], MERGE, [c["tenant"], c["a"], c["b"], None])
    assert row(db, c, third)[0] == uuid.UUID(c["a"])
    assert row(db, c, c["b"])[0] == uuid.UUID(c["a"])


def test_other_legal_entity_cannot_be_merged(db, case):
    c = case
    entity = db.admin("select id from public.legal_entities where tenant_id = %s limit 1", [c["tenant"]])[0][0]
    other = str(uuid.uuid4())
    db.admin("insert into public.legal_entities (tenant_id, id, name) values (%s, %s, 'Outra empresa')", [c["tenant"], other])
    d = str(uuid.uuid4())
    db.admin("insert into public.customers (tenant_id, id, legal_entity_id, name, email) values (%s, %s, %s, 'Maria', 'maria@exemplo.test')",
             [c["tenant"], d, other])
    db.fails("22023", c["who"], MERGE, [c["tenant"], c["a"], d, None])
    assert entity != other


def test_permission_module_and_tenant_isolation(db, case):
    c = case
    plain, _, _ = db.member(c["tenant"], c["owner"], 769001 + next(_n), WORK, role_key=f"sem{next(_n)}")
    db.fails("42501", plain, MERGE, [c["tenant"], c["a"], c["b"], None])
    db.fails("42501", plain, "select public.unmerge_customer(%s, %s)", [c["tenant"], c["b"]])
    db.fails("42501", plain, "select * from public.merge_candidates(%s)", [c["tenant"]])
    t2, o2, _ = provision(db, "shared")
    other, _, _ = db.member(t2, o2, 769100 + next(_n), MERGER, role_key=f"o{next(_n)}")
    db.fails("22023", other, MERGE, [t2, c["a"], c["b"], None])
    db.admin("update public.tenant_modules set enabled = false where tenant_id = %s and module_key = 'crm'", [c["tenant"]])
    db.fails("42501", c["who"], MERGE, [c["tenant"], c["a"], c["b"], None])


def test_clients_cannot_write_merge_columns_directly(db, case):
    c = case
    for sql in ("update public.customers set merged_into = %s, merged_at = now() where id = %s",
                "update public.customers set merged_into = null, merged_at = null where id = %s"):
        params = [c["a"], c["b"]] if "merged_into = %s" in sql else [c["b"]]
        if "null" in sql:
            db.run(c["who"], MERGE, [c["tenant"], c["a"], c["b"], None])
        with pytest.raises(psycopg.Error) as err:
            db.run(c["who"], sql, params)
        assert err.value.sqlstate == "42501"
    with pytest.raises(psycopg.Error) as err:
        db.run(c["who"], "insert into public.customers (tenant_id, id, name, merged_into, merged_at) values (%s, %s, 'X', %s, now())",
               [c["tenant"], str(uuid.uuid4()), c["a"]])
    assert err.value.sqlstate == "42501"


def test_clinic_merger_needs_to_see_both_and_inherits_responsibles(db):
    tenant, owner, unit = provision(db, "by_professional")
    k = next(_n) * 10
    p1, m1, _ = db.member(tenant, owner, 761001 + k, MERGER, role_key=f"p1{k}")
    p2, m2, _ = db.member(tenant, owner, 761002 + k, MERGER, role_key=f"p2{k}")
    mine = add(db, p1, tenant, "Paciente Ana", "ana@exemplo.test")
    theirs = add(db, p2, tenant, "Paciente Ana B", "ana@exemplo.test")
    db.fails("22023", p1, MERGE, [tenant, mine, theirs, None])  # não enxerga o outro cadastro
    db.fails("22023", p1, MERGE, [tenant, theirs, mine, None])  # nem como o que permanece
    assert db.run(p1, "select 1 from public.merge_candidates(%s)", [tenant]) == []
    db.admin("insert into public.customer_relationships (tenant_id, customer_id, membership_id) values (%s, %s, %s)",
             [tenant, theirs, m1])
    db.run(p1, MERGE, [tenant, mine, theirs, None])
    got = {r[0] for r in db.admin("select membership_id from public.customer_relationships where customer_id = %s", [mine])}
    assert got == {m1, m2}  # quem respondia pelo repetido passa a responder por quem fica


def test_followups_show_on_the_survivor_and_stay_reversible(db, case):
    c = case
    tpl = db.one(c["who"], "select public.save_care_template(%s, null, 'M', %s::jsonb)::text",
                 [c["tenant"], '[{"title":"Ligar","kind":"contact","offset_days":1}]'])
    db.run(c["who"], "select public.start_care_plan(%s, %s, %s)", [c["tenant"], c["b"], tpl])
    db.run(c["who"], MERGE, [c["tenant"], c["a"], c["b"], None])
    rows = db.run(c["who"], "select title from public.customer_followups(%s, %s)", [c["tenant"], c["a"]])
    assert rows == [("Ligar",)]
    # nada mudou de dono: ao desfazer, volta para a ficha de origem e some da de quem ficou
    db.run(c["who"], "select public.unmerge_customer(%s, %s)", [c["tenant"], c["b"]])
    assert db.run(c["who"], "select 1 from public.customer_followups(%s, %s)", [c["tenant"], c["a"]]) == []
    assert db.run(c["who"], "select 1 from public.customer_followups(%s, %s)", [c["tenant"], c["b"]]) != []


def test_import_match_ignores_merged_records(db, case):
    c = case
    db.run(c["who"], MERGE, [c["tenant"], c["a"], c["b"], None])
    imp, _, _ = db.member(c["tenant"], c["owner"], 769200 + next(_n), WORK + ["customers.import"], role_key=f"i{next(_n)}")
    rows = db.run(imp, "select customer_id::text from public.customer_match(%s, %s::jsonb)",
                  [c["tenant"], '[{"name":"Maria","email":"maria@exemplo.test"}]'])
    assert rows == [(c["a"],)]
