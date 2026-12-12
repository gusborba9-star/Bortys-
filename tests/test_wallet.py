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
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]]) == {"checked": 1, "inconsistent": [], "payments_inconsistent": [], "cash_inconsistent": []}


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
    serve(db, a, ins, bk)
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
    serve(db, a, ins, bk2)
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


# ───────────────────────── fluxos completos: agenda, política, unidades, reembolso, venda ─────────────────────────
POLICY = "select public.set_wallet_policy(%s, %s, %s, %s, %s, %s, %s)"
POLICIES = "select public.wallet_policies_list(%s, %s)"
REFUND = "select public.refund_wallet_instrument(%s, %s, %s, %s, %s, %s, %s, %s)"
UNREFUND = "select public.reverse_wallet_refund(%s, %s, %s, %s, %s)"


_SLOT = iter(range(1, 10000))


def new_booking(db, a, hours_ahead=None, unit=None):
    """Agendamento confirmado do cliente da carteira, em horário próprio (um minuto, sem colidir com os demais)."""
    n = next(_SLOT)
    when = (f"now() + interval '{hours_ahead} hours' + interval '{n} minutes'" if hours_ahead is not None
            else f"'2031-03-01 00:00+00'::timestamptz + interval '{n} days'")
    return str(db.admin(f"""insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at, status)
                          select %s, %s, resource_id, customer_id, {when}, {when} + interval '1 minute', 'confirmed'
                          from public.bookings where id = %s returning id""", [a["tenant"], unit or a["unit"], a["booking"]])[0][0])


def serve(db, a, ins, booking):
    """Registra no agendamento o serviço do pacote (o que a agenda faz ao agendar): a reserva exige serviço compatível."""
    item = db.admin("select catalog_item_id from public.wallet_instruments where id = %s", [ins])[0][0]
    if item:
        db.one(a["owner"], "select public.set_booking_services(%s, %s, %s, %s, null)", [a["tenant"], a["unit"], booking, [str(item)]])


def package(db, a, units=5, cat=None, **kw):
    return instrument(db, a, "package", units, catalog=cat or service(db, a), title="Pacote", **kw)


def entries(db, ins, kind=None):
    return db.admin("select kind, reason, created_by, operated_unit_id from public.wallet_entries where instrument_id = %s "
                    + ("and kind = %s " if kind else "") + "order by created_at, id", [ins, kind] if kind else [ins])


def test_cancellation_in_time_releases_late_and_no_show_consume_by_default(db, a):
    ins = package(db, a)
    far, near, absent = new_booking(db, a), new_booking(db, a, hours_ahead=3), new_booking(db, a, hours_ahead=60)
    for bk in (far, near, absent):
        serve(db, a, ins, bk)
        db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])
    assert state(db, ins) == (5, 3)
    db.run(a["owner"], "update public.bookings set status = 'cancelled' where id = %s", [far])      # a tempo: libera
    assert state(db, ins) == (5, 2)
    db.run(a["owner"], "update public.bookings set status = 'cancelled' where id = %s", [near])     # fora do prazo: consome
    assert state(db, ins) == (4, 1)
    db.run(a["owner"], "update public.bookings set status = 'no_show' where id = %s", [absent])     # ausência: consome
    assert state(db, ins) == (3, 0)
    got = entries(db, ins)
    assert [(k, r) for k, r, _, _ in got if k in ("release", "consume")] == [
        ("release", "cancelamento dentro do prazo"), ("consume", "cancelamento fora do prazo"), ("consume", "ausência sem cancelamento")]
    assert all(by is not None for k, _, by, _ in got if k in ("release", "consume"))  # responsável gravado
    assert db.admin("select count(*) from public.wallet_entries where instrument_id = %s and kind = 'consume'", [ins]) == [(2,)]
    # a reserva já encerrada não se encerra de novo, nem por fora do gatilho
    hold = db.admin("select id from public.wallet_entries where instrument_id = %s and kind = 'hold' and ref_id = %s", [ins, absent])[0][0]
    with pytest.raises(psycopg.Error):
        db.admin("select app.wallet_entry(%s, %s, %s, 'consume', 1, %s, null, 'booking', %s, null, 'dup-closure-key-1')",
                 [a["tenant"], a["unit"], ins, hold, absent])
    assert state(db, ins) == (3, 0)
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []


def test_policy_per_company_and_service_changes_the_outcome(db, a, b):
    cat = service(db, a)
    ins = package(db, a, cat=cat)
    # padrão da empresa: aviso de 72 h, falta libera; serviço específico: aviso de 0 h (nunca é tardio) e falta consome
    db.one(a["owner"], POLICY, [a["tenant"], a["unit"], None, 72, "consume", "release", True])
    near, absent = new_booking(db, a, hours_ahead=60), new_booking(db, a, hours_ahead=61)
    for bk in (near, absent):
        serve(db, a, ins, bk)
        db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])
    db.run(a["owner"], "update public.bookings set status = 'cancelled' where id = %s", [near])     # 60 h < 72 h: tardio → consome
    db.run(a["owner"], "update public.bookings set status = 'no_show' where id = %s", [absent])     # ausência → libera
    assert state(db, ins) == (4, 0)
    db.one(a["owner"], POLICY, [a["tenant"], a["unit"], cat, 0, "release", "consume", True])
    late, absent2 = new_booking(db, a, hours_ahead=2), new_booking(db, a, hours_ahead=5)
    for bk in (late, absent2):
        serve(db, a, ins, bk)
        db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])
    db.run(a["owner"], "update public.bookings set status = 'cancelled' where id = %s", [late])     # serviço: aviso 0 h → no prazo, libera
    db.run(a["owner"], "update public.bookings set status = 'no_show' where id = %s", [absent2])    # serviço: falta consome
    assert state(db, ins) == (3, 0)
    outcome = lambda bk: db.admin("select kind from public.wallet_entries where ref_id = %s and kind in ('release', 'consume')", [bk])  # noqa: E731
    assert [outcome(near), outcome(absent), outcome(late), outcome(absent2)] == [[("consume",)], [("release",)], [("release",)], [("consume",)]]
    listed = db.one(a["owner"], POLICIES, [a["tenant"], a["unit"]])
    assert listed["default"]["notice_hours"] == 72 and len(listed["items"]) == 2
    # validação, permissão e isolamento
    for bad in ([-1, "consume", "consume", True], [721, "consume", "consume", True], [24, "x", "consume", True], [24, "consume", None, True],
                [24, "consume", "consume", None]):
        db.fails("22023", a["owner"], POLICY, [a["tenant"], a["unit"], None, *bad])
    db.fails("22023", a["owner"], POLICY, [a["tenant"], a["unit"], cat, 24, "consume", "consume", False])  # restrição é da empresa, não do serviço
    db.fails("22023", a["owner"], POLICY, [a["tenant"], a["unit"], str(uuid.uuid4()), 24, "consume", "consume", True])
    user, _, _ = db.member(a["tenant"], a["owner"], 91, ["finance.write", "finance.read"], unit=a["unit"])
    db.fails("42501", user, POLICY, [a["tenant"], a["unit"], None, 24, "consume", "consume", True])
    db.fails("42501", b["owner"], POLICY, [a["tenant"], a["unit"], None, 24, "consume", "consume", True])
    db.fails("42501", b["owner"], POLICIES, [a["tenant"], a["unit"]])
    assert db.admin("select count(*) from public.wallet_policies where tenant_id = %s", [b["tenant"]]) == [(0,)]


def test_balance_is_shared_between_units_of_the_company_unless_restricted(db, a, b):
    ins = instrument(db, a, amount=3000)
    cat = service(db, a)
    pkg = instrument(db, a, "package", 4, catalog=cat)
    u2 = a["unit2"]
    # a unidade 2 enxerga e usa o saldo da matriz
    v = db.one(a["owner"], VIEW, [a["tenant"], u2, a["customer"]])
    assert {i["id"] for i in v["instruments"]} == {ins, pkg} and v["totals"]["money_available_cents"] == 3000
    rec2 = str(db.one(a["owner"], OPEN, [a["tenant"], u2, "manual", None, "charge", "Venda na filial", 1200, FUTURE, a["customer"]]))
    before = ledger_total(db, a)
    out = db.one(a["owner"], APPLY, [a["tenant"], u2, ins, rec2, 1200, key()])
    assert out["status"] == "paid" and state(db, ins) == (1800, 0)
    assert ledger_total(db, a) == before  # baixa pela carteira não é caixa
    assert db.admin("select unit_id, operated_unit_id from public.wallet_entries where instrument_id = %s and kind = 'consume'", [ins]) == [
        (uuid.UUID(a["unit"]), uuid.UUID(u2))]
    h = db.one(a["owner"], HOLD, [a["tenant"], u2, pkg, 2, "manual", None, key()])["hold"]
    db.one(a["owner"], CONSUME, [a["tenant"], u2, pkg, None, h, key()])
    assert state(db, pkg) == (2, 0)
    # desfazer a baixa na filial devolve o saldo ao instrumento da matriz
    db.one(a["owner"], UNAPPLY, [a["tenant"], u2, out["payment"], "cliente desistiu", key()])
    assert state(db, ins) == (3000, 0)
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], u2])["payments_inconsistent"] == []
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []
    # outra empresa nunca enxerga nem usa
    db.fails("22023", b["owner"], HOLD, [b["tenant"], b["unit"], pkg, 1, "manual", None, key()])
    # a empresa restringe: a filial deixa de ver e de usar
    db.one(a["owner"], POLICY, [a["tenant"], a["unit"], None, 24, "consume", "consume", False])
    assert db.one(a["owner"], VIEW, [a["tenant"], u2, a["customer"]])["instruments"] == []
    db.fails("22023", a["owner"], HOLD, [a["tenant"], u2, pkg, 1, "manual", None, key()])
    db.fails("22023", a["owner"], APPLY, [a["tenant"], u2, ins, rec2, 100, key()])
    assert db.one(a["owner"], HOLD, [a["tenant"], a["unit"], pkg, 1, "manual", None, key()])["hold"]  # na matriz segue valendo


def test_unit_only_instrument_stays_in_its_unit(db, a):
    sql = "select public.create_wallet_instrument(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
    ins = str(db.one(a["owner"], sql, [a["tenant"], a["unit"], a["customer"], "credit", "Só matriz", 500, "courtesy", key(), None, None, None,
                                       None, None, None, "motivo", True])["instrument"])
    assert db.admin("select unit_only from public.wallet_instruments where id = %s", [ins]) == [(True,)]
    assert db.one(a["owner"], VIEW, [a["tenant"], a["unit2"], a["customer"]])["instruments"] == []
    db.fails("22023", a["owner"], HOLD, [a["tenant"], a["unit2"], ins, 1, "manual", None, key()])
    assert [i["id"] for i in db.one(a["owner"], VIEW, [a["tenant"], a["unit"], a["customer"]])["instruments"]] == [ins]
    db.admin_fails("23514", "update public.wallet_instruments set unit_only = false where id = %s", [ins])


def purchase(db, a, kind, amount, total, cat=None):
    rec = open_manual(db, a, total, "Venda")
    out = db.one(a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], kind, "Venda", amount, "purchase", key(), rec,
                                      None, None, cat, None, None, None])
    return out["instrument"], rec


def test_refund_is_explicit_audited_tied_to_the_payment_and_reversible(db, a, b):
    ins, rec = purchase(db, a, "credit", 8000, 8000)
    pay1 = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 8000, "pix", TODAY, key(), None])["payment"]
    target = open_manual(db, a, 1000, "Compra")
    pay_with(db, a, ins, target, 1000)
    assert state(db, ins) == (7000, 0)
    k = key()
    args = [a["tenant"], a["unit"], ins, 3000, 3000, pay1, "cliente pediu a devolução", k]
    user, _, _ = db.member(a["tenant"], a["owner"], 92, ["finance.write", "finance.read"], unit=a["unit"])
    db.fails("42501", user, REFUND, args)                              # sem finance.reverse não devolve
    db.fails("42501", b["owner"], REFUND, args)                        # outra empresa
    for code, bad in (("22023", [0, 0]), ("23514", [3000, 2999]), ("23514", [3000, 3001]), ("22023", [3000, 0])):
        db.fails(code, a["owner"], REFUND, [a["tenant"], a["unit"], ins, bad[0], bad[1], pay1, "motivo ok", key()])
    db.fails("22023", a["owner"], REFUND, [a["tenant"], a["unit"], ins, 100, 100, pay1, "x", key()])
    r = db.one(a["owner"], REFUND, args)
    assert r["replayed"] is False and state(db, ins) == (4000, 0)
    assert db.one(a["owner"], REFUND, args)["replayed"] is True        # reenvio não devolve duas vezes
    assert db.admin("select direction, amount_cents, source_type from public.ledger_entries where id = %s", [r["ledger_entry"]]) == [("out", 3000, "wallet_refund")]
    assert db.admin("select payment_id, payout_ledger_id, created_by is not null from public.wallet_entries where id = %s", [r["refund"]]) == [
        (uuid.UUID(pay1), uuid.UUID(r["ledger_entry"]), True)]
    db.fails("22023", a["owner"], REFUND, [a["tenant"], a["unit"], ins, 3100, 3100, pay1, "motivo ok", k])  # chave reutilizada
    db.fails("23514", a["owner"], REFUND, [a["tenant"], a["unit"], ins, 4001, 4001, pay1, "além do saldo", key()])
    # relatório de caixa: a saída aparece e o líquido desconta
    cash = db.one(a["owner"], CASH, [a["tenant"], a["unit"], None, None])
    assert cash["wallet_refunded_cents"] == 3000 and cash["net_cents"] == 8000 - 3000 and cash["wallet_applied_cents"] == 1000
    # a baixa de compra com o saldo mexido não se estorna
    db.fails("23514", a["owner"], REV, [a["tenant"], a["unit"], pay1, key(), None])
    # estorno do reembolso: saldo e caixa voltam, uma vez só
    undo = db.one(a["owner"], UNREFUND, [a["tenant"], a["unit"], r["refund"], "devolução cancelada", key()])
    assert state(db, ins) == (7000, 0)
    assert db.admin("select direction, amount_cents, source_type from public.ledger_entries where id = %s", [undo["ledger_entry"]]) == [("in", 3000, "wallet_refund_reversal")]
    db.fails("23514", a["owner"], UNREFUND, [a["tenant"], a["unit"], r["refund"], "de novo", key()])
    assert db.one(a["owner"], CASH, [a["tenant"], a["unit"], None, None])["net_cents"] == 8000
    # tudo fecha: sem lançamento órfão e sem baixa duplicada
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]]) == {"checked": 1, "inconsistent": [], "payments_inconsistent": [], "cash_inconsistent": []}
    assert db.admin("select count(*) from public.ledger_entries where tenant_id = %s and source_type = 'wallet_refund'", [a["tenant"]]) == [(1,)]


def test_refund_limits_courtesy_units_and_total_per_payment(db, a):
    cour = instrument(db, a, amount=500)
    pay_any = open_manual(db, a, 500)
    p_any = db.one(a["owner"], PAY, [a["tenant"], a["unit"], pay_any, 500, "pix", TODAY, key(), None])["payment"]
    db.fails("23514", a["owner"], REFUND, [a["tenant"], a["unit"], cour, 100, 100, p_any, "cortesia não devolve", key()])
    pkg, rec = purchase(db, a, "package", 5, 20000, service(db, a))
    p = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 20000, "pix", TODAY, key(), None])["payment"]
    db.fails("23514", a["owner"], REFUND, [a["tenant"], a["unit"], pkg, 2, 8001, p, "acima do valor pago", key()])
    db.fails("22023", a["owner"], REFUND, [a["tenant"], a["unit"], pkg, 2, 8000, p_any, "baixa de outra compra", key()])
    r = db.one(a["owner"], REFUND, [a["tenant"], a["unit"], pkg, 2, 8000, p, "devolver dois banhos", key()])
    assert state(db, pkg) == (3, 0) and r["ledger_entry"]
    # nunca devolve mais dinheiro do que a baixa pagou
    h = db.one(a["owner"], HOLD, [a["tenant"], a["unit"], pkg, 1, "manual", None, key()])["hold"]
    db.fails("23514", a["owner"], REFUND, [a["tenant"], a["unit"], pkg, 3, 12000, p, "reserva impede", key()])
    db.one(a["owner"], RELEASE, [a["tenant"], a["unit"], h, "liberar", key()])
    db.one(a["owner"], REFUND, [a["tenant"], a["unit"], pkg, 3, 12000, p, "devolver o resto", key()])
    assert state(db, pkg) == (0, 0)
    assert db.admin("select coalesce(sum(amount_cents), 0) from public.ledger_entries where tenant_id = %s and source_type = 'wallet_refund'", [a["tenant"]]) == [(20000,)]
    db.fails("23514", a["owner"], REFUND, [a["tenant"], a["unit"], pkg, 1, 1, p, "sem saldo", key()])
    # o livro e o caixa não se alteram por fora
    db.admin_fails("23514", "update public.wallet_entries set amount = 1 where payment_id = %s", [p])
    db.admin_fails("23514", "delete from public.wallet_entries where payment_id = %s", [p])


def test_sale_through_the_charge_to_payment_to_booking_use_is_one_flow(db, a):
    """Cobrança de pacote → pagamento → ativação → reserva na agenda → conclusão consome; caixa só do dinheiro recebido."""
    cat = service(db, a)
    pkg, rec = purchase(db, a, "package", 3, 12000, cat)
    assert state(db, pkg) == (0, 0)
    db.fails("23514", a["owner"], HOLD, [a["tenant"], a["unit"], pkg, 1, "manual", None, key()])  # ainda não pago
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 5000, "pix", TODAY, key(), None])
    assert state(db, pkg) == (0, 0)
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 7000, "cash", TODAY, key(), None])
    assert state(db, pkg) == (3, 0)
    cash_before = db.one(a["owner"], CASH, [a["tenant"], a["unit"], None, None])
    assert cash_before["received_cents"] == 12000
    bk = new_booking(db, a, hours_ahead=100)
    serve(db, a, pkg, bk)
    h = db.one(a["owner"], HOLD, [a["tenant"], a["unit"], pkg, 1, "booking", bk, key()])["hold"]
    assert h and state(db, pkg) == (3, 1)
    db.run(a["owner"], "update public.bookings set status = 'in_progress' where id = %s", [bk])
    db.run(a["owner"], "update public.bookings set status = 'completed' where id = %s", [bk])
    assert state(db, pkg) == (2, 0)
    cash_after = db.one(a["owner"], CASH, [a["tenant"], a["unit"], None, None])
    assert (cash_after["received_cents"], cash_after["net_cents"]) == (12000, 12000)  # usar o pacote não cria caixa
    assert ledger_total(db, a)[1] == 12000  # só os dois recebimentos
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]]) == {"checked": 1, "inconsistent": [], "payments_inconsistent": [], "cash_inconsistent": []}


def test_expiry_job_sweeps_every_expired_instrument_once(db, a, b):
    ins = instrument(db, a, amount=700, valid_until=TODAY + datetime.timedelta(days=5))
    past = TODAY - datetime.timedelta(days=1)
    db.admin("alter table public.wallet_instruments disable trigger a_guard")
    db.admin("update public.wallet_instruments set valid_until = %s where id = %s", [past, ins])
    db.admin("alter table public.wallet_instruments enable trigger a_guard")
    assert db.one(a["owner"], ALERTS, [a["tenant"], a["unit"], 30])["expired_pending"] == 1
    assert db.admin("select app.expire_wallet_all()")[0][0] >= 1
    assert state(db, ins) == (0, 0)
    assert db.admin("select app.expire_wallet_all()")[0][0] == 0  # idempotente
    assert db.one(a["owner"], ALERTS, [a["tenant"], a["unit"], 30])["expired_pending"] == 0


def test_wallet_functions_reject_concurrent_double_refund(db, a):
    ins, rec = purchase(db, a, "credit", 1000, 1000)
    p = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 1000, "pix", TODAY, key(), None])["payment"]
    k, results = key(), []

    def go():
        try:
            results.append(db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1000, 1000, p, "devolução concorrente", k])["replayed"])
        except Exception as e:  # noqa: BLE001
            results.append(type(e).__name__)
    ts = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert state(db, ins) == (0, 0)
    assert db.admin("select count(*) from public.ledger_entries where tenant_id = %s and source_type = 'wallet_refund'", [a["tenant"]]) == [(1,)]
    other = key()  # outra chave, saldo já devolvido: nada sobra
    db.fails("23514", a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1000, 1000, p, "devolução concorrente", other])


SELL = "select public.sell_wallet_instrument(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"


def test_sale_rpc_opens_charge_and_instrument_atomically_and_is_idempotent(db, a, b):
    cat = service(db, a)
    k = key()
    args = [a["tenant"], a["unit"], a["customer"], "package", "Pacote 5 banhos", 5, 18000, FUTURE, cat, None, False, k]
    out = db.one(a["owner"], SELL, args)
    assert out["status"] == "pending" and out["replayed"] is False
    assert row(db, out["receivable"]) == ("open", 0, 18000)
    again = db.one(a["owner"], SELL, args)
    assert again["replayed"] is True and again["receivable"] == out["receivable"]
    assert db.admin("select count(*) from public.receivables where tenant_id = %s and title = 'Pacote 5 banhos'", [a["tenant"]]) == [(1,)]
    db.fails("22023", a["owner"], SELL, [*args[:5], 6, *args[6:]])                  # mesma chave, outra venda
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], out["receivable"], 18000, "pix", TODAY, key(), None])
    assert state(db, out["instrument"]) == (5, 0)
    # crédito vale o que se cobra; só crédito e pacote vendem por aqui; sem permissão e de outra empresa, não
    db.fails("22023", a["owner"], SELL, [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 5000, 4000, FUTURE, None, None, False, key()])
    db.fails("22023", a["owner"], SELL, [a["tenant"], a["unit"], a["customer"], "voucher", "Vale", 5000, 5000, FUTURE, None, None, False, key()])
    db.fails("22023", a["owner"], SELL, [a["tenant"], a["unit"], a["customer"], "package", "Sem serviço", 5, 5000, FUTURE, None, None, False, key()])
    db.fails("42501", b["owner"], SELL, [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 5000, 5000, FUTURE, None, None, False, key()])
    user, _, _ = db.member(a["tenant"], a["owner"], 93, ["finance.read"], unit=a["unit"])
    db.fails("42501", user, SELL, [a["tenant"], a["unit"], a["customer"], "credit", "Crédito", 5000, 5000, FUTURE, None, None, False, key()])
    # cliente de outra empresa: nada é aberto (a transação inteira volta)
    n = db.admin("select count(*) from public.receivables where tenant_id = %s", [a["tenant"]])[0][0]
    db.fails("22023", a["owner"], SELL, [a["tenant"], a["unit"], b["customer"], "credit", "Crédito", 5000, 5000, FUTURE, None, None, False, key()])
    assert db.admin("select count(*) from public.receivables where tenant_id = %s", [a["tenant"]])[0][0] == n


def test_refund_never_exceeds_the_payment_it_points_to(db, a):
    """Compra paga em duas baixas: a devolução aponta uma baixa e não passa dela, mesmo com saldo de sobra."""
    ins, rec = purchase(db, a, "credit", 8000, 8000)
    p1 = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 5000, "pix", TODAY, key(), None])["payment"]
    p2 = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 3000, "cash", TODAY, key(), None])["payment"]
    assert state(db, ins) == (8000, 0)
    db.fails("23514", a["owner"], REFUND, [a["tenant"], a["unit"], ins, 3001, 3001, p2, "acima da baixa", key()])
    db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 3000, 3000, p2, "devolve a baixa em dinheiro", key()])
    db.fails("23514", a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1, 1, p2, "a baixa já voltou", key()])
    db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 5000, 5000, p1, "devolve a outra baixa", key()])
    assert state(db, ins) == (0, 0)
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["cash_inconsistent"] == []


def test_integrity_check_flags_an_orphan_cash_movement(db, a):
    """A conferência acusa saída de caixa da carteira sem movimentação (criada por fora das travas, só para provar o detector)."""
    ledger_id = str(uuid.uuid4())
    db.admin(f"""set local session_replication_role = replica;
        insert into public.ledger_entries (tenant_id, unit_id, id, legal_entity_id, direction, amount_cents, source_type, source_id)
        select tenant_id, id, '{ledger_id}', legal_entity_id, 'out', 100, 'wallet_refund', '{ledger_id}' from public.units where id = '{a["unit"]}'""")
    try:
        assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["cash_inconsistent"] == [ledger_id]
    finally:
        db.admin(f"set local session_replication_role = replica; delete from public.ledger_entries where id = '{ledger_id}'")
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["cash_inconsistent"] == []


def test_refund_and_reversal_of_the_same_purchase_never_both_win(db, a):
    """Devolver o dinheiro e estornar a baixa da compra ao mesmo tempo: no máximo um vale; o caixa nunca devolve duas vezes."""
    for _ in range(3):
        ins, rec = purchase(db, a, "credit", 1000, 1000)
        p = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 1000, "pix", TODAY, key(), None])["payment"]
        out = {}

        def refund():
            try:
                db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1000, 1000, p, "devolução concorrente", key()])
                out["refund"] = True
            except psycopg.Error:
                out["refund"] = False

        def reverse():
            try:
                db.one(a["owner"], REV, [a["tenant"], a["unit"], p, key(), None])
                out["reverse"] = True
            except psycopg.Error:
                out["reverse"] = False
        ts = [threading.Thread(target=refund), threading.Thread(target=reverse)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert not (out["refund"] and out["reverse"]), out
        won = out["refund"] or out["reverse"]
        assert state(db, ins) == ((0, 0) if won else (1000, 0))  # sem vencedor (impasse) nada muda
        cash = db.admin("select coalesce(sum(case direction when 'in' then amount_cents else -amount_cents end), 0) from public.ledger_entries "
                        "where tenant_id = %s and id in (select ledger_entry_id from public.receivable_payments where id = %s union "
                        "select payout_ledger_id from public.wallet_entries where payment_id = %s union "
                        "select id from public.ledger_entries where reverses_id in (select ledger_entry_id from public.receivable_payments where id = %s))",
                        [a["tenant"], p, p, p])[0][0]
        assert cash == (0 if won else 1000)
        assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []
