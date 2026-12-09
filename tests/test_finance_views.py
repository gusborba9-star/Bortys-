"""A4: financeiro na ficha do cliente e relatório de caixa (somente leitura, com permissão e isolamento)."""
import datetime

from test_payments_a2 import confirmed, key
from test_receivables import TODAY, open_manual, pay

CUSTOMER_FINANCE = "select public.customer_finance(%s, %s, %s)"
CASH = "select public.cash_report(%s, %s, %s, %s)"


def test_customer_finance_sums_only_that_customer_and_is_permissioned(db, a, b):
    mine = open_manual(db, a, 5000, "Do cliente", a["customer"])
    open_manual(db, a, 3000, "De ninguém")
    pay(db, a, mine, 2000)
    view = db.one(a["owner"], CUSTOMER_FINANCE, [a["tenant"], a["unit"], a["customer"]])
    assert [i["title"] for i in view["items"]] == ["Do cliente"]
    s = view["summary"]
    assert (s["to_receive_cents"], s["paid_cents"], s["overdue_cents"]) == (3000, 2000, 0)
    assert s["last_payment_on"] == str(TODAY)
    # sem leitura do financeiro, de outra empresa ou de cliente que não é da empresa: nada
    nofin, _, _ = db.member(a["tenant"], a["owner"], 311, ["customers.read"])
    db.fails("42501", nofin, CUSTOMER_FINANCE, [a["tenant"], a["unit"], a["customer"]])
    db.fails("42501", b["owner"], CUSTOMER_FINANCE, [a["tenant"], a["unit"], a["customer"]])
    db.fails("22023", a["owner"], CUSTOMER_FINANCE, [a["tenant"], a["unit"], b["customer"]])
    reader, _, _ = db.member(a["tenant"], a["owner"], 312, ["finance.read"])
    assert db.one(reader, CUSTOMER_FINANCE, [a["tenant"], a["unit"], a["customer"]])["summary"]["paid_cents"] == 2000


def test_customer_finance_carries_attempts_and_documents(db, a):
    rec = open_manual(db, a, 4000, "Com cobrança", a["customer"])
    acc = str(db.one(a["owner"], "select public.register_provider_account(%s,%s,%s,%s,%s,%s,%s)",
                     [a["tenant"], a["unit"], "simulador", "payments", "simulator", "cofre/simulador", "a" * 16]))
    db.one(a["owner"], "select public.create_payment_attempt(%s,%s,%s,%s,%s,%s,%s,%s)",
           [a["tenant"], a["unit"], rec, acc, "pix", key(), None, None])
    facc = str(db.one(a["owner"], "select public.register_provider_account(%s,%s,%s,%s,%s,%s,%s)",
                      [a["tenant"], a["unit"], "fiscal_sim", "fiscal", "simulator", "cofre/simulador", "a" * 16]))
    db.one(a["owner"], "select public.request_fiscal_document(%s,%s,%s,%s,%s,%s)",
           [a["tenant"], a["unit"], rec, facc, "nfse", key()])
    view = db.one(a["owner"], CUSTOMER_FINANCE, [a["tenant"], a["unit"], a["customer"]])
    assert [x["method"] for x in view["attempts"]] == ["pix"] and [x["kind"] for x in view["documents"]] == ["nfse"]
    assert "idempotency_key" not in view["attempts"][0] and "access_key" not in view["documents"][0]


def test_cash_report_totals_methods_fees_and_forecast(db, a, b):
    confirmed(db, a, 5000, fee=120)
    rec = open_manual(db, a, 1000, "Futuro")
    r = db.one(a["owner"], CASH, [a["tenant"], a["unit"], None, None])
    assert r["received_cents"] == 5000 and r["reversed_cents"] == 0 and r["fees_cents"] == 120
    assert [m["method"] for m in r["by_method"]] == ["pix"] and r["by_day"][0]["received_cents"] == 5000
    assert sum(w["cents"] for w in r["forecast"]) == 1000 and rec
    # outra empresa não vê esses números; período inválido e sem permissão são recusados
    assert db.one(b["owner"], CASH, [b["tenant"], b["unit"], None, None])["received_cents"] == 0
    db.fails("42501", b["owner"], CASH, [a["tenant"], a["unit"], None, None])
    day = datetime.date.today()
    db.fails("22023", a["owner"], CASH, [a["tenant"], a["unit"], day, day - datetime.timedelta(days=1)])
    db.fails("22023", a["owner"], CASH, [a["tenant"], a["unit"], day - datetime.timedelta(days=400), day])
    nofin, _, _ = db.member(a["tenant"], a["owner"], 313, ["customers.read"])
    db.fails("42501", nofin, CASH, [a["tenant"], a["unit"], None, None])
