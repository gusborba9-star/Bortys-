"""Carteira do cliente: crédito, vale, sinal e pacote pré-pago sobre o financeiro (ledger de movimentações, saldo derivado)."""
import datetime
import secrets
import threading
import uuid

import psycopg
import pytest

from test_receivables import FUTURE, OPEN, TODAY, approve, key, row
from test_receivables import open_manual as _open_manual

CREATE = "select public.create_wallet_instrument(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
HOLD = "select public.wallet_hold(%s, %s, %s, %s, %s, %s, %s)"
RELEASE = "select public.wallet_release(%s, %s, %s, %s, %s)"
CONSUME = "select public.wallet_consume(%s, %s, %s, %s, %s, %s)"
UNDO = "select public.wallet_reverse(%s, %s, %s, %s, %s)"
APPLY = "select public.apply_wallet_to_receivable(%s, %s, %s, %s, %s, %s)"
UNAPPLY = "select public.reverse_wallet_application(%s, %s, %s, %s, %s)"
CANCEL_I = "select public.cancel_wallet_instrument(%s, %s, %s, %s)"
EXPIRE = "select public.expire_wallet_instruments(%s, %s)"
VIEW = "select public.customer_wallet(%s, %s, %s)"
ALERTS = "select public.wallet_alerts(%s, %s, %s)"
INTEGRITY = "select public.wallet_integrity(%s, %s)"
PAY = "select public.receive_receivable(%s, %s, %s, %s, %s, %s, %s, %s)"
REV = "select public.reverse_receivable_payment(%s, %s, %s, %s, %s)"
CASH = "select public.cash_report(%s, %s, %s, %s)"


def instrument(db, a, kind="credit", amount=5000, origin="courtesy", who=None, title="Crédito", **kw):
    """Instrumento sem recebível de compra (cortesia/estorno em crédito): nasce ativo."""
    args = {"receivable": None, "valid_until": None, "restricted_to": None, "catalog": None, "source_type": None, "source": None,
            "reason": "teste de carteira" if origin != "purchase" else None}
    args.update(kw)
    return str(db.one(who or a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], kind, title, amount, origin, key(),
                                                  args["receivable"], args["valid_until"], args["restricted_to"], args["catalog"],
                                                  args["source_type"], args["source"], args["reason"]])["instrument"])


def open_manual(db, a, total=5000, title="Avulso", customer="default"):
    """Recebível avulso do cliente da carteira (sem cliente, a carteira não paga: o saldo é de uma pessoa)."""
    return _open_manual(db, a, total, title, a["customer"] if customer == "default" else customer)


def service(db, a):
    return str(db.admin("insert into public.catalog_items (tenant_id, kind, name, price_cents) values (%s, 'service', 'Banho', 4000) returning id",
                        [a["tenant"]])[0][0])


def state(db, ins):
    r = db.admin("select balance, held from app.wallet_state((select tenant_id from public.wallet_instruments where id = %s), %s)", [ins, ins])
    return r[0]


def pay_with(db, a, ins, rec, amount, k=None, who=None):
    return db.one(who or a["owner"], APPLY, [a["tenant"], a["unit"], ins, rec, amount, k or key()])


def ledger_total(db, a):
    return db.admin("select count(*), coalesce(sum(amount_cents), 0) from public.ledger_entries where tenant_id = %s and source_type like 'receivable_%%'",
                    [a["tenant"]])[0]


# ───────────────────────── compra de crédito ─────────────────────────

def test_credit_purchase_is_pending_until_the_receivable_is_paid(db, a):
    rec = open_manual(db, a, 8000, "Crédito de 80")
    out = db.one(a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 8000, "purchase", key(), rec,
                                      None, None, None, None, None, None])
    ins = out["instrument"]
    assert out["status"] == "pending" and state(db, ins) == (0, 0)
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 3000, "pix", TODAY, key(), None])
    assert state(db, ins) == (0, 0)  # parcial não libera saldo
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 5000, "cash", TODAY, key(), None])
    assert state(db, ins) == (8000, 0)
    assert db.admin("select status from public.wallet_instruments where id = %s", [ins]) == [("active",)]
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []


def test_purchase_validation_and_one_instrument_per_receivable(db, a):
    rec = open_manual(db, a, 8000)
    other = open_manual(db, a, 7000)
    bad = [("credit", 8000, None), ("voucher", 8000, rec), ("deposit", 8000, rec)]
    for kind, amount, r in bad:
        db.fails("22023", a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], kind, "X1", amount, "purchase", key(), r,
                                               None, None, None, None, None, None])
    db.fails("23514", a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 7000, "purchase", key(), rec,
                                           None, None, None, None, None, None])
    ok = [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 8000, "purchase", key(), rec, None, None, None, None, None, None]
    db.one(a["owner"], CREATE, ok)
    db.fails("23505", a["owner"], CREATE, [*ok[:7], key(), *ok[8:]])
    assert other  # outro recebível segue livre


def test_reversing_the_purchase_payment_revokes_unused_balance_and_blocks_used(db, a):
    rec = open_manual(db, a, 5000)
    ins = db.one(a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 5000, "purchase", key(), rec,
                                      None, None, None, None, None, None])["instrument"]
    p = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 5000, "pix", TODAY, key(), None])["payment"]
    # saldo intocado: o estorno do pagamento retira o saldo
    db.one(a["owner"], REV, [a["tenant"], a["unit"], p, key(), None])
    assert state(db, ins) == (0, 0)
    assert db.admin("select status from public.wallet_instruments where id = %s", [ins]) == [("cancelled",)]
    # compra nova, com uso: o estorno é recusado até desfazer o uso
    rec2 = open_manual(db, a, 5000, "Outra")
    ins2 = db.one(a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 5000, "purchase", key(), rec2,
                                       None, None, None, None, None, None])["instrument"]
    p2 = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec2, 5000, "pix", TODAY, key(), None])["payment"]
    target = open_manual(db, a, 1000, "Compra")
    pw = pay_with(db, a, ins2, target, 400)["payment"]
    db.fails("23514", a["owner"], REV, [a["tenant"], a["unit"], p2, key(), None])
    db.one(a["owner"], UNAPPLY, [a["tenant"], a["unit"], pw, "desfeito", key()])
    db.one(a["owner"], REV, [a["tenant"], a["unit"], p2, key(), None])
    assert state(db, ins2) == (0, 0)


# ───────────────────────── utilização parcial, total e saldo ─────────────────────────

def test_partial_and_total_use_settles_receivables_without_moving_cash(db, a):
    ins = instrument(db, a, amount=5000)
    r1, r2 = open_manual(db, a, 3000, "Um"), open_manual(db, a, 4000, "Dois")
    assert pay_with(db, a, ins, r1, 3000)["status"] == "paid"
    assert state(db, ins) == (2000, 0)
    assert pay_with(db, a, ins, r2, 2000)["status"] == "partial"
    assert state(db, ins) == (0, 0)
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], ins, r2, 1, key()])  # saldo esgotado
    assert row(db, r2) == ("partial", 2000, 4000)
    assert ledger_total(db, a) == (0, 0)  # nenhum lançamento de caixa
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []
    rep = db.one(a["owner"], "select public.receivables_integrity(%s, %s)", [a["tenant"], a["unit"]])
    assert rep["inconsistent"] == []


def test_no_negative_balance_and_amount_limits(db, a):
    ins = instrument(db, a, amount=1000)
    rec = open_manual(db, a, 5000)
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], ins, rec, 1001, key()])
    for bad in (0, -5):
        db.fails("22023", a["owner"], APPLY, [a["tenant"], a["unit"], ins, rec, bad, key()])
    db.fails("22023", a["owner"], APPLY, [a["tenant"], a["unit"], ins, rec, 10, "curta"])
    # não paga mais que o saldo do recebível
    big = instrument(db, a, amount=9000)
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], big, rec, 5001, key()])
    # nem o banco aceita saldo negativo por outro caminho: o livro recusa
    db.admin_fails("23514", """insert into public.wallet_entries (tenant_id, unit_id, instrument_id, kind, amount)
                               select tenant_id, unit_id, id, 'consume', 1001 from public.wallet_instruments where id = %s""", [ins])


def test_duplicate_request_applies_once_and_key_cannot_change_meaning(db, a):
    ins = instrument(db, a, amount=5000)
    rec = open_manual(db, a, 3000)
    k = key()
    first = pay_with(db, a, ins, rec, 1000, k)
    again = pay_with(db, a, ins, rec, 1000, k)
    assert again["replayed"] is True and again["payment"] == first["payment"]
    assert state(db, ins) == (4000, 0)
    db.fails("22023", a["owner"], APPLY, [a["tenant"], a["unit"], ins, rec, 999, k])
    ck = key()
    args = [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 700, "courtesy", ck, None, None, None, None, None, None, "motivo"]
    i1 = db.one(a["owner"], CREATE, args)
    assert db.one(a["owner"], CREATE, args)["replayed"] is True
    assert db.one(a["owner"], CREATE, args)["instrument"] == i1["instrument"]
    db.fails("22023", a["owner"], CREATE, [*args[:5], 701, *args[6:]])


def test_concurrent_use_never_overdraws_and_same_key_applies_once(db, a):
    ins = instrument(db, a, amount=1000)
    recs = [open_manual(db, a, 600, f"R{n}") for n in range(8)]
    out = []

    def work(barrier, rec):
        try:
            with db.session(a["owner"]) as conn:
                barrier.wait()
                conn.execute(APPLY, [a["tenant"], a["unit"], ins, rec, 300, key()])
            out.append("ok")
        except psycopg.Error as err:
            out.append(err.sqlstate)

    barrier = threading.Barrier(8, timeout=60)
    threads = [threading.Thread(target=work, args=(barrier, r)) for r in recs]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(out) == ["23514"] * 5 + ["ok"] * 3, out
    assert state(db, ins) == (100, 0)
    # mesma chave em paralelo: uma baixa só
    rec = open_manual(db, a, 600, "Mesma chave")
    k = key()
    seen = []

    def same(barrier):
        with db.session(a["owner"]) as conn:
            barrier.wait()
            seen.append(conn.execute(APPLY, [a["tenant"], a["unit"], ins, rec, 50, k]).fetchone()[0]["replayed"])

    barrier = threading.Barrier(6, timeout=60)
    threads = [threading.Thread(target=same, args=(barrier,)) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(seen) == [False] + [True] * 5
    assert state(db, ins) == (50, 0)


def test_apply_reversal_restores_balance_receivable_and_is_once_only(db, a):
    ins = instrument(db, a, amount=2000)
    rec = open_manual(db, a, 2000)
    p = pay_with(db, a, ins, rec, 1500)["payment"]
    k = key()
    r = db.one(a["owner"], UNAPPLY, [a["tenant"], a["unit"], p, "cliente desistiu", k])
    assert r["status"] == "open" and r["paid_cents"] == 0
    assert db.one(a["owner"], UNAPPLY, [a["tenant"], a["unit"], p, "cliente desistiu", k])["replayed"] is True
    db.fails("23514", a["owner"], UNAPPLY, [a["tenant"], a["unit"], p, "de novo", key()])
    db.fails("22023", a["owner"], UNAPPLY, [a["tenant"], a["unit"], p, "x", key()])  # motivo curto
    assert state(db, ins) == (2000, 0)
    assert row(db, rec) == ("open", 0, 2000)
    # baixa pela carteira não se estorna pelo caminho de caixa
    p2 = pay_with(db, a, ins, rec, 500)["payment"]
    db.fails("23514", a["owner"], REV, [a["tenant"], a["unit"], p2, key(), None])
    entry = db.admin("select wallet_entry_id from public.receivable_payments where id = %s", [p2])[0][0]
    db.fails("23514", a["owner"], UNDO, [a["tenant"], a["unit"], str(entry), "pelo livro", key()])  # o uso de uma conta se desfaz pela baixa
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]]) == {"checked": 1, "inconsistent": [], "payments_inconsistent": []}


# ───────────────────────── vale restrito, sinal e pacote ─────────────────────────

def test_restricted_voucher_only_covers_its_kind_of_line(db, a):
    # orçamento: 2 × 5000 de serviço e 1 produto de 3000; o vale de serviço cobre no máximo a parte de serviço
    cat = service(db, a)
    db.admin("update public.quote_lines set catalog_item_id = %s where id = %s", [cat, a["line"]])
    db.admin("insert into public.quote_lines (tenant_id, unit_id, quote_id, catalog_item_id, description, quantity, unit_price_cents) values (%s,%s,%s,%s,'Peça',1,3000)",
             [a["tenant"], a["unit"], a["quote"], a["item"]])
    approve(db, a)
    rec = str(db.one(a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Cobrança", None, FUTURE, None]))
    assert row(db, rec)[2] == 13000
    vs = instrument(db, a, "voucher", 12000, restricted_to="service")
    vp = instrument(db, a, "voucher", 9000, restricted_to="product")
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], vs, rec, 10001, key()])  # só 10000 de serviço
    pay_with(db, a, vs, rec, 6000)
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], vs, rec, 4001, key()])   # sobram 4000
    pay_with(db, a, vs, rec, 4000)
    pay_with(db, a, vp, rec, 3000)
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], vp, rec, 1, key()])      # recebível já quitado
    assert row(db, rec) == ("paid", 13000, 13000)
    # recebível avulso (sem linhas de orçamento) não aceita vale restrito
    solo = open_manual(db, a, 1000)
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], vs, solo, 100, key()])
    # vale sem restrição é inválido; restrição em crédito também
    db.fails("22023", a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "voucher", "Vale", 100, "courtesy", key(), None, None, None, None, None, None, "motivo"])
    db.fails("22023", a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 100, "courtesy", key(), None, None, "service", None, None, None, "motivo"])


def test_deposit_is_tied_to_its_operation_and_not_free_credit(db, a):
    approve(db, a)
    dep = str(db.one(a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "deposit", "Sinal", 3000, FUTURE, None]))
    ins = db.one(a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "deposit", "Sinal do orçamento", 3000, "purchase", key(), dep,
                                      None, None, None, "quote", a["quote"], None])["instrument"]
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], dep, 3000, "pix", TODAY, key(), None])
    assert state(db, ins) == (3000, 0)
    other = open_manual(db, a, 5000, "Outra compra")
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], ins, other, 100, key()])  # não é crédito livre
    bal = str(db.one(a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Saldo", None, FUTURE, None]))
    assert row(db, bal)[2] == 7000
    pay_with(db, a, ins, bal, 3000)
    assert state(db, ins) == (0, 0)
    # o sinal só se cria para uma operação da própria unidade e do mesmo cliente
    db.fails("22023", a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "deposit", "Sinal", 100, "purchase", key(), dep,
                                           None, None, None, "quote", str(uuid.uuid4()), None])
    db.fails("22023", a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "deposit", "Sinal", 100, "courtesy", key(), None,
                                           None, None, None, "quote", a["quote"], "motivo"])


def test_package_hold_consume_release_and_booking_lifecycle(db, a):
    cat = service(db, a)
    rec = open_manual(db, a, 20000, "Pacote com 5 banhos")
    ins = db.one(a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "package", "5 banhos", 5, "purchase", key(), rec,
                                      None, None, cat, None, None, None])["instrument"]
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 20000, "pix", TODAY, key(), None])
    assert state(db, ins) == (5, 0)
    # reserva manual e liberação
    h = db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 2, "manual", None, key()])["hold"]
    assert state(db, ins) == (5, 2)
    db.fails("23514", a["owner"], HOLD, [a["tenant"], a["unit"], ins, 4, "manual", None, key()])  # só 3 livres
    db.one(a["owner"], RELEASE, [a["tenant"], a["unit"], h, "cliente remarcou", key()])
    assert state(db, ins) == (5, 0)
    db.fails("23514", a["owner"], RELEASE, [a["tenant"], a["unit"], h, "de novo", key()])
    # agendamento: reservar, concluir consome, cancelar libera
    bk = a["booking"]
    hb = db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])["hold"]
    db.fails("23514", a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])  # mesma reserva duas vezes
    assert state(db, ins) == (5, 1)
    db.run(a["owner"], "update public.bookings set status = 'in_progress' where id = %s", [bk])
    db.run(a["owner"], "update public.bookings set status = 'completed' where id = %s", [bk])
    assert state(db, ins) == (4, 0)
    assert db.admin("select kind, hold_id from public.wallet_entries where hold_id = %s", [hb]) == [("consume", uuid.UUID(hb))]
    # novo agendamento cancelado libera
    unit = {"tenant_id": a["tenant"], "unit_id": a["unit"]}
    bk2 = str(db.admin("""insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at, status)
                          select %s, %s, resource_id, customer_id, '2031-02-10 10:00+00', '2031-02-10 11:00+00', 'confirmed'
                          from public.bookings where id = %s returning id""", [a["tenant"], a["unit"], bk])[0][0])
    db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 2, "booking", bk2, key()])
    assert state(db, ins) == (4, 2)
    db.run(a["owner"], "update public.bookings set status = 'cancelled' where id = %s", [bk2])
    assert state(db, ins) == (4, 0)
    # consumo direto e estorno
    c = db.one(a["owner"], CONSUME, [a["tenant"], a["unit"], ins, 1, None, key()])["consumption"]
    assert state(db, ins) == (3, 0)
    db.one(a["owner"], UNDO, [a["tenant"], a["unit"], c, "lançado por engano", key()])
    assert state(db, ins) == (4, 0)
    db.fails("23514", a["owner"], UNDO, [a["tenant"], a["unit"], c, "de novo", key()])
    # pacote não paga recebível e dinheiro não se consome em unidades
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], ins, open_manual(db, a, 100), 1, key()])
    money = instrument(db, a, amount=500)
    db.fails("23514", a["owner"], CONSUME, [a["tenant"], a["unit"], money, 100, None, key()])
    db.fails("23514", a["owner"], HOLD, [a["tenant"], a["unit"], money, 100, "manual", None, key()])
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []
    assert unit


def test_hold_is_consumed_whole_and_a_hold_closes_once(db, a):
    cat = service(db, a)
    ins = instrument(db, a, "package", 4, catalog=cat)
    h = db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 3, "manual", None, key()])["hold"]
    db.fails("23514", a["owner"], CONSUME, [a["tenant"], a["unit"], ins, 2, h, key()])
    r = db.one(a["owner"], CONSUME, [a["tenant"], a["unit"], ins, None, h, key()])
    assert r["amount"] == 3 and state(db, ins) == (1, 0)
    db.fails("23514", a["owner"], CONSUME, [a["tenant"], a["unit"], ins, None, h, key()])
    db.fails("23514", a["owner"], RELEASE, [a["tenant"], a["unit"], h, "tarde demais", key()])


# ───────────────────────── validade ─────────────────────────

def test_expiry_blocks_use_and_sweeps_free_balance_but_honors_holds(db, a):
    cat = service(db, a)
    soon = TODAY + datetime.timedelta(days=5)
    pkg = instrument(db, a, "package", 6, catalog=cat, valid_until=soon)
    cred = instrument(db, a, amount=900, valid_until=soon)
    h = db.one(a["owner"], HOLD, [a["tenant"], a["unit"], pkg, 2, "manual", None, key()])["hold"]
    alerts = db.one(a["owner"], ALERTS, [a["tenant"], a["unit"], 30])
    assert {i["id"] for i in alerts["expiring"]} == {pkg, cred}
    db.fails("22023", a["owner"], ALERTS, [a["tenant"], a["unit"], 0])
    far = TODAY + datetime.timedelta(days=3651)
    db.fails("22023", a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "credit", "Longe", 100, "courtesy", key(), None,
                                           far, None, None, None, None, "motivo"])
    past = TODAY - datetime.timedelta(days=1)
    db.admin("alter table public.wallet_instruments disable trigger a_guard")
    db.admin("update public.wallet_instruments set valid_until = %s where id = any(%s::uuid[])", [past, [pkg, cred]])
    db.admin("alter table public.wallet_instruments enable trigger a_guard")
    rec = open_manual(db, a, 500)
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], cred, rec, 100, key()])
    db.fails("23514", a["owner"], HOLD, [a["tenant"], a["unit"], pkg, 1, "manual", None, key()])
    v = db.one(a["owner"], VIEW, [a["tenant"], a["unit"], a["customer"]])
    assert {i["id"]: i["situation"] for i in v["instruments"]} == {pkg: "expired", cred: "expired"}
    assert v["totals"] == {"money_available_cents": 0, "units_available": 0}
    assert db.one(a["owner"], EXPIRE, [a["tenant"], a["unit"]]) == 2
    assert db.one(a["owner"], EXPIRE, [a["tenant"], a["unit"]]) == 0  # idempotente
    assert state(db, cred) == (0, 0) and state(db, pkg) == (2, 2)  # reserva honrada
    r = db.one(a["owner"], CONSUME, [a["tenant"], a["unit"], pkg, None, h, key()])
    assert r["amount"] == 2 and state(db, pkg) == (0, 0)
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []
    db.fails("22023", a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "credit", "Velho", 100, "courtesy", key(), None,
                                           past, None, None, None, None, "motivo"])


# ───────────────────────── regras, auditoria e imutabilidade ─────────────────────────

def test_courtesy_and_refund_credit_need_reason_and_reverse_permission(db, a):
    base = [a["tenant"], a["unit"], a["customer"], "credit", "Cortesia", 500, "courtesy", key(), None, None, None, None, None, None]
    db.fails("22023", a["owner"], CREATE, [*base, None])
    db.fails("22023", a["owner"], CREATE, [*base, "ab"])
    writer, _, _ = db.member(a["tenant"], a["owner"], 281, ["finance.read", "finance.write"])
    db.fails("42501", writer, CREATE, [*base, "motivo válido"])
    boss, _, _ = db.member(a["tenant"], a["owner"], 282, ["finance.read", "finance.write", "finance.reverse"])
    assert db.one(boss, CREATE, [*base, "motivo válido"])["status"] == "active"
    ev = db.admin("select count(*) from public.audit_events where tenant_id = %s and action like 'wallet_%%'", [a["tenant"]])
    assert ev[0][0] >= 1


def test_cancel_only_unused_non_purchase_instrument(db, a):
    ins = instrument(db, a, amount=300)
    db.fails("22023", a["owner"], CANCEL_I, [a["tenant"], a["unit"], ins, "x"])
    db.run(a["owner"], CANCEL_I, [a["tenant"], a["unit"], ins, "cortesia lançada errada"])
    assert db.admin("select status, cancel_reason from public.wallet_instruments where id = %s", [ins]) == [("cancelled", "cortesia lançada errada")]
    db.fails("23514", a["owner"], CANCEL_I, [a["tenant"], a["unit"], ins, "de novo"])
    used = instrument(db, a, amount=300)
    pay_with(db, a, used, open_manual(db, a, 100), 100)
    db.fails("23514", a["owner"], CANCEL_I, [a["tenant"], a["unit"], used, "já usado"])
    rec = open_manual(db, a, 400)
    paid = db.one(a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 400, "purchase", key(), rec,
                                       None, None, None, None, None, None])["instrument"]
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 400, "pix", TODAY, key(), None])
    db.fails("23514", a["owner"], CANCEL_I, [a["tenant"], a["unit"], paid, "estorne o pagamento"])


def test_ledger_and_instruments_are_immutable_and_not_writable_directly(db, a):
    ins = instrument(db, a, amount=300)
    db.admin_fails("23514", "update public.wallet_entries set amount = 1 where instrument_id = %s", [ins])
    db.admin_fails("23514", "delete from public.wallet_entries where instrument_id = %s", [ins])
    db.admin_fails("23514", "delete from public.wallet_instruments where id = %s", [ins])
    db.admin_fails("23514", "update public.wallet_instruments set initial_amount = 999999 where id = %s", [ins])
    db.admin_fails("23514", "update public.wallet_instruments set status = 'pending' where id = %s", [ins])
    db.fails("42501", a["owner"], "select * from public.wallet_instruments")
    db.fails("42501", a["owner"], "select * from public.wallet_entries")
    db.fails("42501", a["owner"], "insert into public.wallet_entries (tenant_id, unit_id, instrument_id, kind, amount) values (%s, %s, %s, 'grant', 5)",
             [a["tenant"], a["unit"], ins])
    db.fails("42501", a["owner"], "truncate public.wallet_entries")
    # o instrumento é concedido uma vez e o saldo nunca se grava
    db.admin_fails("23514", """insert into public.wallet_entries (tenant_id, unit_id, instrument_id, kind, amount)
                               select tenant_id, unit_id, id, 'grant', 50 from public.wallet_instruments where id = %s""", [ins])
    cols = {r[0] for r in db.admin("select column_name from information_schema.columns where table_name = 'wallet_instruments'")}
    assert "balance" not in cols and "available" not in cols


def test_hold_and_closure_must_match_in_the_book(db, a):
    cat = service(db, a)
    ins = instrument(db, a, "package", 5, catalog=cat)
    h = db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 2, "manual", None, key()])["hold"]
    ex = """insert into public.wallet_entries (tenant_id, unit_id, instrument_id, kind, amount, hold_id)
            select tenant_id, unit_id, instrument_id, 'release', %s, id from public.wallet_entries where id = %s"""
    db.admin_fails("23514", ex, [3, h])  # valor diferente da reserva
    db.admin(ex, [2, h])
    db.admin_fails("23514", ex, [2, h])  # segundo encerramento: a reserva já está encerrada


# ───────────────────────── isolamento e permissões ─────────────────────────

def test_permissions_isolation_module_and_units(db, a, b):
    ins = instrument(db, a, amount=900)
    rec = open_manual(db, a, 900)
    reader, _, _ = db.member(a["tenant"], a["owner"], 283, ["finance.read"])
    writer, _, _ = db.member(a["tenant"], a["owner"], 284, ["finance.read", "finance.write"])
    stranger, _, _ = db.member(a["tenant"], a["owner"], 285, ["customers.read"])
    assert db.one(reader, VIEW, [a["tenant"], a["unit"], a["customer"]])["totals"]["money_available_cents"] == 900
    db.fails("42501", reader, APPLY, [a["tenant"], a["unit"], ins, rec, 100, key()])
    db.fails("42501", stranger, VIEW, [a["tenant"], a["unit"], a["customer"]])
    db.fails("42501", stranger, ALERTS, [a["tenant"], a["unit"], 30])
    db.fails("42501", stranger, INTEGRITY, [a["tenant"], a["unit"]])
    p = db.one(writer, APPLY, [a["tenant"], a["unit"], ins, rec, 100, key()])["payment"]
    db.fails("42501", writer, UNAPPLY, [a["tenant"], a["unit"], p, "estorno", key()])  # estorno pede finance.reverse
    db.fails("42501", writer, CANCEL_I, [a["tenant"], a["unit"], ins, "motivo"])
    # outra empresa nada enxerga nem altera
    for sql, args in [(VIEW, [a["tenant"], a["unit"], a["customer"]]), (APPLY, [a["tenant"], a["unit"], ins, rec, 1, key()]),
                      (EXPIRE, [a["tenant"], a["unit"]]), (INTEGRITY, [a["tenant"], a["unit"]])]:
        db.fails("42501", b["owner"], sql, args)
    # outra unidade da mesma empresa não alcança o instrumento nem o recebível
    db.fails("22023", a["owner"], APPLY, [a["tenant"], a["unit2"], ins, rec, 1, key()])
    other = str(db.one(a["owner"], OPEN, [a["tenant"], a["unit2"], "manual", None, "charge", "Filial", 500, FUTURE, None]))
    db.fails("22023", a["owner"], APPLY, [a["tenant"], a["unit"], ins, other, 100, key()])
    # cliente de outra empresa não recebe instrumento
    db.fails("22023", a["owner"], CREATE, [a["tenant"], a["unit"], b["customer"], "credit", "X1", 100, "courtesy", key(), None,
                                           None, None, None, None, None, "motivo"])
    # módulo financeiro desligado trava tudo
    db.run(a["owner"], "select public.set_tenant_module(%s, 'finance', false)", [a["tenant"]])
    db.fails("42501", a["owner"], VIEW, [a["tenant"], a["unit"], a["customer"]])
    db.fails("42501", a["owner"], APPLY, [a["tenant"], a["unit"], ins, rec, 1, key()])


def test_cross_customer_use_is_refused_and_merge_keeps_the_wallet(db, a):
    ins = instrument(db, a, amount=900)
    stranger = str(db.admin("insert into public.customers (tenant_id, name) values (%s, 'Outro cliente') returning id", [a["tenant"]])[0][0])
    rec = str(db.one(a["owner"], OPEN, [a["tenant"], a["unit"], "manual", None, "charge", "Do outro", 500, FUTURE, stranger]))
    db.fails("23514", a["owner"], APPLY, [a["tenant"], a["unit"], ins, rec, 100, key()])
    # unificação: o saldo do cadastro unido continua utilizável pelo sobrevivente
    dup = str(db.admin("insert into public.customers (tenant_id, name) values (%s, 'Duplicado') returning id", [a["tenant"]])[0][0])
    dins = str(db.one(a["owner"], CREATE, [a["tenant"], a["unit"], dup, "credit", "Do duplicado", 400, "courtesy", key(), None,
                                           None, None, None, None, None, "motivo"])["instrument"])
    db.run(a["owner"], "select public.merge_customers(%s, %s, %s, %s)", [a["tenant"], a["customer"], dup, "duplicado"])
    v = db.one(a["owner"], VIEW, [a["tenant"], a["unit"], a["customer"]])
    assert {i["id"] for i in v["instruments"]} == {ins, dins} and v["totals"]["money_available_cents"] == 1300
    mine = open_manual(db, a, 400, "Do sobrevivente", customer=a["customer"])
    assert pay_with(db, a, dins, mine, 400)["status"] == "paid"


# ───────────────────────── consistência com o financeiro ─────────────────────────

def test_cash_report_excludes_wallet_payments_but_reports_them(db, a):
    cash = open_manual(db, a, 1000, "Em dinheiro")
    before = TODAY - datetime.timedelta(days=3)
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], cash, 1000, "pix", before, key(), None])
    ins = instrument(db, a, amount=700)
    rec = open_manual(db, a, 700, "Com carteira")
    p = pay_with(db, a, ins, rec, 700)["payment"]
    rep = db.one(a["owner"], CASH, [a["tenant"], a["unit"], None, None])
    assert rep["received_cents"] == 1000 and rep["net_cents"] == 1000 and rep["wallet_applied_cents"] == 700
    assert [m["method"] for m in rep["by_method"]] == ["pix"]
    db.one(a["owner"], UNAPPLY, [a["tenant"], a["unit"], p, "desfeito", key()])
    rep = db.one(a["owner"], CASH, [a["tenant"], a["unit"], None, None])
    assert rep["received_cents"] == 1000 and rep["reversed_cents"] == 0 and rep["wallet_applied_cents"] == 0
    cf = db.one(a["owner"], "select public.customer_finance(%s, %s, %s)", [a["tenant"], a["unit"], a["customer"]])
    assert cf["summary"]["last_payment_on"] == str(before)  # a baixa pela carteira não conta como pagamento recebido


def test_history_view_lists_every_movement_and_derives_the_situation(db, a):
    ins = instrument(db, a, amount=1000)
    pay_with(db, a, ins, open_manual(db, a, 1000), 1000)
    v = db.one(a["owner"], VIEW, [a["tenant"], a["unit"], a["customer"]])
    inst = v["instruments"][0]
    assert inst["situation"] == "exhausted" and inst["balance"] == 0 and inst["available"] == 0
    assert [e["kind"] for e in v["entries"]] == ["consume", "grant"]
    low = instrument(db, a, amount=1000, title="Quase no fim")
    pay_with(db, a, low, open_manual(db, a, 850), 850)
    alerts = db.one(a["owner"], ALERTS, [a["tenant"], a["unit"], 30])
    assert [i["id"] for i in alerts["low_balance"]] == [low]
    db.admin("alter table public.wallet_entries disable trigger a_append_only")
    db.admin("update public.wallet_entries set created_at = now() - interval '120 days' where instrument_id = %s", [low])
    db.admin("alter table public.wallet_entries enable trigger a_append_only")
    assert [i["id"] for i in db.one(a["owner"], ALERTS, [a["tenant"], a["unit"], 30])["idle"]] == [low]
