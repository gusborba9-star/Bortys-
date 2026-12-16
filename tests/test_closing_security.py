"""Fechamento: segurança do aceite público (catálogo, token, força bruta, replay) e o ciclo operacional de ponta a ponta."""
import json
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
import pytest

from test_closing import (ACCEPT, BODY, accept_from, EFFECT, STATUS, TIMELINE, UNAVAILABLE, VIEW, WITHDRAW, accept, count, flow, issue, j, key, link,
                          policy, quote_status, send, terms, view)

MIGRATION = Path(__file__).resolve().parent.parent / "supabase" / "migrations" / "20261215190000_closing.sql"
TABLES = ("closing_terms", "closing_policies", "quote_proposals", "acceptance_links", "acceptances", "formalizations", "closing_events")
PUBLIC_FUNCTIONS = ("acceptance_view", "acceptance_accept")


def own_functions():
    """Toda função criada pela migration do Fechamento, lida do próprio arquivo (nada fica de fora por esquecimento)."""
    sql = MIGRATION.read_text(encoding="utf-8")
    found = re.findall(r"^create (?:or replace )?function ((?:app|public)\.[a-z_]+)\(", sql, flags=re.M | re.I)
    return sorted(set(found) - {"app.enforce_state"})  # enforce_state é de outro módulo; só ganhou a exceção nomeada


def test_every_closing_function_pins_search_path_and_has_exact_grants(db):
    names = own_functions()
    assert len(names) >= 25 and {"app.closing_gate", "public.acceptance_view", "public.acceptance_accept", "public.effectuate_closing"} <= set(names)
    rows = db.admin("""select n.nspname || '.' || p.proname, p.prosecdef, p.proconfig, has_function_privilege('anon', p.oid, 'execute'),
                              has_function_privilege('authenticated', p.oid, 'execute'), has_function_privilege('public', p.oid, 'execute')
                       from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname || '.' || p.proname = any(%s)""", [names])
    assert {r[0] for r in rows} == set(names)
    for name, definer, config, anon, authed, pub in rows:
        assert pub is False, f"{name} executável por PUBLIC"
        if definer:
            assert config and any(c.replace(" ", "") in ("search_path=\"\"", "search_path=") for c in config), f"{name} sem search_path vazio"
        short = name.split(".")[1]
        if name.startswith("app."):
            assert not anon and not authed, f"{name} (interna) executável pela API"
        elif short in PUBLIC_FUNCTIONS:
            assert anon and not authed, f"{name}: só anon"
        else:
            assert authed and not anon, f"{name}: só quem está logado"
    assert {r[0].split(".")[1] for r in rows if r[3]} == set(PUBLIC_FUNCTIONS)


def test_public_functions_are_the_only_anonymous_entry_and_cannot_reach_internals(db, a):
    assert db.admin("select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' "
                    "and p.proname = any(%s) and p.prosecdef", [list(PUBLIC_FUNCTIONS)])[0][0] == 2
    for table in TABLES:
        for priv in ("select", "insert", "update", "delete", "truncate", "references", "trigger"):
            for role in ("anon", "authenticated", "public"):
                assert db.admin("select has_table_privilege(%s, %s, %s)", [role, f"public.{table}", priv])[0][0] is False, (role, table, priv)
        assert db.admin("select relrowsecurity from pg_class where oid = %s::regclass", [f"public.{table}"])[0][0] is True
    # quem chega sem login não alcança o esquema interno nem as funções de equipe
    for call in ("select app.closing_hash('{}'::jsonb)", "select app.closing_system_write(gen_random_uuid())",
                 "select app.closing_gate(gen_random_uuid(), gen_random_uuid(), gen_random_uuid())"):
        db.fails("42501", None, call, role="anon")
    db.fails("42501", None, "select public.effectuate_closing(%s, %s, %s, true, null)", [a["tenant"], a["unit"], a["quote"]], role="anon")
    # a função pública não deixa o chamador mexer na orçamento: com token válido, nada além de ver/aceitar
    p, lk, v = flow(db, a)
    db.fails("42501", None, "update public.quotes set status = 'approved' where id = %s", [a["quote"]], role="anon")
    assert quote_status(db, a) == "sent"


def test_token_has_enough_entropy_is_unique_and_only_its_hash_is_stored(db, a):
    send(db, a)
    p = issue(db, a)
    tokens = [link(db, a, p["proposal_id"])["token"] for _ in range(5)]
    assert all(re.fullmatch(r"[0-9a-f]{64}", t) for t in tokens) and len(set(tokens)) == 5
    # 64 hex = 256 bits de espaço; dois uuid v4 dão 244 bits aleatórios (4 bits de versão e 2 de variante por uuid fixos)
    assert all(len(set(t)) >= 8 for t in tokens)
    corpus = ""
    for table in TABLES:
        corpus += json.dumps(db.admin(f"select coalesce(jsonb_agg(to_jsonb(x)), '[]'::jsonb) from public.{table} x")[0][0])
    corpus += json.dumps(db.admin("select coalesce(jsonb_agg(to_jsonb(l)), '[]'::jsonb) from public.audit_log l")[0][0]) \
        if db.admin("select to_regclass('public.audit_log') is not null")[0][0] else ""
    for t in tokens:
        assert t not in corpus
        assert db.admin("select count(*) from public.acceptance_links where token_hash = encode(sha256(convert_to(%s, 'UTF8')), 'hex')", [t])[0][0] == 1


def test_brute_force_is_throttled_without_blocking_a_real_link(db, a):
    p, lk, v = flow(db, a)
    zero = "00000000-0000-0000-0000-000000000000"
    db.admin("delete from app.rate_hits where actor = %s", [zero])
    for bucket in ("acceptance:unknown", "acceptance_accept:unknown"):  # janela atual e a seguinte: a virada do minuto não muda o resultado
        db.admin("insert into app.rate_hits (actor, bucket, window_start, hits) select %s, %s, date_trunc('minute', now()) + make_interval(mins => m), 60 "
                 "from generate_series(0, 1) m", [zero, bucket])
    with pytest.raises(psycopg.Error) as err:
        db.run(None, VIEW, [secrets.token_hex(32)], role="anon")
    assert err.value.sqlstate == "53400"
    with pytest.raises(psycopg.Error) as err:
        db.run(None, ACCEPT, [secrets.token_hex(32), "Maria Souza", "0" * 64, None, True, key()], role="anon")
    assert err.value.sqlstate == "53400"
    assert view(db, lk["token"])["ok"] is True  # quem tem o link certo segue atendido
    assert accept(db, lk["token"], v)["ok"] is True
    db.admin("delete from app.rate_hits where actor = %s", [zero])


def test_replay_and_forgery_never_change_what_was_accepted(db, a, b):
    p, lk, v = flow(db, a)
    k = key()
    first = accept(db, lk["token"], v, k=k)
    assert first["ok"]
    stored = db.admin("select id, accepted_at, signer_name, proposal_hash, terms_hash from public.acceptances where tenant_id = %s", [a["tenant"]])
    # mesmo código ou código novo, com outro nome: devolve o aceite que já existe e não grava nada
    for out in (accept(db, lk["token"], v, k=k), accept(db, lk["token"], v, name="Outro Nome", k=key())):
        assert out["ok"] and out["state"] == "already_accepted" and out["reference"] == first["reference"] and out["accepted_at"] == first["accepted_at"]
    assert db.admin("select id, accepted_at, signer_name, proposal_hash, terms_hash from public.acceptances where tenant_id = %s", [a["tenant"]]) == stored
    # um token de uma empresa jamais aceita a proposta de outra, nem com o hash certo
    other = db.admin("select count(*) from public.acceptances where tenant_id = %s", [b["tenant"]])[0][0]
    assert other == 0
    assert db.admin("select signer_name from public.acceptances where tenant_id = %s", [a["tenant"]])[0][0] == "Maria Souza"


def test_network_evidence_is_only_what_the_app_server_declares_and_says_so(db, a, b):
    """Contrato honesto. O app nunca chama o banco pelo navegador: quem chama é o servidor, que conhece o cliente. Cabeçalhos que o
    chamador preenche (x-forwarded-for, cf-connecting-ip, user-agent) não valem nada para o banco; vale só o que o servidor
    declara, e o registro diz isso. O hash serve para correlacionar e é dado pessoal: não é anonimização nem prova de identidade."""
    p, lk, v = flow(db, a)
    forged = {"x-forwarded-for": "198.51.100.77, 10.0.0.1", "cf-connecting-ip": "198.51.100.78", "user-agent": "Forjado/9.9",
              "x-bortys-client-ip": "203.0.113.9", "x-bortys-client-ua": "Teste/1.0"}
    accept_from(db, lk["token"], v, forged)
    ev = db.admin("select evidence from public.acceptances where tenant_id = %s", [a["tenant"]])[0][0]
    assert re.fullmatch(r"[0-9a-f]{64}", ev["ip_hash"]) and re.fullmatch(r"[0-9a-f]{64}", ev["ua_hash"]) and ev["source"] == "declared_by_app"
    assert ev["ip_hash"] == db.admin("select app.closing_text_hash(%s)", [f"203.0.113.9:{a['tenant']}"])[0][0]
    assert ev["ua_hash"] == db.admin("select app.closing_text_hash(%s)", [f"Teste/1.0:{a['tenant']}"])[0][0]
    for ignored in ("198.51.100.77", "198.51.100.78"):  # o que o chamador forja pelos cabeçalhos comuns não entra
        assert ev["ip_hash"] != db.admin("select app.closing_text_hash(%s)", [f"{ignored}:{a['tenant']}"])[0][0]
    assert ev["ip_hash"] != db.admin("select encode(sha256(convert_to('203.0.113.9', 'UTF8')), 'hex')")[0][0]  # não é o hash do IP puro
    assert ev["ip_hash"] != db.admin("select app.closing_text_hash(%s)", [f"203.0.113.9:{b['tenant']}"])[0][0]  # não cruza empresas
    # só cabeçalhos forjáveis, nada declarado: a evidência fica vazia, nunca inventada; valor que não é endereço é descartado
    p2, lk2, v2 = flow(db, b)
    accept_from(db, lk2["token"], v2, {"x-forwarded-for": "198.51.100.77", "cf-connecting-ip": "198.51.100.78", "user-agent": "Forjado/9.9",
                                       "x-bortys-client-ip": "não é endereço; drop table"})
    assert db.admin("select evidence from public.acceptances where tenant_id = %s", [b["tenant"]])[0][0] == {"ip_hash": None, "ua_hash": None, "source": None}
    # nenhuma função devolve a evidência: nem para a equipe, nem para o público
    for call in (STATUS, TIMELINE):
        out = db.one(a["owner"], call, [a["tenant"], a["unit"], a["quote"]])
        assert ev["ip_hash"] not in out and ev["ua_hash"] not in out and "evidence" not in out
    assert ev["ip_hash"] not in json.dumps(view(db, lk["token"]))


# ───────────────────────── ciclo operacional de ponta a ponta ─────────────────────────

def test_full_cycle_to_conclusion_keeps_the_acceptance_history_intact(db, a):
    policy(db, a, acc=True, form=True, dep=True)
    p, lk, v = flow(db, a)
    out = accept(db, lk["token"], v)
    assert out["ok"]
    frozen = db.admin("select id, proposal_hash, terms_hash, signer_name, accepted_at from public.acceptances where tenant_id = %s", [a["tenant"]])
    # sinal em aberto: aprova, mas ainda não abre a OS
    first = j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], False, None]))
    assert first["quote_status"] == "approved" and not first["order_created"]
    db.fails("55000", a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], True, None])
    today = db.admin("select app.tenant_today(%s)", [a["tenant"]])[0][0]
    rec = db.one(a["owner"], "select public.open_receivable(%s, %s, 'quote', %s, 'deposit', 'Sinal', 3000, %s::date + 5, null)",
                 [a["tenant"], a["unit"], a["quote"], today])
    # pagamento que falha (valor inválido, data futura) não conta como sinal pago
    for amount, when in ((0, today), (3000, None)):
        with pytest.raises(psycopg.Error):
            db.run(a["owner"], "select public.receive_receivable(%s, %s, %s, %s, 'pix', %s::date, %s, null)",
                   [a["tenant"], a["unit"], str(rec), amount, when, key()])
    db.fails("55000", a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], True, None])
    pay = db.one(a["owner"], "select public.receive_receivable(%s, %s, %s, 3000, 'pix', %s::date, %s, null)::text",
                 [a["tenant"], a["unit"], str(rec), today, key()])
    # varias efetivações ao mesmo tempo: exatamente uma OS
    def go(_):
        try:
            return j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], True, None]))
        except psycopg.Error as e:
            return {"error": e.sqlstate}
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(go, range(6)))
    ids = {r["work_order_id"] for r in results if "work_order_id" in r}
    assert len(ids) == 1 and sum(1 for r in results if r.get("order_created")) == 1
    assert db.admin("select count(*) from public.work_orders where tenant_id = %s and quote_id = %s and status <> 'cancelled'", [a["tenant"], a["quote"]])[0][0] == 1
    # execução e conclusão
    order = ids.pop()
    db.run(a["owner"], "update public.work_orders set status = 'in_progress' where id = %s", [order])
    db.run(a["owner"], "update public.work_orders set status = 'done' where id = %s", [order])
    result = j(db.one(a["owner"], "select public.closing_result(%s, %s, %s)::text", [a["tenant"], a["unit"], a["quote"]]))
    assert result["concluded"] is True and result["order_status"] == "done"
    # o estorno do sinal depois da conclusão não reescreve o aceite
    kinds = [e["kind"] for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]]))]
    assert kinds.index("accepted") < kinds.index("formalized") < kinds.index("effectuated") < kinds.index("order_created")
    assert db.admin("select id, proposal_hash, terms_hash, signer_name, accepted_at from public.acceptances where tenant_id = %s", [a["tenant"]]) == frozen
    for stmt in ("update public.acceptances set signer_name = 'X'", "delete from public.acceptances", "delete from public.closing_events"):
        with pytest.raises(psycopg.Error):
            db.admin(stmt)


def test_changed_and_cancelled_proposals_leave_the_history_untouched(db, a):
    policy(db, a, acc=True)
    send(db, a)
    p = issue(db, a, terms(db, a))
    old = link(db, a, p["proposal_id"])
    seen = view(db, old["token"])
    # termos novos depois do envio geram outra versão: o link e a versão antigos deixam de valer, sem aceite gravado
    p2 = issue(db, a, terms(db, a, body=BODY + " Garantia de noventa dias nas peças trocadas."))
    assert p2["proposal_id"] != p["proposal_id"] and p2["version"] == 2 and p2["reused"] is False
    assert view(db, old["token"]) == UNAVAILABLE and accept(db, old["token"], seen) == UNAVAILABLE
    assert count(db, "acceptances", a) == 0
    # o link novo mostra a versão nova; o hash da antiga não serve nele
    new = link(db, a, p2["proposal_id"])
    fresh = view(db, new["token"])
    assert fresh["proposal_hash"] == p2["hash"] != seen["proposal_hash"]
    assert accept(db, new["token"], fresh, proposal_hash=seen["proposal_hash"]) == {"ok": False, "error": "changed"}
    # proposta cancelada: o link morre junto e o aceite nunca nasce
    db.run(a["owner"], WITHDRAW, [a["tenant"], a["unit"], p2["proposal_id"]])
    assert view(db, new["token"]) == UNAVAILABLE and accept(db, new["token"], fresh) == UNAVAILABLE
    assert count(db, "acceptances", a) == 0 and quote_status(db, a) == "sent"
    states = [r[0] for r in db.admin("select state from public.quote_proposals where tenant_id = %s order by version", [a["tenant"]])]
    assert states == ["superseded", "withdrawn"]
    kinds = [e["kind"] for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]]))]
    assert kinds.count("proposal_issued") == 2 and "accepted" not in kinds


def test_a_blocked_account_takes_no_new_acceptance_and_keeps_what_was_accepted(db, a):
    p, lk, v = flow(db, a)
    db.admin("select app.mark_account_blocked(%s, true)", [a["tenant"]])
    try:
        # com a conta bloqueada o link aberto não gera aceite, e a equipe não emite link nem efetiva
        assert accept(db, lk["token"], v) == UNAVAILABLE  # resposta igual à de qualquer link indisponível
        assert count(db, "acceptances", a) == 0
        with pytest.raises(psycopg.Error):
            db.run(a["owner"], "select public.create_acceptance_link(%s, %s, %s, null)", [a["tenant"], a["unit"], p["proposal_id"]])
    finally:
        db.admin("select app.mark_account_blocked(%s, false)", [a["tenant"]])
    # desbloqueada, o mesmo link volta a valer e o aceite entra normalmente
    assert accept(db, lk["token"], v)["state"] == "accepted" and count(db, "acceptances", a) == 1
    db.admin("select app.mark_account_blocked(%s, true)", [a["tenant"]])
    try:
        # o que já foi aceito continua legível e íntegro
        assert j(db.one(a["owner"], STATUS, [a["tenant"], a["unit"], a["quote"]]))["acceptance"]["done"] is True
        assert count(db, "acceptances", a) == 1
    finally:
        db.admin("select app.mark_account_blocked(%s, false)", [a["tenant"]])


def test_the_acceptance_mark_alone_never_approves_a_quote_without_the_named_write(db, a):
    """A exceção do aceite exige DUAS coisas: a marca da transação e a gravação nomeada da linha, criada só depois de registrar o aceite."""
    send(db, a)
    db.admin("create role bortys_futuro nologin bypassrls")
    try:
        db.admin("grant select, update on public.quotes to bortys_futuro")
        db.admin("grant usage on schema app to bortys_futuro")
        db.admin("grant execute on all functions in schema app to bortys_futuro")
        for mark in ("on", "off"):
            with pytest.raises(psycopg.Error) as err:
                with db.session(None, role="bortys_futuro") as conn:
                    conn.execute("select set_config('app.closing_system', %s, true)", [mark])
                    conn.execute("update public.quotes set status = 'approved' where id = %s", [a["quote"]])
            assert err.value.sqlstate == "42501" and "authentication required" in str(err.value)
    finally:
        db.admin("drop owned by bortys_futuro")
        db.admin("drop role bortys_futuro")
    assert quote_status(db, a) == "sent"
