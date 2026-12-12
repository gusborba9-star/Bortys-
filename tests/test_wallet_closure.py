"""Fechamento da carteira: ordem de travas e impasse (40P01), compensação entre unidades e serviço no agendamento."""
import threading
import time
import uuid

import psycopg
import pytest

from test_receivables import FUTURE, OPEN, TODAY, key
from test_wallet import (APPLY, CASH, CONSUME, HOLD, INTEGRITY, PAY, REV, UNAPPLY, UNDO, REFUND, UNREFUND, VIEW,
                         ledger_total, new_booking, open_manual, package, purchase, serve, service, state)

CREATE = "select public.create_wallet_instrument(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
_SLOT2 = iter(range(1, 10000))
SET_SERVICES = "select public.set_booking_services(%s, %s, %s, %s, %s)"
SERVICES_OF = "select public.booking_services_of(%s, %s, %s)"
SETTLE = "select public.wallet_settlement(%s, %s, %s, %s)"


# ───────────────────────── 1. ordem de travas e impasse ─────────────────────────
def _blocked(db, hold_sql, hold_params, call, free_sql, free_params):
    """Segura uma trava (recebível) numa transação aberta, dispara a operação e mostra que ela espera ali SEM ter travado o instrumento."""
    holder = db.connect(autocommit=False)
    box = {}
    try:
        holder.execute(hold_sql, hold_params)

        def go():
            try:
                box["out"] = call()
            except psycopg.Error as e:
                box["err"] = e
        t = threading.Thread(target=go)
        t.start()
        time.sleep(1.0)
        assert t.is_alive(), "a operação devia estar esperando a trava do recebível"
        probe = db.connect(autocommit=False)
        try:
            probe.execute("set local lock_timeout = '300ms'")
            probe.execute(free_sql, free_params)  # se a operação já tivesse travado o instrumento, falharia (55P03)
        finally:
            probe.rollback()
            probe.close()
    finally:
        holder.rollback()
        holder.close()
    t.join(30)
    assert not t.is_alive()
    return box


LOCK_R = "select 1 from public.receivables where id = %s for update"
LOCK_I = "select 1 from public.wallet_instruments where id = %s for update"


def test_refund_takes_the_receivable_before_the_instrument(db, a):
    ins, rec = purchase(db, a, "credit", 1000, 1000)
    p = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 1000, "pix", TODAY, key(), None])["payment"]
    box = _blocked(db, LOCK_R, [rec], lambda: db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1000, 1000, p, "ordem de travas", key()]),
                   LOCK_I, [ins])
    assert "err" not in box and state(db, ins) == (0, 0)


def test_refund_reversal_takes_the_receivable_before_the_instrument(db, a):
    ins, rec = purchase(db, a, "credit", 1000, 1000)
    p = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 1000, "pix", TODAY, key(), None])["payment"]
    entry = db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1000, 1000, p, "devolve", key()])["refund"]
    box = _blocked(db, LOCK_R, [rec], lambda: db.one(a["owner"], UNREFUND, [a["tenant"], a["unit"], entry, "desfaz a devolução", key()]),
                   LOCK_I, [ins])
    assert "err" not in box and state(db, ins) == (1000, 0)


def test_application_and_its_reversal_take_the_receivable_first(db, a):
    ins = None
    ins, rec = purchase(db, a, "credit", 3000, 3000)
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 3000, "pix", TODAY, key(), None])
    target = open_manual(db, a, 1000, "Compra")
    box = _blocked(db, LOCK_R, [target], lambda: db.one(a["owner"], APPLY, [a["tenant"], a["unit"], ins, target, 1000, key()]), LOCK_I, [ins])
    assert "err" not in box and state(db, ins) == (2000, 0)
    pay = db.admin("select id from public.receivable_payments where receivable_id = %s and origin = 'wallet' and kind = 'payment'", [target])[0][0]
    box = _blocked(db, LOCK_R, [target], lambda: db.one(a["owner"], UNAPPLY, [a["tenant"], a["unit"], str(pay), "desfaz", key()]), LOCK_I, [ins])
    assert "err" not in box and state(db, ins) == (3000, 0)


def test_two_instruments_crossing_paying_each_others_purchase_never_deadlock(db, a):
    """A paga a compra de B e B paga a compra de A ao mesmo tempo: ordem canônica (recebível, instrumentos por id) → sem ciclo."""
    insA, recA = purchase(db, a, "credit", 2000, 2000)
    insB, recB = purchase(db, a, "credit", 2000, 2000)
    # a compra de cada um segue em aberto: o saldo só nasce quando paga; pagamos a metade da outra com o outro instrumento é impossível
    # (pendente não paga). Então cruzamos depois de ativar ambos, pagando recebíveis avulsos que apontam para as compras já pagas.
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], recA, 2000, "pix", TODAY, key(), None])
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], recB, 2000, "pix", TODAY, key(), None])
    errors = []

    def go(sql, args):
        try:
            db.one(a["owner"], sql, args)
        except psycopg.Error as e:
            errors.append(e.sqlstate)
    for _ in range(4):
        x, y = open_manual(db, a, 500, "Venda x"), open_manual(db, a, 500, "Venda y")
        ts = [threading.Thread(target=go, args=(APPLY, [a["tenant"], a["unit"], insA, x, 100, key()])),
              threading.Thread(target=go, args=(APPLY, [a["tenant"], a["unit"], insB, y, 100, key()])),
              threading.Thread(target=go, args=(UNAPPLY if False else APPLY, [a["tenant"], a["unit"], insB, x, 50, key()]))]
        [t.start() for t in ts]
        [t.join() for t in ts]
    assert "40P01" not in errors, errors
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []


def test_refund_against_reversal_of_the_purchase_payment_never_deadlocks(db, a):
    """Antes da correção os dois travavam em ordem oposta (recebível→instrumento × instrumento→baixa): agora exatamente um vence."""
    wins = {"refund": 0, "reverse": 0}
    bad = []
    for _ in range(12):
        ins, rec = purchase(db, a, "credit", 1000, 1000)
        p = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 1000, "pix", TODAY, key(), None])["payment"]
        out = {}

        def refund():
            try:
                db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1000, 1000, p, "devolução concorrente", key()])
                out["refund"] = True
            except psycopg.Error as e:
                out["refund"] = False
                bad.append(e.sqlstate)

        def reverse():
            try:
                db.one(a["owner"], REV, [a["tenant"], a["unit"], p, key(), None])
                out["reverse"] = True
            except psycopg.Error as e:
                out["reverse"] = False
                bad.append(e.sqlstate)
        ts = [threading.Thread(target=refund), threading.Thread(target=reverse)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert out["refund"] != out["reverse"], out  # exatamente um vence (sem impasse, ninguém fica sem resposta)
        wins["refund" if out["refund"] else "reverse"] += 1
        assert state(db, ins) == (0, 0)
        assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []
    assert "40P01" not in bad, bad  # nenhuma das duas chegou a ser derrubada por impasse
    assert set(bad) <= {"23514", "22023"}, bad


def test_deadlock_victim_is_retried_with_the_same_idempotency_key(db, a):
    """Impasse provocado de fora: o reembolso é escolhido como vítima, repete sozinho e conclui uma única vez."""
    ins, rec = purchase(db, a, "credit", 1000, 1000)
    p = db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, 1000, "pix", TODAY, key(), None])["payment"]
    k = key()
    holder = db.connect(autocommit=False)
    box = {}
    try:
        holder.execute("select 1 from public.receivable_payments where id = %s for update", [p])  # a baixa que o reembolso vai querer

        def go():
            try:
                box["out"] = db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1000, 1000, p, "devolução com impasse", k])
            except psycopg.Error as e:
                box["err"] = e.sqlstate
        t = threading.Thread(target=go)
        t.start()
        time.sleep(0.5)  # o reembolso já tem o instrumento e espera a baixa
        try:
            holder.execute("set local statement_timeout = '15s'")
            holder.execute(LOCK_I, [ins])  # fecha o ciclo: quem espera há mais tempo (o reembolso) é a vítima
        except psycopg.Error as e:
            box["holder_err"] = e.sqlstate
        holder.commit()
    finally:
        holder.rollback()
        holder.close()
    t.join(60)
    assert "holder_err" not in box, box
    assert "err" not in box, box
    assert box["out"]["replayed"] is False and state(db, ins) == (0, 0)
    assert db.admin("select count(*) from public.ledger_entries where tenant_id = %s and source_type = 'wallet_refund'", [a["tenant"]]) == [(1,)]
    again = db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1000, 1000, p, "devolução com impasse", k])
    assert again["replayed"] is True


# ───────────────────────── 2. compensação entre unidades ─────────────────────────
def sold_package(db, a, units=4, total=4000, who_pays=None):
    """Pacote vendido (e pago) na matriz; devolve instrumento, serviço e recebível."""
    cat = service(db, a)
    rec = open_manual(db, a, total, "Pacote")
    out = db.one(a["owner"], CREATE, [a["tenant"], a["unit"], a["customer"], "package", "Pacote", units, "purchase", key(), rec, None, None, cat,
                                      None, None, None, False])
    db.one(a["owner"], PAY, [a["tenant"], a["unit"], rec, total, "pix", TODAY, key(), None])
    return out["instrument"], cat, rec


def booking_at(db, a, unit):
    """Agendamento confirmado do cliente da carteira na unidade informada (com recurso da própria unidade)."""
    if unit == a["unit"]:
        return new_booking(db, a)
    res = db.admin("select id from public.resources where tenant_id = %s and unit_id = %s limit 1", [a["tenant"], unit])
    res = res[0][0] if res else db.admin("insert into public.resources (tenant_id, unit_id, name) values (%s, %s, 'Sala filial') returning id", [a["tenant"], unit])[0][0]
    n = next(_SLOT2)
    return str(db.admin("""insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at, status)
                          values (%s, %s, %s, %s, '2032-03-01 00:00+00'::timestamptz + %s * interval '1 day', '2032-03-01 00:00+00'::timestamptz + %s * interval '1 day' + interval '1 minute', 'confirmed')
                          returning id""", [a["tenant"], unit, res, a["customer"], n, n])[0][0])


def test_consumption_in_another_unit_records_the_value_and_never_touches_cash(db, a, b):
    ins, cat, rec = sold_package(db, a, 4, 4000)
    u2 = a["unit2"]
    cash_before = ledger_total(db, a)
    bk = booking_at(db, a, u2)
    db.one(a["owner"], SET_SERVICES, [a["tenant"], u2, bk, [str(cat)], None])
    h = db.one(a["owner"], HOLD, [a["tenant"], u2, ins, 1, "booking", bk, key()])["hold"]
    db.run(a["owner"], "update public.bookings set status = 'in_progress' where id = %s", [bk])
    db.run(a["owner"], "update public.bookings set status = 'completed' where id = %s", [bk])
    c = db.admin("select unit_id, operated_unit_id, settle_cents, kind from public.wallet_entries where hold_id = %s", [h])
    assert c == [(uuid.UUID(a["unit"]), uuid.UUID(u2), 1000, "consume")]
    # a matriz tem a receber; a filial, a pagar; o caixa e a receita ficam intactos
    rep = db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])
    assert rep["to_receive_cents"] == 1000 and rep["to_pay_cents"] == 0
    assert [(p["unit"], p["to_receive_cents"], p["to_pay_cents"], p["net_cents"]) for p in rep["pairs"]] == [(u2, 1000, 0, 1000)]
    assert [e["cents"] for e in rep["entries"]] == [1000] and rep["entries"][0]["used_unit"] == u2
    assert [(o["instrument"], o["units_left"], o["unconsumed_cents"]) for o in rep["open"]] == [(ins, 3, 3000)]
    rep2 = db.one(a["owner"], SETTLE, [a["tenant"], u2, None, None])
    assert rep2["to_pay_cents"] == 1000 and rep2["to_receive_cents"] == 0 and rep2["open"] == []
    assert ledger_total(db, a) == cash_before
    assert db.one(a["owner"], CASH, [a["tenant"], a["unit"], None, None])["wallet_refunded_cents"] == 0
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []


def test_settlement_total_closes_on_the_price_and_reversal_cancels_it(db, a):
    ins, cat, rec = sold_package(db, a, 3, 1000)  # 1000 / 3: 333 + 333 + 334
    u2 = a["unit2"]
    got = []
    for _ in range(3):
        bk = booking_at(db, a, u2)
        db.one(a["owner"], SET_SERVICES, [a["tenant"], u2, bk, [str(cat)], None])
        db.one(a["owner"], HOLD, [a["tenant"], u2, ins, 1, "booking", bk, key()])
        db.run(a["owner"], "update public.bookings set status = 'in_progress' where id = %s", [bk])
        db.run(a["owner"], "update public.bookings set status = 'completed' where id = %s", [bk])
        got.append(db.admin("select settle_cents from public.wallet_entries where instrument_id = %s and kind = 'consume' order by created_at desc limit 1", [ins])[0][0])
    assert got == [333, 333, 334] and sum(got) == 1000
    rep = db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])
    assert rep["to_receive_cents"] == 1000 and rep["open"] == []
    # estorno de um consumo cancela o valor dele (linha negativa no relatório) e histórico fica
    last = db.admin("select id from public.wallet_entries where instrument_id = %s and kind = 'consume' order by created_at desc limit 1", [ins])[0][0]
    db.one(a["owner"], UNDO, [a["tenant"], u2, str(last), "atendimento desfeito", key()])
    rep = db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])
    assert rep["to_receive_cents"] == 666 and len(rep["entries"]) == 4
    assert [o["unconsumed_cents"] for o in rep["open"]] == [334]
    # consumir de novo devolve exatamente o que faltava: o total nunca passa do preço
    bk = booking_at(db, a, u2)
    db.one(a["owner"], SET_SERVICES, [a["tenant"], u2, bk, [str(cat)], None])
    db.one(a["owner"], HOLD, [a["tenant"], u2, ins, 1, "booking", bk, key()])
    db.run(a["owner"], "update public.bookings set status = 'in_progress' where id = %s", [bk])
    db.run(a["owner"], "update public.bookings set status = 'completed' where id = %s", [bk])
    assert db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])["to_receive_cents"] == 1000


def test_same_unit_use_and_courtesy_are_not_compensated(db, a):
    ins, cat, rec = sold_package(db, a, 2, 2000)
    bk = booking_at(db, a, a["unit"])
    db.one(a["owner"], SET_SERVICES, [a["tenant"], a["unit"], bk, [str(cat)], None])
    db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])
    db.run(a["owner"], "update public.bookings set status = 'in_progress' where id = %s", [bk])
    db.run(a["owner"], "update public.bookings set status = 'completed' where id = %s", [bk])
    courtesy = package(db, a, 3)
    db.one(a["owner"], CONSUME, [a["tenant"], a["unit2"], courtesy, 1, None, key()])
    assert db.admin("select settle_cents from public.wallet_entries where instrument_id = %s and kind = 'consume'", [courtesy]) == [(0,)]
    rep = db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])
    assert rep["to_receive_cents"] == 0 and rep["pairs"] == []


def test_settlement_is_isolated_by_permission_company_and_period(db, a, b):
    ins, cat, rec = sold_package(db, a, 2, 2000)
    bk = booking_at(db, a, a["unit2"])
    db.one(a["owner"], SET_SERVICES, [a["tenant"], a["unit2"], bk, [str(cat)], None])
    db.one(a["owner"], HOLD, [a["tenant"], a["unit2"], ins, 1, "booking", bk, key()])
    db.run(a["owner"], "update public.bookings set status = 'in_progress' where id = %s", [bk])
    db.run(a["owner"], "update public.bookings set status = 'completed' where id = %s", [bk])
    db.fails("42501", b["owner"], SETTLE, [a["tenant"], a["unit"], None, None])           # outra empresa
    leak = db.one(b["owner"], SETTLE, [b["tenant"], a["unit"], None, None])               # unidade de outra empresa: tudo filtrado pela empresa, nada vaza
    assert leak["pairs"] == [] and leak["entries"] == [] and leak["open"] == [] and leak["to_receive_cents"] == 0
    user, _, _ = db.member(a["tenant"], a["owner"], 94, ["customers.read"], unit=a["unit"])
    db.fails("42501", user, SETTLE, [a["tenant"], a["unit"], None, None])                 # sem finance.read
    db.fails("22023", a["owner"], SETTLE, [a["tenant"], a["unit"], TODAY, TODAY.replace(year=TODAY.year - 3)])
    db.fails("22023", a["owner"], SETTLE, [a["tenant"], a["unit"], TODAY.replace(year=TODAY.year - 3), TODAY])
    old = db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], FUTURE, FUTURE])         # período sem movimento
    assert old["to_receive_cents"] == 0 and old["entries"] == []
    assert db.one(b["owner"], SETTLE, [b["tenant"], b["unit"], None, None])["pairs"] == []
    # o livro e o valor gravado não se alteram por fora
    db.admin_fails("23514", "update public.wallet_entries set settle_cents = 1 where instrument_id = %s", [ins])
    db.admin_fails("23514", "delete from public.wallet_entries where instrument_id = %s", [ins])


# ───────────────────────── 3. serviço no agendamento ─────────────────────────
def test_booking_services_history_is_append_only_and_only_open_bookings_change(db, a, b):
    s1, s2 = service(db, a), service(db, a)
    bk = new_booking(db, a)
    args = [a["tenant"], a["unit"], bk]
    assert db.one(a["owner"], SET_SERVICES, [*args, [s1], None])["added"] == 1
    assert db.one(a["owner"], SET_SERVICES, [*args, [s1], None])["added"] == 0           # repetir o mesmo conjunto não grava nada
    out = db.one(a["owner"], SET_SERVICES, [*args, [s1, s2, s2], "cliente pediu o segundo"])
    assert (out["added"], out["removed"]) == (1, 0)
    out = db.one(a["owner"], SET_SERVICES, [*args, [s2], "trocou de serviço"])
    assert (out["added"], out["removed"]) == (0, 1)
    now = db.one(a["owner"], SERVICES_OF, [a["tenant"], a["unit"], [bk]])
    assert [x["item"] for x in now] == [s2]
    assert [r[0] for r in db.admin("select action from public.booking_service_events where booking_id = %s order by seq", [bk])] == ["add", "add", "remove"]
    # inválidos
    db.fails("22023", a["owner"], SET_SERVICES, [*args, [], None])
    db.fails("22023", a["owner"], SET_SERVICES, [*args, [str(uuid.uuid4())], None])
    db.fails("22023", a["owner"], SET_SERVICES, [*args, [s2], "x"])
    db.fails("22023", a["owner"], SET_SERVICES, [a["tenant"], a["unit"], str(uuid.uuid4()), [s2], None])
    prod = str(db.admin("insert into public.catalog_items (tenant_id, kind, name, price_cents) values (%s, 'product', 'Ração', 100) returning id", [a["tenant"]])[0][0])
    db.fails("22023", a["owner"], SET_SERVICES, [*args, [prod], None])                   # só serviço ativo
    # permissão e outra empresa
    user, _, _ = db.member(a["tenant"], a["owner"], 95, ["schedule.read"], unit=a["unit"])
    db.fails("42501", user, SET_SERVICES, [*args, [s2], None])
    db.fails("42501", b["owner"], SET_SERVICES, [*args, [s2], None])
    db.fails("42501", b["owner"], SERVICES_OF, [a["tenant"], a["unit"], [bk]])
    # histórico não se altera nem apaga; agendamento encerrado não muda
    db.admin_fails("23514", "update public.booking_service_events set reason = 'x' where booking_id = %s", [bk])
    db.admin_fails("23514", "delete from public.booking_service_events where booking_id = %s", [bk])
    db.run(a["owner"], "update public.bookings set status = 'cancelled' where id = %s", [bk])
    db.fails("23514", a["owner"], SET_SERVICES, [*args, [s1], None])
    assert [x["item"] for x in db.one(a["owner"], SERVICES_OF, [a["tenant"], a["unit"], [bk]])] == [s2]


def test_package_hold_requires_the_matching_service(db, a):
    cat = service(db, a)
    other = service(db, a)
    ins = package(db, a, 3, cat=cat)
    bk = new_booking(db, a)
    # agendamento antigo, sem serviço: não reserva (nada é presumido)
    db.fails("23514", a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])
    db.one(a["owner"], SET_SERVICES, [a["tenant"], a["unit"], bk, [other], None])
    db.fails("23514", a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])   # serviço de outro pacote
    db.one(a["owner"], SET_SERVICES, [a["tenant"], a["unit"], bk, [other, cat], None])             # vários serviços no mesmo agendamento
    h = db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])["hold"]
    assert state(db, ins) == (3, 1)
    # com a reserva feita, o serviço do pacote não sai do agendamento; o outro pode sair
    db.fails("23514", a["owner"], SET_SERVICES, [a["tenant"], a["unit"], bk, [other], None])
    assert db.one(a["owner"], SET_SERVICES, [a["tenant"], a["unit"], bk, [cat], "tirou o outro"])["removed"] == 1
    db.run(a["owner"], "update public.bookings set status = 'cancelled' where id = %s", [bk])
    assert state(db, ins) == (3, 0) and h


def test_service_change_races_the_hold_without_breaking_the_rule(db, a):
    """Tirar o serviço e reservar o pacote ao mesmo tempo: nunca fica reserva sem o serviço do pacote."""
    for _ in range(6):
        cat, other = service(db, a), service(db, a)
        ins = package(db, a, 3, cat=cat)
        bk = new_booking(db, a)
        db.one(a["owner"], SET_SERVICES, [a["tenant"], a["unit"], bk, [cat, other], None])
        out = {}

        def hold():
            try:
                db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])
                out["hold"] = True
            except psycopg.Error as e:
                out["hold"] = e.sqlstate

        def drop():
            try:
                db.one(a["owner"], SET_SERVICES, [a["tenant"], a["unit"], bk, [other], "trocou"])
                out["drop"] = True
            except psycopg.Error as e:
                out["drop"] = e.sqlstate
        ts = [threading.Thread(target=hold), threading.Thread(target=drop)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert "40P01" not in out.values(), out
        assert not (out["hold"] is True and out["drop"] is True), out
        held = state(db, ins)[1]
        has = db.admin("select exists (select 1 from app.booking_service_set(%s, %s) s where s.catalog_item_id = %s)", [a["tenant"], bk, cat])[0][0]
        assert held == 0 or has, (out, held, has)


def test_public_booking_and_old_bookings(db, a):
    """O pedido público guarda o serviço escolhido; agendamentos antigos sem serviço seguem como estão (nada é inventado)."""
    bk = new_booking(db, a)
    assert db.one(a["owner"], SERVICES_OF, [a["tenant"], a["unit"], [bk]]) == []
    assert db.admin("select count(*) from public.booking_service_events where booking_id = %s", [bk]) == [(0,)]
    assert db.admin("select status from public.bookings where id = %s", [bk]) == [("confirmed",)]


def test_hold_waits_for_a_booking_that_is_being_edited(db, a):
    """A reserva trava o agendamento em leitura: enquanto os serviços dele são alterados, ela espera e depois confere o resultado."""
    cat, other = service(db, a), service(db, a)
    ins = package(db, a, 3, cat=cat)
    bk = new_booking(db, a)
    db.one(a["owner"], SET_SERVICES, [a["tenant"], a["unit"], bk, [cat, other], None])
    holder = db.connect(autocommit=False)
    box = {}
    try:
        holder.execute("select 1 from public.bookings where id = %s for update", [bk])

        def go():
            try:
                box["out"] = db.one(a["owner"], HOLD, [a["tenant"], a["unit"], ins, 1, "booking", bk, key()])
            except psycopg.Error as e:
                box["err"] = e.sqlstate
        t = threading.Thread(target=go)
        t.start()
        time.sleep(1.0)
        assert t.is_alive(), "a reserva devia esperar o agendamento em edição"
    finally:
        holder.rollback()
        holder.close()
    t.join(30)
    assert "err" not in box and state(db, ins) == (3, 1)


def test_instruments_of_one_operation_are_locked_by_id_after_the_receivable(db, a):
    """Pagar a compra pendente de B com o crédito de A: as duas travas seguem a ordem de id, para duas operações cruzadas nunca fecharem ciclo."""
    insB, recB = purchase(db, a, "credit", 2000, 2000)  # compra de B segue em aberto: B fica pendente
    for _ in range(30):
        insA, recA = purchase(db, a, "credit", 2000, 2000)
        db.one(a["owner"], PAY, [a["tenant"], a["unit"], recA, 2000, "pix", TODAY, key(), None])
        if str(insA) > str(insB):
            break
    else:
        pytest.skip("sem identificador maior em 30 tentativas")
    box = _blocked(db, LOCK_I, [insB], lambda: db.one(a["owner"], APPLY, [a["tenant"], a["unit"], insA, recB, 500, key()]), LOCK_I, [insA])
    assert "err" not in box and state(db, insA) == (1500, 0)
    pay = db.admin("select id from public.receivable_payments where receivable_id = %s and origin = 'wallet' and kind = 'payment'", [recB])[0][0]
    box = _blocked(db, LOCK_I, [insB], lambda: db.one(a["owner"], UNAPPLY, [a["tenant"], a["unit"], str(pay), "desfaz", key()]), LOCK_I, [insA])
    assert "err" not in box and state(db, insA) == (2000, 0)


# ───────────── reembolso × compensação: o valor não consumido desconta o que voltou ao cliente ─────────────
def _payment_of(db, rec):
    return db.admin("select id from public.receivable_payments where receivable_id = %s and kind = 'payment' order by created_at limit 1", [rec])[0][0]


def _use_in(db, a, ins, cat, unit):
    bk = booking_at(db, a, unit)
    db.one(a["owner"], SET_SERVICES, [a["tenant"], unit, bk, [str(cat)], None])
    db.one(a["owner"], HOLD, [a["tenant"], unit, ins, 1, "booking", bk, key()])
    db.run(a["owner"], "update public.bookings set status = 'in_progress' where id = %s", [bk])
    db.run(a["owner"], "update public.bookings set status = 'completed' where id = %s", [bk])


def _rep(db, a):
    rep = db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])
    op = rep["open"][0] if rep["open"] else {"consumed_cents": 0, "refunded_cents": 0, "unconsumed_cents": 0}
    return rep["to_receive_cents"], op["consumed_cents"], op["refunded_cents"], op["unconsumed_cents"], rep["refunded_cents"]


def test_partial_refund_before_any_use_is_not_a_debt_between_units(db, a):
    ins, cat, rec = sold_package(db, a, 4, 4000)
    assert _rep(db, a) == (0, 0, 0, 4000, 0)
    p = _payment_of(db, rec)
    ref = db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1, 1000, p, "devolve uma", key()])["refund"]
    # devolvido ao cliente: sai do disponível; nada vira dívida entre unidades
    assert _rep(db, a) == (0, 0, 1000, 3000, 1000)
    rep = db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])
    assert rep["pairs"] == [] and rep["to_pay_cents"] == 0 and rep["open"][0]["units_left"] == 3
    # o estorno do reembolso devolve o valor ao disponível
    db.one(a["owner"], UNREFUND, [a["tenant"], a["unit"], str(ref), "voltou atrás", key()])
    assert _rep(db, a) == (0, 0, 0, 4000, 0)


def test_use_in_another_unit_then_refund_of_the_remaining_balance(db, a):
    ins, cat, rec = sold_package(db, a, 3, 3000)
    p = _payment_of(db, rec)
    _use_in(db, a, ins, cat, a["unit2"])
    assert _rep(db, a) == (1000, 1000, 0, 2000, 0)
    ref = db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 2, 2000, p, "devolve o resto", key()])["refund"]
    # a compensação continua só com o consumido; o devolvido não entra; sobra nada disponível (saldo zerado some da lista aberta)
    rep = db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])
    assert rep["to_receive_cents"] == 1000 and rep["open"] == [] and rep["refunded_cents"] == 2000
    assert db.one(a["owner"], CASH, [a["tenant"], a["unit"], None, None])["wallet_refunded_cents"] == 2000
    # desfazer o reembolso devolve 2 unidades; consumir uma delas fecha com o que falta, sem passar do preço
    db.one(a["owner"], UNREFUND, [a["tenant"], a["unit"], str(ref), "voltou atrás", key()])
    _use_in(db, a, ins, cat, a["unit2"])
    _use_in(db, a, ins, cat, a["unit2"])
    assert db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])["to_receive_cents"] == 3000


def test_consumption_while_a_refund_is_active_never_exceeds_the_paid_price(db, a):
    ins, cat, rec = sold_package(db, a, 3, 3000)
    p = _payment_of(db, rec)
    db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1, 1000, p, "devolve uma", key()])
    _use_in(db, a, ins, cat, a["unit2"])
    _use_in(db, a, ins, cat, a["unit2"])
    # 3000 pagos = 1000 devolvidos + 2000 consumidos; a última unidade fecha no que resta
    assert _rep(db, a)[0] == 2000 and db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])["open"] == []
    total = db.admin("select coalesce(sum(settle_cents) filter (where kind = 'consume'), 0) - coalesce(sum(settle_cents) filter (where kind = 'reverse'), 0) from public.wallet_entries where instrument_id = %s", [ins])[0][0]
    assert total == 2000
    # refund de dinheiro maior que o proporcional continua barrado
    ins2, cat2, rec2 = sold_package(db, a, 3, 3000)
    db.fails("23514", a["owner"], REFUND, [a["tenant"], a["unit"], ins2, 1, 1500, _payment_of(db, rec2), "acima do pago", key()])


def test_refund_and_use_racing_keep_the_total_within_the_price(db, a):
    for _ in range(6):
        ins, cat, rec = sold_package(db, a, 2, 2000)
        p = _payment_of(db, rec)
        bk = booking_at(db, a, a["unit2"])
        db.one(a["owner"], SET_SERVICES, [a["tenant"], a["unit2"], bk, [str(cat)], None])
        db.one(a["owner"], HOLD, [a["tenant"], a["unit2"], ins, 1, "booking", bk, key()])
        out = {}

        def refund():
            try:
                db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1, 1000, p, "devolução concorrente", key()])
                out["r"] = True
            except psycopg.Error:
                out["r"] = False

        def use():
            try:
                db.run(a["owner"], "update public.bookings set status = 'in_progress' where id = %s", [bk])
                db.run(a["owner"], "update public.bookings set status = 'completed' where id = %s", [bk])
                out["u"] = True
            except psycopg.Error:
                out["u"] = False
        ts = [threading.Thread(target=refund), threading.Thread(target=use)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        rep = db.one(a["owner"], SETTLE, [a["tenant"], a["unit"], None, None])
        op = [o for o in rep["open"] if o["instrument"] == str(ins)]
        refunded = db.admin("select coalesce(sum(l.amount_cents), 0) from public.wallet_entries f join public.ledger_entries l on l.id = f.payout_ledger_id where f.instrument_id = %s and f.kind = 'refund'", [ins])[0][0]
        consumed = db.admin("select coalesce(sum(settle_cents), 0) from public.wallet_entries where instrument_id = %s and kind = 'consume'", [ins])[0][0]
        assert consumed + refunded <= 2000, (consumed, refunded, out)
        assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == []
        if op:
            assert op[0]["consumed_cents"] + op[0]["refunded_cents"] + op[0]["unconsumed_cents"] == 2000


def test_last_unit_after_a_refund_closes_exactly_on_what_is_left(db, a):
    ins, cat, rec = sold_package(db, a, 3, 1000)  # 333 por unidade, a última leva o resto
    db.one(a["owner"], REFUND, [a["tenant"], a["unit"], ins, 1, 333, _payment_of(db, rec), "devolve uma", key()])
    _use_in(db, a, ins, cat, a["unit2"])
    _use_in(db, a, ins, cat, a["unit2"])
    # 1000 pagos = 333 devolvidos + 667 consumidos (333 + 334)
    assert _rep(db, a)[0] == 667
