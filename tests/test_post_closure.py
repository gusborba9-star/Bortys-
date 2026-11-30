"""Unidade encerrada: só operações nomeadas, ligadas a registros que já existem.

Cada teste tenta usar a exceção para escrever o que não deveria.
"""
import threading
import uuid

import psycopg
import pytest

from conftest import PLATFORM, insert, uid
from test_organization_limits import CLOSE, FORCE, RELEASE, REOPEN, START, UNIT_TABLES, attempts_on_unit, race
from test_unit_lifecycle import approved_quote, ledger, order, status

REVERSE = "select public.post_closure_reverse(%s, %s, %s, %s, 'acerto de teste', %s)::text"
RESTORE = "select public.post_closure_restore(%s, %s, %s, 'acerto de teste', %s)::text"
RECEIPT = "select public.post_closure_record_receipt(%s, %s, %s, 'acerto de teste', %s)::text"
REGISTER = "select public.post_closure_register_payment(%s, %s, %s, 'manual', %s, 'acerto de teste', %s)::text"
SETTLE = "select public.post_closure_settle_payment(%s, %s, %s, %s, 'acerto de teste', %s)::text"
LINK = "select public.post_closure_link_payment(%s, %s, %s, %s, 'acerto de teste', %s)::text"


def key():
    return f"chave-{uuid.uuid4()}"


def closed(db, a, forced=True):
    """Encerra a unidade deixando uma ordem concluída ainda sem recebimento."""
    done = order(db, a, approved_quote(db, a), ["in_progress", "done"])
    db.platform(FORCE, [a["tenant"], a["unit"]])
    return done


def calls(a, done, entry=None):
    """Uma chamada válida de cada operação."""
    t, u = a["tenant"], a["unit"]
    entry = entry or a["ledger"]
    return {
        "reverse": (REVERSE, [t, u, entry, "chargeback", key()]),
        "record_receipt": (RECEIPT, [t, u, done, key()]),
        "register_payment": (REGISTER, [t, u, entry, "ext-" + key(), key()]),
        "settle_payment": (SETTLE, [t, u, a["payment"], "confirmed", key()]),
        "link_payment": (LINK, [t, u, a["payment"], entry, key()]),
    }


def snapshot(db, tenant):
    tables = UNIT_TABLES + ["post_closure_operations", "audit_events"]
    return {table: db.admin(f"select md5(coalesce(string_agg(x::text, ',' order by x::text), '')) "
                            f"from public.{table} x where tenant_id = %s", [tenant])[0][0] for table in tables}


def test_closed_unit_has_no_generic_write_even_for_the_owner(db, a):
    t, owner = a["tenant"], a["owner"]
    done = closed(db, a)
    item = insert(db, owner, "catalog_items", {"tenant_id": t, "kind": "product", "name": "p2", "price_cents": 1})
    attempts = attempts_on_unit(a)
    attempts["stock_items"]["catalog_item_id"] = item
    base = {"tenant_id": t, "unit_id": a["unit"]}
    # mesmo as gravações que valeriam durante o encerramento
    extra = [("ledger_entries", {**base, "direction": "out", "amount_cents": 10000, "source_type": "t",
                                 "source_id": "r", "reverses_id": a["ledger"]}),
             ("ledger_entries", {**base, "direction": "in", "amount_cents": 7000, "source_type": "work_order",
                                 "source_id": done}),
             ("payment_references", {**base, "ledger_entry_id": a["ledger"], "provider": "manual",
                                     "external_id": "d1"}),
             ("stock_movements", {**base, "stock_item_id": a["stock"], "delta": -1, "reason": "adjustment",
                                  "source_type": "t", "source_id": "a"})]
    for table, values in list(attempts.items()) + extra:
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            insert(db, owner, table, values)
    for sql, record in [("update public.payment_references set status = 'confirmed' where id = %s", a["payment"]),
                        ("update public.payment_references set ledger_entry_id = %s where id = %s", None),
                        ("update public.conversations set status = 'closed' where id = %s", a["conversation"])]:
        params = [record] if record else [a["ledger"], a["payment"]]
        db.fails("55000", owner, sql, params)


def test_named_operations_do_exactly_one_linked_write(db, a):
    t, owner = a["tenant"], a["owner"]
    done = closed(db, a)
    counts = lambda: {x: db.admin(f"select count(*) from public.{x} where tenant_id = %s", [t])[0][0]
                      for x in UNIT_TABLES}
    before = counts()
    receipt = db.one(owner, RECEIPT, [t, a["unit"], done, key()])
    assert db.run(owner, "select direction, amount_cents, source_id from public.ledger_entries where id = %s",
                  [receipt]) == [("in", 7000, done)]
    payment = db.one(owner, REGISTER, [t, a["unit"], receipt, "gw-1", key()])
    db.one(owner, SETTLE, [t, a["unit"], payment, "confirmed", key()])
    dispute = db.one(owner, REVERSE, [t, a["unit"], receipt, "chargeback", key()])
    assert db.run(owner, """select direction, amount_cents, reverses_id::text from public.ledger_entries
                            where id = %s""", [dispute]) == [("out", 7000, receipt)]
    won = db.one(owner, RESTORE, [t, a["unit"], dispute, key()])
    assert db.run(owner, "select direction, amount_cents from public.ledger_entries where id = %s", [won]) \
        == [("in", 7000)]
    db.one(owner, SETTLE, [t, a["unit"], payment, "refunded", key()])
    db.one(owner, LINK, [t, a["unit"], a["payment"], a["ledger"], key()])
    after = counts()
    assert {x: after[x] - before[x] for x in after if after[x] != before[x]} \
        == {"ledger_entries": 3, "payment_references": 1}
    trail = db.run(owner, """select kind, actor_id::text = %s, reason, source_id is not null
        from public.post_closure_operations order by occurred_at""", [owner])
    assert [r[0] for r in trail] == ["record_receipt", "register_payment", "settle_payment", "reverse",
                                     "restore", "settle_payment", "link_payment"]
    assert all(r[1:] == (True, "acerto de teste", True) for r in trail)
    assert db.admin("select count(*) from app.write_grants")[0][0] == 0


def test_repeating_a_request_returns_the_same_result_and_writes_nothing(db, a):
    owner = a["owner"]
    done = closed(db, a)
    for name, (sql, params) in calls(a, done).items():
        if name == "link_payment":
            continue
        first = db.one(owner, sql, params)
        before = snapshot(db, a["tenant"])
        assert db.one(owner, sql, params) == first, name
        assert snapshot(db, a["tenant"]) == before, name


def test_same_effect_with_another_key_is_refused(db, a):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    done = closed(db, a)
    db.one(owner, RECEIPT, [t, u, done, key()])
    dispute = db.one(owner, REVERSE, [t, u, a["ledger"], "chargeback", key()])
    db.one(owner, RESTORE, [t, u, dispute, key()])
    db.one(owner, REGISTER, [t, u, a["ledger"], "gw-2", key()])
    db.one(owner, SETTLE, [t, u, a["payment"], "confirmed", key()])
    db.one(owner, LINK, [t, u, a["payment"], a["ledger"], key()])
    before = snapshot(db, t)
    for state, sql, params in [
        ("23505", RECEIPT, [t, u, done, key()]),
        ("23505", REVERSE, [t, u, a["ledger"], "refund", key()]),
        ("23505", RESTORE, [t, u, dispute, key()]),
        ("23505", REGISTER, [t, u, a["ledger"], "gw-2", key()]),
        ("22023", SETTLE, [t, u, a["payment"], "confirmed", key()]),
        ("23514", SETTLE, [t, u, a["payment"], "pending", key()]),
        ("22023", LINK, [t, u, a["payment"], a["ledger"], key()]),
    ]:
        db.fails(state, owner, sql, params)
    assert snapshot(db, t) == before


def test_a_key_cannot_be_reused_for_something_else(db, a):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    done = closed(db, a)
    used = key()
    db.one(owner, REVERSE, [t, u, a["ledger"], "refund", used])
    db.platform(FORCE, [t, a["unit2"]])
    for sql, params in [(REVERSE, [t, u, a["ledger"], "chargeback", used]),
                        (REVERSE, [t, u, str(uuid.uuid4()), "refund", used]),
                        (REVERSE, [t, a["unit2"], a["ledger"], "refund", used]),
                        (RECEIPT, [t, u, done, used])]:
        db.fails("22023", owner, sql, params)


def test_operations_only_reach_existing_records_of_that_unit(db, a, b):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    done_elsewhere = insert(db, owner, "work_orders", {"tenant_id": t, "unit_id": a["unit2"],
                                                       "customer_id": a["customer"]})
    closed(db, a)
    db.platform(FORCE, [t, a["unit2"]])
    ghost = str(uuid.uuid4())
    before = snapshot(db, t), snapshot(db, b["tenant"])
    for foreign in (ghost, b["ledger"], b["payment"], b["work_order"]):
        for sql, params in [(REVERSE, [t, u, foreign, "refund", key()]),
                            (RESTORE, [t, u, foreign, key()]),
                            (RECEIPT, [t, u, foreign, key()]),
                            (REGISTER, [t, u, foreign, "x", key()]),
                            (SETTLE, [t, u, foreign, "confirmed", key()]),
                            (LINK, [t, u, a["payment"], foreign, key()])]:
            db.fails("22023", owner, sql, params)
    # registros de outra unidade da mesma conta
    for sql, params in [(REVERSE, [t, a["unit2"], a["ledger"], "refund", key()]),
                        (SETTLE, [t, a["unit2"], a["payment"], "confirmed", key()]),
                        (RECEIPT, [t, u, done_elsewhere, key()])]:
        db.fails("22023", owner, sql, params)
    # sem recebimento para o que não foi concluído com valor aprovado
    db.fails("22023", owner, RECEIPT, [t, u, a["work_order"], key()])
    assert (snapshot(db, t), snapshot(db, b["tenant"])) == before


def test_only_a_charged_back_receipt_can_be_restored(db, a):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    expense = ledger(db, a, direction="out")
    expense_back = ledger(db, a, direction="in", reverses_id=expense, source_type="chargeback")
    sale = ledger(db, a)
    refund = ledger(db, a, direction="out", reverses_id=sale, source_type="refund")
    closed(db, a)
    own_refund = db.one(owner, REVERSE, [t, u, a["ledger"], "refund", key()])
    for record in (a["ledger"], sale, expense, expense_back, refund, own_refund):
        db.fails("22023", owner, RESTORE, [t, u, record, key()])


def test_reversal_inputs_are_validated(db, a):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    closed(db, a)
    for kind in (None, "sale", "bonus"):
        db.fails("22023", owner, REVERSE, [t, u, a["ledger"], kind, key()])
    for bad_key in (None, "", "curta", "x" * 201):
        db.fails("22023", owner, REVERSE, [t, u, a["ledger"], "refund", bad_key])
    for reason in (None, "", "    ", "ok"):
        db.fails("22023", owner, "select public.post_closure_reverse(%s, %s, %s, 'refund', %s, %s)",
                 [t, u, a["ledger"], reason, key()])
    reversal = db.one(owner, REVERSE, [t, u, a["ledger"], "refund", key()])
    db.fails("23514", owner, REVERSE, [t, u, reversal, "refund", key()])  # estorno de estorno


def test_active_unit_must_use_the_regular_operations(db, a):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    done = order(db, a, approved_quote(db, a), ["in_progress", "done"])
    before = snapshot(db, t)
    for sql, params in calls(a, done).values():
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState, match="unit is operating"):
            db.run(owner, sql, params)
    assert snapshot(db, t) == before


@pytest.mark.parametrize("steps", [[], ["in_progress"], ["in_progress", "waiting"], ["cancelled"]])
def test_closed_unit_receives_only_for_a_concluded_order(db, a, steps):
    unfinished = order(db, a, approved_quote(db, a), steps)
    db.platform(FORCE, [a["tenant"], a["unit"]])
    before = snapshot(db, a["tenant"])
    db.fails("22023", a["owner"], RECEIPT, [a["tenant"], a["unit"], unfinished, key()])
    assert snapshot(db, a["tenant"]) == before


def test_closing_unit_accepts_the_named_operations_too(db, a):
    owner = a["owner"]
    done = order(db, a, approved_quote(db, a), ["in_progress", "done"])
    db.run(owner, START, [a["tenant"], a["unit"]])
    for name, (sql, params) in calls(a, done).items():
        if name != "link_payment":
            db.one(owner, sql, params)
    assert db.admin("select count(*) from app.write_grants")[0][0] == 0


def test_replay_still_answers_after_the_unit_reopens(db, a):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    closed(db, a)
    params = [t, u, a["ledger"], "refund", key()]
    first = db.one(owner, REVERSE, params)
    db.platform(RELEASE, [t, u])
    db.run(owner, REOPEN, [t, u])
    assert db.one(owner, REVERSE, params) == first
    db.fails("55000", owner, REGISTER, [t, u, a["ledger"], "n", key()])


def test_authorization_is_specific_and_comes_before_any_lookup(db, a, b):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    done = closed(db, a)
    all_finance = ["finance.read", "finance.write", "finance.reverse"]
    without, _, _ = db.member(t, owner, 900, all_finance)  # financeiro completo, sem a permissão própria
    only_post, _, _ = db.member(t, owner, 901, ["finance.post_closure"])
    no_reverse, _, _ = db.member(t, owner, 902, ["finance.post_closure", "finance.write", "finance.read"])
    other_unit, _, _ = db.member(t, owner, 903, all_finance + ["finance.post_closure"], unit=a["unit2"])
    right, _, _ = db.member(t, owner, 904, all_finance + ["finance.post_closure"], unit=u)
    before = snapshot(db, t)
    for user in (without, only_post, other_unit, b["owner"], PLATFORM, None):
        for sql, params in calls(a, done).values():
            db.fails("42501", user, sql, params, aal="aal2")
    for user in (b["owner"], without):  # alvo real, falso ou unidade falsa respondem igual
        answers = set()
        for unit, entry in [(u, a["ledger"]), (u, str(uuid.uuid4())), (str(uuid.uuid4()), a["ledger"]),
                            (None, a["ledger"])]:
            with pytest.raises(psycopg.Error) as err:
                db.run(user, REVERSE, [t, unit, entry, "refund", key()])
            answers.add((err.value.sqlstate, err.value.diag.message_primary))
        assert len(answers) == 1, answers
    # sem a permissão de estorno: nem estornar, nem restaurar, nem marcar como reembolsado
    for sql, params in [(REVERSE, [t, u, a["ledger"], "refund", key()]),
                        (RESTORE, [t, u, a["ledger"], key()]),
                        (SETTLE, [t, u, a["payment"], "refunded", key()])]:
        db.fails("42501", no_reverse, sql, params)
    assert snapshot(db, t) == before
    db.one(no_reverse, RECEIPT, [t, u, done, key()])
    reversal_key = key()
    reversal = db.one(right, REVERSE, [t, u, a["ledger"], "refund", reversal_key])
    # repetir também exige a mesma autorização
    for user in (no_reverse, without, b["owner"]):
        db.fails("42501", user, REVERSE, [t, u, a["ledger"], "refund", reversal_key])
    assert db.one(owner, REVERSE, [t, u, a["ledger"], "refund", reversal_key]) == reversal


def test_permission_alone_gives_no_write_in_a_closed_unit(db, a):
    t, u = a["tenant"], a["unit"]
    closed(db, a)
    user, _, _ = db.member(t, a["owner"], 905, ["finance.post_closure"])
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        insert(db, user, "ledger_entries", {"tenant_id": t, "unit_id": u, "direction": "in", "amount_cents": 1,
                                            "source_type": "t", "source_id": "z"})


def test_disabled_finance_or_suspended_account_blocks_the_operations(db, a):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    closed(db, a)
    db.run(owner, "select public.set_tenant_module(%s, 'finance', false)", [t])
    db.fails("42501", owner, REVERSE, [t, u, a["ledger"], "refund", key()])
    db.run(owner, "select public.set_tenant_module(%s, 'finance', true)", [t])
    db.platform("select public.platform_set_tenant_status(%s, 'suspended', 'teste de suspensão')", [t])
    db.fails("42501", owner, REVERSE, [t, u, a["ledger"], "refund", key()])


def test_the_record_of_operations_is_private_and_immutable(db, a, b):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    closed(db, a)
    db.one(owner, REVERSE, [t, u, a["ledger"], "refund", key()])
    plain, _, _ = db.member(t, owner, 906, ["units.manage"])
    count = "select count(*) from public.post_closure_operations"
    assert db.one(owner, count) == 1 and db.one(plain, count) == 0 and db.one(b["owner"], count) == 0
    for sql in ["delete from public.post_closure_operations", "update public.post_closure_operations set reason = 'x'",
                "insert into public.post_closure_operations (tenant_id) values (gen_random_uuid())",
                "select app.post_closure_begin(gen_random_uuid(), gen_random_uuid(), 'x', 'x', 'x', '{}', false)",
                "select app.post_closure_finish(gen_random_uuid(), gen_random_uuid(), 'x', 'x', 'x', '{}', 'x', "
                "gen_random_uuid(), 'x', gen_random_uuid(), 'insert')",
                "select app.closing_allows('ledger_entries', 'INSERT', null, '{}', false)"]:
        db.fails("42501", owner, sql)
    for sql in ["delete from public.post_closure_operations", "update public.post_closure_operations set reason = 'xxxxxx'",
                "truncate public.post_closure_operations"]:
        db.admin_fails("42501", sql)


def test_a_failed_operation_leaves_no_authorization_behind(db, a):
    """Uma falha desfaz a autorização; ela não serve para a gravação direta seguinte."""
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    closed(db, a)
    with db.session(owner) as conn:
        conn.execute(REVERSE, [t, u, a["ledger"], "refund", key()])
        with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
            conn.execute(REVERSE, [t, u, a["ledger"], "refund", key()])
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState), conn.transaction():
            conn.execute("""insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents,
                source_type, source_id) values (%s, %s, 'in', 1, 't', 'depois')""", [t, u])
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState), conn.transaction():
            conn.execute("update public.payment_references set status = 'confirmed' where id = %s", [a["payment"]])
    assert db.admin("select count(*) from app.write_grants")[0][0] == 0


@pytest.mark.parametrize("isolation", ["read committed", "repeatable read", "serializable"])
@pytest.mark.parametrize("same_key", [True, False])
def test_concurrent_requests_produce_one_effect(db, a, isolation, same_key):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    done = closed(db, a)
    shared = key()
    results = race(db, [(owner, RECEIPT, [t, u, done, shared if same_key else key()]) for _ in range(8)], isolation)
    assert results.count("ok") >= 1, results
    if not same_key:
        assert results.count("ok") == 1, results
    assert set(results) <= {"ok", "23505", "40001"}, results
    if same_key and isolation == "read committed":
        assert results == ["ok"] * 8, results  # repetição segura
    assert db.admin("select count(*) from public.ledger_entries where source_id = %s", [done])[0][0] == 1
    assert db.admin("select count(*) from public.post_closure_operations where tenant_id = %s", [t])[0][0] == 1


def test_reopening_waits_for_a_settlement_in_progress(db, a):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    closed(db, a)
    db.platform(RELEASE, [t, u])
    outcome = []

    def reopen():
        db.run(owner, REOPEN, [t, u])
        outcome.append("ok")

    with db.connect(autocommit=False) as conn:
        conn.execute("set local role authenticated")
        conn.execute("select set_config('request.jwt.claims', %s, true)", [f'{{"sub": "{owner}"}}'])
        conn.execute(REVERSE, [t, u, a["ledger"], "refund", key()])
        th = threading.Thread(target=reopen)
        th.start()
        th.join(timeout=1.5)
        assert th.is_alive()
        conn.commit()
    th.join(timeout=30)
    assert outcome == ["ok"]
