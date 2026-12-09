"""A2: tentativas, caixa de eventos, baixa externa, reembolso, disputa, repasse, conciliação e fiscal (provedor simulado)."""
import datetime
import json
import secrets
import threading

import pytest

from test_receivables import FUTURE, TODAY, open_manual, row

REGISTER = "select public.register_provider_account(%s, %s, %s, %s, %s, %s, %s)"
DISABLE = "select public.disable_provider_account(%s, %s, %s)"
ATTEMPT = "select public.create_payment_attempt(%s, %s, %s, %s, %s, %s, %s, %s)"
CANCEL_ATTEMPT = "select public.cancel_payment_attempt(%s, %s, %s)"
LIST = "select public.payment_attempts_list(%s, %s, %s)"
RECON = "select public.payments_reconciliation(%s, %s)"
RESOLVE = "select public.resolve_reconciliation_issue(%s, %s, %s, %s)"
FISCAL = "select public.request_fiscal_document(%s, %s, %s, %s, %s, %s)"
FISCAL_CANCEL = "select public.request_fiscal_cancellation(%s, %s, %s, %s)"
FISCAL_LIST = "select public.fiscal_documents_list(%s, %s, %s)"
CLAIM = "select * from public.worker_payments_claim(%s, %s)"
CREATED = "select public.worker_payments_created(%s, %s, %s, %s)"
FAILED = "select public.worker_payments_failed(%s, %s, %s)"
INGEST = "select public.worker_payments_ingest(%s, %s, %s, %s, %s, %s)"
PROCESS = "select public.worker_payments_process(%s, %s)"
SETTLE = "select public.worker_payments_settlement(%s, %s, %s, %s, %s, %s)"
SCAN = "select public.worker_payments_scan(%s)"
FCLAIM = "select * from public.worker_fiscal_claim(%s, %s)"
FSUBMIT = "select public.worker_fiscal_submitted(%s, %s, %s)"
FFAIL = "select public.worker_fiscal_failed(%s, %s, %s)"
W = {"role": "bortys_worker"}


def key():
    return secrets.token_urlsafe(16)


def account(db, a, channel="payments", mode="simulator", provider="simulador"):
    return str(db.one(a["owner"], REGISTER, [a["tenant"], a["unit"], provider, channel, mode, "cofre/simulador", "a" * 16]))


def attempt(db, a, rec, acc, method="pix", amount=None, who=None):
    r = db.one(who or a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, method, key(), amount, None])
    return r["attempt"]


def external(db, att, ext):
    """O trabalhador cria a cobrança no provedor (simulado) e guarda o id dele."""
    lease = db.admin("select lease_token from public.payment_attempts where id = %s", [att])
    got = db.run(None, CLAIM, [10, 60], **W)
    tok = [r[-1] for r in got if str(r[0]) == att][0]
    assert db.one(None, CREATED, [att, tok, ext, None], **W) is True
    return ext


def ingest(db, acc, ev, typ, payload, ok=True, at=None):
    return db.one(None, INGEST, [acc, ev, typ, at or datetime.datetime.now(datetime.timezone.utc), json.dumps(payload), ok], **W)


def process(db):
    return db.one(None, PROCESS, [50, 60], **W)


def due(db):
    db.admin("update public.payment_events set next_attempt_at = now() - interval '1 second' where status = 'received'")


def confirmed(db, a, total=5000, amount=None, fee=120, method="pix", acc=None):
    rec = open_manual(db, a, total)
    acc = acc or account(db, a)
    att = attempt(db, a, rec, acc, method, amount)
    ext = external(db, att, "pay_" + key())
    ingest(db, acc, "e_" + key(), "payment.confirmed", {"attempt": ext, "amount_cents": amount or total, "fee_cents": fee})
    assert process(db)["applied"] == 1
    return rec, acc, att, ext


def status(db, att):
    return db.admin("select status, fee_cents, refunded_cents, payment_id is not null from public.payment_attempts where id = %s", [att])[0]


def integrity(db, a):
    return db.one(a["owner"], "select public.receivables_integrity(%s, %s)", [a["tenant"], a["unit"]])["inconsistent"]


# ───────────────────────── contas ─────────────────────────
def test_accounts_hold_only_a_reference_never_live_and_are_permissioned(db, a, b):
    acc = account(db, a)
    db.fails("22023", a["owner"], REGISTER, [a["tenant"], a["unit"], "asaas", "payments", "live", "cofre/x", "b" * 16])
    db.fails("23514", a["owner"], REGISTER, [a["tenant"], a["unit"], "simulador", "payments", "simulator", "cofre/x", "b" * 16])
    db.fails("22023", a["owner"], REGISTER, [a["tenant"], a["unit"], "asaas", "other", "sandbox", "cofre/x", "b" * 16])
    # o segredo em si não cabe no campo de referência
    db.fails("23514", a["owner"], REGISTER, [a["tenant"], a["unit"], "asaas", "payments", "sandbox", "chave com espaço ou $", "b" * 16])
    reader, _, _ = db.member(a["tenant"], a["owner"], 191, ["finance.read"])
    db.fails("42501", reader, REGISTER, [a["tenant"], a["unit"], "asaas", "payments", "sandbox", "cofre/x", "b" * 16])
    db.fails("42501", b["owner"], REGISTER, [a["tenant"], a["unit"], "asaas", "payments", "sandbox", "cofre/x", "b" * 16])
    lst = db.one(reader, "select public.provider_accounts_list(%s, %s)", [a["tenant"], a["unit"]])
    assert [x["id"] for x in lst] == [acc] and "secret_ref" not in lst[0]
    db.fails("42501", b["owner"], "select public.provider_accounts_list(%s, %s)", [a["tenant"], a["unit"]])
    db.run(a["owner"], DISABLE, [a["tenant"], a["unit"], acc])
    rec = open_manual(db, a, 1000)
    db.fails("22023", a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "pix", key(), None, None])
    db.admin_fails("23514", "update public.provider_accounts set mode = 'sandbox' where id = %s", [acc])


# ───────────────────────── tentativas ─────────────────────────
def test_attempt_is_bound_to_the_balance_idempotent_and_one_live_per_method(db, a, b):
    rec = open_manual(db, a, 5000)
    acc = account(db, a)
    k = key()
    r = db.one(a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "pix", k, None, None])
    assert r["amount_cents"] == 5000 and r["status"] == "created" and r["replayed"] is False
    again = db.one(a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "pix", k, None, None])
    assert again["attempt"] == r["attempt"] and again["replayed"] is True
    db.fails("22023", a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "boleto", k, None, None])
    db.fails("23514", a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "pix", key(), None, None])  # já há uma viva
    attempt(db, a, rec, acc, "boleto", 2000)
    db.fails("23514", a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "card", key(), 5001, None])  # acima do saldo
    db.fails("22023", a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "link", "curta", None, None])
    db.fails("22023", a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "cheque", key(), None, None])
    db.run(a["owner"], CANCEL_ATTEMPT, [a["tenant"], a["unit"], r["attempt"]])
    db.run(a["owner"], CANCEL_ATTEMPT, [a["tenant"], a["unit"], r["attempt"]])  # repetir não faz mal
    attempt(db, a, rec, acc, "pix")  # cancelada libera
    # outra empresa e quem não escreve no financeiro
    db.fails("22023", b["owner"], ATTEMPT, [b["tenant"], b["unit"], rec, acc, "link", key(), None, None])
    reader, _, _ = db.member(a["tenant"], a["owner"], 192, ["finance.read"])
    db.fails("42501", reader, ATTEMPT, [a["tenant"], a["unit"], rec, acc, "link", key(), None, None])
    db.fails("42501", b["owner"], LIST, [a["tenant"], a["unit"], None])
    assert len(db.one(reader, LIST, [a["tenant"], a["unit"], rec])) == 3
    db.fails("42501", a["owner"], "select * from public.payment_attempts")


def test_a_closed_or_cancelled_receivable_takes_no_attempt_and_cancelling_drops_the_live_ones(db, a):
    rec = open_manual(db, a, 3000)
    acc = account(db, a)
    att = attempt(db, a, rec, acc)
    db.run(a["owner"], "select public.cancel_receivable(%s, %s, %s, 'motivo de teste')", [a["tenant"], a["unit"], rec])
    assert status(db, att)[0] == "cancelled"
    db.fails("23514", a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "pix", key(), None, None])


def test_worker_claims_creates_and_backs_off_a_failing_provider(db, a):
    rec = open_manual(db, a, 3000)
    acc = account(db, a)
    att = attempt(db, a, rec, acc)
    got = db.run(None, CLAIM, [5, 60], **W)
    assert [str(r[0]) for r in got] == [att] and got[0][4] == "simulador" and got[0][6] == "cofre/simulador"
    assert db.run(None, CLAIM, [5, 60], **W) == []  # com lease, ninguém mais pega
    tok = got[0][-1]
    assert db.one(None, FAILED, [att, tok, "provedor fora do ar"], **W) is True
    assert db.run(None, CLAIM, [5, 60], **W) == []  # espera crescente
    db.admin("update public.payment_attempts set next_attempt_at = now() where id = %s", [att])
    got = db.run(None, CLAIM, [5, 60], **W)
    assert db.one(None, CREATED, [att, uuid_other(), "pay_x", None], **W) is False  # lease errado
    assert db.one(None, CREATED, [att, got[0][-1], "pay_x", None], **W) is True
    assert status(db, att)[0] == "pending"
    for who in (a["owner"], None):
        db.fails("42501", who, CLAIM, [1, 1])


def uuid_other():
    import uuid
    return str(uuid.uuid4())


# ───────────────────────── caixa de eventos ─────────────────────────
def test_ingest_rejects_bad_signature_unknown_account_pii_and_wrong_channel_and_dedupes(db, a, b):
    rec = open_manual(db, a, 3000)
    acc = account(db, a)
    att = attempt(db, a, rec, acc)
    ext = external(db, att, "pay_1")
    ok = {"attempt": ext}
    assert ingest(db, acc, "e1", "payment.pending", ok, ok=False) == {"accepted": False, "reason": "signature"}
    assert ingest(db, uuid_other(), "e1", "payment.pending", ok)["reason"] == "account"
    # dado do pagador não entra na caixa
    assert ingest(db, acc, "e2", "payment.confirmed", {**ok, "payer_name": "Fulano", "payer_tax_id": "123"})["reason"] == "invalid"
    assert ingest(db, acc, "e3", "fiscal.authorized", {"document": "d1", "number": "1"})["reason"] == "invalid"
    assert ingest(db, acc, "e4", "payment.exploded", ok)["reason"] == "invalid"
    big = {**ok, "message": "x" * 5000}
    assert ingest(db, acc, "e5", "payment.failed", big)["reason"] == "invalid"
    assert db.admin("select count(*) from public.payment_events")[0][0] == 0
    assert ingest(db, acc, "e6", "payment.pending", ok)["duplicate"] is False
    assert ingest(db, acc, "e6", "payment.pending", ok)["duplicate"] is True
    assert db.admin("select count(*) from public.payment_events")[0][0] == 1
    # o conteúdo recebido não se reescreve, nem o resultado depois de processado
    db.admin_fails("23514", "update public.payment_events set payload = '{}'::jsonb")
    process(db)
    db.admin_fails("23514", "update public.payment_events set status = 'received'")
    db.fails("42501", None, "select count(*) from public.payment_events", role="bortys_worker")
    db.fails("42501", a["owner"], INGEST, [acc, "e7", "payment.pending", datetime.datetime.now(datetime.timezone.utc), "{}", True])


def test_a_disabled_account_accepts_nothing_and_events_belong_to_the_account_company(db, a, b):
    acc = account(db, a)
    ingest(db, acc, "e1", "payment.pending", {"attempt": "x"})
    assert db.admin("select tenant_id::text from public.payment_events")[0][0] == a["tenant"]
    db.run(a["owner"], DISABLE, [a["tenant"], a["unit"], acc])
    assert ingest(db, acc, "e2", "payment.pending", {"attempt": "x"})["reason"] == "account"


# ───────────────────────── confirmação e baixa ─────────────────────────
def test_confirmation_settles_the_receivable_with_fee_ledger_and_reference_and_replay_is_harmless(db, a):
    rec, acc, att, ext = confirmed(db, a, 5000, fee=150)
    assert row(db, rec) == ("paid", 5000, 5000)
    assert status(db, att) == ("confirmed", 150, 0, True)
    pay = db.admin("""select p.origin, p.fee_cents, p.method, p.payment_reference_id is not null, l.direction, l.amount_cents, r.status
                      from public.receivable_payments p join public.ledger_entries l on l.id = p.ledger_entry_id
                      join public.payment_references r on r.id = p.payment_reference_id where p.receivable_id = %s""", [rec])
    assert pay == [("external", 150, "pix", True, "in", 5000, "confirmed")]
    assert integrity(db, a) == []
    # o mesmo evento 10 vezes: um efeito só
    ingest_again = [ingest(db, acc, "e_dup", "payment.confirmed", {"attempt": ext, "amount_cents": 5000, "fee_cents": 150}) for _ in range(3)]
    assert [x["duplicate"] for x in ingest_again] == [False, True, True]
    assert process(db)["stale"] == 1  # outro id de evento para o que já foi baixado
    assert db.admin("select count(*) from public.receivable_payments where receivable_id = %s", [rec])[0][0] == 1
    # a baixa vinda do provedor não se estorna à mão
    pid = db.admin("select id::text from public.receivable_payments where receivable_id = %s", [rec])[0][0]
    db.fails("23514", a["owner"], "select public.reverse_receivable_payment(%s, %s, %s, %s, null)", [a["tenant"], a["unit"], pid, key()])
    # nem a parcela quitada recebe outra tentativa
    db.fails("23514", a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, acc, "pix", key(), None, None])


def test_events_out_of_order_never_move_the_state_backwards(db, a):
    rec = open_manual(db, a, 3000)
    acc = account(db, a)
    att = attempt(db, a, rec, acc)
    ext = external(db, att, "pay_ooo")
    ingest(db, acc, "e1", "payment.confirmed", {"attempt": ext, "amount_cents": 3000})
    ingest(db, acc, "e2", "payment.pending", {"attempt": ext})
    ingest(db, acc, "e3", "payment.failed", {"attempt": ext})
    r = process(db)
    assert (r["applied"], r["stale"]) == (1, 2)
    assert status(db, att)[0] == "confirmed" and row(db, rec)[0] == "paid"


def test_a_refund_that_arrives_before_the_confirmation_waits_and_then_applies(db, a):
    rec = open_manual(db, a, 3000)
    acc = account(db, a)
    att = attempt(db, a, rec, acc)
    ext = external(db, att, "pay_wait")
    ingest(db, acc, "r1", "refund.created", {"attempt": ext, "refund": "rf1", "amount_cents": 1000})
    assert process(db)["retry"] == 1
    assert db.admin("select status, attempts from public.payment_events")[0] == ("received", 1)
    ingest(db, acc, "c1", "payment.confirmed", {"attempt": ext, "amount_cents": 3000})
    process(db)
    due(db)
    r = process(db)
    assert r["applied"] == 1 and row(db, rec) == ("partial", 2000, 3000)


def test_money_for_a_closed_receivable_or_with_a_different_amount_becomes_an_issue_not_a_loss(db, a):
    rec = open_manual(db, a, 3000)
    acc = account(db, a)
    att = attempt(db, a, rec, acc)
    ext = external(db, att, "pay_late")
    # valor diferente do cobrado: nada é baixado
    ingest(db, acc, "m1", "payment.confirmed", {"attempt": ext, "amount_cents": 2999})
    assert process(db)["issue"] == 1 and row(db, rec)[1] == 0 and status(db, att)[0] == "pending"
    # cancelada antes de o dinheiro chegar: o dinheiro chega e vira pendência
    db.run(a["owner"], "select public.cancel_receivable(%s, %s, %s, 'motivo de teste')", [a["tenant"], a["unit"], rec])
    db.admin("update public.payment_attempts set status = 'pending' where id = %s", [att])
    ingest(db, acc, "m2", "payment.confirmed", {"attempt": ext, "amount_cents": 3000})
    assert process(db)["issue"] == 1
    assert row(db, rec)[:2] == ("cancelled", 0) and status(db, att)[0] == "confirmed"
    kinds = {r[0] for r in db.admin("select kind from public.reconciliation_issues where status = 'open'")}
    assert kinds == {"amount_mismatch", "payment_not_applicable"}
    rc = db.one(a["owner"], RECON, [a["tenant"], a["unit"]])
    assert len(rc["open_issues"]) == 2 and rc["confirmed_unsettled_cents"] == 3000
    iid = rc["open_issues"][0]["id"]
    db.fails("22023", a["owner"], RESOLVE, [a["tenant"], a["unit"], iid, "x"])
    db.run(a["owner"], RESOLVE, [a["tenant"], a["unit"], iid, "devolvido ao cliente pelo provedor"])
    db.fails("22023", a["owner"], RESOLVE, [a["tenant"], a["unit"], iid, "devolvido ao cliente pelo provedor"])
    reader, _, _ = db.member(a["tenant"], a["owner"], 193, ["finance.read"])
    db.fails("42501", reader, RESOLVE, [a["tenant"], a["unit"], iid, "tentativa sem permissão"])


# ───────────────────────── reembolso e disputa ─────────────────────────
def test_partial_and_total_refunds_mirror_in_the_ledger_and_never_exceed_the_payment(db, a):
    rec, acc, att, ext = confirmed(db, a, 5000, fee=100)
    ingest(db, acc, "rf1", "refund.created", {"attempt": ext, "refund": "R1", "amount_cents": 2000})
    ingest(db, acc, "rf1b", "refund.created", {"attempt": ext, "refund": "R1", "amount_cents": 2000})  # outro id de evento, mesmo reembolso
    r = process(db)
    assert (r["applied"], r["stale"]) == (1, 1)
    assert row(db, rec) == ("partial", 3000, 5000) and status(db, att)[2] == 2000
    ingest(db, acc, "rf2", "refund.created", {"attempt": ext, "refund": "R2", "amount_cents": 3001})
    assert process(db)["issue"] == 1 and row(db, rec)[1] == 3000
    ingest(db, acc, "rf3", "refund.created", {"attempt": ext, "refund": "R3", "amount_cents": 3000})
    assert process(db)["applied"] == 1
    assert row(db, rec) == ("open", 0, 5000)
    assert db.admin("select status from public.payment_references where external_id = %s", [ext])[0][0] == "refunded"
    assert db.admin("""select direction, sum(amount_cents) from public.ledger_entries
                       where tenant_id = %s and source_type like 'receivable_%%' group by direction order by direction""", [a["tenant"]]) \
        == [("in", 5000), ("out", 5000)]
    assert integrity(db, a) == []
    assert db.admin("select kind, count(*) from public.receivable_payments where receivable_id = %s group by kind order by kind", [rec]) \
        == [("payment", 1), ("refund", 2)]
    hist = db.one(a["owner"], "select public.receivable_history(%s, %s, %s)", [a["tenant"], a["unit"], rec])
    assert [h["kind"] for h in hist].count("refunded") == 2
    # a parcela reaberta pode ser cobrada de novo
    attempt(db, a, rec, acc, "boleto")


def test_dispute_lost_charges_back_once_won_moves_nothing(db, a):
    rec, acc, att, ext = confirmed(db, a, 5000)
    ingest(db, acc, "d1", "dispute.opened", {"attempt": ext, "dispute": "D1", "amount_cents": 5000})
    assert process(db)["applied"] == 1
    assert row(db, rec)[1] == 5000  # aberta não mexe no caixa
    ingest(db, acc, "d2", "dispute.lost", {"attempt": ext, "dispute": "D1"})
    ingest(db, acc, "d3", "dispute.lost", {"attempt": ext, "dispute": "D1"})
    ingest(db, acc, "d4", "dispute.won", {"attempt": ext, "dispute": "D1"})
    r = process(db)
    assert r["applied"] == 1 and r["stale"] == 2
    assert row(db, rec) == ("open", 0, 5000)
    assert db.admin("select cause, amount_cents from public.payment_refunds") == [("chargeback", 5000)]
    assert db.admin("select status from public.payment_disputes")[0][0] == "lost"
    assert integrity(db, a) == []
    rec2, acc2, att2, ext2 = confirmed(db, a, 4000, acc=acc)
    ingest(db, acc2, "w1", "dispute.opened", {"attempt": ext2, "dispute": "D2", "amount_cents": 4000})
    ingest(db, acc2, "w2", "dispute.won", {"attempt": ext2, "dispute": "D2"})
    process(db)
    due(db)
    process(db)
    assert row(db, rec2)[1] == 4000 and status(db, att2)[2] == 0
    assert sorted(r[0] for r in db.admin("select status from public.payment_disputes")) == ["lost", "won"]


def test_concurrent_processing_and_ingest_make_exactly_one_effect(db, a):
    rec = open_manual(db, a, 4000)
    acc = account(db, a)
    att = attempt(db, a, rec, acc)
    ext = external(db, att, "pay_conc")
    errors, results = [], []

    def push():
        try:
            results.append(ingest(db, acc, "same", "payment.confirmed", {"attempt": ext, "amount_cents": 4000}))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=push) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors and sum(1 for r in results if not r["duplicate"]) == 1
    runs = []

    def work():
        try:
            runs.append(process(db))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=work) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors and sum(r["applied"] for r in runs) == 1
    assert db.admin("select count(*) from public.receivable_payments where receivable_id = %s", [rec])[0][0] == 1
    assert row(db, rec) == ("paid", 4000, 4000) and integrity(db, a) == []


def test_an_event_that_never_finds_its_attempt_goes_dead_with_an_issue(db, a):
    acc = account(db, a)
    ingest(db, acc, "orphan", "payment.confirmed", {"attempt": "nao_existe", "amount_cents": 100})
    for _ in range(8):
        process(db)
        due(db)
    assert db.admin("select status, attempts from public.payment_events")[0] == ("dead", 8)
    assert db.admin("select kind from public.reconciliation_issues")[0][0] == "dead_event"
    assert db.one(a["owner"], RECON, [a["tenant"], a["unit"]])["dead_events"] == 1


# ───────────────────────── repasse e conciliação ─────────────────────────
def test_settlement_matches_attempts_and_everything_else_becomes_an_issue(db, a):
    rec, acc, att, ext = confirmed(db, a, 5000, fee=100)
    rec2, _, att2, ext2 = confirmed(db, a, 3000, fee=60, acc=acc)
    items = [{"attempt": ext, "amount_cents": 5000, "fee_cents": 100},
             {"attempt": ext2, "amount_cents": 2999, "fee_cents": 60},
             {"attempt": "desconhecida", "amount_cents": 700, "fee_cents": 7}]
    gross, fee = 5000 + 2999 + 700, 100 + 60 + 7
    db.fails("22023", None, SETTLE, [acc, "S1", TODAY, gross + 1, fee, json.dumps(items)], **W)  # total não bate com as linhas
    r = db.one(None, SETTLE, [acc, "S1", TODAY, gross, fee, json.dumps(items)], **W)
    assert r["issues"] == 2 and r["replayed"] is False
    assert db.one(None, SETTLE, [acc, "S1", TODAY, gross, fee, json.dumps(items)], **W)["replayed"] is True
    assert status(db, att)[0] == "settled" and status(db, att2)[0] == "confirmed"  # valor diferente não liquida em silêncio
    assert sorted(x[0] for x in db.admin("select kind from public.reconciliation_issues")) == ["settlement_amount", "settlement_unmatched"]
    s = db.admin("select gross_cents, fee_cents, net_cents from public.provider_settlements")[0]
    assert s == (gross, fee, gross - fee)
    db.admin_fails("23514", "update public.provider_settlements set net_cents = 1")
    # liquidação duas vezes da mesma tentativa vira pendência, não dupla liquidação
    r2 = db.one(None, SETTLE, [acc, "S2", TODAY, 5000, 100, json.dumps([items[0]])], **W)
    assert r2["issues"] == 1
    rc = db.one(a["owner"], RECON, [a["tenant"], a["unit"]])
    assert rc["settled_net_cents"] == (gross - fee) + 4900 and rc["confirmed_unsettled_cents"] == 3000


def test_fee_difference_is_flagged_and_unsettled_payments_surface_after_the_deadline(db, a):
    rec, acc, att, ext = confirmed(db, a, 5000, fee=100)
    r = db.one(None, SETTLE, [acc, "S1", TODAY, 5000, 90, json.dumps([{"attempt": ext, "amount_cents": 5000, "fee_cents": 90}])], **W)
    assert r["issues"] == 1 and status(db, att)[0] == "settled"
    rec2, _, att2, _ = confirmed(db, a, 2000, acc=acc)
    assert db.one(None, SCAN, [5], **W) == 0
    db.admin("update public.payment_attempts set confirmed_at = now() - interval '6 days' where id = %s", [att2])
    assert db.one(None, SCAN, [5], **W) == 1
    assert db.one(None, SCAN, [5], **W) == 1
    assert db.admin("select count(*) from public.reconciliation_issues where kind = 'settlement_missing'")[0][0] == 1  # não se repete


def test_settlement_needs_an_active_payments_account(db, a):
    acc = account(db, a)
    fiscal = account(db, a, "fiscal", provider="fiscal_sim")
    db.fails("22023", None, SETTLE, [fiscal, "S1", TODAY, 0, 0, "[]"], **W)
    db.fails("22023", None, SETTLE, [uuid_other(), "S1", TODAY, 0, 0, "[]"], **W)
    db.fails("22023", None, SETTLE, [acc, "S1", TODAY, 10, 20, "[]"], **W)
    db.fails("42501", a["owner"], SETTLE, [acc, "S1", TODAY, 0, 0, "[]"])


# ───────────────────────── fiscal ─────────────────────────
def doc(db, a, rec, facc, kind="nfse"):
    return db.one(a["owner"], FISCAL, [a["tenant"], a["unit"], rec, facc, kind, key()])["document"]


def claim_fiscal(db, d):
    got = [r for r in db.run(None, FCLAIM, [10, 60], **W) if str(r[0]) == d]
    return got[0]


def authorize(db, facc, d, ext, number="123"):
    claimed = claim_fiscal(db, d)
    assert db.one(None, FSUBMIT, [d, claimed[-1], ext], **W) is True
    ingest(db, facc, "a_" + key(), "fiscal.authorized", {"document": ext, "number": number, "series": "1", "access_key": "1" * 50})
    assert process(db)["applied"] == 1


def test_fiscal_document_lifecycle_with_cancellation_and_stale_events(db, a):
    rec = open_manual(db, a, 5000)
    facc = account(db, a, "fiscal", provider="fiscal_sim")
    k = key()
    r = db.one(a["owner"], FISCAL, [a["tenant"], a["unit"], rec, facc, "nfse", k])
    assert r["status"] == "queued"
    assert db.one(a["owner"], FISCAL, [a["tenant"], a["unit"], rec, facc, "nfse", k])["replayed"] is True
    db.fails("22023", a["owner"], FISCAL, [a["tenant"], a["unit"], rec, facc, "nfe", k])
    db.fails("23514", a["owner"], FISCAL, [a["tenant"], a["unit"], rec, facc, "nfse", key()])  # uma viva por parcela e tipo
    d = r["document"]
    claimed = claim_fiscal(db, d)
    assert claimed[8] == "emit" and claimed[6] == "cofre/simulador"
    assert db.run(None, FCLAIM, [10, 60], **W) == []
    assert db.one(None, FSUBMIT, [d, claimed[-1], "nf_1"], **W) is True
    ingest(db, facc, "f1", "fiscal.processing", {"document": "nf_1"})
    ingest(db, facc, "f2", "fiscal.authorized", {"document": "nf_1", "number": "77", "series": "A", "access_key": "2" * 44})
    ingest(db, facc, "f3", "fiscal.processing", {"document": "nf_1"})  # atrasado
    r = process(db)
    assert (r["applied"], r["stale"]) == (1, 2)  # o envio já deixou o documento em processamento
    lst = db.one(a["owner"], FISCAL_LIST, [a["tenant"], a["unit"], rec])
    assert lst[0]["status"] == "authorized" and lst[0]["number"] == "77"
    assert [h["to"] for h in lst[0]["history"]] == ["queued", "processing", "authorized"]
    # a nota autorizada se cancela primeiro, depois a cobrança
    db.fails("23514", a["owner"], "select public.cancel_receivable(%s, %s, %s, 'motivo de teste')", [a["tenant"], a["unit"], rec])
    db.fails("22023", a["owner"], FISCAL_CANCEL, [a["tenant"], a["unit"], d, "curto"])
    reader, _, _ = db.member(a["tenant"], a["owner"], 194, ["finance.read", "finance.write"])
    db.fails("42501", reader, FISCAL_CANCEL, [a["tenant"], a["unit"], d, "cancelamento por erro de digitação"])
    db.run(a["owner"], FISCAL_CANCEL, [a["tenant"], a["unit"], d, "cancelamento por erro de digitação"])
    db.run(a["owner"], FISCAL_CANCEL, [a["tenant"], a["unit"], d, "cancelamento por erro de digitação"])
    assert claim_fiscal(db, d)[8] == "cancel"
    ingest(db, facc, "f4", "fiscal.cancel_rejected", {"document": "nf_1", "message": "prazo vencido"})
    assert process(db)["applied"] == 1
    assert db.one(a["owner"], FISCAL_LIST, [a["tenant"], a["unit"], rec])[0]["status"] == "authorized"
    db.run(a["owner"], FISCAL_CANCEL, [a["tenant"], a["unit"], d, "cancelamento por erro de digitação"])
    ingest(db, facc, "f5", "fiscal.cancelled", {"document": "nf_1"})
    ingest(db, facc, "f6", "fiscal.authorized", {"document": "nf_1", "number": "99"})
    r = process(db)
    assert (r["applied"], r["stale"]) == (1, 1)
    assert db.one(a["owner"], FISCAL_LIST, [a["tenant"], a["unit"], rec])[0]["status"] == "cancelled"
    doc(db, a, rec, facc)  # cancelada libera nova emissão


def test_fiscal_rejection_needs_a_code_authorization_a_number_and_substitution_links_documents(db, a):
    rec = open_manual(db, a, 5000)
    facc = account(db, a, "fiscal", provider="fiscal_sim")
    d = doc(db, a, rec, facc)
    claimed = claim_fiscal(db, d)
    db.run(None, FSUBMIT, [d, claimed[-1], "nf_a"], **W)
    ingest(db, facc, "x1", "fiscal.authorized", {"document": "nf_a"})  # sem número: erro de contrato, tenta de novo e some em dead
    assert process(db)["retry"] == 1
    ingest(db, facc, "x2", "fiscal.rejected", {"document": "nf_a", "code": "E100", "message": "CNPJ do tomador inválido"})
    assert process(db)["applied"] == 1
    st = db.one(a["owner"], FISCAL_LIST, [a["tenant"], a["unit"], rec])[0]
    assert st["status"] == "rejected" and st["reject_code"] == "E100"
    d2 = doc(db, a, rec, facc)  # rejeitada libera nova emissão
    authorize(db, facc, d2, "nf_b", "500")
    d3 = doc(db, a, rec, facc, "nfe")
    authorize(db, facc, d3, "nf_c", "600")
    ingest(db, facc, "s1", "fiscal.substituted", {"document": "nf_b", "replaced_by": "nf_c"})
    assert process(db)["applied"] == 1
    assert db.admin("select status, replaced_by::text from public.fiscal_documents where id = %s", [d2]) == [("substituted", d3)]
    assert db.admin("select count(*) from public.fiscal_events where document_id = %s", [d2])[0][0] == 4  # fila, envio, autorização e substituição


def test_a_queued_fiscal_document_is_dropped_with_its_receivable_and_the_adapter_gives_up_visibly(db, a):
    rec = open_manual(db, a, 5000)
    facc = account(db, a, "fiscal", provider="fiscal_sim")
    d = doc(db, a, rec, facc)
    claimed = claim_fiscal(db, d)
    assert db.one(None, FFAIL, [d, claimed[-1], "provedor fora"], **W) is True
    assert db.run(None, FCLAIM, [10, 60], **W) == []  # espera
    db.admin("update public.fiscal_documents set attempts = 6, locked_until = now() - interval '1 second' where id = %s", [d])
    db.run(None, FCLAIM, [10, 60], **W)
    st = db.admin("select status, reject_code from public.fiscal_documents where id = %s", [d])[0]
    assert st == ("rejected", "ADAPTER")
    assert db.admin("select kind from public.fiscal_events where document_id = %s order by created_at desc limit 1", [d])[0][0] == "adapter_gave_up"
    rec2 = open_manual(db, a, 1000)
    d2 = doc(db, a, rec2, facc)
    db.run(a["owner"], "select public.cancel_receivable(%s, %s, %s, 'motivo de teste')", [a["tenant"], a["unit"], rec2])
    assert db.admin("select status, reject_code from public.fiscal_documents where id = %s", [d2])[0] == ("rejected", "CANCELLED")
    db.fails("23514", a["owner"], FISCAL, [a["tenant"], a["unit"], rec2, facc, "nfse", key()])


def test_fiscal_is_isolated_permissioned_and_separate_from_payment(db, a, b):
    rec = open_manual(db, a, 5000)
    facc = account(db, a, "fiscal", provider="fiscal_sim")
    pacc = account(db, a)
    db.fails("22023", a["owner"], FISCAL, [a["tenant"], a["unit"], rec, pacc, "nfse", key()])  # conta de pagamento não emite nota
    db.fails("22023", a["owner"], ATTEMPT, [a["tenant"], a["unit"], rec, facc, "pix", key(), None, None])  # nem conta fiscal cobra
    reader, _, _ = db.member(a["tenant"], a["owner"], 195, ["finance.read"])
    db.fails("42501", reader, FISCAL, [a["tenant"], a["unit"], rec, facc, "nfse", key()])
    db.fails("42501", b["owner"], FISCAL, [a["tenant"], a["unit"], rec, facc, "nfse", key()])
    db.fails("42501", b["owner"], FISCAL_LIST, [a["tenant"], a["unit"], None])
    db.fails("42501", a["owner"], "select * from public.fiscal_documents")
    # evento de pagamento não passa por conta fiscal e vice-versa
    assert ingest(db, facc, "z1", "payment.confirmed", {"attempt": "x"})["reason"] == "invalid"
    # pagar a parcela não emite nada, e emitir nota não paga nada
    doc(db, a, rec, facc)
    assert row(db, rec)[:2] == ("open", 0)


def test_the_system_write_needs_the_mark_and_a_named_grant_of_that_row(db):
    """A dispensa de identidade do sistema não vale sem a marca da transação e sem a gravação nomeada da própria linha."""
    row = "'00000000-0000-0000-0000-0000000000f1'"
    sql = "select set_config('app.a2_system', %s, true)::text, app.a2_system_write('payment_references', " + row + "::uuid)"
    assert db.admin(sql, ["off"])[0][1] is False
    assert db.admin(sql, ["on"])[0][1] is False  # marca sem gravação nomeada


def test_the_simulator_gate_only_opens_for_a_writer_on_an_active_simulator_account(db, a, b):
    acc = account(db, a)
    sql = "select public.payments_simulator_gate(%s, %s, %s)"
    assert db.one(a["owner"], sql, [a["tenant"], a["unit"], acc]) == "simulador"
    db.fails("42501", b["owner"], sql, [a["tenant"], a["unit"], acc])  # outra empresa
    reader, _, _ = db.member(a["tenant"], a["owner"], 192, ["finance.read"])
    db.fails("42501", reader, sql, [a["tenant"], a["unit"], acc])  # só leitura não abre
    sandbox = account(db, a, mode="sandbox", provider="outro")
    db.fails("22023", a["owner"], sql, [a["tenant"], a["unit"], sandbox])  # só o modo simulador
    db.run(a["owner"], "select public.disable_provider_account(%s, %s, %s)", [a["tenant"], a["unit"], acc])
    db.fails("22023", a["owner"], sql, [a["tenant"], a["unit"], acc])  # conta desligada
