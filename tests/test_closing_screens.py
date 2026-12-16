"""Fechamento nas telas: links acompanháveis, "compartilhado" como fato declarado (nunca mensagem enviada), indisponibilidade
rastreada sem mudar a resposta pública, painel e isolamento."""
import json

import psycopg
import pytest

from test_closing import (BODY, EFFECT, STATUS, TIMELINE, UNAVAILABLE, WITHDRAW, accept, count, flow, issue, j, link, policy, send, terms, view)

LINKS = "select public.closing_links(%s, %s, %s)::text"
SHARE = "select public.mark_link_shared(%s, %s, %s, %s)"
BOARD = "select public.closing_board(%s, %s, 50)::text"
REVOKE = "select public.revoke_acceptance_link(%s, %s, %s, %s)"


def expire(db, link_id):
    db.admin("alter table public.acceptance_links disable trigger user")
    db.admin("update public.acceptance_links set expires_at = now() - interval '1 second' where id = %s", [link_id])
    db.admin("alter table public.acceptance_links enable trigger user")


def links(db, a, who=None):
    return j(db.one(who or a["owner"], LINKS, [a["tenant"], a["unit"], a["quote"]]))


def kinds(db, a):
    return [e["kind"] for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]]))]


def test_links_show_every_state_and_never_the_code(db, a):
    send(db, a)
    p = issue(db, a, terms(db, a))
    first = link(db, a, p["proposal_id"])
    second = link(db, a, p["proposal_id"])
    third = link(db, a, p["proposal_id"])
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], second["link_id"], "link errado"])
    expire(db, third["link_id"])
    by = {l["id"]: l for l in links(db, a)}
    assert by[first["link_id"]]["state"] == "active" and by[second["link_id"]]["state"] == "revoked" and by[third["link_id"]]["state"] == "expired"
    assert by[second["link_id"]]["revoked_reason"] == "link errado" and by[first["link_id"]]["views"] == 0
    # nenhum código, nem hash de código, sai por aqui
    dumped = json.dumps(links(db, a))
    for t in (first, second, third):
        assert t["token"] not in dumped
    assert "token" not in dumped and db.admin("select token_hash from public.acceptance_links limit 1")[0][0] not in dumped
    # proposta substituída: os links antigos viram "encerrado"; aceite feito: o ativo vira "usado"
    p2 = issue(db, a, terms(db, a, body=BODY + " Prazo de garantia estendido para noventa dias."))
    assert {l["state"] for l in links(db, a) if l["proposal_id"] == p["proposal_id"]} <= {"revoked", "closed", "expired"}
    lk = link(db, a, p2["proposal_id"])
    v = view(db, lk["token"])
    assert accept(db, lk["token"], v)["ok"]
    assert {l["id"]: l["state"] for l in links(db, a)}[lk["link_id"]] == "used"
    assert {l["id"]: l for l in links(db, a)}[lk["link_id"]]["views"] == 1


def test_sharing_is_a_declared_fact_and_is_never_a_sent_message(db, a):
    p, lk, v = flow(db, a)
    for how in ("copy", "whatsapp_link", "native_share"):
        db.run(a["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], how])
    row = {l["id"]: l for l in links(db, a)}[lk["link_id"]]
    assert row["shares"] == 3 and row["last_shared_how"] == "native_share" and row["last_shared_at"]
    shared = [e for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]])) if e["kind"] == "link_shared"]
    assert len(shared) == 3 and all(e["data"]["declared"] is True and e["actor"] == "staff" for e in shared)
    # não existe, e não é criado, nenhum evento de mensagem enviada: nenhum canal de envio está configurado
    assert not [k for k in kinds(db, a) if "sent" in k or "message" in k]
    assert db.admin("select count(*) from public.outbox_events where payload::text ilike %s", [f"%{lk['link_id']}%"])[0][0] == 0
    db.fails("22023", a["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], "carrier_pigeon"])
    db.fails("22023", a["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], None])
    # o histórico é de inclusão: o link compartilhado depois de revogado já não aceita novo registro
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], lk["link_id"], "cliente pediu outro"])
    db.fails("22023", a["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], "copy"])
    assert {l["id"]: l for l in links(db, a)}[lk["link_id"]]["shares"] == 3


def test_an_unavailable_link_is_tracked_for_the_team_but_answers_the_public_alike(db, a):
    send(db, a)
    p = issue(db, a, terms(db, a))
    lk = link(db, a, p["proposal_id"])
    unknown = view(db, "f" * 64)
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], lk["link_id"], "cancelado"])
    answers = [view(db, lk["token"]) for _ in range(3)]
    assert answers == [unknown] * 3 == [UNAVAILABLE] * 3  # idêntico a um link que nunca existiu
    row = {l["id"]: l for l in links(db, a)}[lk["link_id"]]
    assert row["blocked_count"] == 3 and row["blocked_at"] and row["views"] == 0
    assert kinds(db, a).count("link_unavailable") == 1  # evento só na primeira vez; as demais ficam na contagem
    ev = [e for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]])) if e["kind"] == "link_unavailable"][0]
    assert ev["actor"] == "customer" and ev["data"]["why"] == "revoked"
    # uma consulta com código que não existe não grava nada em lugar nenhum
    before = db.admin("select count(*) from public.closing_events")[0][0]
    view(db, "e" * 64)
    assert db.admin("select count(*) from public.closing_events")[0][0] == before
    # vencido
    lk2 = link(db, a, p["proposal_id"])
    expire(db, lk2["link_id"])
    assert view(db, lk2["token"]) == UNAVAILABLE
    assert [e["data"]["why"] for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]])) if e["kind"] == "link_unavailable"] == ["revoked", "expired"]


def test_the_tracking_never_breaks_the_uniform_answer_when_the_account_is_blocked(db, a):
    send(db, a)
    p = issue(db, a, terms(db, a))
    lk = link(db, a, p["proposal_id"])
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], lk["link_id"], "cancelado"])
    db.admin("select app.mark_account_blocked(%s, true)", [a["tenant"]])
    try:
        assert view(db, lk["token"]) == UNAVAILABLE  # a gravação é recusada pela conta bloqueada e a resposta segue igual
    finally:
        db.admin("select app.mark_account_blocked(%s, false)", [a["tenant"]])


def test_links_and_sharing_follow_permission_unit_and_company(db, a, b):
    p, lk, v = flow(db, a)
    reader = db.member(a["tenant"], a["owner"], 811, ["quotes.read"])[0]
    nobody = db.member(a["tenant"], a["owner"], 812, ["customers.read"])[0]
    assert links(db, a, reader)[0]["id"] == lk["link_id"]
    db.fails("42501", reader, SHARE, [a["tenant"], a["unit"], lk["link_id"], "copy"])  # só ler não registra compartilhamento
    db.fails("42501", nobody, LINKS, [a["tenant"], a["unit"], a["quote"]])
    # outra empresa não enxerga nem registra nada neste link
    db.fails("42501", b["owner"], LINKS, [a["tenant"], a["unit"], a["quote"]])
    db.fails("42501", b["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], "copy"])
    assert j(db.one(b["owner"], LINKS, [b["tenant"], b["unit"], b["quote"]])) == []
    # e quem não entrou não chama nada disso
    for call, args in ((LINKS, [a["tenant"], a["unit"], a["quote"]]), (SHARE, [a["tenant"], a["unit"], lk["link_id"], "copy"]), (BOARD, [a["tenant"], a["unit"]])):
        db.fails("42501", None, call, args, role="anon")


def test_the_board_says_where_each_closing_is_waiting(db, a):
    policy(db, a, acc=True)
    send(db, a)
    row = lambda: j(db.one(a["owner"], BOARD, [a["tenant"], a["unit"]]))[0]
    assert row()["waiting_on"] == "proposal" and row()["views"] == 0
    p = issue(db, a, terms(db, a))
    assert row()["waiting_on"] == "acceptance" and row()["link_active"] is False
    lk = link(db, a, p["proposal_id"])
    assert row()["link_active"] is True
    v = view(db, lk["token"])
    assert row()["views"] == 1 and row()["customer_id"] == a["customer"]
    accept(db, lk["token"], v)
    r = row()
    assert r["waiting_on"] == "effectuation" and r["accepted"] and r["accepted_at"]
    j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], False, None]))
    assert row()["waiting_on"] == "order"
    j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], True, None]))
    assert row()["waiting_on"] == "execution"
    # outra empresa nunca aparece no painel desta
    assert all(x["quote_id"] == a["quote"] for x in j(db.one(a["owner"], BOARD, [a["tenant"], a["unit"]])))


# ───────────────────────── pedido de ajuste pelo link e sinais de atenção ─────────────────────────

CHANGE = "select public.acceptance_request_change(%s, %s, %s)::text"


def ask(db, token, message="Pode incluir a limpeza do filtro no mesmo preço?", k=None):
    from test_closing import key
    return j(db.run(None, CHANGE, [token, message, k or key()], role="anon")[0][0])


def test_customer_can_ask_for_a_change_without_touching_the_proposal_or_the_acceptance(db, a):
    from test_closing import key
    p, lk, v = flow(db, a)
    k = key()
    assert ask(db, lk["token"], k=k) == {"ok": True, "state": "sent"}
    assert ask(db, lk["token"], k=k) == {"ok": True, "state": "already_sent"}  # duplo clique não duplica
    asked = [e for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]])) if e["kind"] == "change_requested"]
    assert len(asked) == 1 and asked[0]["actor"] == "customer" and "filtro" in asked[0]["data"]["message"]
    assert quote_state(db, a) == "sent" and count(db, "acceptances", a) == 0 and view(db, lk["token"])["change_requests"] == 1
    row = j(db.one(a["owner"], BOARD, [a["tenant"], a["unit"]]))[0]
    assert row["change_requested"] is True and row["attention"] == "change_requested"
    # a proposta continua aceitável como antes
    assert accept(db, lk["token"], v)["ok"]
    # depois do aceite não se pede mais ajuste: o que foi aceito é o que vale
    assert ask(db, lk["token"]) == {"ok": False, "error": "closed"}


def test_change_requests_are_validated_limited_and_uniform_for_dead_links(db, a):
    from test_closing import key
    p, lk, v = flow(db, a)
    for bad in ("", "oi", "x" * 501, "texto\x07com controle", None):
        assert ask(db, lk["token"], message=bad) == {"ok": False, "error": "invalid"}
    assert ask(db, lk["token"], message="linha um\nlinha dois")["ok"]  # quebra de linha é permitida
    for _ in range(4):
        assert ask(db, lk["token"])["ok"]
    assert ask(db, lk["token"]) == {"ok": False, "error": "limit"}
    assert len([e for e in j(db.one(a["owner"], TIMELINE, [a["tenant"], a["unit"], a["quote"]])) if e["kind"] == "change_requested"]) == 5
    assert ask(db, "0" * 64) == UNAVAILABLE and ask(db, "nao-e-codigo") == {"ok": False, "error": "invalid"}
    # link revogado e conta bloqueada respondem igual a um link que nunca existiu
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], lk["link_id"], "cancelado"])
    assert ask(db, lk["token"]) == UNAVAILABLE


def test_a_new_version_clears_the_change_flag_and_the_board_ranks_what_needs_action(db, a):
    policy(db, a, acc=True)
    send(db, a)
    board = lambda: j(db.one(a["owner"], BOARD, [a["tenant"], a["unit"]]))[0]
    p = issue(db, a, terms(db, a))
    lk = link(db, a, p["proposal_id"])
    assert board()["attention"] is None
    v = view(db, lk["token"])
    # aberto e parado há dois dias
    db.admin("alter table public.acceptance_links disable trigger user")
    db.admin("update public.acceptance_links set opened_at = now() - interval '3 days' where id = %s", [lk["link_id"]])
    db.admin("alter table public.acceptance_links enable trigger user")
    assert board()["attention"] == "stalled"
    assert ask(db, lk["token"])["ok"] and board()["attention"] == "change_requested"
    # a equipe reemite (versão nova): o pedido anterior pertence à versão antiga e a bandeira some
    p2 = issue(db, a, terms(db, a, body=BODY + " Inclui a limpeza do filtro sem custo adicional."))
    assert board()["change_requested"] is False and board()["attention"] is None
    lk2 = link(db, a, p2["proposal_id"])
    db.run(a["owner"], REVOKE, [a["tenant"], a["unit"], lk2["link_id"], "teste"])
    view(db, lk2["token"])
    assert board()["attention"] == "dead_link_visited"
    lk3 = link(db, a, p2["proposal_id"])
    v3 = view(db, lk3["token"])
    assert accept(db, lk3["token"], v3)["ok"] and board()["attention"] == "accepted_waiting"


def test_the_receipt_data_reaches_only_the_holder_of_the_link(db, a):
    p, lk, v = flow(db, a)
    before = view(db, lk["token"])
    assert before["signer"] is None and before["reference"] is None
    done = accept(db, lk["token"], v)
    after = view(db, lk["token"])
    assert after["accepted"] and after["signer"] == "Maria Souza" and after["reference"] == done["reference"] and len(after["reference"]) == 8
    assert view(db, "d" * 64) == UNAVAILABLE


def quote_state(db, a):
    return db.admin("select status from public.quotes where id = %s", [a["quote"]])[0][0]


def test_settings_are_readable_only_by_staff_with_the_permission_and_never_by_table(db, a, b):
    s = j(db.one(a["owner"], "select public.closing_settings(%s)::text", [a["tenant"]]))
    assert s["policy"]["require_acceptance"] is True and s["policy"]["link_days"] == 7 and s["can_edit"] is True and s["terms"] == []
    terms(db, a)
    s = j(db.one(a["owner"], "select public.closing_settings(%s)::text", [a["tenant"]]))
    assert len(s["terms"]) == 1 and s["terms"][0]["active"] is True and "body" in s["terms"][0]
    # outra empresa e papel anônimo não leem; leitura direta das tabelas continua fechada
    db.fails("42501", b["owner"], "select public.closing_settings(%s)", [a["tenant"]])
    db.fails("42501", a["owner"], "select * from public.closing_terms")
    db.fails("42501", a["owner"], "select * from public.closing_policies")
    db.fails("42501", None, "select public.closing_settings(%s)", [a["tenant"]], role="anon")


def test_an_expired_link_cannot_be_marked_as_shared(db, a):
    p, lk, v = flow(db, a)
    db.run(a["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], "copy"])
    expire(db, lk["link_id"])
    db.fails("22023", a["owner"], SHARE, [a["tenant"], a["unit"], lk["link_id"], "copy"])
    assert {l["id"]: l for l in links(db, a)}[lk["link_id"]]["shares"] == 1
