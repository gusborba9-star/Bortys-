"""Onda 4.1: cópia completa da empresa ao fim do contrato. Só a proprietária, por seção, com cursor, registrada e sem credenciais."""
import uuid

import psycopg
import pytest

from conftest import PLATFORM, SUPPORT
from test_customer_channel import link, _n, case  # noqa: F401
from test_customer_portfolio import provision

PLAN = "select public.company_export_plan(%s)"
PAGE = "select public.company_export_page(%s, %s, %s, %s)"
CHECK = "select public.company_export_check(%s, %s, %s)"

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
    "closing_terms": "modelos de termos da empresa: texto jurídico versionado, preservado como registro do que foi acordado",
    "closing_policies": "política de fechamento da empresa, configuração operacional",
    "quote_proposals": "retrato imutável do que foi proposto: prova de versão, preservado com o aceite",
    "acceptance_links": "credencial técnica do Link de Aceite (só o hash do código)",
    "acceptances": "registro do aceite do cliente com evidência técnica em hash, preservado como prova",
    "formalizations": "registro dos termos acordados, preservado como prova",
    "closing_events": "linha do tempo técnica do fechamento",
    "document_links": "credencial técnica dos links da Central (só o hash do código)",
    "document_link_events": "linha do tempo técnica dos links da Central",
    "tenant_modality": "contrato comercial da empresa com a plataforma (modalidade), controle interno",
    "tenant_modality_history": "histórico contratual de trocas de modalidade, controle interno da plataforma",
    "tenant_addons": "complementos contratados, controle interno da plataforma",
    "tenant_meter_terms": "condições de franquia e excedente por empresa, controle interno da plataforma",
    "usage_ledger": "ledger técnico de medição de uso, controle interno da plataforma",
    "usage_reservations": "reservas técnicas de medição de uso, controle interno da plataforma",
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
                    "has_function_privilege('anon', 'public.company_export_page(uuid, text, text, integer, bigint)', 'execute')") == [(False, False)]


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


def test_usage_ceilings(db, case):
    c = case
    db.run(c["owner"], PLAN, [c["tenant"]])
    who = db.admin("select actor from app.rate_hits where bucket = 'company_export_plan' order by window_start desc limit 1")[0][0]
    set_hits = ("insert into app.rate_hits (actor, bucket, window_start, hits) values (%s, %s, date_trunc('minute', now()), %s) "
                "on conflict (actor, bucket, window_start) do update set hits = %s")
    # o plano tem teto próprio (6 por minuto); as páginas e conferências têm outro (600)
    db.admin(set_hits, [who, "company_export_plan", 6, 6])
    db.fails("53400", c["owner"], PLAN, [c["tenant"]])
    page(db, c["owner"], c["tenant"], "customers")  # outro tipo de chamada não é atingido
    db.admin(set_hits, [who, "company_export", 600, 600])
    db.fails("53400", c["owner"], PAGE, [c["tenant"], "customers", None, 10])
    db.fails("53400", c["owner"], CHECK, [c["tenant"], "customers", None])
    # quem não é dono é recusado antes de gastar o teto de qualquer pessoa
    db.fails("42501", c["boss"], PLAN, [c["tenant"]])


def fingerprints(db, c):
    plan = db.run(c["owner"], PLAN, [c["tenant"]])[0][0]
    return {s["section"]: s for s in plan["sections"]}


def check(db, c, section, upto=None):
    return db.run(c["owner"], CHECK, [c["tenant"], section, upto])[0][0]


def test_fingerprint_is_stable_and_matches_the_check(db, case):
    c = case
    seed_customers(db, c["tenant"], 3)
    plan = fingerprints(db, c)
    assert all(s["fingerprint"] and ":" in s["fingerprint"] for s in plan.values())
    assert plan["customers"]["fingerprint"].endswith(":4")
    # nada mudou: a conferência de qualquer seção devolve a mesma impressão do plano
    for name, s in plan.items():
        assert check(db, c, name, s["upto"]) == s["fingerprint"], name
    # ler as páginas e gravar a própria auditoria da cópia não muda nada (inclusive a auditoria, cortada no plano)
    walk(db, c["owner"], c["tenant"], "customers", 2)
    audit = plan["audit_events"]
    assert audit["upto"] > 0
    assert check(db, c, "audit_events", audit["upto"]) == audit["fingerprint"]
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and id > %s", [c["tenant"], audit["upto"]])[0][0] >= 1


def test_every_kind_of_change_is_detected_even_with_the_same_count(db, case):
    c = case
    ids = seed_customers(db, c["tenant"], 3)
    base = fingerprints(db, c)["customers"]["fingerprint"]
    # edição de um valor (contagem igual)
    db.admin("update public.customers set name = 'Outro nome' where tenant_id = %s and id = %s", [c["tenant"], ids[0]])
    edited = check(db, c, "customers")
    assert edited != base and edited.split(":")[1] == base.split(":")[1]
    # volta ao valor original: a impressão continua diferente (a linha tem nova gravação)
    db.admin("update public.customers set name = 'Cliente 0' where tenant_id = %s and id = %s", [c["tenant"], ids[0]])
    assert check(db, c, "customers") not in (base, edited)
    # troca de uma linha por outra (mesma contagem)
    before = check(db, c, "customers")
    db.admin("delete from public.customers where tenant_id = %s and id = %s", [c["tenant"], ids[1]])
    db.admin("insert into public.customers (tenant_id, id, name) values (%s, %s, 'Troca')", [c["tenant"], str(uuid.uuid4())])
    swapped = check(db, c, "customers")
    assert swapped != before and swapped.split(":")[1] == before.split(":")[1]
    # inserção e exclusão
    db.admin("insert into public.customers (tenant_id, id, name) values (%s, %s, 'Mais um')", [c["tenant"], str(uuid.uuid4())])
    grown = check(db, c, "customers")
    assert grown != swapped and grown.endswith(":5")
    # outra empresa mudando não altera a impressão desta
    other, _, _ = provision(db, "shared")
    seed_customers(db, other, 2)
    assert check(db, c, "customers") == grown
    # outra seção intocada segue igual
    assert check(db, c, "units") == fingerprints(db, c)["units"]["fingerprint"]


def test_check_and_page_cut_the_numeric_key_sections_at_the_plan(db, case):
    c = case
    plan = fingerprints(db, c)
    upto = plan["audit_events"]["upto"]
    out = db.run(c["owner"], "select public.company_export_page(%s, 'audit_events', null, 1000, %s)", [c["tenant"], upto])[0][0]
    assert out["rows"] and max(r["id"] for r in out["rows"]) <= upto
    full = db.run(c["owner"], "select public.company_export_page(%s, 'audit_events', null, 1000, null)", [c["tenant"]])[0][0]
    assert len(full["rows"]) > len(out["rows"])  # o plano e a página inicial já gravaram auditoria depois do corte
    assert len(out["rows"]) == plan["audit_events"]["rows"]
    db.fails("42501", c["boss"], CHECK, [c["tenant"], "customers", None])
    db.fails("42501", c["owner"], CHECK, [str(uuid.uuid4()), "customers", None])
    db.fails("22023", c["owner"], CHECK, [c["tenant"], "channel_entries", None])
    db.fails("22023", c["owner"], CHECK, [c["tenant"], "tenants", None])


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


# Tabelas SEM tenant_id (public e app). Cada uma precisa de decisão: ou não pertence a nenhuma empresa, ou liga a uma
# por chave estrangeira (relação indireta) e então a decisão diz por que sai ou não sai da cópia.
NO_TENANT = {
    "app.activity_presets": "catálogo global de presets de atividade (versionado no banco; o que cada empresa aplicou sai em applied_activity_presets)",
    "app.extensible_entities": "registro técnico das entidades que aceitam campos configuráveis (catálogo da plataforma, sem dado da empresa)",
    "app.block_registry": "catálogo técnico de bloqueios",
    "app.closing_transitions": "catálogo técnico de fechamento",
    "app.event_handlers": "catálogo técnico de eventos",
    "app.rate_hits": "contador de uso por pessoa",
    "app.state_initial": "catálogo técnico de estados",
    "app.state_transitions": "catálogo técnico de estados",
    "app.worker_heartbeat": "controle técnico do trabalhador",
    "app.write_grants": "controle técnico de escrita",
    "public.modalities": "catálogo global de modalidades comerciais",
    "public.modality_modules": "catálogo global: módulos de cada modalidade",
    "public.modality_allowances": "catálogo global: franquia de cada modalidade",
    "public.usage_meters": "catálogo global de medidores de uso",
    "public.addons": "catálogo global de complementos",
    "public.attachment_kinds": "catálogo global de tipos de anexo (formato, tamanho e retenção por tipo)",
    "public.features": "catálogo global de direitos (a exceção de cada empresa, tenant_features, sai na cópia)",
    "public.module_dependencies": "catálogo global de módulos",
    "public.modules": "catálogo global de módulos",
    "public.permissions": "catálogo global de permissões",
    "public.platform_staff": "equipe da plataforma, não da empresa",
    "public.security_incidents": "incidente da plataforma; a empresa vê só o aviso (incident_notices, na cópia)",
    "public.tenants": "a própria empresa: sai no cabeçalho (manifesto) da cópia",
    "public.user_preferences": "preferência da pessoa, fora de qualquer empresa",
}
# Sem tenant_id, mas ligadas por chave estrangeira a tabela de empresa (direta ou por outra): decisão explícita.
INDIRECT = {
    "public.inbox_events": "marca técnica de eventos já processados (aponta para outbox_events, que fica fora da cópia)",
}


def test_tables_related_to_a_company_without_tenant_id_are_decided_too(db):
    rows = db.admin("""select c.oid::regclass::text, (c.relnamespace::regnamespace)::text,
        exists (select 1 from pg_attribute a where a.attrelid = c.oid and a.attname = 'tenant_id' and not a.attisdropped)
        from pg_class c where c.relkind in ('r', 'p') and c.relnamespace::regnamespace::text in ('public', 'app')""")
    scoped = {r[0].replace('"', "") for r in rows if r[2]} | {"tenants"}
    unscoped = {(n if "." in n else f"public.{n}") for n in {r[0].replace('"', "") for r in rows if not r[2]}}
    edges = db.admin("""select k.conrelid::regclass::text, k.confrelid::regclass::text from pg_constraint k
        where k.contype = 'f' and k.connamespace::regnamespace::text in ('public', 'app')""")
    q = lambda n: n.replace('"', "") if "." in n.replace('"', "") else f"public.{n.replace(chr(34), '')}"  # noqa: E731
    graph = {}
    for src, dst in edges:
        graph.setdefault(q(src), set()).add(q(dst))
    scoped_q = {q(n) for n in scoped}
    # alcança uma tabela de empresa seguindo chaves estrangeiras (direta ou em cadeia)?
    def reaches(start, seen=()):
        for nxt in graph.get(start, ()):
            if nxt in scoped_q or (nxt not in seen and reaches(nxt, seen + (start,))):
                return True
        return False
    related = {t for t in unscoped if reaches(t)}
    undecided = unscoped - set(NO_TENANT) - set(INDIRECT)
    assert not undecided, f"tabela sem tenant_id sem decisão de exportação (NO_TENANT ou INDIRECT): {sorted(undecided)}"
    assert related <= set(INDIRECT), f"tabela ligada a empresa por chave estrangeira sem decisão em INDIRECT: {sorted(related - set(INDIRECT))}"
    assert set(INDIRECT) <= related, f"INDIRECT lista tabela que não se liga a empresa: {sorted(set(INDIRECT) - related)}"
    assert not (set(NO_TENANT) & related), f"tabela de NO_TENANT que se liga a empresa: {sorted(set(NO_TENANT) & related)}"
    assert set(NO_TENANT) | set(INDIRECT) <= unscoped, "decisão sobre tabela que não existe ou que já tem tenant_id"
    assert unscoped and scoped_q  # a consulta enxergou as tabelas
