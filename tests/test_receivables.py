"""Contas a receber: sinal, baixa parcial, estorno espelhado, idempotência e concorrência (bloco A1)."""
import datetime
import secrets
import threading
import uuid
import zoneinfo

import psycopg
import pytest

OPEN = "select public.open_receivable(%s, %s, %s, %s, %s, %s, %s, %s, %s)"
PAY = "select public.receive_receivable(%s, %s, %s, %s, %s, %s, %s, %s)"
REV = "select public.reverse_receivable_payment(%s, %s, %s, %s, %s)"
CANCEL = "select public.cancel_receivable(%s, %s, %s, %s)"
# data civil da empresa (America/Sao_Paulo), a mesma que o banco usa; a data do servidor em UTC erra depois das 21h
TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date()
FUTURE = TODAY + datetime.timedelta(days=10)


def key():
    return secrets.token_urlsafe(16)


def approve(db, a):
    db.run(a["owner"], "update public.quotes set status = 'sent', valid_until = now() + interval '1 day' where id = %s", [a["quote"]])
    db.run(a["owner"], "update public.quotes set status = 'approved' where id = %s", [a["quote"]])


def open_quote(db, a, kind="charge", total=None, due=FUTURE):
    return str(db.one(a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], kind, "Cobrança", total, due, None]))


def open_manual(db, a, total=5000, title="Avulso", customer=None):
    return str(db.one(a["owner"], OPEN, [a["tenant"], a["unit"], "manual", None, "charge", title, total, FUTURE, customer]))


def pay(db, a, rec, amount, k=None, user=None, on=TODAY):
    return db.one(user or a["owner"], PAY, [a["tenant"], a["unit"], rec, amount, "pix", on, k or key(), None])


def row(db, rec):
    return db.admin("select status, paid_cents, total_cents from public.receivables where id = %s", [rec])[0]


def ledger(db, a):
    return db.admin("""select direction, amount_cents, source_type from public.ledger_entries
                       where tenant_id = %s and source_type like 'receivable_%%' order by created_at, id""", [a["tenant"]])


def test_open_from_approved_quote_takes_total_from_the_quote(db, a):
    db.fails("22023", a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Cobrança", None, FUTURE, None])
    approve(db, a)
    rec = open_quote(db, a)
    assert row(db, rec) == ("open", 0, 10000)
    # o orçamento não é cobrado acima do total
    db.fails("23514", a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Outra", 1, FUTURE, None])
    db.fails("23514", a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Outra", None, FUTURE, None])


def test_deposit_then_balance_never_exceeds_the_quote(db, a):
    approve(db, a)
    dep = open_quote(db, a, "deposit", 3000)
    bal = open_quote(db, a, "charge")
    assert row(db, bal)[2] == 7000
    db.fails("23514", a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "deposit", "Outro sinal", 1, FUTURE, None])
    db.run(a["owner"], CANCEL, [a["tenant"], a["unit"], dep, "motivo de teste"])
    open_quote(db, a, "deposit", 10000 - 7000)  # cancelado libera o valor


def test_one_active_charge_and_one_deposit_per_quote(db, a):
    approve(db, a)
    open_quote(db, a, "deposit", 3000)
    open_quote(db, a, "charge", 2000)
    db.fails("23505", a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Outra", 1000, FUTURE, None])
    db.fails("23505", a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "deposit", "Outro", 1000, FUTURE, None])


def test_partial_payments_close_the_receivable_and_write_the_ledger(db, a):
    rec = open_manual(db, a, 5000)
    assert pay(db, a, rec, 2000)["status"] == "partial"
    assert row(db, rec) == ("partial", 2000, 5000)
    db.fails("23514", a["owner"], PAY, [a["tenant"], a["unit"], rec, 3001, "pix", TODAY, key(), None])
    assert pay(db, a, rec, 3000)["status"] == "paid"
    db.fails("23514", a["owner"], PAY, [a["tenant"], a["unit"], rec, 1, "pix", TODAY, key(), None])
    assert ledger(db, a) == [("in", 2000, "receivable_payment"), ("in", 3000, "receivable_payment")]


def test_payment_is_idempotent_and_key_cannot_be_reused_for_another_amount(db, a):
    rec = open_manual(db, a, 5000)
    k = key()
    first = pay(db, a, rec, 1000, k)
    again = pay(db, a, rec, 1000, k)
    assert again["replayed"] is True and again["payment"] == first["payment"]
    assert row(db, rec)[1] == 1000
    db.fails("22023", a["owner"], PAY, [a["tenant"], a["unit"], rec, 2000, "pix", TODAY, k, None])


def test_reversal_mirrors_restores_balance_and_applies_once(db, a):
    rec = open_manual(db, a, 5000)
    p = pay(db, a, rec, 5000)["payment"]
    k = key()
    r = db.one(a["owner"], REV, [a["tenant"], a["unit"], p, k, "erro"])
    assert r["status"] == "open" and r["paid_cents"] == 0
    assert db.one(a["owner"], REV, [a["tenant"], a["unit"], p, k, "erro"])["replayed"] is True
    db.fails("23514", a["owner"], REV, [a["tenant"], a["unit"], p, key(), None])
    assert ledger(db, a) == [("in", 5000, "receivable_payment"), ("out", 5000, "receivable_reversal")]
    assert pay(db, a, rec, 5000)["status"] == "paid"  # pode receber de novo


def test_ledger_reserved_sources_and_direct_reversal_are_refused(db, a):
    rec = open_manual(db, a, 5000)
    p = pay(db, a, rec, 1000)["payment"]
    ins = """insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents, source_type, source_id,
             reverses_id) values (%s, %s, %s, %s, %s, 'x', %s)"""
    db.fails("23514", a["owner"], ins, [a["tenant"], a["unit"], "in", 1, "receivable_payment", None])
    db.fails("23514", a["owner"], ins, [a["tenant"], a["unit"], "out", 1, "receivable_reversal", None])
    # estornar a baixa direto no ledger deixaria o saldo do recebível errado
    db.fails("23514", a["owner"], ins, [a["tenant"], a["unit"], "out", 1000, "test", p])


def test_cancel_only_without_payments(db, a):
    rec = open_manual(db, a, 5000)
    p = pay(db, a, rec, 100)["payment"]
    db.fails("23514", a["owner"], CANCEL, [a["tenant"], a["unit"], rec, "motivo de teste"])
    db.one(a["owner"], REV, [a["tenant"], a["unit"], p, key(), None])
    db.run(a["owner"], CANCEL, [a["tenant"], a["unit"], rec, "motivo de teste"])
    assert row(db, rec)[0] == "cancelled"
    db.fails("23514", a["owner"], PAY, [a["tenant"], a["unit"], rec, 1, "pix", TODAY, key(), None])


def test_old_receipt_path_and_receivable_do_not_double_count(db, a):
    approve(db, a)
    rec = open_quote(db, a)
    wo = db.one(a["owner"], "insert into public.work_orders (tenant_id, unit_id, customer_id, quote_id) values (%s,%s,%s,%s) returning id",
                [a["tenant"], a["unit"], a["customer"], a["quote"]])
    for s in ("in_progress", "done"):
        db.run(a["owner"], "update public.work_orders set status = %s where id = %s", [s, wo])
    old = """insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents, source_type, source_id)
             values (%s, %s, 'in', 10000, 'work_order', %s)"""
    db.fails("23514", a["owner"], old, [a["tenant"], a["unit"], str(wo)])
    db.run(a["owner"], CANCEL, [a["tenant"], a["unit"], rec, "motivo de teste"])
    db.run(a["owner"], old, [a["tenant"], a["unit"], str(wo)])
    db.fails("23514", a["owner"], OPEN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Cobrança", None, FUTURE, None])


def test_validation(db, a):
    bad = [("manual", a["quote"], "charge", "Avulso", 5, FUTURE), ("manual", None, "charge", "x", 5, FUTURE),
           ("manual", None, "charge", "Avulso", 0, FUTURE), ("manual", None, "charge", "Avulso", 5, TODAY - datetime.timedelta(days=400)),
           ("manual", None, "charge", "Avulso", 5, None), ("manual", None, "weird", "Avulso", 5, FUTURE),
           ("work_order", None, "charge", "Avulso", 5, FUTURE)]
    for st, src, kind, title, total, due in bad:
        db.fails("22023", a["owner"], OPEN, [a["tenant"], a["unit"], st, src, kind, title, total, due, None])
    rec = open_manual(db, a, 5000)
    for args in [(0, "pix", TODAY, key()), (1, "x", TODAY, key()), (1, "pix", TODAY + datetime.timedelta(days=2), key()),
                 (1, "pix", TODAY, "curta")]:
        db.fails("22023", a["owner"], PAY, [a["tenant"], a["unit"], rec, *args, None])
    db.fails("22023", a["owner"], OPEN, [a["tenant"], a["unit"], "manual", None, "charge", "Avulso", 5, FUTURE, str(uuid.uuid4())])


def test_permissions_module_and_isolation(db, a, b):
    rec = open_manual(db, a, 5000)
    reader, _, _ = db.member(a["tenant"], a["owner"], 181, ["finance.read"])
    writer, _, _ = db.member(a["tenant"], a["owner"], 182, ["finance.read", "finance.write"])
    db.fails("42501", reader, PAY, [a["tenant"], a["unit"], rec, 1, "pix", TODAY, key(), None])
    db.fails("42501", reader, OPEN, [a["tenant"], a["unit"], "manual", None, "charge", "Avulso", 5, FUTURE, None])
    db.fails("42501", reader, CANCEL, [a["tenant"], a["unit"], rec, "motivo de teste"])
    p = pay(db, a, rec, 100, user=writer)["payment"]
    db.fails("42501", writer, REV, [a["tenant"], a["unit"], p, key(), None])
    assert db.one(reader, "select public.receivables_overview(%s, %s)", [a["tenant"], a["unit"]])["summary"]["to_receive_cents"] == 4900
    stranger, _, _ = db.member(a["tenant"], a["owner"], 183, ["customers.read"])
    db.fails("42501", stranger, "select public.receivables_overview(%s, %s)", [a["tenant"], a["unit"]])
    db.fails("42501", b["owner"], "select public.receivables_overview(%s, %s)", [a["tenant"], a["unit"]])
    db.fails("42501", b["owner"], PAY, [a["tenant"], a["unit"], rec, 1, "pix", TODAY, key(), None])
    db.fails("42501", a["owner"], "select * from public.receivables")
    db.fails("42501", a["owner"], "select * from public.receivable_payments")
    # outra unidade da mesma empresa não alcança o recebível
    db.fails("22023", a["owner"], PAY, [a["tenant"], a["unit2"], rec, 1, "pix", TODAY, key(), None])


def test_finance_module_off_blocks_everything(db, a):
    rec = open_manual(db, a, 5000)
    db.run(a["owner"], "select public.set_tenant_module(%s, 'finance', false)", [a["tenant"]])
    db.fails("42501", a["owner"], OPEN, [a["tenant"], a["unit"], "manual", None, "charge", "Avulso", 5, FUTURE, None])
    db.fails("42501", a["owner"], PAY, [a["tenant"], a["unit"], rec, 1, "pix", TODAY, key(), None])
    db.fails("42501", a["owner"], "select public.receivables_overview(%s, %s)", [a["tenant"], a["unit"]])
    db.fails("42501", a["owner"], "select public.receivable_payments_list(%s, %s, %s)", [a["tenant"], a["unit"], rec])


def test_overview_derives_overdue_and_filters(db, a):
    past = TODAY - datetime.timedelta(days=3)
    late = str(db.one(a["owner"], OPEN, [a["tenant"], a["unit"], "manual", None, "charge", "Atrasado", 700, past, None]))
    open_manual(db, a, 300, "Em dia")
    ov = db.one(a["owner"], "select public.receivables_overview(%s, %s, 'overdue')", [a["tenant"], a["unit"]])
    assert [i["id"] for i in ov["items"]] == [late] and ov["items"][0]["overdue"] is True
    assert ov["summary"] == {"to_receive_cents": 1000, "overdue_cents": 700, "received_cents": 0}
    db.fails("22023", a["owner"], "select public.receivables_overview(%s, %s, 'x')", [a["tenant"], a["unit"]])
    pay(db, a, late, 700)
    ov = db.one(a["owner"], "select public.receivables_overview(%s, %s, 'overdue')", [a["tenant"], a["unit"]])
    assert ov["items"] == []
    lst = db.one(a["owner"], "select public.receivable_payments_list(%s, %s, %s)", [a["tenant"], a["unit"], late])
    assert [x["amount_cents"] for x in lst] == [700]


def test_records_are_append_only_and_cannot_be_forged(db, a):
    rec = open_manual(db, a, 5000)
    p = pay(db, a, rec, 100)["payment"]
    db.admin_fails("23514", "update public.receivable_payments set note = 'x' where id = %s", [p])
    db.admin_fails("23514", "update public.receivables set status = 'paid' where id = %s", [rec])


def test_concurrent_payments_never_overpay(db, a):
    rec = open_manual(db, a, 1000)
    out = []

    def work(barrier):
        try:
            with db.session(a["owner"]) as conn:
                barrier.wait()
                conn.execute(PAY, [a["tenant"], a["unit"], rec, 300, "pix", TODAY, key(), None])
            out.append("ok")
        except psycopg.Error as err:
            out.append(err.sqlstate)

    barrier = threading.Barrier(8, timeout=60)
    threads = [threading.Thread(target=work, args=(barrier,)) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(out) == ["23514"] * 5 + ["ok"] * 3, out
    assert row(db, rec) == ("partial", 900, 1000)
    assert sum(r[1] for r in ledger(db, a)) == 900


def test_concurrent_same_key_applies_once(db, a):
    rec = open_manual(db, a, 1000)
    k = key()
    out = []

    def work(barrier):
        with db.session(a["owner"]) as conn:
            barrier.wait()
            out.append(conn.execute(PAY, [a["tenant"], a["unit"], rec, 100, "pix", TODAY, k, None]).fetchone()[0]["replayed"])

    barrier = threading.Barrier(6, timeout=60)
    threads = [threading.Thread(target=work, args=(barrier,)) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(out) == [False] + [True] * 5
    assert row(db, rec)[1] == 100


def test_concurrent_reversals_apply_once(db, a):
    rec = open_manual(db, a, 1000)
    p = pay(db, a, rec, 1000)["payment"]
    out = []

    def work(barrier, k):
        try:
            with db.session(a["owner"]) as conn:
                barrier.wait()
                conn.execute(REV, [a["tenant"], a["unit"], p, k, None])
            out.append("ok")
        except psycopg.Error as err:
            out.append(err.sqlstate)

    barrier = threading.Barrier(6, timeout=60)
    threads = [threading.Thread(target=work, args=(barrier, key())) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(out) == ["23514"] * 5 + ["ok"], out
    assert row(db, rec) == ("open", 0, 1000)


def test_company_copy_includes_receivables(db, a):
    sections = {r[0] for r in db.admin("select section from app.export_sections()")}
    assert {"receivables", "receivable_payments"} <= sections
    omit = db.admin("select omit from app.export_sections() where section = 'receivable_payments'")[0][0]
    assert omit == ["idempotency_key"]
