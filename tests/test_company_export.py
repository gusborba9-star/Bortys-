"""Onda 4.1: cópia completa da empresa ao fim do contrato. Só a proprietária, por seção, com cursor, registrada e sem credenciais."""
import uuid

import psycopg
import pytest

from conftest import PLATFORM, SUPPORT
from test_customer_channel import link, _n, case  # noqa: F401
from test_customer_portfolio import provision

PLAN = "select public.company_export_plan(%s)"
PAGE = "select public.company_export_page(%s, %s, %s, %s)"

# Tabelas com tenant_id que NÃO saem na cópia, cada uma com o motivo. Tabela nova precisa entrar aqui ou na cópia.
EXCLUDED = {
    "channel_entries": "o código do convite de balcão é credencial",
    "email_queue": "fila técnica de envio",
    "outbox_events": "caixa técnica de eventos",
    "idempotency_keys": "controle técnico de repetição",
    "incident_tenants": "controle interno da plataforma",
    "limit_changes": "controle interno de limites da plataforma",
    "operation_blocks": "controle interno da plataforma",
    "block_exceptions": "controle interno da plataforma",
    "closed_unit_blocks": "controle interno da plataforma",
    "post_closure_operations": "controle técnico de fechamento",
    "quota_events": "contagem técnica de uso",
    "module_allowlist": "liberação de módulos pela plataforma",
}


def page(db, who, tenant, section, after=None, limit=500, **kw):
    return db.run(who, PAGE, [tenant, section, after, limit], **kw)[0][0]


def walk(db, who, tenant, section, limit):
    rows, after, calls = [], None, 0
    while True:
        out = page(db, who, tenant, section, after, limit)
        rows += out["rows"]
        calls += 1
        after = out["next"]
        if after is None:
            return rows, calls
        assert calls < 100


def seed_customers(db, tenant, n):
    ids = [str(uuid.uuid4()) for _ in range(n)]
    for i, cid in enumerate(ids):
        db.admin("insert into public.customers (tenant_id, id, name) values (%s, %s, %s)", [tenant, cid, f"Cliente {i}"])
    return ids


def test_only_the_owner_gets_a_copy(db, case):
    c = case
    for who in (c["boss"], c["pro"], PLATFORM, SUPPORT):
        db.fails("42501", who, PLAN, [c["tenant"]], aal="aal2")
        db.fails("42501", who, PAGE, [c["tenant"], "customers", None, 10], aal="aal2")
    # empresa inexistente responde igual a não ser dona: sem pista de existência
    db.fails("42501", c["owner"], PLAN, [str(uuid.uuid4())])
    # dona de outra empresa não alcança esta
    other, other_owner, _ = provision(db, "shared")
    db.fails("42501", other_owner, PLAN, [c["tenant"]])
    db.fails("42501", other_owner, PAGE, [c["tenant"], "customers", None, 10])
    assert other != c["tenant"]
    assert db.admin("select has_function_privilege('anon', 'public.company_export_plan(uuid)', 'execute'), "
                    "has_function_privilege('anon', 'public.company_export_page(uuid, text, text, integer)', 'execute')") == [(False, False)]


def test_plan_counts_and_header(db, case):
    c = case
    seed_customers(db, c["tenant"], 4)
    plan = db.run(c["owner"], PLAN, [c["tenant"]])[0][0]
    assert plan["tenant"]["id"] == c["tenant"]
    by = {s["section"]: s for s in plan["sections"]}
    assert by["customers"]["rows"] == 5  # 4 + a cliente do caso
    assert by["units"]["rows"] >= 1 and by["memberships"]["rows"] >= 3
    assert by["customer_links"]["omitted"] == ["token_hash"]
    assert by["customer_guardians"]["omitted"] == ["cpf", "declared_ip"]
    assert [s["section"] for s in plan["sections"]] == sorted(by)


def test_pages_walk_every_row_once_with_a_cursor(db, case):
    c = case
    ids = set(seed_customers(db, c["tenant"], 7)) | {c["customer"]}
    rows, calls = walk(db, c["owner"], c["tenant"], "customers", 3)
    got = [r["id"] for r in rows]
    assert len(got) == len(set(got)) == 8 and set(got) == ids
    assert calls == 3  # 3 + 3 + 2
    # linhas completas, como estão no banco
    assert {"id", "tenant_id", "name", "created_at"} <= set(rows[0])
    # seção sem coluna id percorre pelo cursor da linha
    expected = db.admin("select count(*) from public.role_permissions where tenant_id = %s", [c["tenant"]])[0][0]
    rp, calls = walk(db, c["owner"], c["tenant"], "role_permissions", 2)
    assert len(rp) == expected and len({str(sorted(r.items())) for r in rp}) == expected and calls > 1
    # seção de chave numérica
    n_audit = db.admin("select count(*) from public.audit_events where tenant_id = %s", [c["tenant"]])[0][0]
    ev, _ = walk(db, c["owner"], c["tenant"], "audit_events", 4)
    assert len(ev) >= n_audit and len({r["id"] for r in ev}) == len(ev)


def test_never_leaks_another_company(db, case):
    c = case
    mine = set(seed_customers(db, c["tenant"], 3))
    other, other_owner, _ = provision(db, "shared")
    theirs = set(seed_customers(db, other, 5))
    for section in ("customers", "units", "memberships", "audit_events", "legal_entities"):
        rows, _ = walk(db, c["owner"], c["tenant"], section, 50)
        assert {str(r["tenant_id"]) for r in rows} <= {c["tenant"]}, section
    got = {r["id"] for r in walk(db, c["owner"], c["tenant"], "customers", 50)[0]}
    assert mine <= got and not (theirs & got)


def test_credentials_stay_out_of_the_copy(db, case):
    c = case
    lid, token = link(db, c)
    assert db.admin("select token_hash is not null from public.customer_links where id = %s", [lid]) == [(True,)]
    rows, _ = walk(db, c["owner"], c["tenant"], "customer_links", 50)
    assert len(rows) == 1 and rows[0]["id"] == lid and "token_hash" not in rows[0]
    blob = str(rows) + str(db.run(c["owner"], PLAN, [c["tenant"]]))
    assert token not in blob
    # a seção do convite de balcão (com a credencial) não existe na cópia
    db.fails("22023", c["owner"], PAGE, [c["tenant"], "channel_entries", None, 10])
    db.fails("22023", c["owner"], PAGE, [c["tenant"], "email_queue", None, 10])


def test_invalid_input_is_refused(db, case):
    c = case
    for section in ("nao_existe", "tenants", "public.customers", "customers; drop table x", ""):
        db.fails("22023", c["owner"], PAGE, [c["tenant"], section, None, 10])
    for limit in (0, -1, 1001, None):
        db.fails("22023", c["owner"], PAGE, [c["tenant"], "customers", None, limit])
    db.fails("22P02", c["owner"], PAGE, [c["tenant"], "customers", "nao-e-uuid", 10])
    db.fails("22P02", c["owner"], PAGE, [c["tenant"], "audit_events", "abc", 10])
    assert db.admin("select to_regclass('public.x')") == [(None,)]


def test_every_extraction_is_audited_without_data(db, case):
    c = case
    seed_customers(db, c["tenant"], 5)
    q = "select action, after::text, reason from public.audit_events where tenant_id = %s and action like 'company_export_%%' order by id"
    assert db.admin(q, [c["tenant"]]) == []
    db.run(c["owner"], PLAN, [c["tenant"]])
    first = page(db, c["owner"], c["tenant"], "customers", None, 2)
    page(db, c["owner"], c["tenant"], "customers", first["next"], 2)  # páginas seguintes da mesma seção não repetem
    page(db, c["owner"], c["tenant"], "units", None, 2)
    log = db.admin(q, [c["tenant"]])
    assert [r[0] for r in log] == ["company_export_plan", "company_export_section", "company_export_section"]
    assert '"customers"' in log[1][1] and '"units"' in log[2][1]
    assert "Cliente" not in str(log)
    # recusa não deixa registro de cópia
    db.fails("42501", c["boss"], PLAN, [c["tenant"]])
    assert len(db.admin(q, [c["tenant"]])) == 3


def test_usage_ceiling(db, case):
    c = case
    db.run(c["owner"], PLAN, [c["tenant"]])
    who = db.admin("select actor from app.rate_hits where bucket = 'company_export' order by window_start desc limit 1")[0][0]
    set_hits = ("insert into app.rate_hits (actor, bucket, window_start, hits) values (%s, 'company_export', date_trunc('minute', now()), 240) "
                "on conflict (actor, bucket, window_start) do update set hits = 240")
    db.admin(set_hits, [who])
    with pytest.raises(psycopg.Error) as err:
        db.run(c["owner"], PLAN, [c["tenant"]])
    assert err.value.sqlstate == "53400"
    # quem não é dono é recusado antes de gastar o teto de qualquer outra pessoa
    db.fails("42501", c["boss"], PLAN, [c["tenant"]])


def test_no_tenant_table_is_forgotten(db):
    tables = {r[0] for r in db.admin(
        "select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace "
        "join pg_attribute a on a.attrelid = c.oid and a.attname = 'tenant_id' and not a.attisdropped "
        "where n.nspname = 'public' and c.relkind in ('r', 'p')")}
    sections = {r[0] for r in db.admin("select section from app.export_sections()")}
    assert sections <= tables, f"seção sem tabela com tenant_id: {sections - tables}"
    assert not (sections & set(EXCLUDED)), "tabela ao mesmo tempo na cópia e nas exclusões"
    forgotten = tables - sections - set(EXCLUDED)
    assert not forgotten, f"tabela com tenant_id sem decisão de exportação (incluir na cópia ou justificar em EXCLUDED): {sorted(forgotten)}"
    assert set(EXCLUDED) <= tables, f"exclusão de tabela que não existe: {set(EXCLUDED) - tables}"
    # chave de página coerente com a tabela
    for section, kind in db.admin("select section, kind from app.export_sections()"):
        t = db.admin("select format_type(a.atttypid, null) from pg_attribute a where a.attrelid = ('public.' || %s)::regclass and a.attname = 'id'", [section])
        assert (t[0][0] if t else None) == {"uuid": "uuid", "bigint": "bigint", "row": None}[kind], section


def test_omitted_columns_exist(db):
    for section, omit in db.admin("select section, omit from app.export_sections() where cardinality(omit) > 0"):
        for col in omit:
            assert db.admin("select count(*) from information_schema.columns where table_schema = 'public' and table_name = %s and column_name = %s",
                            [section, col]) == [(1,)], (section, col)
