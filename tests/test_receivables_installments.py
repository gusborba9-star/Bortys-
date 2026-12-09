"""Contas a receber, consolidação A1b: parcelas, histórico, reagendamento, cancelamento, relatório e conferência."""
import datetime

import psycopg
import pytest

from test_forced_closure import CANCEL as CANCEL_QUOTE
from test_organization_limits import FORCE, RESUME
from test_receivables import CANCEL, FUTURE, OPEN, PAY, REV, TODAY, approve, key, open_manual, pay, row

PLAN = "select public.open_receivable_plan(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
CANCEL_PLAN = "select public.cancel_receivable_plan(%s, %s, %s, %s)"
RESCHEDULE = "select public.reschedule_receivable(%s, %s, %s, %s, %s)"
HISTORY = "select public.receivable_history(%s, %s, %s)"
REPORT = "select public.receivables_report(%s, %s, %s, %s)"
INTEGRITY = "select public.receivables_integrity(%s, %s)"


def d(n):
    return TODAY + datetime.timedelta(days=n)


def plan(db, a, dues, amounts=None, total=None, kind="charge", who=None):
    return db.one(who or a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], kind, "Parcelado", total, dues, amounts, None])


def test_plan_splits_evenly_with_remainder_in_the_last_installment(db, a):
    approve(db, a)
    ids = plan(db, a, [d(10), d(40), d(70)], total=10000)
    assert len(ids) == 3
    rows = db.admin("""select installment_no, installments, total_cents, due_on from public.receivables
                       where id = any(%s::uuid[]) order by installment_no""", [ids])
    assert [r[2] for r in rows] == [3333, 3333, 3334]
    assert [r[0] for r in rows] == [1, 2, 3] and {r[1] for r in rows} == {3}
    assert [r[3] for r in rows] == [d(10), d(40), d(70)]


def test_plan_with_explicit_amounts_and_validation(db, a):
    approve(db, a)
    db.fails("22023", a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Parc", None, [d(1), d(2)], [1000], None])
    db.fails("22023", a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Parc", None, [], None, None])
    db.fails("22023", a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Parc", None, [d(1)] * 61, None, None])
    db.fails("22023", a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Parc", None, [d(1), d(2)], [5000, 0], None])
    db.fails("22023", a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Parc", 9000, [d(1), d(2)], [5000, 5000], None])
    db.fails("22023", a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Parc", None, [d(5000)], None, None])
    db.fails("23514", a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Parc", None, [d(1), d(2)], [9000, 2000], None])
    ids = plan(db, a, [d(1), d(2)], [7000, 3000])
    assert sorted(r[0] for r in db.admin("select total_cents from public.receivables where id = any(%s::uuid[])", [ids])) == [3000, 7000]


def test_second_plan_for_the_same_source_and_kind_is_refused(db, a):
    approve(db, a)
    plan(db, a, [d(10), d(20)], total=6000)
    db.fails("23505", a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Outro", 1000, [d(5)], None, None])
    # o sinal é outro tipo e cabe no que sobra
    plan(db, a, [d(3)], total=4000, kind="deposit")
    db.fails("23514", a["owner"], PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "deposit", "Excesso", 1, [d(5)], None, None])


def test_installments_are_independent_for_payment_and_status(db, a):
    approve(db, a)
    ids = plan(db, a, [d(-5), d(30)], total=10000)
    first, second = ids
    pay(db, a, str(first), 2000)
    assert row(db, str(first)) == ("partial", 2000, 5000)
    assert row(db, str(second)) == ("open", 0, 5000)
    pay(db, a, str(first), 3000)
    assert row(db, str(first)) == ("paid", 5000, 5000)
    db.fails("23514", a["owner"], PAY, [a["tenant"], a["unit"], str(first), 1, "pix", TODAY, key(), None])


def test_history_records_every_change_in_order(db, a):
    approve(db, a)
    rec = str(plan(db, a, [d(10)], total=10000)[0])
    p = pay(db, a, rec, 4000)["payment"]
    db.run(a["owner"], RESCHEDULE, [a["tenant"], a["unit"], rec, d(20), "cliente pediu"])
    db.run(a["owner"], REV, [a["tenant"], a["unit"], p, key(), "engano"])
    db.run(a["owner"], CANCEL, [a["tenant"], a["unit"], rec, "desistiu"])
    kinds = [e["kind"] for e in db.one(a["owner"], HISTORY, [a["tenant"], a["unit"], rec])]
    assert kinds == ["opened", "paid", "rescheduled", "payment_reversed", "cancelled"]
    ev = db.one(a["owner"], HISTORY, [a["tenant"], a["unit"], rec])
    assert ev[2]["due_before"] == str(d(10)) and ev[2]["due_after"] == str(d(20)) and ev[2]["reason"] == "cliente pediu"
    # idempotência não duplica o histórico
    k = key()
    rec2 = open_manual(db, a)
    pay(db, a, rec2, 1000, k)
    pay(db, a, rec2, 1000, k)
    assert len(db.one(a["owner"], HISTORY, [a["tenant"], a["unit"], rec2])) == 2


def test_history_is_append_only(db, a):
    rec = open_manual(db, a)
    db.admin_fails("23514", "update public.receivable_events set reason = 'x' where receivable_id = %s", [rec])
    db.fails("42501", a["owner"], "delete from public.receivable_events where receivable_id = %s", [rec])
    db.fails("42501", a["owner"], "select * from public.receivable_events", [])


def test_reschedule_rules(db, a):
    rec = open_manual(db, a)
    db.fails("22023", a["owner"], RESCHEDULE, [a["tenant"], a["unit"], rec, d(5), ""])
    db.fails("22023", a["owner"], RESCHEDULE, [a["tenant"], a["unit"], rec, d(9000), "motivo"])
    db.run(a["owner"], RESCHEDULE, [a["tenant"], a["unit"], rec, d(5), "novo prazo"])
    assert db.admin("select due_on from public.receivables where id = %s", [rec])[0][0] == d(5)
    # mesma data não gera evento
    db.run(a["owner"], RESCHEDULE, [a["tenant"], a["unit"], rec, d(5), "novo prazo"])
    assert len(db.one(a["owner"], HISTORY, [a["tenant"], a["unit"], rec])) == 2
    pay(db, a, rec, 5000)
    db.fails("23514", a["owner"], RESCHEDULE, [a["tenant"], a["unit"], rec, d(8), "tarde"])


def test_cancel_requires_a_reason_and_refuses_when_paid(db, a):
    rec = open_manual(db, a)
    db.fails("22023", a["owner"], CANCEL, [a["tenant"], a["unit"], rec, " "])
    pay(db, a, rec, 1000)
    db.fails("23514", a["owner"], CANCEL, [a["tenant"], a["unit"], rec, "motivo"])
    assert row(db, rec)[0] == "partial"


def test_cancel_plan_is_all_or_nothing(db, a):
    approve(db, a)
    ids = plan(db, a, [d(10), d(20), d(30)], total=9000)
    pid = db.admin("select plan_id from public.receivables where id = %s", [str(ids[0])])[0][0]
    pay(db, a, str(ids[1]), 1000)
    db.fails("23514", a["owner"], CANCEL_PLAN, [a["tenant"], a["unit"], pid, "desistiu"])
    assert {r[0] for r in db.admin("select status from public.receivables where plan_id = %s", [pid])} == {"open", "partial"}
    p = db.admin("select id from public.receivable_payments where receivable_id = %s", [str(ids[1])])[0][0]
    db.run(a["owner"], REV, [a["tenant"], a["unit"], str(p), key(), None])
    assert db.one(a["owner"], CANCEL_PLAN, [a["tenant"], a["unit"], pid, "desistiu"]) == 3
    assert {r[0] for r in db.admin("select status from public.receivables where plan_id = %s", [pid])} == {"cancelled"}
    # o valor volta a ficar livre para novo plano
    plan(db, a, [d(7)], total=9000)


def test_cancelled_receivable_is_final(db, a):
    rec = open_manual(db, a)
    db.run(a["owner"], CANCEL, [a["tenant"], a["unit"], rec, "motivo"])
    db.admin_fails("23514", "update public.receivables set status = 'open', cancelled_at = null, cancel_reason = null where id = %s", [rec])
    db.fails("23514", a["owner"], PAY, [a["tenant"], a["unit"], rec, 1, "pix", TODAY, key(), None])
    db.fails("23514", a["owner"], RESCHEDULE, [a["tenant"], a["unit"], rec, d(3), "motivo"])


def test_cancelled_needs_a_reason_in_the_table_itself(db, a):
    rec = open_manual(db, a)
    db.admin_fails("23514", "update public.receivables set status = 'cancelled', cancelled_at = now() where id = %s", [rec])
    db.admin_fails("23514", "update public.receivables set status = 'cancelled', cancelled_at = now(), cancel_reason = 'x' where id = %s", [rec])
    db.admin_fails("23514", "update public.receivables set cancel_reason = 'motivo solto' where id = %s", [rec])


def test_receivable_keeps_what_it_was_opened_with(db, a):
    rec = open_manual(db, a)
    for col, val in (("total_cents", 1), ("title", "'outro'"), ("installment_no", 2), ("kind", "'deposit'")):
        db.admin_fails("23514", f"update public.receivables set {col} = {val} where id = %s", [rec])


def test_quote_cancellation_takes_unpaid_receivables_along(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    approve(db, a)
    ids = plan(db, a, [d(10), d(20)], total=10000)
    db.platform(FORCE, [t, unit])
    db.run(owner, RESUME, [t, unit])
    db.run(owner, CANCEL_QUOTE, [t, unit, a["quote"]])
    assert {r[0] for r in db.admin("select status from public.receivables where id = any(%s::uuid[])", [ids])} == {"cancelled"}
    assert [e["kind"] for e in db.one(owner, HISTORY, [t, unit, str(ids[1])])] == ["opened", "cancelled"]


def test_quote_cancellation_is_refused_while_a_receivable_holds_money(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    approve(db, a)
    ids = plan(db, a, [d(10), d(20)], total=10000)
    pay(db, a, str(ids[0]), 100)
    db.platform(FORCE, [t, unit])
    db.run(owner, RESUME, [t, unit])
    db.fails("23514", owner, CANCEL_QUOTE, [t, unit, a["quote"]])
    assert db.admin("select status from public.quotes where id = %s", [a["quote"]])[0][0] == "approved"
    assert row(db, str(ids[0]))[0] == "partial"


def test_report_aging_delinquency_and_net_received(db, a):
    approve(db, a)
    ids = plan(db, a, [d(-100), d(-45), d(-10), d(5)], amounts=[1000, 2000, 3000, 4000])
    manual = open_manual(db, a, 2500)
    today_row = db.one(a["owner"], PLAN, [a["tenant"], a["unit"], "manual", None, "charge", "Vence hoje", 700, [d(0)], None, None])[0]
    pay(db, a, str(ids[0]), 400)
    p = pay(db, a, manual, 500)["payment"]
    db.run(a["owner"], REV, [a["tenant"], a["unit"], p, key(), None])
    r = db.one(a["owner"], REPORT, [a["tenant"], a["unit"], d(-1), d(0)])
    assert r["aging"] == {"current": 4000 + 2500 + 700, "d1_30": 3000, "d31_60": 2000, "d61_90": 0, "d90_plus": 600}
    assert r["open_cents"] == 12800 and r["overdue_cents"] == 5600 and r["overdue_bps"] == 5600 * 10000 // 12800
    assert r["received_cents"] == 400 and r["received_by_method"] == {"pix": 400}
    assert r["due_in_period_cents"] == 700 and str(today_row)
    db.fails("22023", a["owner"], REPORT, [a["tenant"], a["unit"], d(0), d(-3)])
    # o avulso sem cliente não entra no ranking; as parcelas do orçamento entram pelo cliente dele
    assert r["top_overdue"] == [{"customer_id": a["customer"], "cents": 5600, "installments": 3}]


def test_overdue_ranking_ignores_cancelled_and_paid_installments(db, a):
    approve(db, a)
    first, second, third = plan(db, a, [d(-5), d(-4), d(-3)], [4000, 3000, 3000])
    db.run(a["owner"], CANCEL, [a["tenant"], a["unit"], str(second), "desistiu desta parcela"])
    pay(db, a, str(third), 3000)
    r = db.one(a["owner"], REPORT, [a["tenant"], a["unit"], None, None])
    assert r["top_overdue"] == [{"customer_id": a["customer"], "cents": 4000, "installments": 1}]
    assert r["overdue_cents"] == 4000 and r["open_cents"] == 4000


def test_aging_bucket_boundaries(db, a):
    # cada limite cai numa faixa só: 0 (vence hoje) a vencer; 30 e 31, 60 e 61, 90 e 91 dias de atraso
    days = [0, 30, 31, 60, 61, 90, 91]
    amounts = [1, 10, 100, 1000, 10000, 100000, 1000000]
    db.one(a["owner"], PLAN, [a["tenant"], a["unit"], "manual", None, "charge", "Limites", None, [d(-n) for n in days], amounts, None])
    aging = db.one(a["owner"], REPORT, [a["tenant"], a["unit"], None, None])["aging"]
    assert aging == {"current": 1, "d1_30": 10, "d31_60": 100 + 1000, "d61_90": 10000 + 100000, "d90_plus": 1000000}


def test_report_and_history_need_finance_read_and_the_right_unit(db, a):
    rec = open_manual(db, a)
    outsider, _, _ = db.member(a["tenant"], a["owner"], 191, ["customers.read"])
    db.fails("42501", outsider, REPORT, [a["tenant"], a["unit"], None, None])
    db.fails("42501", outsider, HISTORY, [a["tenant"], a["unit"], rec])
    db.fails("42501", outsider, INTEGRITY, [a["tenant"], a["unit"]])
    db.fails("42501", outsider, CANCEL_PLAN, [a["tenant"], a["unit"], rec, "motivo"])
    assert db.one(a["owner"], HISTORY, [a["tenant"], a["unit"], str(uuid_zero())]) == []


def test_history_of_another_unit_is_not_readable_through_this_one(db, a):
    rec = open_manual(db, a)
    assert len(db.one(a["owner"], HISTORY, [a["tenant"], a["unit"], rec])) == 1
    # a mesma conta, outra unidade: o recebível não aparece
    assert db.one(a["owner"], HISTORY, [a["tenant"], a["unit2"], rec]) == []


def test_plan_and_cancel_need_finance_write(db, a):
    approve(db, a)
    reader, _, _ = db.member(a["tenant"], a["owner"], 192, ["finance.read"])
    db.fails("42501", reader, PLAN, [a["tenant"], a["unit"], "manual", None, "charge", "Plano", 3000, [d(3), d(9)], None, None])
    db.fails("42501", reader, PLAN, [a["tenant"], a["unit"], "quote", a["quote"], "charge", "Plano", None, [d(3)], None, None])
    db.fails("42501", reader, RESCHEDULE, [a["tenant"], a["unit"], open_manual(db, a), d(4), "motivo"])


def uuid_zero():
    import uuid
    return uuid.UUID(int=0)


def test_integrity_check_is_clean_and_detects_drift(db, a):
    rec = open_manual(db, a)
    p = pay(db, a, rec, 1500)["payment"]
    db.run(a["owner"], REV, [a["tenant"], a["unit"], p, key(), None])
    pay(db, a, rec, 700)
    out = db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])
    assert out["inconsistent"] == [] and out["checked"] >= 1
    # o lançamento do ledger também é conferido: valor diferente da baixa aparece como divergência
    db.admin("alter table public.ledger_entries disable trigger user")
    db.admin("update public.ledger_entries set amount_cents = amount_cents + 1 where id = (select ledger_entry_id from public.receivable_payments where receivable_id = %s and kind = 'payment' limit 1)", [rec])
    db.admin("alter table public.ledger_entries enable trigger user")
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == [rec]
    db.admin("alter table public.ledger_entries disable trigger user")
    db.admin("update public.ledger_entries set amount_cents = amount_cents - 1 where id = (select ledger_entry_id from public.receivable_payments where receivable_id = %s and kind = 'payment' limit 1)", [rec])
    db.admin("alter table public.ledger_entries enable trigger user")
    db.admin("alter table public.receivables disable trigger a_immutable")
    db.admin("update public.receivables set paid_cents = paid_cents + 1, total_cents = total_cents + 1 where id = %s", [rec])
    db.admin("alter table public.receivables enable trigger a_immutable")
    assert db.one(a["owner"], INTEGRITY, [a["tenant"], a["unit"]])["inconsistent"] == [rec]


def test_external_payment_structure_is_ready_but_unreachable_by_manual_flow(db, a):
    rec = open_manual(db, a)
    p = pay(db, a, rec, 1000)["payment"]
    row_ = db.admin("select origin, fee_cents, payment_reference_id from public.receivable_payments where id = %s", [p])[0]
    assert row_ == ("manual", 0, None)
    # externa exige a referência; manual não pode ter taxa; a taxa nunca passa do valor
    db.admin("alter table public.receivable_payments disable trigger a_append_only")
    db.admin_fails("23514", "update public.receivable_payments set origin = 'external' where id = %s", [p])
    db.admin_fails("23514", "update public.receivable_payments set fee_cents = 10 where id = %s", [p])
    # a referência precisa existir na mesma empresa
    db.admin_fails("23503", "update public.receivable_payments set origin = 'external', payment_reference_id = %s where id = %s",
                   [str(uuid_zero()), p])
    db.admin("alter table public.receivable_payments enable trigger a_append_only")
    # a baixa externa não se estorna pelo fluxo manual
    ref = db.admin("""insert into public.payment_references (tenant_id, unit_id, legal_entity_id, ledger_entry_id, provider, external_id, status)
                      select tenant_id, unit_id, legal_entity_id, id, 'teste', 'ext-1', 'pending' from public.ledger_entries
                      where id = %s returning id""", [p])[0][0]
    db.admin("alter table public.receivable_payments disable trigger a_append_only")
    db.admin_fails("23514", "update public.receivable_payments set origin = 'external', payment_reference_id = %s, fee_cents = 1001 where id = %s", [ref, p])
    db.admin("update public.receivable_payments set origin = 'external', payment_reference_id = %s, fee_cents = 50 where id = %s", [ref, p])
    db.admin("alter table public.receivable_payments enable trigger a_append_only")
    db.fails("23514", a["owner"], REV, [a["tenant"], a["unit"], p, key(), None])
