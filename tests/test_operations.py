"""Estados, concorrência e invariantes de dinheiro, estoque e agenda."""
import itertools
import json
import threading

import psycopg
import pytest

import remote
from conftest import ROOT, insert

MACHINES = json.loads((ROOT / "contracts" / "state-machines.json").read_text())["machines"]
ID_OF = {"customers": "customer", "service_requests": "request", "quotes": "quote", "bookings": "booking",
         "work_orders": "work_order", "payment_references": "payment", "conversations": "conversation"}


def states(machine):
    spec = MACHINES[machine]
    return sorted(set(spec["initial"]) | {t[k] for t in spec["transitions"] for k in ("from", "to")})


def test_state_machine_contract_matches_database(db):
    got = {(m, f, t, p) for m, f, t, p in db.admin("select * from app.state_transitions")}
    want = {(m, t["from"], t["to"], t["permission"]) for m, s in MACHINES.items() for t in s["transitions"]}
    assert got == want
    assert set(db.admin("select * from app.state_initial")) == {(m, s) for m, x in MACHINES.items() for s in x["initial"]}


def test_every_state_is_reachable_and_no_machine_is_stuck_at_start():
    for name, spec in MACHINES.items():
        reached = set(spec["initial"])
        while True:
            more = {t["to"] for t in spec["transitions"] if t["from"] in reached} - reached
            if not more:
                break
            reached |= more
        assert reached == set(states(name)), name


@pytest.mark.parametrize("machine", sorted(MACHINES))
def test_every_undeclared_transition_is_refused(db, a, machine):
    allowed = {(t["from"], t["to"]) for t in MACHINES[machine]["transitions"]}
    row = a[ID_OF[machine]]
    for origin, target in itertools.permutations(states(machine), 2):
        if (origin, target) in allowed:
            continue
        with db.connect() as conn:
            conn.execute(f"alter table public.{machine} disable trigger user")  # posiciona o estado de partida
            conn.execute(f"update public.{machine} set status = %s where id = %s", [origin, row])
            conn.execute(f"alter table public.{machine} enable trigger user")
            with pytest.raises(psycopg.errors.CheckViolation):
                conn.execute(f"update public.{machine} set status = %s where id = %s", [target, row])


def test_records_cannot_be_born_in_a_late_state(db, a):
    db.fails("23514", a["owner"], """insert into public.quotes (tenant_id, unit_id, customer_id, status)
             values (%s, %s, %s, 'approved')""", [a["tenant"], a["unit"], a["customer"]])
    db.fails("23514", a["owner"], """insert into public.work_orders (tenant_id, unit_id, customer_id, status)
             values (%s, %s, %s, 'done')""", [a["tenant"], a["unit"], a["customer"]])


# ───────────── orçamento e ordem de serviço ─────────────

def set_quote(db, a, status, extra=""):
    return db.run(a["owner"], f"update public.quotes set status = %s {extra} where id = %s", [status, a["quote"]])


def total(db, a):
    return db.admin("select total_cents from public.quotes where id = %s", [a["quote"]])[0][0]


def test_total_is_computed_by_the_database(db, a):
    assert total(db, a) == 10000
    db.run(a["owner"], """insert into public.quote_lines (tenant_id, unit_id, quote_id, description, quantity,
           unit_price_cents) values (%s, %s, %s, 'meia hora', 0.5, 333)""", [a["tenant"], a["unit"], a["quote"]])
    assert total(db, a) == 10167
    db.run(a["owner"], "delete from public.quote_lines where id = %s", [a["line"]])
    assert total(db, a) == 167
    new = insert(db, a["owner"], "quotes", {"tenant_id": a["tenant"], "unit_id": a["unit"],
                                            "customer_id": a["customer"], "total_cents": 999999})
    assert db.admin("select total_cents from public.quotes where id = %s", [new])[0][0] == 0


def test_client_cannot_overwrite_the_total(db, a):
    """Total informado pelo cliente não pode prevalecer sobre a soma das linhas."""
    db.run(a["owner"], "update public.quotes set total_cents = 1 where id = %s", [a["quote"]])
    assert total(db, a) == 10000
    db.run(a["owner"], "update public.quotes set status = 'sent', total_cents = 1, valid_until = now() + "
           "interval '1 day' where id = %s", [a["quote"]])
    assert total(db, a) == 10000


def test_quote_rules(db, a):
    empty = insert(db, a["owner"], "quotes", {"tenant_id": a["tenant"], "unit_id": a["unit"], "customer_id": a["customer"]})
    db.fails("23514", a["owner"], "update public.quotes set status = 'sent', valid_until = now() + interval '1 day' "
             "where id = %s", [empty])
    db.fails("23514", a["owner"], "update public.quotes set status = 'sent' where id = %s", [a["quote"]])
    db.fails("23514", a["owner"], """insert into public.work_orders (tenant_id, unit_id, customer_id, quote_id)
             values (%s, %s, %s, %s)""", [a["tenant"], a["unit"], a["customer"], a["quote"]])
    set_quote(db, a, "sent", ", valid_until = now() + interval '1 day'")
    for sql, key in [("update public.quote_lines set unit_price_cents = 1 where id = %s", "line"),
                     ("delete from public.quote_lines where id = %s", "line"),
                     ("update public.quotes set valid_until = now() + interval '9 days' where id = %s", "quote"),
                     ("update public.quotes set total_cents = 1 where id = %s", "quote")]:
        db.fails("23514", a["owner"], sql, [a[key]])
    db.fails("23514", a["owner"], "update public.quotes set status = 'approved', total_cents = 1 where id = %s", [a["quote"]])
    db.fails("23514", a["owner"], "update public.quotes set status = 'expired' where id = %s", [a["quote"]])
    db.admin_fails("23514", """insert into public.quote_lines (tenant_id, unit_id, quote_id, description, quantity,
                   unit_price_cents) values (%s, %s, %s, 'x', 1, 1)""", [a["tenant"], a["unit"], a["quote"]])
    set_quote(db, a, "approved")
    order = """insert into public.work_orders (tenant_id, unit_id, customer_id, quote_id) values (%s, %s, %s, %s)"""
    args = [a["tenant"], a["unit"], a["customer"], a["quote"]]
    db.run(a["owner"], order, args)
    db.fails("23505", a["owner"], order, args)
    assert total(db, a) == 10000


def test_expired_quote_cannot_be_approved(db, a):
    set_quote(db, a, "sent", ", valid_until = now() + interval '1 second'")
    db.admin("select pg_sleep(1.2)")
    db.fails("23514", a["owner"], "update public.quotes set status = 'approved' where id = %s", [a["quote"]])
    set_quote(db, a, "expired")


def test_adding_a_line_while_sending_never_changes_a_sent_quote(db, a):
    for round_number in range(10):
        q = insert(db, a["owner"], "quotes", {"tenant_id": a["tenant"], "unit_id": a["unit"], "customer_id": a["customer"]})
        line = """insert into public.quote_lines (tenant_id, unit_id, quote_id, description, quantity, unit_price_cents)
                  values (%s, %s, %s, 'x', 1, 100)"""
        db.run(a["owner"], line, [a["tenant"], a["unit"], q])
        barrier, results = threading.Barrier(2), {}

        def do(name, sql, params):
            barrier.wait()
            try:
                with db.session(a["owner"]) as conn:
                    cur = conn.execute(sql, params)
                    if name == "send":
                        results["total_at_send"] = conn.execute(
                            "select total_cents from public.quotes where id = %s", [q]).fetchone()[0]
                    del cur
                results[name] = "ok"
            except psycopg.Error as err:
                results[name] = err.sqlstate

        threads = [threading.Thread(target=do, args=("line", line, [a["tenant"], a["unit"], q])),
                   threading.Thread(target=do, args=("send", "update public.quotes set status = 'sent', "
                                    "valid_until = now() + interval '1 day' where id = %s", [q]))]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert results["send"] == "ok", results
        final = db.admin("select total_cents from public.quotes where id = %s", [q])[0][0]
        lines = db.admin("select sum(unit_price_cents) from public.quote_lines where quote_id = %s", [q])[0][0]
        assert final == lines == results["total_at_send"], (round_number, results)


def test_finished_work_order_is_frozen(db, a):
    for status in ("in_progress", "done"):
        db.run(a["owner"], "update public.work_orders set status = %s where id = %s", [status, a["work_order"]])
    db.fails("23514", a["owner"], "update public.work_orders set asset_id = %s where id = %s",
             [a["asset"], a["work_order"]])


def test_asset_must_belong_to_the_customer(db, a):
    other = insert(db, a["owner"], "customers", {"tenant_id": a["tenant"], "name": "Outro"})
    db.fails("23503", a["owner"], """insert into public.work_orders (tenant_id, unit_id, customer_id, asset_id)
             values (%s, %s, %s, %s)""", [a["tenant"], a["unit"], other, a["asset"]])


# ───────────── agenda ─────────────

BOOK = """insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at,
          buffer_before, buffer_after, status, hold_expires_at)
          values (%(t)s, %(u)s, %(r)s, %(c)s, %(s)s, %(e)s, %(bb)s, %(ba)s, %(st)s, %(h)s)"""


def slot(a, start, end, status="confirmed", before=0, after=0, hold=None):
    return {"t": a["tenant"], "u": a["unit"], "r": a["resource"], "c": a["customer"],
            "s": f"2031-03-01 {start}+00", "e": f"2031-03-01 {end}+00", "bb": before, "ba": after,
            "st": status, "h": hold}


def test_overlaps_and_buffers(db, a):
    db.run(a["owner"], BOOK, slot(a, "10:00", "11:00", after=15))
    db.fails("23P01", a["owner"], BOOK, slot(a, "10:59", "12:00"))
    db.fails("23P01", a["owner"], BOOK, slot(a, "11:10", "12:00"))
    db.fails("23P01", a["owner"], BOOK, slot(a, "11:20", "12:00", before=10))
    db.run(a["owner"], BOOK, slot(a, "11:15", "12:00"))
    db.run(a["owner"], BOOK, slot(a, "09:00", "10:00"))
    db.fails("23514", a["owner"], BOOK, slot(a, "14:00", "14:00"))


def test_client_cannot_forge_the_busy_range(db, a):
    db.run(a["owner"], BOOK, slot(a, "10:00", "11:00"))
    try:
        db.run(a["owner"], "update public.bookings set busy = 'empty' where starts_at = '2031-03-01 10:00+00'")
    except psycopg.Error:
        pass
    db.fails("23P01", a["owner"], BOOK, slot(a, "10:30", "10:45"))


def test_cancelling_frees_the_slot_and_finished_bookings_are_frozen(db, a):
    db.run(a["owner"], "update public.bookings set status = 'cancelled' where id = %s", [a["booking"]])
    params = slot(a, "10:00", "11:00")
    params.update(s="2031-01-10 10:00+00", e="2031-01-10 11:00+00")
    db.run(a["owner"], BOOK, params)
    db.fails("23514", a["owner"], "update public.bookings set starts_at = starts_at - interval '1 hour' where id = %s",
             [a["booking"]])


def test_holds_expire(db, a):
    db.fails("23514", a["owner"], BOOK, slot(a, "10:00", "11:00", "held"))
    db.fails("23514", a["owner"], BOOK, slot(a, "10:00", "11:00", "held", hold="2099-01-01"))
    soon = db.admin("select (now() + interval '1 second')::text")[0][0]
    db.run(a["owner"], BOOK, slot(a, "10:00", "11:00", "held", hold=soon))
    db.fails("23P01", a["owner"], BOOK, slot(a, "10:00", "11:00"))
    held = db.admin("select id from public.bookings where status = 'held'")[0][0]
    db.fails("23514", a["owner"], "update public.bookings set status = 'expired' where id = %s", [held])
    db.admin("select pg_sleep(1.2)")
    db.fails("23514", a["owner"], "update public.bookings set status = 'confirmed' where id = %s", [held])
    db.run(a["owner"], BOOK, slot(a, "10:00", "11:00"))
    assert db.admin("select status from public.bookings where id = %s", [held])[0][0] == "expired"


# o pool do projeto de teste remoto aceita poucas sessões simultâneas por banco
MAX_PARALLEL = 10 if remote.ENABLED else 100


def hammer(db, user, sql, params_list):
    """Dispara os comandos ao mesmo tempo, em levas que cabem nas conexões disponíveis."""
    results = []

    def work(barrier, params):
        try:
            with db.session(user) as conn:
                barrier.wait()
                conn.execute(sql, params)
            results.append("ok")
        except psycopg.Error as err:
            results.append(err.sqlstate)

    for start in range(0, len(params_list), MAX_PARALLEL):
        wave = params_list[start:start + MAX_PARALLEL]
        barrier = threading.Barrier(len(wave), timeout=60)  # falta de conexão reprova em vez de travar
        threads = [threading.Thread(target=work, args=(barrier, p)) for p in wave]
        [t.start() for t in threads]
        [t.join() for t in threads]
    return results


def test_no_double_booking_under_concurrency(db, a):
    for round_number in range(5):
        params = slot(a, f"{10 + round_number}:00", f"{10 + round_number}:50")
        results = hammer(db, a["owner"], BOOK, [params] * 20)
        assert sorted(results) == ["23P01"] * 19 + ["ok"], results


# ───────────── estoque ─────────────

MOVE = """insert into public.stock_movements (tenant_id, unit_id, stock_item_id, delta, reason, source_type, source_id)
          values (%s, %s, %s, %s, %s, 'test', %s)"""


def move(a, delta, reason, source):
    return [a["tenant"], a["unit"], a["stock"], delta, reason, source]


def balance(db, a):
    return db.admin("select on_hand from public.stock_items where id = %s", [a["stock"]])[0][0]


def test_stock_rules(db, a):
    db.fails("23514", a["owner"], MOVE, move(a, -6, "sale", "x"))
    db.fails("23514", a["owner"], MOVE, move(a, -1, "receipt", "y"))
    db.fails("23514", a["owner"], MOVE, move(a, 1, "sale", "z"))
    db.run(a["owner"], MOVE, move(a, -2, "sale", "order-1"))
    db.fails("23505", a["owner"], MOVE, move(a, -2, "sale", "order-1"))
    assert balance(db, a) == 3
    db.fails("42501", a["owner"], "update public.stock_items set on_hand = 100 where id = %s", [a["stock"]])
    item = insert(db, a["owner"], "catalog_items", {"tenant_id": a["tenant"], "kind": "product", "name": "N", "price_cents": 1})
    db.fails("23514", a["owner"], """insert into public.stock_items (tenant_id, unit_id, catalog_item_id, on_hand)
             values (%s, %s, %s, 100)""", [a["tenant"], a["unit"], item])
    db.admin_fails("42501", "delete from public.stock_movements where id = %s", [a["movement"]])


def test_stock_never_goes_negative_under_concurrency(db, a):
    results = hammer(db, a["owner"], MOVE, [move(a, -1, "sale", f"c{i}") for i in range(20)])
    assert sorted(results) == ["23514"] * 15 + ["ok"] * 5, results
    assert balance(db, a) == 0


def test_same_stock_event_delivered_many_times_applies_once(db, a):
    results = hammer(db, a["owner"], MOVE, [move(a, -1, "sale", "evento-repetido")] * 15)
    assert results.count("ok") == 1 and set(results) <= {"ok", "23505"}, results
    assert balance(db, a) == 4


# ───────────── financeiro, mensagens, consentimento, vínculos ─────────────

ENTRY = """insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents, source_type, source_id,
           reverses_id) values (%s, %s, %s, %s, 'test', %s, %s)"""


def entry(a, direction, amount, source, reverses=None):
    return [a["tenant"], a["unit"], direction, amount, source, reverses]


def test_ledger_is_append_only_and_reversal_mirrors_the_original(db, a):
    for sql in ["update public.ledger_entries set amount_cents = 1 where id = %s",
                "delete from public.ledger_entries where id = %s"]:
        db.fails("42501", a["owner"], sql, [a["ledger"]])
        db.admin_fails("42501", sql, [a["ledger"]])
    db.admin_fails("42501", "truncate public.ledger_entries cascade")
    for bad in [entry(a, "in", 10000, "r1", a["ledger"]), entry(a, "out", 9999, "r2", a["ledger"])]:
        db.fails("23514", a["owner"], ENTRY, bad)
    db.run(a["owner"], ENTRY, entry(a, "out", 10000, "r3", a["ledger"]))
    db.fails("23505", a["owner"], ENTRY, entry(a, "out", 10000, "r4", a["ledger"]))
    reversal = str(db.admin("select id from public.ledger_entries where source_id = 'r3'")[0][0])
    db.fails("23514", a["owner"], ENTRY, entry(a, "in", 10000, "r5", reversal))
    db.fails("23514", a["owner"], ENTRY, entry(a, "in", 0, "zero"))


def test_reversal_needs_its_own_permission(db, a):
    clerk, _, _ = db.member(a["tenant"], a["owner"], 170, ["finance.read", "finance.write"])
    db.run(clerk, ENTRY, entry(a, "in", 5, "ok"))
    db.fails("42501", clerk, ENTRY, entry(a, "out", 10000, "estorno", a["ledger"]))


def test_concurrent_reversals_apply_once(db, a):
    results = hammer(db, a["owner"], ENTRY, [entry(a, "out", 10000, f"x{i}", a["ledger"]) for i in range(10)])
    assert sorted(results) == ["23505"] * 9 + ["ok"], results


def test_authorship_and_time_cannot_be_forged(db, a, b):
    ids = [
        insert(db, a["owner"], "messages", {"tenant_id": a["tenant"], "unit_id": a["unit"],
               "conversation_id": a["conversation"], "direction": "outbound", "body": "x",
               "created_by": b["owner"], "created_at": "2000-01-01"}),
        insert(db, a["owner"], "consent_records", {"tenant_id": a["tenant"], "customer_id": a["customer"],
               "purpose": "marketing", "channel": "email", "version": "1", "granted": True, "origin": "balcao",
               "recorded_by": b["owner"], "recorded_at": "2000-01-01"}),
    ]
    for table, row, who, when in [("messages", ids[0], "created_by", "created_at"),
                                  ("consent_records", ids[1], "recorded_by", "recorded_at")]:
        got = db.admin(f"select {who}::text, {when} > now() - interval '1 minute' from public.{table} where id = %s", [row])
        assert got == [(a["owner"], True)], table
        db.admin_fails("42501", f"delete from public.{table} where id = %s", [row])


def test_consent_is_per_channel_and_has_no_catch_all(db, a):
    sql = """insert into public.consent_records (tenant_id, customer_id, purpose, channel, version, granted, origin)
             values (%s, %s, 'marketing', %s, '1', true, 'balcao')"""
    for bad in ["all", "any", "", "Email"]:
        db.fails("23514", a["owner"], sql, [a["tenant"], a["customer"], bad])
    db.fails("23502", a["owner"], sql, [a["tenant"], a["customer"], None])


@pytest.mark.parametrize("table,key", [("service_requests", "request"), ("bookings", "booking")])
def test_attribution_source_cannot_be_rewritten(db, a, table, key):
    # nulo na criação continua nulo: a origem não é atribuída depois do fato
    db.fails("23514", a["owner"], f"update public.{table} set source_channel = 'marketplace' where id = %s", [a[key]])
    assert db.admin(f"select source_channel from public.{table} where id = %s", [a[key]]) == [(None,)]


def test_conversation_kind_is_closed_list(db, a):
    sql = """insert into public.conversations (tenant_id, unit_id, customer_id, channel, kind)
             values (%s, %s, %s, 'email', %s)"""
    params = [a["tenant"], a["unit"], a["customer"]]
    db.run(a["owner"], sql, params + ["recovery"])
    db.fails("23514", a["owner"], sql, params + ["spam"])


def test_external_link_must_point_to_a_real_record(db, a):
    db.fails("23503", a["owner"], """insert into public.external_links (tenant_id, entity_type, entity_id, system,
             external_id, direction, source_of_truth) values (%s, 'work_order', %s, 'erp', 'z', 'inbound', 'bortys')""",
             [a["tenant"], a["customer"]])


def test_ownership_columns_are_immutable(db, a):
    for column, value in [("id", "00000000-0000-0000-0000-000000000099"), ("created_at", "2000-01-01")]:
        db.fails("23514", a["owner"], f"update public.customers set {column} = %s where id = %s", [value, a["customer"]])
    db.fails("23514", a["owner"], "update public.work_orders set unit_id = %s where id = %s",
             [a["unit2"], a["work_order"]])


def test_payment_reference_keeps_provider_identity_and_ledger_link(db, a):
    """Referência já ligada a um lançamento não é reapontada, solta nem renomeada."""
    other = insert(db, a["owner"], "ledger_entries", {
        "tenant_id": a["tenant"], "unit_id": a["unit"], "direction": "in", "amount_cents": 5,
        "source_type": "t", "source_id": "outro"})
    link = "update public.payment_references set ledger_entry_id = %s where id = %s"
    db.run(a["owner"], link, [a["ledger"], a["payment"]])   # a primeira ligação é permitida
    for value in (other, None):
        db.fails("23514", a["owner"], link, [value, a["payment"]])
        db.admin_fails("23514", link, [value, a["payment"]])
    for change in ("external_id = 'outro'", "provider = 'outro'"):
        db.fails("23514", a["owner"], f"update public.payment_references set {change} where id = %s", [a["payment"]])
    db.run(a["owner"], "update public.payment_references set status = 'confirmed' where id = %s", [a["payment"]])
