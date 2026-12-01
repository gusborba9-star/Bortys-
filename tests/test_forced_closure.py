"""Depois do encerramento forçado, resolver pendências e voltar a operar são autorizações separadas;
orçamento aprovado sem ordem pode ser cancelado na unidade reaberta; cada encerramento efetivo é um
ciclo próprio. Cada teste cobre uma decisão ou tenta contorná-la.
"""
import json
from pathlib import Path

import psycopg
import pytest

from conftest import NEW_UNIT, PLATFORM, SUPPORT, cnpj, insert, uid
from test_cnpj import REGULARIZE, self_employed
from test_organization_limits import CLOSE, FORCE, REOPEN, RESUME, SET_LIMITS, START, limits, race
from test_unit_lifecycle import (EXTEND, approved_quote, capacity, close, expire_retention, ledger, order, row,
                                 state, status)

ROOT = Path(__file__).resolve().parents[1]
OPERATOR = uid(3)
RELEASE = "select public.platform_release_unit_operation(%s, %s, 'liberação de teste')"
REVOKE = "select public.platform_revoke_unit_operation_release(%s, %s, 'revogação de teste')"
CANCEL = "select public.cancel_approved_quote(%s, %s, %s, 'cliente desistiu')"
BLOCK = "select operation_release from public.units where id = %s"
GRANTS = "select count(*) from app.write_grants"
ISOLATIONS = ["read committed", "repeatable read", "serializable"]


def block(db, unit):
    return db.admin(BLOCK, [unit])[0][0]


def operator(db):
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'operator') on conflict do nothing",
             [OPERATOR])
    return OPERATOR


def forced(db, a, unit=None, origin="active"):
    unit = unit or a["unit2"]
    if origin == "closing":
        db.run(a["owner"], START, [a["tenant"], unit])
    db.platform(FORCE, [a["tenant"], unit])
    return unit


def refused_return(db, owner, tenant, unit):
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState, match="requires Bortys release"):
        db.run(owner, REOPEN, [tenant, unit])


def hashes(db, tenant, tables):
    return {t: db.admin(f"select md5(coalesce(string_agg(x::text, ',' order by x::text), '')) "
                        f"from public.{t} x where tenant_id = %s", [tenant])[0][0] for t in tables}


# ───────────────────────── 1. encerramento forçado e retorno à operação ─────────────────────────

@pytest.mark.parametrize("origin", ["active", "closing"])
def test_customer_cannot_return_a_force_closed_unit_to_operation(db, a, origin):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a, origin=origin)
    assert block(db, unit) == "required"
    refused_return(db, owner, t, unit)
    for _ in range(3):  # nem reabrindo para pendências, nem passando de novo pelo encerramento
        db.run(owner, RESUME, [t, unit])
        refused_return(db, owner, t, unit)
        db.fails("55000", owner, START, [t, unit])
        db.run(owner, CLOSE, [t, unit])
        refused_return(db, owner, t, unit)
    assert (state(db, unit), block(db, unit)) == ("closed", "required")


@pytest.mark.parametrize("origin", ["active", "closing"])
def test_forced_closure_leaves_no_open_deadline_for_the_customer(db, a, origin):
    """Mesmo que a unidade estivesse em encerramento com prazo correndo, a reabertura vem vencida."""
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a, origin=origin)
    closed_at = row(db, unit)[4]
    deadline = db.one(owner, RESUME, [t, unit])
    assert deadline == closed_at
    assert row(db, unit)[:2] == ("closing", True)


def test_extension_serves_pendings_only_and_does_not_survive_the_next_closure(db, a):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a)
    db.run(owner, RESUME, [t, unit])
    db.run(operator(db), EXTEND, [t, unit], aal="aal2")
    assert row(db, unit)[1] is True and block(db, unit) == "required"
    refused_return(db, owner, t, unit)
    db.run(owner, CLOSE, [t, unit])
    closed_at = row(db, unit)[4]
    assert db.one(owner, RESUME, [t, unit]) == closed_at  # o prazo prorrogado não volta


def test_release_is_a_separate_action_of_the_bortys_owner_only(db, a, b):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a)
    db.run(owner, RESUME, [t, unit])
    op = operator(db)
    for user, aal in [(owner, "aal2"), (b["owner"], "aal2"), (SUPPORT, "aal2"), (op, "aal2"),
                      (PLATFORM, "aal1"), (None, "aal2")]:
        for sql in (RELEASE, REVOKE):
            db.fails("42501", user, sql, [t, unit], aal=aal)
    for reason in [None, "", "   ", "ok"]:
        db.fails("22023", PLATFORM, "select public.platform_release_unit_operation(%s, %s, %s)",
                 [t, unit, reason], aal="aal2")
    db.fails("22023", PLATFORM, REVOKE, [t, unit], aal="aal2")  # nada a revogar
    for tenant, target in [(t, a["unit"]), (b["tenant"], unit), (t, uid(999))]:
        db.fails("22023", PLATFORM, RELEASE, [tenant, target], aal="aal2")
    assert block(db, unit) == "required"
    before = row(db, unit)
    db.platform(RELEASE, [t, unit])
    # liberar não reativa nem mexe no prazo: só permite o retorno
    assert row(db, unit) == before and block(db, unit) == "granted"
    db.fails("22023", PLATFORM, RELEASE, [t, unit], aal="aal2")
    assert db.admin("""select actor_user_id::text, reason, before ->> 'operation_release',
        after ->> 'operation_release', occurred_at is not null from public.audit_events
        where tenant_id = %s and action = 'release_operation'""", [t]) == [
        (PLATFORM, "liberação de teste", "required", "granted", True)]
    assert db.admin(GRANTS)[0][0] == 0


@pytest.mark.parametrize("origin", ["closed", "resumed"])
def test_released_unit_returns_once_and_the_release_is_consumed(db, a, origin):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a)
    if origin == "resumed":
        db.run(owner, RESUME, [t, unit])
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    assert (state(db, unit), block(db, unit)) == ("active", None)
    db.fails("22023", PLATFORM, REVOKE, [t, unit], aal="aal2")  # já usada
    db.fails("22023", PLATFORM, RELEASE, [t, unit], aal="aal2")
    close(db, a, unit)                                            # encerramento comum não bloqueia
    db.run(owner, REOPEN, [t, unit])
    forced(db, a, unit)                                           # novo forçado, nova exigência
    assert block(db, unit) == "required"
    refused_return(db, owner, t, unit)


def test_release_does_not_give_a_new_deadline(db, a):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a)
    db.platform(RELEASE, [t, unit])
    closed_at = row(db, unit)[4]
    assert db.one(owner, RESUME, [t, unit]) == closed_at


def test_a_new_forced_closure_cancels_an_unused_release(db, a):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a)
    db.run(owner, RESUME, [t, unit])
    db.platform(RELEASE, [t, unit])
    db.platform(FORCE, [t, unit])
    assert block(db, unit) == "required"
    refused_return(db, owner, t, unit)


def test_release_can_be_revoked_before_it_is_used(db, a):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a)
    db.platform(RELEASE, [t, unit])
    db.platform(REVOKE, [t, unit])
    assert block(db, unit) == "required"
    refused_return(db, owner, t, unit)
    assert db.admin("""select actor_user_id::text, reason from public.audit_events
        where tenant_id = %s and action = 'revoke_operation_release'""", [t]) == [(PLATFORM, "revogação de teste")]
    assert db.admin(GRANTS)[0][0] == 0


def test_release_does_not_bypass_capacity_or_company_rules(db, a):
    t, owner = a["tenant"], a["owner"]
    limits(db, t, units=2)
    unit = forced(db, a)
    expire_retention(db, unit)
    other = db.new_unit(t, owner, "no lugar")
    db.platform(RELEASE, [t, unit])
    db.fails("53400", owner, REOPEN, [t, unit])
    close(db, a, other)
    expire_retention(db, other)
    db.run(owner, REOPEN, [t, unit])


def test_freeing_the_slot_is_not_a_release(db, a):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a)
    db.platform("select public.platform_release_unit_slot(%s, %s, 'vaga de teste')", [t, unit])
    assert block(db, unit) == "required"
    refused_return(db, owner, t, unit)


def test_no_path_changes_the_block_without_the_named_function(db, a):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a)
    for sql in ["update public.units set operation_release = null where id = %s",
                "update public.units set operation_release = 'granted' where id = %s",
                "select app.grant_write('units', %s, 'operation_release')"]:
        db.fails("42501", owner, sql, [unit])
        db.fails("42501", PLATFORM, sql, [unit], aal="aal2")
    # nem uma gravação direta de manutenção contorna o gatilho
    for value in (None, "granted"):
        db.admin("update public.units set operation_release = %s where id = %s", [value, unit])
        assert block(db, unit) == "required"
    db.admin_fails("55000", "update public.units set state = 'active' where id = %s", [unit])
    db.admin_fails("55000", "update public.units set state = 'active', operation_release = null where id = %s",
                   [unit])
    db.admin("update public.units set state = 'closing', closing_deadline = now() + interval '9 days' "
             "where id = %s", [unit])
    assert row(db, unit)[3] <= db.admin("select clock_timestamp()")[0][0]
    db.admin_fails("55000", "update public.units set state = 'active' where id = %s", [unit])
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'owner') on conflict do nothing", [owner])
    db.fails("42501", owner, RELEASE, [t, unit])  # sem segundo fator, nem sendo equipe


def test_a_unit_is_never_born_blocked_and_active_units_carry_no_block(db, a):
    new = db.admin("""insert into public.units (tenant_id, legal_entity_id, name, tax_id, operation_release)
        select tenant_id, legal_entity_id, 'nova', %s, 'required' from public.units where id = %s
        returning operation_release""", [cnpj(a["tax_root"], "0900"), a["unit"]])
    assert new == [(None,)]
    db.admin("update public.units set operation_release = 'required' where id = %s", [a["unit"]])
    assert block(db, a["unit"]) is None


@pytest.mark.parametrize("isolation", ISOLATIONS)
def test_revocation_and_return_cannot_both_win(db, a, isolation):
    t, owner = a["tenant"], a["owner"]
    unit = forced(db, a)
    db.platform(RELEASE, [t, unit])
    results = race(db, [(owner, REOPEN, [t, unit]), (PLATFORM, REVOKE, [t, unit])], isolation)
    assert results.count("ok") == 1, results
    if results[0] == "ok":
        assert (state(db, unit), block(db, unit)) == ("active", None)
    else:
        assert (state(db, unit), block(db, unit)) == ("closed", "required")


# autônomo só tem uma operação: criar outra unidade seria voltar a operar sem a Bortys

def blocked_self_employed(db, n):
    owner, t, entity = self_employed(db, n)
    unit = str(db.one(owner, NEW_UNIT, [t, "Banca", None, None]))
    db.platform(FORCE, [t, unit])
    expire_retention(db, unit)
    return owner, t, entity, unit


def test_self_employed_cannot_replace_a_force_closed_unit(db):
    owner, t, entity, unit = blocked_self_employed(db, 960)
    for released in (False, True):
        if released:
            db.platform(RELEASE, [t, unit])
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState, match="requires Bortys release"):
            db.run(owner, NEW_UNIT, [t, "Outra", None, None])
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState, match="requires Bortys release"):
            db.run(owner, REGULARIZE, [t, entity, cnpj("88888888")])
    db.fails("53400", owner, "select public.create_legal_entity(%s, 'Outra')", [t])
    db.run(owner, REOPEN, [t, unit])
    assert block(db, unit) is None
    db.run(owner, REGULARIZE, [t, entity, cnpj("88888888")])


def test_self_employed_after_a_normal_closing_is_not_affected(db):
    owner, t, entity = self_employed(db, 961)
    unit = str(db.one(owner, NEW_UNIT, [t, "Banca", None, None]))
    db.run(owner, START, [t, unit])
    db.run(owner, CLOSE, [t, unit])
    expire_retention(db, unit)
    db.run(owner, NEW_UNIT, [t, "Outra", None, None])


def test_company_may_still_open_another_establishment(db, a):
    """Comportamento declarado: o bloqueio é da unidade; outro estabelecimento segue o contratado."""
    unit = forced(db, a)
    db.new_unit(a["tenant"], a["owner"], "terceira")
    assert block(db, unit) == "required"
    db.fails("55000", a["owner"], NEW_UNIT, [a["tenant"], "mesma", None, cnpj(a["tax_root"], "0002")])


def test_contract_declares_who_releases(db):
    spec = json.loads((ROOT / "contracts" / "state-machines.json").read_text())["unitLifecycle"]["forcedClosure"]
    assert spec["column"] == "units.operation_release"
    assert (spec["release"]["function"], spec["release"]["platformRoles"]) == (
        "platform_release_unit_operation", ["owner"])
    assert (spec["revoke"]["function"], spec["revoke"]["platformRoles"]) == (
        "platform_revoke_unit_operation_release", ["owner"])
    values = db.admin("""select pg_get_constraintdef(oid) from pg_constraint
        where conrelid = 'public.units'::regclass and pg_get_constraintdef(oid) like '%%operation_release%%'""")
    for value in spec["values"]:
        assert any(f"'{value}'" in v for (v,) in values)


# ───────────────────────── 2. orçamento aprovado sem ordem de serviço ─────────────────────────

def resumed_with_quote(db, a, steps=None):
    t = a["tenant"]
    quote = approved_quote(db, a)
    if steps is not None:
        order(db, a, quote, steps)
    db.platform(FORCE, [t, a["unit"]])
    db.run(a["owner"], RESUME, [t, a["unit"]])
    return quote


QUOTE = """select status, total_cents, currency, approved_at, approved_by::text, valid_until
           from public.quotes where id = %s"""
MONEY = ["ledger_entries", "payment_references", "post_closure_operations", "quote_lines", "work_orders",
         "unit_closures"]


def approved_pendings(db, a):
    return [i["id"] for i in db.admin("select app.unit_pending_items(%s, %s)",
                                      [a["tenant"], a["unit"]])[0][0]["approved_quotes"]]


def test_cancelling_ends_the_pending_item_and_keeps_approval_and_money(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = approved_quote(db, a)
    # sinal já recebido sobre o orçamento: continua exatamente como está
    ledger(db, a, amount_cents=2000, source_type="quote", source_id=quote)
    db.platform(FORCE, [t, unit])
    db.run(owner, RESUME, [t, unit])
    before = db.admin(QUOTE, [quote])[0]
    assert before[0] == "approved" and before[3] is not None and before[4] == owner
    money = hashes(db, t, MONEY)
    assert quote in approved_pendings(db, a)
    record = db.one(owner, CANCEL, [t, unit, quote])
    assert db.admin(QUOTE, [quote])[0] == ("cancelled",) + before[1:]
    assert approved_pendings(db, a) == []
    assert hashes(db, t, MONEY) == money
    assert db.admin("""select id, unit_id::text, quote_id::text, reason, actor_id::text,
        occurred_at > now() - interval '1 minute' from public.quote_cancellations where tenant_id = %s""", [t]) \
        == [(record, unit, quote, "cliente desistiu", owner, True)]
    trail = db.admin("""select payload ->> 'from', payload ->> 'to' from public.outbox_events
        where tenant_id = %s and aggregate_id = %s order by occurred_at, payload ->> 'from' desc""", [t, quote])
    assert ("sent", "approved") in trail and ("approved", "cancelled") in trail
    assert db.admin(GRANTS)[0][0] == 0


def test_cancelled_quote_never_becomes_an_order_again(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = resumed_with_quote(db, a)
    db.run(owner, CANCEL, [t, unit, quote])
    values = {"tenant_id": t, "unit_id": unit, "customer_id": a["customer"], "quote_id": quote}
    for _ in range(2):
        with pytest.raises(psycopg.Error) as err:
            insert(db, owner, "work_orders", values)
        assert err.value.sqlstate in ("23514", "55000")
        if block(db, unit) == "required":
            db.platform(RELEASE, [t, unit])
            db.run(owner, REOPEN, [t, unit])  # operando de novo, o orçamento continua cancelado
    db.fails("23514", owner, "insert into public.work_orders (tenant_id, unit_id, customer_id, quote_id) "
                             "values (%s, %s, %s, %s)", [t, unit, a["customer"], quote])
    db.fails("23514", owner, "update public.work_orders set quote_id = %s where id = %s",
             [quote, a["work_order"]])
    for value in ("approved", "sent", "draft"):
        db.fails("23514", owner, "update public.quotes set status = %s where id = %s", [value, quote])
    assert state(db, unit) == "active"


def test_the_unit_closes_after_the_pending_items_are_resolved(db, a):
    t, unit, owner = a["tenant"], a["unit2"], a["owner"]
    quote = approved_quote(db, a, unit)
    db.platform(FORCE, [t, unit])
    db.run(owner, RESUME, [t, unit])
    db.fails("55000", owner, CLOSE, [t, unit])
    db.run(owner, CANCEL, [t, unit, quote])
    db.run(owner, CLOSE, [t, unit])
    assert state(db, unit) == "closed"


@pytest.mark.parametrize("situation", ["active", "closing", "closed", "released_active"])
def test_cancellation_is_refused_outside_overdue_or_resolution_closing(db, a, situation):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = approved_quote(db, a)
    if situation == "closing":
        db.run(owner, START, [t, unit])
    elif situation != "active":
        db.platform(FORCE, [t, unit])
        if situation == "released_active":
            db.platform(RELEASE, [t, unit])
            db.run(owner, REOPEN, [t, unit])
    before = hashes(db, t, ["quotes", "quote_cancellations"] + MONEY)
    db.fails("55000", owner, CANCEL, [t, unit, quote])
    # o caminho genérico não existe em estado nenhum
    sql = "update public.quotes set status = 'cancelled' where id = %s"
    with pytest.raises(psycopg.Error) as err:
        db.run(owner, sql, [quote])
    assert err.value.sqlstate in ("23514", "55000")
    db.admin_fails("23514", sql, [quote])
    assert hashes(db, t, ["quotes", "quote_cancellations"] + MONEY) == before


@pytest.mark.parametrize("steps", [[], ["in_progress"], ["in_progress", "done"], ["cancelled"]])
def test_quote_that_originated_an_order_is_not_cancelled(db, a, steps):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = resumed_with_quote(db, a, steps)
    db.fails("22023", owner, CANCEL, [t, unit, quote])
    assert db.admin(QUOTE, [quote])[0][0] == "approved"


def test_cancellation_refuses_everything_else_and_changes_nothing(db, a, b):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    elsewhere = approved_quote(db, a, a["unit2"])
    quote = approved_quote(db, a)
    db.platform(FORCE, [t, unit])
    db.run(owner, RESUME, [t, unit])
    draft = a["quote"]
    for target in (draft, elsewhere, uid(999), None):
        db.fails("22023", owner, CANCEL, [t, unit, target])
    for reason in (None, "", "    ", "ok"):
        db.fails("22023", owner, "select public.cancel_approved_quote(%s, %s, %s, %s)", [t, unit, quote, reason])
    writer, _, _ = db.member(t, owner, 900, ["quotes.read", "quotes.write", "units.manage", "finance.write"])
    elsewhere_only, _, _ = db.member(t, owner, 901, ["quotes.approve", "quotes.read"], unit=a["unit2"])
    before = hashes(db, t, ["quotes", "quote_cancellations"] + MONEY)
    for user in (writer, elsewhere_only, b["owner"], PLATFORM, None):
        db.fails("42501", user, CANCEL, [t, unit, quote], aal="aal2")
        db.fails("42501", user, CANCEL, [t, unit, uid(999)], aal="aal2")  # não revela o que existe
    db.fails("42501", owner, CANCEL, [t, None, quote])
    db.fails("22023", b["owner"], CANCEL, [b["tenant"], unit, quote])  # unidade alheia não existe lá
    db.fails("55000", b["owner"], CANCEL, [b["tenant"], b["unit"], quote])  # a própria está operando
    assert hashes(db, t, ["quotes", "quote_cancellations"] + MONEY) == before


def test_cancellation_needs_the_sales_module(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = resumed_with_quote(db, a)
    db.platform("select public.platform_set_entitlement(%s, 'sales', now() - interval '1 second', 'motivo de teste')", [t])
    db.fails("42501", owner, CANCEL, [t, unit, quote])


def test_who_only_approves_may_approve_and_cancel(db, a):
    """Aprovar grava a aprovação sem exigir permissão de edição; cancelar usa a mesma autoridade."""
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    approver, _, _ = db.member(t, owner, 902, ["quotes.read", "quotes.approve"], unit=unit)
    base = {"tenant_id": t, "unit_id": unit}
    quote = insert(db, owner, "quotes", {**base, "customer_id": a["customer"]})
    insert(db, owner, "quote_lines", {**base, "quote_id": quote, "description": "x", "quantity": 1,
                                      "unit_price_cents": 300})
    db.run(owner, "update public.quotes set status = 'sent', valid_until = now() + interval '1 day' "
                  "where id = %s", [quote])
    db.run(approver, "update public.quotes set status = 'approved' where id = %s", [quote])
    assert db.admin(QUOTE, [quote])[0][4] == approver
    db.platform(FORCE, [t, unit])
    db.run(owner, RESUME, [t, unit])
    db.run(approver, CANCEL, [t, unit, quote])
    assert db.admin(QUOTE, [quote])[0][4] == approver


def test_the_approval_record_cannot_be_forged_or_edited(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    forged = {"approved_at": "2001-01-01 00:00+00", "approved_by": uid(777)}
    quote = insert(db, owner, "quotes", {"tenant_id": t, "unit_id": unit, "customer_id": a["customer"], **forged})
    assert db.admin(QUOTE, [quote])[0][3:5] == (None, None)
    edit = "update public.quotes set approved_by = %s, approved_at = now() where id = %s"
    db.run(owner, edit, [uid(777), quote])
    assert db.admin(QUOTE, [quote])[0][3:5] == (None, None)
    insert(db, owner, "quote_lines", {"tenant_id": t, "unit_id": unit, "quote_id": quote, "description": "x",
                                      "quantity": 1, "unit_price_cents": 5})
    db.run(owner, "update public.quotes set status = 'sent', valid_until = now() + interval '1 day', "
                  "approved_by = %s where id = %s", [uid(777), quote])
    assert db.admin(QUOTE, [quote])[0][3:5] == (None, None)
    db.fails("23514", owner, edit, [uid(777), quote])
    db.fails("23514", owner, "update public.quotes set status = 'approved', approved_by = %s where id = %s",
             [uid(777), quote])
    status(db, a, "quotes", quote, "approved")
    stamped = db.admin(QUOTE, [quote])[0]
    assert stamped[4] == owner and stamped[3].year >= 2025
    db.fails("23514", owner, edit, [uid(777), quote])
    db.admin_fails("23514", "update public.quotes set approved_by = %s, approved_at = null where id = %s",
                   [uid(777), quote])
    assert db.admin(QUOTE, [quote])[0] == stamped


def test_cancellation_records_are_read_only(db, a, b):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = resumed_with_quote(db, a)
    other = approved_quote(db, a, a["unit2"])
    db.run(owner, CANCEL, [t, unit, quote])
    forge = ("insert into public.quote_cancellations (tenant_id, unit_id, quote_id, reason, actor_id) "
             "values (%s, %s, %s, 'forjado aqui', %s)")
    db.fails("42501", owner, forge, [t, a["unit2"], other, owner])
    for sql in ("update public.quote_cancellations set reason = 'outro motivo'",
                "delete from public.quote_cancellations"):
        db.fails("42501", owner, sql)
        db.admin_fails("42501", sql)
    db.admin_fails("42501", "truncate public.quote_cancellations")
    db.admin_fails("23505", forge, [t, unit, quote, owner])
    reader, _, _ = db.member(t, owner, 903, ["quotes.read"], unit=unit)
    outsider, _, _ = db.member(t, owner, 904, ["quotes.read"], unit=a["unit2"])
    count = "select count(*) from public.quote_cancellations"
    assert (db.one(owner, count), db.one(reader, count)) == (1, 1)
    assert (db.one(outsider, count), db.one(b["owner"], count)) == (0, 0)


@pytest.mark.parametrize("isolation", ISOLATIONS)
def test_concurrent_cancellations_produce_one_record(db, a, isolation):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = resumed_with_quote(db, a)
    results = race(db, [(owner, CANCEL, [t, unit, quote]) for _ in range(6)], isolation)
    if isolation != "read committed":  # recusa: um retrato antigo não veria a ordem recém-gravada
        assert set(results) == {"0A000"}, results
        assert db.admin("select count(*) from public.quote_cancellations where tenant_id = %s", [t])[0][0] == 0
        return
    assert results.count("ok") == 1, results
    assert set(results) <= {"ok", "22023", "40001"}, results
    assert db.admin("select count(*) from public.quote_cancellations where tenant_id = %s", [t])[0][0] == 1


def test_contract_declares_the_named_cancellation(db):
    spec = json.loads((ROOT / "contracts" / "state-machines.json").read_text())["machines"]["quotes"]
    assert spec["namedTransitions"] == [{
        "from": "approved", "to": "cancelled", "function": "cancel_approved_quote", "permission": "quotes.approve",
        "unit": "closing_resolution_only_or_overdue", "requires": "no_work_order"}]
    assert not any(t["from"] == "approved" for t in spec["transitions"])
    assert db.admin("""select count(*) from app.state_transitions
                       where machine = 'quotes' and from_state = 'approved'""")[0][0] == 0


# ───────────────────────── 3. cada encerramento efetivo é um ciclo ─────────────────────────

CYCLES = """select forced, resolution_only, closing_started_at, closing_deadline, closed_at, retain_until,
                   closed_by::text, reason
            from public.unit_closures where unit_id = %s order by closed_at"""


def test_each_effective_closure_opens_its_own_window_and_keeps_its_history(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    limits(db, t, units=2)
    full = (2, 1, 1, 0)
    close(db, a, unit)                      # ciclo 1: normal
    first = db.admin(CYCLES, [unit])
    assert capacity(db, owner, t) == full
    db.run(owner, RESUME, [t, unit])
    assert capacity(db, owner, t) == (2, 2, 0, 0)
    db.run(owner, CLOSE, [t, unit])         # ciclo 2: fim da reabertura para pendências
    second = db.admin(CYCLES, [unit])
    assert capacity(db, owner, t) == full
    db.run(owner, REOPEN, [t, unit])
    db.run(owner, START, [t, unit])
    db.admin("update public.units set closing_started_at = now() - interval '20 days' where id = %s", [unit])
    db.platform(FORCE, [t, unit])           # ciclo 3: forçado, pedido antigo
    third = db.admin(CYCLES, [unit])
    assert capacity(db, owner, t) == full
    assert second[:1] == first and third[:2] == second          # ciclos anteriores intactos
    assert [(c[0], c[1]) for c in third] == [(False, False), (False, True), (True, False)]
    closed = [c[4] for c in third]
    assert closed == sorted(set(closed))
    for c in third:
        assert (c[5] - c[4]).total_seconds() == 30 * 86400     # conta do encerramento, não do pedido
        assert c[6] in (owner, PLATFORM)
    assert (third[2][6], third[2][7]) == (PLATFORM, "encerramento de teste")
    assert (third[2][4] - third[2][2]).days >= 19              # o pedido era bem anterior
    assert row(db, unit)[4:] == (third[2][4], third[2][5])      # a unidade mostra o ciclo vigente
    assert db.admin("select count(*) from public.units where tenant_id = %s", [t])[0][0] == 2
    db.fails("53400", owner, NEW_UNIT, db.unit_args(t))


def test_authorizations_between_cycles_stay_audited(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    forced(db, a, unit)
    db.run(owner, RESUME, [t, unit])
    db.platform(EXTEND, [t, unit])
    db.run(owner, CLOSE, [t, unit])
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    close(db, a, unit)
    db.platform("select public.platform_release_unit_slot(%s, %s, 'vaga de teste')", [t, unit])
    named = db.admin("""select action, actor_user_id::text, reason from public.audit_events
        where tenant_id = %s and entity_id = %s and reason is not null order by id""", [t, unit])
    assert named == [("force_close", PLATFORM, "encerramento de teste"), ("extend_closing", PLATFORM, "acerto"),
                     ("release_operation", PLATFORM, "liberação de teste"),
                     ("release_slot", PLATFORM, "vaga de teste")]
    states = db.admin("""select before ->> 'state', after ->> 'state', actor_user_id::text
        from public.audit_events where tenant_id = %s and entity_id = %s and entity_type = 'units'
          and before ->> 'state' is distinct from after ->> 'state' and action = 'update' order by id""", [t, unit])
    assert [s[:2] for s in states] == [("active", "closed"), ("closed", "closing"), ("closing", "closed"),
                                       ("closed", "active"), ("active", "closing"), ("closing", "closed")]
    assert [s[2] for s in states] == [PLATFORM, owner, owner, owner, owner, owner]
    cycles = db.admin(CYCLES, [unit])
    assert len(cycles) == 3
    # liberar a vaga depois não reescreve a janela registrada no ciclo
    assert cycles[-1][5] > row(db, unit)[5]


def test_self_employed_cannot_return_through_an_older_unit(db):
    """Uma unidade antiga, encerrada normalmente, não serve de atalho enquanto outra está bloqueada."""
    owner, t, _ = self_employed(db, 962)
    old = str(db.one(owner, NEW_UNIT, [t, "Antiga", None, None]))
    db.run(owner, START, [t, old])
    db.run(owner, CLOSE, [t, old])
    expire_retention(db, old)
    unit = str(db.one(owner, NEW_UNIT, [t, "Atual", None, None]))
    db.platform(FORCE, [t, unit])
    expire_retention(db, unit)
    refused_return(db, owner, t, old)
    db.run(owner, RESUME, [t, old])       # resolver pendências continua possível
    refused_return(db, owner, t, old)
    db.run(owner, CLOSE, [t, old])
    expire_retention(db, old)
    db.platform(RELEASE, [t, unit])
    refused_return(db, owner, t, old)     # a liberação é da unidade liberada
    db.run(owner, REOPEN, [t, unit])
    db.run(owner, START, [t, unit])
    db.run(owner, CLOSE, [t, unit])
    expire_retention(db, unit)
    db.run(owner, REOPEN, [t, old])


def test_work_order_keeps_the_quote_that_originated_it(db, a):
    """Desligar a ordem do orçamento faria parecer que ele nunca gerou uma."""
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote, other = approved_quote(db, a), approved_quote(db, a, amount=100)
    record = order(db, a, quote, ["cancelled"])
    open_order = order(db, a, other)
    for target, value in [(record, None), (open_order, None), (open_order, quote)]:
        sql = "update public.work_orders set quote_id = %s where id = %s"
        db.fails("23514", owner, sql, [value, target])
        db.admin_fails("23514", sql, [value, target])
    late = approved_quote(db, a, amount=200)
    db.run(owner, "update public.work_orders set quote_id = %s where id = %s", [late, a["work_order"]])
    db.platform(FORCE, [t, unit])
    db.run(owner, RESUME, [t, unit])
    for used in (quote, other, late):
        db.fails("22023", owner, CANCEL, [t, unit, used])
