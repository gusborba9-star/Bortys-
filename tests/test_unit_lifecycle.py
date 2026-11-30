"""Estados da unidade, retenção de vaga, prazo, pendências e encerramento forçado.

Cada teste cobre um critério de aceitação ou tenta contorná-lo.
"""
import json
import uuid
from pathlib import Path

import psycopg
import pytest

from conftest import NEW_UNIT, PLATFORM, SUPPORT, insert, uid
from test_organization_limits import CLOSE, FORCE, RELEASE, REOPEN, RESUME, SET_LIMITS, START, limits, race

COUNT = "select count(*) from public.{} where tenant_id = %s"
ROOT = Path(__file__).resolve().parents[1]


def state(db, unit):
    return db.admin("select state from public.units where id = %s", [unit])[0][0]


def close(db, a, unit):
    db.run(a["owner"], START, [a["tenant"], unit])
    db.run(a["owner"], CLOSE, [a["tenant"], unit])


def expire_retention(db, unit):
    db.admin("update public.units set retain_until = clock_timestamp() - interval '1 second' where id = %s", [unit])


def overdue(db, unit):
    db.admin("update public.units set closing_deadline = clock_timestamp() - interval '1 second' where id = %s",
             [unit])


def capacity(db, user, tenant, kind="unit", **kw):
    rows = db.run(user, "select * from public.account_capacity(%s)", [tenant], **kw)
    return {r[0]: r[1:] for r in rows}[kind]


def status(db, a, table, record, value, user=None):
    return db.run(user or a["owner"], f"update public.{table} set status = %s where id = %s", [value, record])


def ledger(db, a, **values):
    base = {"tenant_id": a["tenant"], "unit_id": a["unit"], "direction": "in", "amount_cents": 10000,
            "source_type": "t", "source_id": str(uuid.uuid4())}
    return insert(db, a["owner"], "ledger_entries", {**base, **values})


def approved_quote(db, a, unit=None, amount=7000):
    base = {"tenant_id": a["tenant"], "unit_id": unit or a["unit"]}
    quote = insert(db, a["owner"], "quotes", {**base, "customer_id": a["customer"]})
    insert(db, a["owner"], "quote_lines", {**base, "quote_id": quote, "description": "x", "quantity": 1,
                                           "unit_price_cents": amount})
    db.run(a["owner"], "update public.quotes set status = 'sent', valid_until = now() + interval '1 day' "
                       "where id = %s", [quote])
    status(db, a, "quotes", quote, "approved")
    return quote


def order(db, a, quote=None, steps=()):
    values = {"tenant_id": a["tenant"], "unit_id": a["unit"], "customer_id": a["customer"]}
    if quote:
        values["quote_id"] = quote
    record = insert(db, a["owner"], "work_orders", values)
    for step in steps:
        status(db, a, "work_orders", record, step)
    return record


# ───────────────────────── ocupação e retenção ─────────────────────────

def test_closing_unit_keeps_occupying_its_slot(db, a):
    t = a["tenant"]
    limits(db, t, units=2)
    db.run(a["owner"], START, [t, a["unit2"]])
    assert capacity(db, a["owner"], t) == (2, 2, 0, 0)
    db.fails("53400", a["owner"], NEW_UNIT, db.unit_args(t))


def test_retention_starts_at_the_effective_closure(db, a):
    t = a["tenant"]
    db.run(a["owner"], START, [t, a["unit2"]])
    # pedido de encerramento antigo: não adianta a contagem
    db.admin("""update public.units set closing_started_at = now() - interval '90 days'
                where id = %s""", [a["unit2"]])
    assert db.admin("select retain_until from public.units where id = %s", [a["unit2"]])[0][0] is None
    db.run(a["owner"], CLOSE, [t, a["unit2"]])
    days = db.admin("""select retain_until - closed_at, closed_at > now() - interval '1 minute'
                       from public.units where id = %s""", [a["unit2"]])[0]
    assert (days[0].days, days[0].seconds, days[1]) == (30, 0, True)


def test_retained_slot_cannot_be_used_by_a_substitute_until_it_expires(db, a):
    t = a["tenant"]
    limits(db, t, units=2)
    close(db, a, a["unit2"])
    assert capacity(db, a["owner"], t) == (2, 1, 1, 0)
    args = db.unit_args(t, "substituta")
    db.fails("53400", a["owner"], NEW_UNIT, args)
    db.admin("""update public.units set retain_until = clock_timestamp() + interval '1 minute'
                where id = %s""", [a["unit2"]])
    db.fails("53400", a["owner"], NEW_UNIT, args)
    expire_retention(db, a["unit2"])
    assert capacity(db, a["owner"], t) == (2, 1, 0, 1)
    db.run(a["owner"], NEW_UNIT, args)


def test_reopening_within_retention_uses_the_same_slot_and_keeps_identity(db, a):
    t = a["tenant"]
    limits(db, t, units=2)
    before = db.admin("select id, name, tax_id, created_at from public.units where id = %s", [a["unit2"]])
    history = db.admin(COUNT.format("ledger_entries"), [t])
    close(db, a, a["unit2"])
    db.run(a["owner"], REOPEN, [t, a["unit2"]])
    assert db.admin("select id, name, tax_id, created_at from public.units where id = %s", [a["unit2"]]) == before
    assert db.admin(COUNT.format("ledger_entries"), [t]) == history
    assert capacity(db, a["owner"], t) == (2, 2, 0, 0)
    assert db.admin("""select closed_at, retain_until, closing_deadline from public.units
                       where id = %s""", [a["unit2"]]) == [(None, None, None)]
    # o encerramento anterior continua registrado
    assert db.admin("select count(*) from public.unit_closures where unit_id = %s", [a["unit2"]])[0][0] == 1


def test_reopening_after_the_slot_was_released_needs_free_capacity(db, a):
    t = a["tenant"]
    limits(db, t, units=2)
    close(db, a, a["unit2"])
    expire_retention(db, a["unit2"])
    other = db.new_unit(t, a["owner"], "no lugar")
    db.fails("53400", a["owner"], REOPEN, [t, a["unit2"]])
    close(db, a, other)
    db.fails("53400", a["owner"], REOPEN, [t, a["unit2"]])  # a vaga da outra está retida
    expire_retention(db, other)
    db.run(a["owner"], REOPEN, [t, a["unit2"]])


def test_closing_and_reopening_never_creates_an_extra_slot(db, a):
    t = a["tenant"]
    limits(db, t, units=2)
    for _ in range(3):
        close(db, a, a["unit2"])
        db.fails("53400", a["owner"], NEW_UNIT, db.unit_args(t))
        db.run(a["owner"], REOPEN, [t, a["unit2"]])
    assert db.admin("select count(*) from public.units where tenant_id = %s", [t])[0][0] == 2


def test_reduction_ignores_retained_slots_but_they_cannot_rotate(db, a):
    """Vagas retidas não impedem reduzir; depois disso, reabrir exige caber ativas + retidas."""
    t, owner = a["tenant"], a["owner"]
    units = [a["unit2"]] + [db.new_unit(t, owner, f"loja {n}") for n in range(3)]  # 5 unidades
    for unit in units[1:]:
        close(db, a, unit)                                                       # 2 operando, 3 retidas
    limits(db, t, units=2)
    assert capacity(db, owner, t) == (2, 2, 3, 0)
    db.fails("53400", owner, NEW_UNIT, db.unit_args(t))
    for unit in units[1:]:
        db.fails("53400", owner, REOPEN, [t, unit])
    db.platform(FORCE, [t, a["unit"]])
    for unit in units[1:]:  # trocar qual loja opera também é recusado
        db.fails("53400", owner, REOPEN, [t, unit])
    for unit in units[1:]:
        expire_retention(db, unit)
    db.platform(RELEASE, [t, a["unit"]])   # foi encerramento forçado
    db.run(owner, REOPEN, [t, a["unit"]])  # a própria vaga retida, agora que cabe


def test_platform_releases_a_slot_taken_by_a_registration_mistake(db, a):
    t = a["tenant"]
    limits(db, t, units=2)
    release = "select public.platform_release_unit_slot(%s, %s, %s)"
    db.fails("22023", PLATFORM, release, [t, a["unit2"], "unidade ativa"], aal="aal2")
    close(db, a, a["unit2"])
    for user, aal in [(a["owner"], "aal2"), (SUPPORT, "aal2"), (PLATFORM, "aal1")]:
        db.fails("42501", user, release, [t, a["unit2"], "cadastro errado"], aal=aal)
    db.fails("22023", PLATFORM, release, [t, a["unit2"], "  "], aal="aal2")
    db.platform(release, [t, a["unit2"], "cadastrada em duplicidade"])
    db.new_unit(t, a["owner"], "correta")
    db.fails("22023", PLATFORM, release, [t, a["unit2"], "de novo"], aal="aal2")
    assert db.admin("""select reason, actor_user_id::text from public.audit_events
        where tenant_id = %s and action = 'release_slot'""", [t]) == [("cadastrada em duplicidade", PLATFORM)]


def test_state_and_dates_are_not_writable_by_the_customer(db, a):
    for sql in ["update public.units set state = 'active'", "update public.units set retain_until = now()",
                "update public.units set closing_deadline = now() + interval '9 years'",
                "delete from public.unit_closures", "update public.unit_closures set forced = false",
                "insert into app.write_grants values (pg_current_xact_id(), 'ledger_entries', gen_random_uuid(), 'insert')",
                "select app.grant_write('ledger_entries', gen_random_uuid(), 'insert')",
                "select app.consume_grant('ledger_entries', gen_random_uuid(), 'insert')",
                "select app.close_now(gen_random_uuid(), gen_random_uuid(), 'unit', '{}', 'x')",
                "select app.unit_pending_items(gen_random_uuid(), gen_random_uuid())",
                "select app.make_company(gen_random_uuid(), gen_random_uuid(), 'x')",
                "delete from app.closing_transitions",
                "update app.closing_transitions set after_deadline = true"]:
        db.fails("42501", a["owner"], sql)
    db.admin("update public.units set state = 'closed' where id = %s", [a["unit2"]])
    # por qualquer caminho, sair de "encerrada" para "em encerramento" vem com a marca e sem prazo novo
    db.admin("""update public.units set state = 'closing', closing_deadline = now() + interval '900 days'
                where id = %s""", [a["unit2"]])
    assert db.admin("""select resolution_only, closing_deadline <= clock_timestamp() from public.units
                       where id = %s""", [a["unit2"]]) == [(True, True)]


def test_lifecycle_steps_follow_the_order(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    db.fails("55000", owner, CLOSE, [t, unit])   # não pula o encerramento
    db.fails("55000", owner, REOPEN, [t, unit])
    db.run(owner, START, [t, unit])
    db.fails("55000", owner, START, [t, unit])
    db.run(owner, REOPEN, [t, unit])             # desistência
    close(db, a, unit)
    db.fails("55000", owner, START, [t, unit])
    db.fails("55000", owner, CLOSE, [t, unit])
    retained = db.admin("select retain_until from public.units where tenant_id = %s and id = %s", [t, unit])
    db.platform(FORCE, [t, unit], aal="aal2")  # bloqueio posterior não inicia novo encerramento
    assert state(db, unit) == "closed"
    assert db.admin("select retain_until, operation_release from public.units where tenant_id = %s and id = %s",
                    [t, unit]) == [(retained[0][0], "required")]
    db.fails("55000", owner, REOPEN, [t, unit])


# ───────────────────────── em encerramento ─────────────────────────

NEW_COMMERCIAL = ["service_requests", "quotes", "quote_lines", "resources", "bookings", "work_orders",
                  "stock_items", "ledger_entries", "payment_references", "conversations"]


@pytest.mark.parametrize("late", [False, True])
def test_closing_unit_starts_nothing_new(db, a, late):
    from test_organization_limits import attempts_on_unit
    t, owner = a["tenant"], a["owner"]
    item = insert(db, owner, "catalog_items", {"tenant_id": t, "kind": "product", "name": "p2", "price_cents": 1})
    attempts = attempts_on_unit(a)
    attempts["stock_items"]["catalog_item_id"] = item
    db.run(owner, START, [t, a["unit"]])
    if late:
        overdue(db, a["unit"])
    for table in NEW_COMMERCIAL + ["stock_movements"]:
        with pytest.raises(psycopg.Error) as err:
            insert(db, owner, table, attempts[table])
        assert err.value.sqlstate == "55000", f"{table}: {err.value}"
    # saída que não é acerto nem consumo de ordem aberta
    movement = {**attempts["stock_movements"], "delta": -1, "reason": "sale"}
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        insert(db, owner, "stock_movements", movement)
    for sql, record in [("update public.service_requests set summary = 'y' where id = %s", a["request"]),
                        ("update public.service_requests set status = 'triaged' where id = %s", a["request"]),
                        ("update public.quotes set valid_until = now() + interval '1 day' where id = %s", a["quote"]),
                        ("""update public.quotes set status = 'sent', valid_until = now() + interval '1 day'
                            where id = %s""", a["quote"]),
                        ("update public.quote_lines set quantity = 9 where id = %s", a["line"]),
                        ("delete from public.quote_lines where id = %s", a["line"]),
                        ("update public.resources set name = 'y' where id = %s", a["resource"]),
                        ("""update public.bookings set starts_at = '2032-01-01 10:00+00',
                            ends_at = '2032-01-01 11:00+00' where id = %s""", a["booking"])]:
        db.fails("55000", owner, sql, [record])


def test_closing_unit_resolves_what_exists_and_then_closes(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit"]
    base = {"tenant_id": t, "unit_id": unit}
    quote = approved_quote(db, a)
    db.run(owner, START, [t, unit])
    with pytest.raises(psycopg.Error) as err:
        db.run(owner, CLOSE, [t, unit])
    assert err.value.sqlstate == "55000" and "pending items" in str(err.value)
    counts = db.one(owner, "select public.unit_pendings(%s, %s)", [t, unit])
    assert counts == {"service_requests": 1, "quotes": 1, "approved_quotes": 1, "bookings": 1, "work_orders": 1,
                      "conversations": 1, "stock_items": 1, "pending_payments": 1, "unreceived_orders": 0}
    insert(db, owner, "messages", {**base, "conversation_id": a["conversation"], "direction": "outbound",
                                   "body": "vamos encerrar"})
    status(db, a, "service_requests", a["request"], "cancelled")
    status(db, a, "quotes", a["quote"], "cancelled")
    status(db, a, "bookings", a["booking"], "in_progress")
    status(db, a, "bookings", a["booking"], "completed")
    status(db, a, "work_orders", a["work_order"], "cancelled")
    # o que o cliente já aprovou pode ser executado, uma ordem por orçamento
    new_order = order(db, a, quote, ["in_progress"])
    with pytest.raises(psycopg.errors.UniqueViolation):
        order(db, a, quote)
    insert(db, owner, "stock_movements", {**base, "stock_item_id": a["stock"], "delta": -2, "reason": "consumption",
                                          "source_type": "work_order", "source_id": new_order})
    insert(db, owner, "stock_movements", {**base, "stock_item_id": a["stock"], "delta": -3, "reason": "adjustment",
                                          "source_type": "closing", "source_id": "1"})
    status(db, a, "work_orders", new_order, "done")
    receipt = ledger(db, a, amount_cents=7000, source_type="work_order", source_id=new_order)
    insert(db, owner, "payment_references", {**base, "ledger_entry_id": receipt, "provider": "manual",
                                             "external_id": "tardio"})
    status(db, a, "payment_references", a["payment"], "confirmed")
    status(db, a, "conversations", a["conversation"], "closed")
    db.run(owner, CLOSE, [t, unit])
    assert state(db, unit) == "closed"
    record = db.run(owner, "select forced, pendings from public.unit_closures where unit_id = %s", [unit])
    assert record[0][0] is False and len(record[0][1]["pending_payments"]) == 1


@pytest.mark.parametrize("amount,currency,direction,reason", [
    (6999, "BRL", "in", "valor diferente"), (7001, "BRL", "in", "valor maior"),
    (7000, "USD", "in", "moeda diferente"), (7000, "BRL", "out", "saída"),
])
def test_closing_receipt_must_match_the_approved_amount(db, a, amount, currency, direction, reason):
    quote = approved_quote(db, a)
    done = order(db, a, quote, ["in_progress", "done"])
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        ledger(db, a, amount_cents=amount, currency=currency, direction=direction, source_type="work_order",
               source_id=done)


def test_closing_money_cannot_come_from_nowhere(db, a):
    quote = approved_quote(db, a)
    open_order = order(db, a, quote)
    elsewhere = approved_quote(db, a, a["unit2"])
    other = insert(db, a["owner"], "work_orders", {"tenant_id": a["tenant"], "unit_id": a["unit2"],
                                                   "customer_id": a["customer"], "quote_id": elsewhere})
    for step in ("in_progress", "done"):
        status(db, a, "work_orders", other, step)
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    for source in (open_order, other, a["work_order"], str(uuid.uuid4())):
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            ledger(db, a, amount_cents=7000, source_type="work_order", source_id=source)
    # consumo só de ordem aberta desta unidade
    for source in (other, str(uuid.uuid4())):
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            insert(db, a["owner"], "stock_movements", {
                "tenant_id": a["tenant"], "unit_id": a["unit"], "stock_item_id": a["stock"], "delta": -1,
                "reason": "consumption", "source_type": "work_order", "source_id": source})
    # ordem sem orçamento aprovado não nasce em encerramento
    for quote_id in (None, a["quote"]):
        with pytest.raises(psycopg.Error) as err:
            order(db, a, quote_id)
        assert err.value.sqlstate in ("55000", "23514"), err.value
    # estorno de lançamento existente segue permitido, uma vez
    ledger(db, a, direction="out", reverses_id=a["ledger"])
    with pytest.raises(psycopg.errors.UniqueViolation):
        ledger(db, a, direction="out", reverses_id=a["ledger"])


def test_expired_deadline_only_cancels_concludes_and_settles(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit"]
    quote = approved_quote(db, a)
    running = order(db, a, None, ["in_progress"])
    done = order(db, a, quote, ["in_progress", "done"])
    db.run(owner, START, [t, unit])
    overdue(db, unit)
    before = db.one(owner, "select public.unit_pendings(%s, %s)", [t, unit])
    for table, record, value in [("bookings", a["booking"], "in_progress"),
                                 ("work_orders", a["work_order"], "in_progress"),
                                 ("work_orders", running, "waiting"),
                                 ("conversations", a["conversation"], "waiting_customer")]:
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            status(db, a, table, record, value)
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        insert(db, owner, "messages", {"tenant_id": t, "unit_id": unit, "conversation_id": a["conversation"],
                                       "direction": "outbound", "body": "x"})
    # nada é descartado só porque o prazo venceu
    assert db.one(owner, "select public.unit_pendings(%s, %s)", [t, unit]) == before
    assert state(db, unit) == "closing"
    status(db, a, "work_orders", running, "done")
    status(db, a, "work_orders", a["work_order"], "cancelled")
    status(db, a, "bookings", a["booking"], "cancelled")
    status(db, a, "payment_references", a["payment"], "confirmed")
    ledger(db, a, amount_cents=7000, source_type="work_order", source_id=done)
    ledger(db, a, direction="out", reverses_id=a["ledger"])


def test_only_the_platform_extends_the_deadline(db, a):
    t, unit = a["tenant"], a["unit"]
    sql = "select public.platform_extend_unit_closing(%s, %s, now() + %s::interval, 'negociação')"
    db.fails("22023", PLATFORM, sql, [t, unit, "10 days"], aal="aal2")  # não está encerrando
    db.run(a["owner"], START, [t, unit])
    overdue(db, unit)
    for user, aal in [(a["owner"], "aal2"), (SUPPORT, "aal2"), (PLATFORM, "aal1")]:
        db.fails("42501", user, sql, [t, unit, "10 days"], aal=aal)
    for bad in ["-1 day", "0 seconds", "400 days"]:
        db.fails("22023", PLATFORM, sql, [t, unit, bad], aal="aal2")
    db.platform(sql, [t, unit, "10 days"])
    status(db, a, "work_orders", a["work_order"], "in_progress")


# ───────────────────────── encerramento forçado ─────────────────────────

def test_forced_closure_is_restricted_and_records_every_pending_item(db, a):
    t, unit = a["tenant"], a["unit"]
    quote = approved_quote(db, a)
    done = order(db, a, approved_quote(db, a, amount=1500), ["in_progress", "done"])
    linked = insert(db, a["owner"], "payment_references", {
        "tenant_id": t, "unit_id": unit, "ledger_entry_id": a["ledger"], "provider": "manual", "external_id": "l1"})
    db.run(a["owner"], START, [t, unit])
    for user, aal in [(a["owner"], "aal2"), (SUPPORT, "aal2"), (PLATFORM, "aal1"), (None, "aal2")]:
        db.fails("42501", user, FORCE, [t, unit], aal=aal)
    for reason in [None, "", "ok"]:
        db.fails("22023", PLATFORM, "select public.platform_close_unit(%s, %s, %s)", [t, unit, reason], aal="aal2")
    totals = {table: db.admin(COUNT.format(table), [t])[0][0] for table in NEW_COMMERCIAL}
    db.platform(FORCE, [t, unit])
    forced, pendings, who, reason, when = db.admin(
        """select forced, pendings, closed_by::text, reason, closed_at from public.unit_closures
           where unit_id = %s""", [unit])[0]
    assert (forced, who, reason) == (True, PLATFORM, "encerramento de teste") and when is not None
    assert [i["id"] for i in pendings["work_orders"]] == [a["work_order"]]
    assert pendings["approved_quotes"] == [{"id": quote, "status": "approved", "amount_cents": 7000,
                                            "currency": "BRL"}]
    assert [(i["id"], i["amount_cents"]) for i in pendings["unreceived_orders"]] == [(done, 1500)]
    money = {i["id"]: i["amount_cents"] for i in pendings["pending_payments"]}
    assert money == {a["payment"]: None, linked: 10000}
    # as pendências continuam existindo, com a situação que tinham
    assert {table: db.admin(COUNT.format(table), [t])[0][0] for table in NEW_COMMERCIAL} == totals
    assert db.admin("select status from public.work_orders where id = %s", [a["work_order"]]) == [("open",)]
    db.admin_fails("42501", "delete from public.unit_closures")
    db.admin_fails("42501", "update public.unit_closures set pendings = '{}'")
    db.admin_fails("42501", "truncate public.unit_closures")
    db.admin_fails("42501", "update public.audit_events set reason = 'x' where action = 'force_close'")
    assert db.admin("""select count(*) from public.audit_events where tenant_id = %s
                       and action = 'force_close' and reason = 'encerramento de teste'""", [t])[0][0] == 1


def test_closure_record_with_values_needs_financial_access(db, a, b):
    t = a["tenant"]
    db.platform(FORCE, [t, a["unit"]])
    manager, _, _ = db.member(t, a["owner"], 800, ["units.manage"])
    finance, _, _ = db.member(t, a["owner"], 801, ["units.manage", "finance.read"])
    auditor, _, _ = db.member(t, a["owner"], 802, ["audit.read"])
    count = COUNT.format("unit_closures")
    assert db.one(a["owner"], count, [t]) == 1 and db.one(finance, count, [t]) == 1
    for user in (manager, auditor, b["owner"]):
        assert db.one(user, count, [t]) == 0
    leaked = db.admin("""select count(*) from public.audit_events
        where entity_type = 'unit_closures' and after::text like '%%amount_cents%%'""")[0][0]
    assert leaked == 0


# ───────────────────────── capacidade ─────────────────────────

def test_capacity_separates_contracted_used_retained_and_available(db, a, b):
    t = a["tenant"]
    limits(db, t, units=5, members=4, entities=3)
    close(db, a, a["unit2"])
    db.one(a["owner"], "select public.invite_member(%s, %s)", [t, uid(810)])
    manager, _, _ = db.member(t, a["owner"], 811, ["units.manage"])
    for user, aal in [(a["owner"], "aal1"), (manager, "aal1"), (PLATFORM, "aal2"), (SUPPORT, "aal2")]:
        assert capacity(db, user, t, aal=aal) == (5, 1, 1, 3)
        assert capacity(db, user, t, "member", aal=aal) == (4, 3, 0, 1)
        assert capacity(db, user, t, "legal_entity", aal=aal) == (3, 1, 0, 2)
    plain, _, _ = db.member(t, a["owner"], 812, ["catalog.read"])
    for user, aal in [(plain, "aal1"), (b["owner"], "aal1"), (PLATFORM, "aal1"), (None, "aal2")]:
        db.fails("42501", user, "select * from public.account_capacity(%s)", [t], aal=aal)


# ───────────────────────── concorrência ─────────────────────────

@pytest.mark.parametrize("isolation", ["read committed", "repeatable read", "serializable"])
def test_concurrent_reopenings_cannot_exceed_the_limit(db, a, isolation):
    t, owner = a["tenant"], a["owner"]
    units = [db.new_unit(t, owner, f"u{n}") for n in range(6)]
    for unit in units:
        close(db, a, unit)
        expire_retention(db, unit)
    limits(db, t, units=3)  # duas operando, uma vaga
    results = race(db, [(owner, REOPEN, [t, unit]) for unit in units], isolation)
    assert results.count("ok") == 1 and set(results) <= {"ok", "53400", "40001"}, results
    assert db.admin("select count(*) from public.units where tenant_id = %s and state <> 'closed'", [t])[0][0] == 3


@pytest.mark.parametrize("isolation", ["read committed", "repeatable read"])
def test_unit_cannot_close_over_a_write_in_progress(db, a, isolation):
    """A contagem de pendências espera a gravação iniciada antes dela."""
    import threading
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    base = {"tenant_id": t, "unit_id": unit, "customer_id": a["customer"], "channel": "phone"}
    conversation = insert(db, owner, "conversations", base)
    db.run(owner, START, [t, unit])
    outcome = []

    def finish():
        try:
            db.run(owner, CLOSE, [t, unit])
            outcome.append("ok")
        except psycopg.Error as err:
            outcome.append(err.sqlstate)

    with db.connect(autocommit=False) as writer:
        writer.execute("set local role authenticated")
        writer.execute("select set_config('request.jwt.claims', %s, true)", [f'{{"sub": "{owner}"}}'])
        # gravação em andamento sobre uma pendência da unidade
        writer.execute("update public.conversations set status = 'waiting_customer' where id = %s", [conversation])
        th = threading.Thread(target=finish)
        th.start()
        th.join(timeout=1.5)
        assert th.is_alive(), f"fechamento não esperou: {outcome}"
        writer.commit()
    th.join(timeout=30)
    assert outcome[0] in ("55000", "40001"), outcome
    assert state(db, unit) == "closing"


@pytest.mark.parametrize("isolation", ["repeatable read", "serializable"])
def test_closing_refuses_a_stale_view_of_the_pending_items(db, a, isolation):
    db.run(a["owner"], START, [a["tenant"], a["unit2"]])
    for user, sql in [(a["owner"], CLOSE), (PLATFORM, FORCE)]:
        results = race(db, [(user, sql, [a["tenant"], a["unit2"]])], isolation)
        assert results == ["0A000"], results
    assert state(db, a["unit2"]) == "closing"


def test_closing_unit_opens_no_second_order_for_an_approved_quote(db, a):
    quote = approved_quote(db, a)
    order(db, a, quote, ["cancelled"])
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        order(db, a, quote)


def test_closing_transitions_mirror_the_contract(db):
    """A lista aplicada pelo banco e a declarada no contrato não podem divergir."""
    machines = json.loads((ROOT / "contracts" / "state-machines.json").read_text())["machines"]
    contract = {(m, t["from"], t["to"], t["closing"] == "always")
                for m, spec in machines.items() for t in spec["transitions"] if "closing" in t}
    assert {t["closing"] for s in machines.values() for t in s["transitions"] if "closing" in t} \
        == {"always", "until_deadline"}
    applied = set(db.admin("select machine, from_state, to_state, after_deadline from app.closing_transitions"))
    assert applied == contract


@pytest.mark.parametrize("state_name", ["closing", "closed"])
def test_a_unit_is_born_active_by_any_path(db, a, state_name):
    _, name, entity, tax_id = db.unit_args(a["tenant"])
    with pytest.raises(psycopg.errors.CheckViolation, match="unit must start active"):
        db.admin("""insert into public.units (tenant_id, legal_entity_id, name, tax_id, state, closed_at, retain_until)
                    values (%s, %s, %s, %s, %s, now(), now())""", [a["tenant"], entity, name, tax_id, state_name])


def stock_out(db, a, delta, reason, source_type, source_id):
    return insert(db, a["owner"], "stock_movements", {
        "tenant_id": a["tenant"], "unit_id": a["unit"], "stock_item_id": a["stock"], "delta": delta,
        "reason": reason, "source_type": source_type, "source_id": source_id})


@pytest.mark.parametrize("late", [False, True])
def test_closing_stock_only_leaves(db, a, late):
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    if late:
        overdue(db, a["unit"])
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        stock_out(db, a, 5, "adjustment", "closing", "entrada")
    stock_out(db, a, -1, "adjustment", "closing", "saida")


@pytest.mark.parametrize("final", [["in_progress", "done"], ["cancelled"]])
def test_closing_consumes_only_for_an_order_still_open(db, a, final):
    finished = order(db, a, None, final)
    running = order(db, a, None, ["in_progress"])
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        stock_out(db, a, -1, "consumption", "work_order", finished)
    stock_out(db, a, -1, "consumption", "work_order", running)


def test_expired_deadline_opens_no_order_even_for_an_approved_quote(db, a):
    quote = approved_quote(db, a)
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    overdue(db, a["unit"])
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        order(db, a, quote)


def test_closing_status_change_carries_no_other_edit(db, a):
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        db.run(a["owner"], "update public.service_requests set status = 'cancelled', summary = 'outra' "
                           "where id = %s", [a["request"]])
    status(db, a, "service_requests", a["request"], "cancelled")


# ───────────────────────── reabrir só para resolver pendências ─────────────────────────

DATES = """select state, resolution_only, closing_started_at, closing_deadline, closed_at, retain_until
           from public.units where id = %s"""
EXTEND = "select public.platform_extend_unit_closing(%s, %s, clock_timestamp() + interval '10 days', 'acerto')"


def row(db, unit):
    return db.admin(DATES, [unit])[0]


def test_resume_keeps_identity_history_and_the_deadline(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    identity = "select id, legal_entity_id, name, tax_id, created_at from public.units where id = %s"
    db.run(owner, START, [t, unit])
    _, _, started, deadline, _, _ = row(db, unit)
    db.run(owner, CLOSE, [t, unit])
    before = db.admin(identity, [unit])
    money = db.admin(COUNT.format("ledger_entries"), [t])
    assert db.one(owner, RESUME, [t, unit]) == deadline
    assert row(db, unit) == ("closing", True, started, deadline, None, None)
    assert db.admin(identity, [unit]) == before
    assert db.admin(COUNT.format("ledger_entries"), [t]) == money
    assert db.admin("select count(*) from public.unit_closures where unit_id = %s", [unit])[0][0] == 1
    audited = db.admin("""select count(*) from public.audit_events where tenant_id = %s and entity_type = 'units'
                          and entity_id = %s and actor_user_id = %s""", [t, unit, owner])[0][0]
    assert audited >= 3  # encerrar, fechar e reabrir


def test_resume_after_a_forced_closure_starts_expired_until_bortys_extends(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit"]
    record = order(db, a, None, [])
    db.platform(FORCE, [t, unit])
    closed_at = row(db, unit)[4]
    db.run(owner, RESUME, [t, unit])
    assert row(db, unit)[:4] == ("closing", True, closed_at, closed_at)
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        status(db, a, "work_orders", record, "in_progress")  # vencido: não avança
    db.fails("42501", owner, EXTEND, [t, unit])
    db.fails("42501", SUPPORT, EXTEND, [t, unit], aal="aal2")
    db.platform(EXTEND, [t, unit])
    status(db, a, "work_orders", record, "in_progress")
    assert row(db, unit)[1] is True  # prorrogar não libera pedido novo


def test_resume_never_restarts_an_expired_deadline(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    db.run(owner, START, [t, unit])
    overdue(db, unit)
    expired = row(db, unit)[3]
    db.run(owner, CLOSE, [t, unit])
    for _ in range(3):
        assert db.one(owner, RESUME, [t, unit]) == expired
        db.run(owner, CLOSE, [t, unit])


def test_resume_forgets_the_deadline_of_a_closing_that_was_abandoned(db, a):
    """Prazo de um encerramento desistido não vale para o encerramento forçado posterior."""
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    db.run(owner, START, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    db.platform(FORCE, [t, unit])
    closed_at = row(db, unit)[4]
    assert db.one(owner, RESUME, [t, unit]) == closed_at


@pytest.mark.parametrize("late", [False, True])
def test_resumed_unit_starts_nothing_new(db, a, late):
    from test_organization_limits import attempts_on_unit
    t, owner, unit = a["tenant"], a["owner"], a["unit"]
    item = insert(db, owner, "catalog_items", {"tenant_id": t, "kind": "product", "name": "p3", "price_cents": 1})
    quote = approved_quote(db, a)
    db.platform(FORCE, [t, unit])
    db.run(owner, RESUME, [t, unit])
    if not late:
        db.platform(EXTEND, [t, unit])
    attempts = attempts_on_unit(a)
    attempts["stock_items"]["catalog_item_id"] = item
    attempts["work_orders"] = {**attempts["work_orders"], "quote_id": quote}  # nem a ordem aprovada
    for table in NEW_COMMERCIAL + ["stock_movements"]:
        with pytest.raises(psycopg.Error) as err:
            insert(db, owner, table, attempts[table])
        assert err.value.sqlstate == "55000", f"{table}: {err.value}"
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        order(db, a, quote)


def test_resumed_unit_resolves_pendings_and_closes_again_with_new_retention(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit"]
    quote = approved_quote(db, a)
    record = order(db, a, quote, ["in_progress"])
    db.platform(FORCE, [t, unit])
    first = row(db, unit)[5]
    db.run(owner, RESUME, [t, unit])
    db.platform(EXTEND, [t, unit])
    status(db, a, "work_orders", record, "done")
    ledger(db, a, amount_cents=7000, source_type="work_order", source_id=record)
    leftovers = db.admin("select app.unit_pending_items(%s, %s)", [t, unit])[0][0]
    for item in leftovers["service_requests"]:
        status(db, a, "service_requests", item["id"], "cancelled")
    for item in leftovers["quotes"]:
        status(db, a, "quotes", item["id"], "cancelled")
    for item in leftovers["bookings"]:
        status(db, a, "bookings", item["id"], "cancelled")
    for item in leftovers["conversations"]:
        status(db, a, "conversations", item["id"], "closed")
    for item in leftovers["work_orders"]:
        status(db, a, "work_orders", item["id"], "cancelled")
    for item in leftovers["stock_items"]:
        stock_out(db, a, -item["on_hand"], "adjustment", "closing", item["id"])
    db.run(owner, CLOSE, [t, unit])
    state_, only, _, _, _, retained = row(db, unit)
    assert (state_, only) == ("closed", False)
    assert retained > first


def test_resumed_unit_occupies_its_own_retained_slot_once(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    limits(db, t, units=2)
    close(db, a, unit)
    assert capacity(db, owner, t) == (2, 1, 1, 0)
    db.run(owner, RESUME, [t, unit])
    assert capacity(db, owner, t) == (2, 2, 0, 0)
    db.fails("53400", owner, NEW_UNIT, db.unit_args(t))


def test_resume_after_the_slot_was_released_needs_free_capacity(db, a):
    t, owner = a["tenant"], a["owner"]
    limits(db, t, units=2)
    close(db, a, a["unit2"])
    expire_retention(db, a["unit2"])
    other = db.new_unit(t, owner, "no lugar")
    db.fails("53400", owner, RESUME, [t, a["unit2"]])
    close(db, a, other)
    db.fails("53400", owner, RESUME, [t, a["unit2"]])  # a vaga da outra está retida
    expire_retention(db, other)
    db.run(owner, RESUME, [t, a["unit2"]])


def test_resume_cannot_get_around_a_reduced_contract(db, a):
    t, owner = a["tenant"], a["owner"]
    limits(db, t, units=2)
    db.platform(FORCE, [t, a["unit"]])
    close(db, a, a["unit2"])
    db.platform(SET_LIMITS, [t, 1, 10, 3])
    db.fails("53400", owner, RESUME, [t, a["unit"]])
    expire_retention(db, a["unit2"])
    db.run(owner, RESUME, [t, a["unit"]])
    db.fails("53400", owner, RESUME, [t, a["unit2"]])


def test_only_closed_units_can_be_resumed_by_who_manages_units(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    db.fails("55000", owner, RESUME, [t, unit])
    db.run(owner, START, [t, unit])
    db.fails("55000", owner, RESUME, [t, unit])
    db.run(owner, CLOSE, [t, unit])
    reader, _, _ = db.member(t, owner, 640, ["catalog.read", "finance.read"])
    db.fails("42501", reader, RESUME, [t, unit])
    db.fails("42501", None, RESUME, [t, unit])
    db.run(owner, RESUME, [t, unit])
    db.fails("55000", owner, RESUME, [t, unit])


def test_resumed_unit_returns_to_a_normal_state_when_it_leaves_closing(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    close(db, a, unit)
    db.run(owner, RESUME, [t, unit])
    db.admin("update public.units set resolution_only = false where id = %s", [unit])
    assert row(db, unit)[1] is True  # a marca só muda junto com o estado
    db.run(owner, REOPEN, [t, unit])
    assert row(db, unit)[:4] == ("active", False, None, None)
    db.run(owner, START, [t, unit])
    assert row(db, unit)[1] is False  # encerramento comum volta a valer a lista comum
    db.admin("update public.units set resolution_only = true where id = %s", [unit])
    assert row(db, unit)[1] is False
    db.fails("42501", owner, "update public.units set resolution_only = true where id = %s", [unit])


def test_normal_closing_still_opens_the_order_of_an_approved_quote(db, a):
    quote = approved_quote(db, a)
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    order(db, a, quote)


@pytest.mark.parametrize("isolation", ["read committed", "repeatable read", "serializable"])
def test_concurrent_resumptions_cannot_exceed_the_limit(db, a, isolation):
    t, owner = a["tenant"], a["owner"]
    limits(db, t, units=2)
    db.platform(FORCE, [t, a["unit"]])
    close(db, a, a["unit2"])
    db.platform(SET_LIMITS, [t, 1, 10, 3])
    for unit in (a["unit"], a["unit2"]):
        expire_retention(db, unit)
    results = race(db, [(owner, RESUME, [t, unit]) for unit in (a["unit"], a["unit2"])], isolation)
    assert sorted(r == "ok" for r in results) == [False, True], results
    assert capacity(db, owner, t) == (1, 1, 0, 0)


@pytest.mark.parametrize("origin", ["active", "closing", "closed"])
def test_unit_functions_follow_the_declared_lifecycle(db, a, origin):
    """Cada função, a partir de cada estado, faz o que o contrato declara, ou é recusada."""
    declared = json.loads((ROOT / "contracts" / "state-machines.json").read_text())["unitLifecycle"]["transitions"]
    t, owner = a["tenant"], a["owner"]
    calls = {"start_unit_closing": START, "close_unit": CLOSE, "reopen_unit": REOPEN,
             "reopen_unit_for_closing": RESUME, "platform_close_unit": FORCE}
    assert {d["function"] for d in declared} == set(calls)
    for function, sql in calls.items():
        unit = db.new_unit(t, owner, f"{origin}-{function}")
        if origin != "active":
            db.run(owner, START, [t, unit])
        if origin == "closed":
            db.run(owner, CLOSE, [t, unit])
        actors = {d["actor"] for d in declared if d["function"] == function}
        assert len(actors) == 1
        platform = actors == {"platform"}
        target = [d["to"] for d in declared if d["function"] == function and d["from"] == origin]
        run = (lambda: db.platform(sql, [t, unit])) if platform else (lambda: db.run(owner, sql, [t, unit]))
        if target:
            run()
            assert [state(db, unit)] == target, function
        else:
            with pytest.raises(psycopg.Error) as err:
                run()
            assert err.value.sqlstate in ("55000", "22023"), f"{function}: {err.value}"
            assert state(db, unit) == origin
        if platform:  # o cliente nunca encerra à força
            db.fails("42501", owner, sql, [t, unit])
