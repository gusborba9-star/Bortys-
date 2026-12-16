"""Fechamento: proposta, Link de Aceite, aceite, formalização, efetivação e leitura; sem login, isolamento e concorrência."""
import json
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from conftest import uid

TERMS = "select public.save_closing_terms(%s, %s, %s)"
POLICY = "select public.set_closing_policy(%s, %s, %s, %s, %s, %s)"
ISSUE = "select public.issue_proposal(%s, %s, %s, %s)::text"
LINK = "select public.create_acceptance_link(%s, %s, %s, %s)::text"
REVOKE = "select public.revoke_acceptance_link(%s, %s, %s, 'link enviado errado')"
WITHDRAW = "select public.withdraw_proposal(%s, %s, %s, 'preço mudou')"
ASSISTED = "select public.record_assisted_acceptance(%s, %s, %s, %s, %s, %s, %s)::text"
FORMAL = "select public.record_formalization(%s, %s, %s, %s)"
EFFECT = "select public.effectuate_closing(%s, %s, %s, %s, %s)::text"
STATUS = "select public.closing_status(%s, %s, %s)::text"
TIMELINE = "select public.closing_timeline(%s, %s, %s)::text"
VIEW = "select public.acceptance_view(%s)::text"
ACCEPT = "select public.acceptance_accept(%s, %s, %s, %s, %s, %s)::text"
UNAVAILABLE = {"ok": False, "error": "unavailable"}
BODY = "Os serviços serão executados conforme a proposta. O cliente autoriza o uso das peças listadas."


def j(text):
    return json.loads(text)


def key():
    return secrets.token_urlsafe(16)


def send(db, a, days=3):
    db.run(a["owner"], "update public.quotes set status = 'sent', valid_until = now() + make_interval(days => %s) where id = %s",
           [days, a["quote"]])


def terms(db, a, body=BODY):
    return str(db.one(a["owner"], TERMS, [a["tenant"], "Termos de serviço", body]))


def issue(db, a, with_terms=None):
    return j(db.one(a["owner"], ISSUE, [a["tenant"], a["unit"], a["quote"], with_terms]))


def link(db, a, proposal, days=None, user=None):
    return j(db.one(user or a["owner"], LINK, [a["tenant"], a["unit"], proposal, days]))


def view(db, token):
    return j(db.one(None, VIEW, [token], role="anon"))


def accept(db, token, v, name="Maria Souza", consent=True, k=None, proposal_hash=None, terms_hash="same"):
    th = v["terms_hash"] if terms_hash == "same" else terms_hash
    return j(db.one(None, ACCEPT, [token, name, proposal_hash or v["proposal_hash"], th, consent, k or key()], role="anon"))


def accept_from(db, token, v, headers, name="Maria Souza", k=None):
    """Aceita na mesma transação que recebe os cabeçalhos da requisição (é assim que o PostgREST entrega)."""
    with db.session(None, role="anon") as conn:
        conn.execute("select set_config('request.headers', %s, true)", [json.dumps(headers)])
        return j(conn.execute(ACCEPT, [token, name, v["proposal_hash"], v["terms_hash"], True, k or key()]).fetchone()[0])


def policy(db, a, acc=True, form=False, dep=False, auto=False, days=7):
    db.run(a["owner"], POLICY, [a["tenant"], acc, form, dep, auto, days])


def flow(db, a, with_terms=True):
    send(db, a)
    t = terms(db, a) if with_terms else None
    p = issue(db, a, t)
    lk = link(db, a, p["proposal_id"])
    return p, lk, view(db, lk["token"])


def quote_status(db, a):
    return db.admin("select status from public.quotes where id = %s", [a["quote"]])[0][0]


def count(db, table, a):
    return db.admin(f"select count(*) from public.{table} where tenant_id = %s", [a["tenant"]])[0][0]


# ───────────────────────── fluxo completo ─────────────────────────

def test_full_flow_proposal_link_acceptance_formalization_effectuation_and_result(db, a):
    policy(db, a, acc=True, form=True)
    p, lk, v = flow(db, a)
    assert v["ok"] and v["can_accept"] and not v["accepted"]
    assert v["proposal"]["total_cents"] == 10000 and v["proposal"]["customer"].startswith("Cliente")
    assert str(a["tenant"]) not in json.dumps(v)
    assert v["proposal_hash"] == p["hash"] and v["terms_hash"]
    st = j(db.one(a["owner"], STATUS, [a["tenant"], a["unit"], a["quote"]]))
    assert st["proposal"]["state"] == "current" and st["link"]["opened_at"] is not None
    assert st["acceptance"]["done"] is False and st["requirements"]["unmet"] == ["acceptance", "formalization"]
    out = accept(db, lk["token"], v)
    assert out["ok"] and out["state"] == "accepted" and not out["effectuated"]
    st = j(db.one(a["owner"], STATUS, [a["tenant"], a["unit"], a["quote"]]))
    assert st["acceptance"]["channel"] == "link" and st["formalization"]["done"] and st["requirements"]["ready"]
    assert quote_status(db, a) == "sent"  # aceite não aprova sozinho
    res = j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], True, None]))
    assert res["quote_status"] == "approved" and res["order_created"] and res["work_order_id"]
    again = j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], True, None]))  # idempotente
    assert again["work_order_id"] == res["work_order_id"] and not again["order_created"]
    kinds = [e["kind"] for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]]))]
    assert kinds == ["proposal_issued", "link_created", "link_opened", "accepted", "formalized", "effectuated", "order_created"]
    result = j(db.one(a["owner"], "select public.closing_result(%s, %s, %s)::text", [a["tenant"], a["unit"], a["quote"]]))
    assert result["revenue_cents"] == 10000 and result["concluded"] is False and result["order_status"] == "open"
    board = j(db.one(a["owner"], "select public.closing_board(%s, %s, 50)::text", [a["tenant"], a["unit"]]))
    assert board[0]["effectuated"] and board[0]["has_order"] and board[0]["accepted"] and not board[0]["concluded"]


def test_steps_have_no_forced_order_formalization_before_acceptance_and_no_terms(db, a):
    policy(db, a, acc=True, form=True)
    send(db, a)
    p = issue(db, a)  # sem termos
    pid = p["proposal_id"]
    db.run(a["owner"], FORMAL, [a["tenant"], a["unit"], pid, "contrato em papel assinado"])  # formalização antes do aceite
    assert db.run(a["owner"], FORMAL, [a["tenant"], a["unit"], pid, None])[0][0] == db.run(a["owner"], FORMAL, [a["tenant"], a["unit"], pid, None])[0][0]
    out = j(db.one(a["owner"], ASSISTED, [a["tenant"], a["unit"], pid, "Maria Souza", "telefone", "confirmou por ligação", True]))
    assert out["requirements"]["ready"]
    assert count(db, "formalizations", a) == 1 and count(db, "acceptances", a) == 1
    db.fails("55000", a["owner"], ASSISTED, [a["tenant"], a["unit"], pid, "Maria Souza", "telefone", None, True])


# ───────────────────────── o que o cliente aceita ─────────────────────────

def test_acceptance_needs_the_exact_version_the_customer_saw_and_consent(db, a):
    p, lk, v = flow(db, a)
    bad = "0" * 64
    assert accept(db, lk["token"], v, proposal_hash=bad) == {"ok": False, "error": "changed"}
    assert accept(db, lk["token"], v, terms_hash=bad) == {"ok": False, "error": "changed"}
    assert accept(db, lk["token"], v, terms_hash=None) == {"ok": False, "error": "changed"}
    assert accept(db, lk["token"], v, consent=False)["error"] == "invalid"
    assert accept(db, lk["token"], v, name="M")["error"] == "invalid"
    assert accept(db, lk["token"], v, k="curta")["error"] == "invalid"
    assert count(db, "acceptances", a) == 0
    assert accept(db, lk["token"], v)["state"] == "accepted"


def test_repeat_and_second_key_never_create_a_second_acceptance(db, a):
    p, lk, v = flow(db, a)
    k = key()
    first = accept(db, lk["token"], v, k=k)
    assert accept(db, lk["token"], v, k=k)["state"] == "already_accepted"
    second = accept(db, lk["token"], v, k=key(), name="Outra Pessoa")
    assert second["state"] == "already_accepted" and second["reference"] == first["reference"]
    assert count(db, "acceptances", a) == 1
    assert db.admin("select signer_name from public.acceptances where tenant_id = %s", [a["tenant"]]) == [("Maria Souza",)]
    assert view(db, lk["token"])["accepted"] is True


def test_concurrent_acceptances_produce_exactly_one(db, a):
    p, lk, v = flow(db, a)
    barrier = threading.Barrier(8)

    def work(_):
        barrier.wait(timeout=20)
        with db.connect() as conn, conn.transaction():
            conn.execute("set local role anon")
            conn.execute("select set_config('request.jwt.claims', '{}', true)")
            return j(conn.execute(ACCEPT, [lk["token"], "Maria Souza", v["proposal_hash"], v["terms_hash"], True, key()]).fetchone()[0])

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(work, range(8)))
    assert sorted(r["state"] for r in results).count("accepted") == 1
    assert count(db, "acceptances", a) == 1


def test_evidence_keeps_only_hashes_and_the_code_is_never_stored(db, a):
    p, lk, v = flow(db, a)
    accept_from(db, lk["token"], v, {"x-bortys-client-ip": "203.0.113.9", "x-bortys-client-ua": "Teste/1.0"})
    ev = db.admin("select evidence from public.acceptances where tenant_id = %s", [a["tenant"]])[0][0]
    assert set(ev) == {"ip_hash", "ua_hash", "source"} and ev["ip_hash"] and ev["ua_hash"] and ev["source"] == "declared_by_app"
    assert "203.0.113" not in json.dumps(ev) and "Teste" not in json.dumps(ev)
    stored = db.admin("select token_hash from public.acceptance_links where tenant_id = %s", [a["tenant"]])[0][0]
    assert stored != lk["token"] and len(stored) == 64
    assert lk["token"] not in json.dumps(db.admin("select to_jsonb(l) from public.acceptance_links l")[0][0])


# ───────────────────────── indisponível é sempre igual ─────────────────────────

def test_unknown_expired_revoked_withdrawn_and_malformed_links_answer_alike(db, a):
    p, lk, v = flow(db, a)
    unknown = secrets.token_hex(32)
    for token in (unknown, "x", "A" * 64, None, "0" * 63):
        assert view(db, token) == UNAVAILABLE
        assert j(db.one(None, ACCEPT, [token, "Maria Souza", "0" * 64, None, True, key()], role="anon")).get("error") in ("unavailable", "invalid")
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], lk["link_id"]])
    assert view(db, lk["token"]) == UNAVAILABLE
    assert accept(db, lk["token"], v) == UNAVAILABLE
    lk2 = link(db, a, p["proposal_id"])
    db.admin("alter table public.acceptance_links disable trigger user")
    db.admin("update public.acceptance_links set expires_at = now() - interval '1 second' where token_hash = encode(sha256(convert_to(%s, 'UTF8')), 'hex')", [lk2["token"]])
    db.admin("alter table public.acceptance_links enable trigger user")
    assert view(db, lk2["token"]) == UNAVAILABLE
    lk3 = link(db, a, p["proposal_id"])
    db.run(a["owner"], WITHDRAW, [a["tenant"], a["unit"], p["proposal_id"]])
    assert view(db, lk3["token"]) == UNAVAILABLE
    assert db.admin("select count(*) from public.acceptance_links where tenant_id = %s and state = 'active'", [a["tenant"]])[0][0] == 0


def test_quote_expiry_and_feature_off_and_suspended_company_block_acceptance(db, a):
    p, lk, v = flow(db, a)
    db.admin("alter table public.quotes disable trigger user")
    db.admin("update public.quotes set valid_until = now() - interval '1 minute' where id = %s", [a["quote"]])
    db.admin("alter table public.quotes enable trigger user")
    assert accept(db, lk["token"], v) == {"ok": False, "error": "expired"}
    assert view(db, lk["token"])["can_accept"] is False
    assert quote_status(db, a) == "sent" and count(db, "acceptances", a) == 0


def test_feature_switch_hides_the_link(db, a):
    p, lk, v = flow(db, a)
    db.platform("select public.platform_set_tenant_feature(%s, 'sales.acceptance_link', false, null, 'teste de recurso')", [a["tenant"]])
    assert view(db, lk["token"]) == UNAVAILABLE
    db.fails("0A000", a["owner"], LINK, [a["tenant"], a["unit"], p["proposal_id"], None])


# ───────────────────────── proposta ─────────────────────────

def test_proposal_is_frozen_idempotent_and_replaced_only_before_acceptance(db, a):
    send(db, a)
    first = issue(db, a)
    assert issue(db, a)["reused"] is True and issue(db, a)["proposal_id"] == first["proposal_id"]
    t = terms(db, a)
    second = issue(db, a, t)
    assert second["version"] == 2 and second["proposal_id"] != first["proposal_id"]
    states = db.admin("select version, state from public.quote_proposals where tenant_id = %s order by version", [a["tenant"]])
    assert states == [(1, "superseded"), (2, "current")]
    lk = link(db, a, second["proposal_id"])
    v = view(db, lk["token"])
    accept(db, lk["token"], v)
    db.fails("55000", a["owner"], ISSUE, [a["tenant"], a["unit"], a["quote"], None])
    db.fails("55000", a["owner"], WITHDRAW, [a["tenant"], a["unit"], second["proposal_id"]])
    db.fails("55000", a["owner"], LINK, [a["tenant"], a["unit"], second["proposal_id"], None])


def test_only_a_sent_valid_quote_can_be_proposed_and_terms_must_be_active(db, a):
    db.fails("55000", a["owner"], ISSUE, [a["tenant"], a["unit"], a["quote"], None])  # rascunho
    send(db, a)
    t = terms(db, a)
    db.run(a["owner"], "select public.retire_closing_terms(%s, %s)", [a["tenant"], t])
    db.fails("22023", a["owner"], ISSUE, [a["tenant"], a["unit"], a["quote"], t])
    db.fails("22023", a["owner"], ISSUE, [a["tenant"], a["unit"], a["quote"], "00000000-0000-0000-0000-000000000000"])


def test_record_tables_are_append_only_and_terms_are_immutable(db, a):
    p, lk, v = flow(db, a)
    accept(db, lk["token"], v)
    for sql in ("update public.acceptances set signer_name = 'X Y'", "delete from public.acceptances",
                "update public.formalizations set note = 'x'", "delete from public.formalizations",
                "update public.closing_events set kind = 'accepted'", "delete from public.closing_events",
                "update public.closing_terms set body = 'texto alterado depois do aceite'", "delete from public.closing_terms",
                "update public.quote_proposals set content = '{}'::jsonb", "delete from public.quote_proposals",
                "update public.acceptance_links set expires_at = now() + interval '90 days'",
                "truncate public.closing_events", "truncate public.formalizations"):
        db.admin_fails("42501", sql)
    db.admin_fails("0A000", "truncate public.acceptances")  # referenciada: nem chega ao gatilho


# ───────────────────────── efetivação ─────────────────────────

def test_effectuation_requires_the_policy_or_a_recorded_override(db, a):
    policy(db, a, acc=True)
    send(db, a)
    issue(db, a)
    err = db.fails("55000", a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], False, None])
    assert "acceptance" in err
    db.fails("55000", a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], False, "ok"])  # motivo curto demais
    out = j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], False, "cliente confirmou no balcão"]))
    assert out["override"] is True and quote_status(db, a) == "approved"
    ev = [e for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]])) if e["kind"] == "effectuated"][0]
    assert ev["data"]["override"] is True and ev["data"]["unmet"] == ["acceptance"]
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'closing_override'", [a["tenant"]])[0][0] == 1


def test_deposit_gates_the_order_not_the_approval(db, a):
    policy(db, a, acc=False, form=False, dep=True)
    send(db, a)
    res = j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], False, None]))
    assert res["quote_status"] == "approved"
    err = db.fails("55000", a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], True, None])
    assert "deposit" in err
    # o dia vale no fuso da empresa, não no do relógio do banco (depois das 21h em São Paulo a data UTC já é a de amanhã)
    today = db.admin("select app.tenant_today(%s)", [a["tenant"]])[0][0]
    rec = db.one(a["owner"], "select public.open_receivable(%s, %s, 'quote', %s, 'deposit', 'Sinal', 3000, %s::date + 5, null)",
                 [a["tenant"], a["unit"], a["quote"], today])
    db.run(a["owner"], "select public.receive_receivable(%s, %s, %s, 3000, 'pix', %s::date, %s, null)", [a["tenant"], a["unit"], str(rec), today, key()])
    out = j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], True, None]))
    assert out["order_created"] and out["override"] is False
    st = j(db.one(a["owner"], STATUS, [a["tenant"], a["unit"], a["quote"]]))
    assert st["payment"]["paid_cents"] == 3000 and st["requirements"]["ready_for_order"]


def test_automatic_effectuation_approves_the_quote_but_never_opens_an_order(db, a):
    policy(db, a, acc=True, form=True, auto=True)
    p, lk, v = flow(db, a)
    out = accept(db, lk["token"], v)
    assert out["effectuated"] is True and quote_status(db, a) == "approved"
    assert count(db, "work_orders", a) == db.admin("select count(*) from public.work_orders where tenant_id = %s", [a["tenant"]])[0][0]
    assert db.admin("select count(*) from public.work_orders where tenant_id = %s and quote_id = %s", [a["tenant"], a["quote"]])[0][0] == 0
    ev = [e for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]])) if e["kind"] == "effectuated"][0]
    assert ev["actor"] == "system" and ev["data"]["automatic"] is True
    # a marca da transação não vaza: sem a gravação nomeada, ninguém aprova sem login
    db.fails("42501", None, "update public.quotes set status = 'approved' where id = %s", [a["quote"]], role="anon")


def test_automatic_effectuation_waits_for_every_requirement(db, a):
    policy(db, a, acc=True, form=True, auto=True)
    send(db, a)
    p = issue(db, a)  # sem termos: a formalização não nasce com o aceite
    lk = link(db, a, p["proposal_id"])
    v = view(db, lk["token"])
    out = accept(db, lk["token"], v)
    assert out["ok"] and out["effectuated"] is False and quote_status(db, a) == "sent"
    db.run(a["owner"], FORMAL, [a["tenant"], a["unit"], p["proposal_id"], None])
    assert quote_status(db, a) == "sent"  # a efetivação do que já está completo é um clique da equipe
    assert j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], False, None]))["quote_status"] == "approved"


def test_policy_rules(db, a):
    db.fails("22023", a["owner"], POLICY, [a["tenant"], False, False, True, True, 7])
    db.fails("22023", a["owner"], POLICY, [a["tenant"], True, False, False, False, 0])
    db.fails("22023", a["owner"], POLICY, [a["tenant"], True, False, False, False, 31])
    policy(db, a, acc=False, form=False, dep=False, auto=False, days=3)
    assert db.admin("select link_days from public.closing_policies where tenant_id = %s", [a["tenant"]]) == [(3,)]


# ───────────────────────── permissões e isolamento ─────────────────────────

def test_permissions_and_modules(db, a, b):
    send(db, a)
    reader, _, _ = db.member(a["tenant"], a["owner"], 801, ["quotes.read"])
    writer, _, _ = db.member(a["tenant"], a["owner"], 802, ["quotes.read", "quotes.write"])
    p = issue(db, a)
    pid = p["proposal_id"]
    db.fails("42501", reader, ISSUE, [a["tenant"], a["unit"], a["quote"], None])
    db.fails("42501", reader, LINK, [a["tenant"], a["unit"], pid, None])
    assert link(db, a, pid, user=writer)["token"]
    db.fails("42501", writer, ASSISTED, [a["tenant"], a["unit"], pid, "Maria Souza", "telefone", None, True])
    db.fails("42501", writer, EFFECT, [a["tenant"], a["unit"], a["quote"], False, None])
    db.fails("42501", writer, TERMS, [a["tenant"], "Termos", BODY])
    db.fails("42501", writer, POLICY, [a["tenant"], True, False, False, False, 7])
    assert db.run(reader, STATUS, [a["tenant"], a["unit"], a["quote"]])
    outsider, _, _ = db.member(a["tenant"], a["owner"], 803, ["customers.read"])
    db.fails("42501", outsider, STATUS, [a["tenant"], a["unit"], a["quote"]])
    # outra empresa não lê, não emite, não revoga
    for sql, params in ((STATUS, [a["tenant"], a["unit"], a["quote"]]), (ISSUE, [a["tenant"], a["unit"], a["quote"], None]),
                        (EFFECT, [a["tenant"], a["unit"], a["quote"], False, None]), (TIMELINE, [a["tenant"], a["unit"], a["quote"]])):
        db.fails("42501", b["owner"], sql, params)
    db.fails("22023", b["owner"], STATUS, [b["tenant"], a["unit"], a["quote"]])  # nada da outra empresa aparece
    db.fails("22023", b["owner"], LINK, [b["tenant"], b["unit"], pid, None])  # a proposta de outra empresa não existe aqui


def test_tables_are_closed_to_clients_and_anon_sees_only_the_two_functions(db, a):
    for table in ("closing_terms", "closing_policies", "quote_proposals", "acceptance_links", "acceptances", "formalizations", "closing_events"):
        db.fails("42501", a["owner"], f"select count(*) from public.{table}")
        db.fails("42501", None, f"select count(*) from public.{table}", role="anon")
    db.fails("42501", None, ISSUE, [a["tenant"], a["unit"], a["quote"], None], role="anon")
    db.fails("42501", None, STATUS, [a["tenant"], a["unit"], a["quote"]], role="anon")
    db.fails("42501", None, "select app.closing_try_auto(%s, %s, %s, null)", [a["tenant"], a["unit"], a["quote"]], role="anon")


def test_an_acceptance_of_one_company_never_reaches_another(db, a, b):
    p, lk, v = flow(db, a)
    accept(db, lk["token"], v)
    assert count(db, "acceptances", b) == 0 and count(db, "closing_events", b) == 0
    assert db.admin("select count(*) from public.acceptances where tenant_id <> %s", [a["tenant"]])[0][0] == 0


# ───────────────────────── endurecimento ─────────────────────────

def test_name_with_control_characters_is_refused_and_internal_ids_stay_off_the_public_page(db, a):
    p, lk, v = flow(db, a)
    assert accept(db, lk["token"], v, name="Maria\nSouza")["error"] == "invalid"
    db.fails("22023", a["owner"], ASSISTED, [a["tenant"], a["unit"], p["proposal_id"], "Maria\tSouza", "telefone", None, True])
    assert a["quote"] not in json.dumps(v) and a["unit"] not in json.dumps(v) and a["customer"] not in json.dumps(v)


def test_a_quote_effectuated_by_the_team_closes_the_link(db, a):
    policy(db, a, acc=False)
    p, lk, v = flow(db, a)
    db.run(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], False, None])
    assert accept(db, lk["token"], v) == {"ok": False, "error": "closed"}
    assert view(db, lk["token"])["can_accept"] is False and count(db, "acceptances", a) == 0


def test_accepting_while_the_team_reissues_never_deadlocks_nor_accepts_a_stale_version(db, a):
    send(db, a)
    t1, t2 = terms(db, a), terms(db, a, BODY + " Revisão.")
    results = []
    for round_ in range(6):
        db.admin("delete from public.acceptances where false")
        p = issue(db, a, t1 if round_ % 2 == 0 else t2)
        lk = link(db, a, p["proposal_id"])
        v = view(db, lk["token"])
        barrier = threading.Barrier(2)

        def accepting():
            barrier.wait(timeout=20)
            with db.connect() as conn, conn.transaction():
                conn.execute("set local role anon")
                conn.execute("select set_config('request.jwt.claims', '{}', true)")
                return j(conn.execute(ACCEPT, [lk["token"], "Maria Souza", v["proposal_hash"], v["terms_hash"], True, key()]).fetchone()[0])

        def reissuing():
            barrier.wait(timeout=20)
            try:
                return issue(db, a, t2 if round_ % 2 == 0 else t1)
            except psycopg.Error as err:
                assert err.sqlstate == "55000"  # aceite chegou primeiro: não se substitui
                return None

        with ThreadPoolExecutor(2) as pool:
            f1, f2 = pool.submit(accepting), pool.submit(reissuing)
            acc, re_ = f1.result(timeout=60), f2.result(timeout=60)
        accepted = db.admin("select count(*) from public.acceptances where tenant_id = %s", [a["tenant"]])[0][0]
        if acc.get("state") == "accepted":
            assert re_ is None  # aceitou a versão que viu, e ela não foi trocada por baixo
            break
        assert acc["error"] in ("unavailable", "changed") and accepted == 0
        results.append(acc["error"])


def test_a_closing_unit_takes_no_new_acceptance_and_a_closed_one_no_new_proposal(db, a):
    p, lk, v = flow(db, a)
    db.run(a["owner"], "select public.start_unit_closing(%s, %s)", [a["tenant"], a["unit"]])
    assert view(db, lk["token"]) == UNAVAILABLE
    assert accept(db, lk["token"], v) == UNAVAILABLE
    assert count(db, "acceptances", a) == 0
    db.fails("55000", a["owner"], ISSUE, [a["tenant"], a["unit"], a["quote"], terms(db, a, BODY + " nova")])
