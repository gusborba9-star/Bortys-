"""Sinal pelo Link de Aceite: o cliente pede para pagar; o valor vem do recebível; só o provedor (evento assinado) confirma."""
import datetime
import json
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from test_closing import EFFECT, UNAVAILABLE, accept, flow, j, key, link, policy, send, view
from test_closing_screens import expire
from test_payments_a2 import CLAIM, CREATED, W, account, ingest, process, status

DEPOSIT = "select public.acceptance_deposit(%s)::text"
PAY = "select public.acceptance_request_payment(%s, %s)::text"
CHECKOUT = "select public.worker_payments_checkout(%s, %s, %s)"
OPEN = "select public.open_receivable(%s, %s, 'quote', %s, 'deposit', 'Sinal', %s, %s::date + 5, null)"
RECEIVE = "select public.receive_receivable(%s, %s, %s, %s, 'pix', %s::date, %s, null)"


def deposit(db, token):
    return j(db.one(None, DEPOSIT, [token], role="anon"))


def pay(db, token, k=None):
    return j(db.one(None, PAY, [token, k or key()], role="anon"))


def ready(db, a, cents=3000):
    """Proposta aceita, orçamento efetivado (aprovado) e sinal aberto: o ponto em que o link passa a mostrar o sinal."""
    policy(db, a, acc=True, form=False, dep=False)
    p, lk, v = flow(db, a)
    p["second"] = link(db, a, p["proposal_id"])
    assert accept(db, lk["token"], v)["ok"]
    j(db.one(a["owner"], EFFECT, [a["tenant"], a["unit"], a["quote"], False, None]))
    today = db.admin("select app.tenant_today(%s)", [a["tenant"]])[0][0]
    rec = str(db.one(a["owner"], OPEN, [a["tenant"], a["unit"], a["quote"], cents, today]))
    return p, lk, rec


def attempts(db, rec):
    return db.admin("select id::text, method, amount_cents, status, checkout_url from public.payment_attempts where receivable_id = %s order by created_at", [rec])


def worker_creates(db, att, ext="sim_ok", url="https://pagamento.simulado.invalid/x"):
    got = db.run(None, CLAIM, [10, 60], **W)
    tok = [r[-1] for r in got if str(r[0]) == att][0]
    if url:
        assert db.one(None, CHECKOUT, [att, tok, url], **W) is True
    assert db.one(None, CREATED, [att, tok, ext, None], **W) is True


def test_no_deposit_no_provider_and_unknown_links_are_told_apart_only_where_it_is_safe(db, a):
    policy(db, a, acc=True, form=False, dep=False)
    p, lk, v = flow(db, a)
    assert deposit(db, lk["token"]) == {"ok": True, "state": "none"}
    assert pay(db, lk["token"]) == {"ok": False, "error": "no_deposit"}
    for bad in ("0" * 64, "xyz", "", "A" * 64):
        assert deposit(db, bad) == UNAVAILABLE
        assert pay(db, bad) == UNAVAILABLE or pay(db, bad) == {"ok": False, "error": "invalid"}
    assert db.one(None, PAY, [lk["token"], "curta"], role="anon") is not None


def test_without_a_provider_the_page_says_so_and_nothing_is_created(db, a):
    p, lk, rec = ready(db, a)
    d = deposit(db, lk["token"])
    assert (d["state"], d["amount_cents"], d["currency"], d["provider"], d["attempt"]) == ("open", 3000, "BRL", "missing", None)
    assert pay(db, lk["token"]) == {"ok": False, "error": "no_provider"}
    assert attempts(db, rec) == []


def test_the_customer_asks_the_amount_is_the_balance_and_only_the_provider_confirms(db, a):
    p, lk, rec = ready(db, a)
    account(db, a)
    d = deposit(db, lk["token"])
    assert d["provider"] == "ready" and d["attempt"] is None
    k = key()
    first = pay(db, lk["token"], k)
    assert first == {"ok": True, "state": "requested", "attempt_status": "created"}
    # mesma chave (duplo clique) e outra chave (outra aba): uma tentativa só
    assert pay(db, lk["token"], k)["state"] == "already_requested"
    assert pay(db, lk["token"])["state"] == "already_requested"
    (att, method, cents, st, url), = attempts(db, rec)
    assert (method, cents, st, url) == ("link", 3000, "created", None)
    # a chave que o cliente mandou não é a chave guardada (nem se adivinha pela de outro link)
    assert db.admin("select idempotency_key from public.payment_attempts where id = %s", [att])[0][0] not in (k,)
    # antes de o provedor criar a cobrança não há endereço de pagamento e nada está pago
    assert deposit(db, lk["token"])["attempt"] == {"status": "created", "live": True, "checkout_url": None, "expires_at": deposit(db, lk["token"])["attempt"]["expires_at"]}
    # o trabalhador já gravou o endereço, mas a cobrança ainda não existe no provedor: o cliente não vê endereço algum
    lease = [r[-1] for r in db.run(None, CLAIM, [10, 60], **W) if str(r[0]) == att][0]
    assert db.one(None, CHECKOUT, [att, lease, "https://pagamento.simulado.invalid/x"], **W) is True
    assert deposit(db, lk["token"])["attempt"]["checkout_url"] is None
    assert db.one(None, CREATED, [att, lease, "sim_pay_1", None], **W) is True
    d = deposit(db, lk["token"])
    assert d["attempt"]["status"] == "pending" and d["attempt"]["checkout_url"] == "https://pagamento.simulado.invalid/x"
    # voltar do provedor não é prova: o recebível segue aberto até o evento assinado
    assert d["state"] == "open"
    assert db.admin("select status, paid_cents from public.receivables where id = %s", [rec]) == [("open", 0)]
    acc = db.admin("select provider_account_id::text from public.payment_attempts where id = %s", [att])[0][0]
    assert ingest(db, acc, "e_forged", "payment.confirmed", {"attempt": "sim_pay_1", "amount_cents": 3000}, ok=False)["accepted"] is False
    process(db)
    assert db.admin("select status from public.receivables where id = %s", [rec]) == [("open",)]
    ingest(db, acc, "e_ok", "payment.confirmed", {"attempt": "sim_pay_1", "amount_cents": 3000, "fee_cents": 90})
    assert process(db)["applied"] == 1
    d = deposit(db, lk["token"])
    assert d["state"] == "paid" and d["amount_cents"] == 0 and d["attempt"]["checkout_url"] is None
    assert pay(db, lk["token"]) == {"ok": False, "error": "paid"}
    st = j(db.one(a["owner"], "select public.closing_status(%s, %s, %s)::text", [a["tenant"], a["unit"], a["quote"]]))
    assert st["payment"]["paid_cents"] == 3000
    kinds = [e[0] for e in db.admin("select kind from public.closing_events where quote_id = %s order by seq", [a["quote"]])]
    assert kinds.count("payment_requested") == 1


def test_a_wrong_amount_never_pays_the_deposit(db, a):
    p, lk, rec = ready(db, a)
    acc = account(db, a)
    pay(db, lk["token"])
    (att, *_), = attempts(db, rec)
    worker_creates(db, att, "sim_wrong")
    ingest(db, acc, "e_low", "payment.confirmed", {"attempt": "sim_wrong", "amount_cents": 100})
    process(db)
    assert db.admin("select status, paid_cents from public.receivables where id = %s", [rec]) == [("open", 0)]


def test_a_partially_paid_deposit_asks_only_for_the_balance(db, a):
    p, lk, rec = ready(db, a)
    account(db, a)
    today = db.admin("select app.tenant_today(%s)", [a["tenant"]])[0][0]
    db.run(a["owner"], RECEIVE, [a["tenant"], a["unit"], rec, 1000, today, key()])
    d = deposit(db, lk["token"])
    assert (d["state"], d["amount_cents"], d["total_cents"]) == ("partial", 2000, 3000)
    assert pay(db, lk["token"])["ok"]
    assert attempts(db, rec)[0][2] == 2000


def test_eight_concurrent_requests_create_exactly_one_attempt(db, a):
    p, lk, rec = ready(db, a)
    account(db, a)
    barrier = threading.Barrier(8)

    def work(_):
        barrier.wait(timeout=20)
        with db.connect() as conn, conn.transaction():
            conn.execute("set local role anon")
            conn.execute("select set_config('request.jwt.claims', '{}', true)")
            return j(conn.execute(PAY, [lk["token"], key()]).fetchone()[0])

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(work, range(8)))
    assert sorted(r["state"] for r in results).count("requested") == 1
    assert len(attempts(db, rec)) == 1


def test_a_revoked_expired_or_closed_link_cannot_ask_or_see(db, a):
    p, lk, rec = ready(db, a)
    account(db, a)
    db.run(a["owner"], "select public.revoke_acceptance_link(%s, %s, %s, 'enviado errado')", [a["tenant"], a["unit"], lk["link_id"]])
    assert deposit(db, lk["token"]) == UNAVAILABLE and pay(db, lk["token"]) == UNAVAILABLE
    assert attempts(db, rec) == []
    lk2 = p["second"]
    expire(db, lk2["link_id"])
    assert deposit(db, lk2["token"]) == UNAVAILABLE and pay(db, lk2["token"]) == UNAVAILABLE


def test_a_cancelled_deposit_is_not_offered(db, a):
    p, lk, rec = ready(db, a)
    account(db, a)
    db.run(a["owner"], "select public.cancel_receivable(%s, %s, %s, 'sinal cancelado')", [a["tenant"], a["unit"], rec])
    assert deposit(db, lk["token"]) == {"ok": True, "state": "none"}
    assert pay(db, lk["token"]) == {"ok": False, "error": "no_deposit"}


def test_nothing_internal_reaches_the_customer(db, a):
    p, lk, rec = ready(db, a)
    account(db, a)
    pay(db, lk["token"])
    (att, *_), = attempts(db, rec)
    worker_creates(db, att, "sim_priv")
    dumped = json.dumps(deposit(db, lk["token"]))
    for secret in (a["tenant"], a["unit"], rec, att, "sim_priv", str(a["quote"])):
        assert str(secret) not in dumped


def test_the_checkout_address_is_https_only_and_needs_the_live_lease(db, a):
    p, lk, rec = ready(db, a)
    account(db, a)
    pay(db, lk["token"])
    (att, *_), = attempts(db, rec)
    got = db.run(None, CLAIM, [10, 60], **W)
    tok = [r[-1] for r in got if str(r[0]) == att][0]
    for bad in ("http://x.example/p", "javascript:alert(1)", "https://x.example/ a", "https://x.example/\n", "https://" + "a" * 600):
        db.fails("22023", None, CHECKOUT, [att, tok, bad], **W)
    assert db.one(None, CHECKOUT, [att, secrets.token_hex(16).join(["00000000-0000-4000-8000-", ""])[:36], "https://x.example/p"], **W) is False
    assert db.admin("select checkout_url from public.payment_attempts where id = %s", [att]) == [(None,)]


def test_surface_closed_to_everyone_but_the_right_role(db, a):
    p, lk, rec = ready(db, a)
    db.fails("42501", a["owner"], PAY, [lk["token"], key()])
    db.fails("42501", a["owner"], DEPOSIT, [lk["token"]])
    db.fails("42501", None, CHECKOUT, ["00000000-0000-4000-8000-000000000000", "00000000-0000-4000-8000-000000000000", "https://x.example/p"], role="anon")
    db.fails("42501", a["owner"], CHECKOUT, ["00000000-0000-4000-8000-000000000000", "00000000-0000-4000-8000-000000000000", "https://x.example/p"])
    db.fails("42501", None, "select * from app.closing_link_context(%s)", [lk["token"]], role="anon")


def test_one_company_link_never_reaches_the_deposit_of_another(db, a, b):
    p, lk, rec = ready(db, a)
    account(db, a)
    # o recebível de b não aparece no link de a, mesmo que b tenha um sinal
    assert deposit(db, lk["token"])["amount_cents"] == 3000
    assert db.admin("select count(*) from public.receivables where tenant_id = %s and kind = 'deposit'", [b["tenant"]])[0][0] == 0
    pay(db, lk["token"])
    assert db.admin("select count(*) from public.payment_attempts where tenant_id = %s", [b["tenant"]])[0][0] == 0


def test_a_link_cannot_be_used_to_hammer_the_payment_request(db, a):
    p, lk, rec = ready(db, a)
    account(db, a)
    seen = 0
    for _ in range(14):
        try:
            pay(db, lk["token"])
            seen += 1
        except Exception as err:  # noqa: BLE001 - o limite chega como erro do banco
            assert getattr(err, "sqlstate", None) == "53400"
            break
    assert 1 <= seen <= 10
    assert len(attempts(db, rec)) == 1
