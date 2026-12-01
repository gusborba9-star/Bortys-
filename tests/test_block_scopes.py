"""Alcance do bloqueio forçado (unidade, empresa legal, conta) e cancelamento de orçamento aprovado no
encerramento comum com prazo vencido. Cada teste cobre uma decisão ou tenta contorná-la.
"""
import contextlib
import json
import threading
import time
from pathlib import Path

import psycopg
import pytest

from conftest import NEW_UNIT, PLATFORM, SUPPORT, cnpj, insert, uid
from test_cnpj import REGULARIZE, self_employed
from test_forced_closure import CANCEL, MONEY, QUOTE, hashes, operator
from test_organization_limits import CLOSE, FORCE, RELEASE, REOPEN, RESUME, START, limits, second_company
from test_unit_lifecycle import EXTEND, approved_quote, close, order, overdue, state, status

ROOT = Path(__file__).resolve().parents[1]
SCOPED = "select public.platform_close_unit(%s, %s, 'fraude em análise', %s)"
SHARED = "select public.platform_close_unit(%s, %s, 'fraude em análise', %s, %s)"
LIFT = "select public.platform_release_operation_block(%s, %s, 'análise concluída')"
UNDO = "select public.platform_revoke_operation_block_release(%s, %s, 'surgiu fato novo')"
REACH = "select public.platform_close_unit(%s, %s, 'fraude em análise', 'unit', true)"  # CNPJ em outra conta
BLOCKS = "select id::text, scope, situation from public.platform_operation_blocks(%s)"
PROVISION = "select public.platform_provision_tenant('Nova', %s, %s, 3, 5, 2, %s, %s)"
NEW_ENTITY = "select public.create_legal_entity(%s, 'Nova Ltda', %s)"
OTHER_ROOT = "30000003"
SCOPES = ["unit", "legal_entity", "account"]


def force(db, a, scope, unit=None, shared=None):
    unit = unit or a["unit2"]
    db.platform(SHARED, [a["tenant"], unit, scope, shared])
    return unit


def blocks(db, tenant):
    return db.run(PLATFORM, BLOCKS, [tenant], aal="aal2")


def the_block(db, tenant):
    rows = blocks(db, tenant)
    assert len(rows) == 1, rows
    return rows[0][0]


def situation(db, tenant):
    return [r[2] for r in blocks(db, tenant)]


def denied(db, user, sql, params=None, **kw):
    message = db.fails("55000", user, sql, params, **kw)
    assert ("blocked" in message or "requires Bortys release" in message
            or "tax id requires verification by Bortys" in message), message
    return message


def allowed(db, user, sql, params=None, **kw):
    """Executa dentro de uma transação desfeita: prova que passaria, sem gastar liberação nem vaga."""
    with pytest.raises(Rollback):
        with db.session(user, **kw) as conn:
            conn.execute(sql, params)
            raise Rollback


class Rollback(Exception):
    pass


def provision(db, slug, owner, root=None, kind="company"):
    return str(db.platform(PROVISION, [slug, owner, kind, root])[0][0])


def refused_provision(db, slug, owner, root=None, kind="company"):
    denied(db, PLATFORM, PROVISION, [slug, owner, kind, root], aal="aal2")


def flags(db, tenant):
    return {r[0] for r in db.admin("select account_blocked from public.units where tenant_id = %s", [tenant])}


def new_unit_args(a, root=None, branch="0009"):
    return [a["tenant"], "Nova", None, cnpj(root or a["tax_root"], branch)]


def unit_of(db, owner, tenant, root, branch="0001"):
    """Registra a raiz numa conta (empresa legal nova) e abre uma unidade com ela."""
    limits(db, tenant)
    entity = str(db.one(owner, NEW_ENTITY, [tenant, root]))
    unit = str(db.one(owner, NEW_UNIT, [tenant, "Com a raiz", entity, cnpj(root, branch)]))
    return entity, unit


def commercial(a, unit=None):
    base = {"tenant_id": a["tenant"], "unit_id": unit or a["unit"]}
    customer = a["customer"]
    return {
        "service_requests": {**base, "customer_id": customer, "summary": "x"},
        "quotes": {**base, "customer_id": customer},
        "work_orders": {**base, "customer_id": customer},
        "conversations": {**base, "customer_id": customer, "channel": "phone"},
        "bookings": {**base, "resource_id": a["resource"], "customer_id": customer, "status": "confirmed",
                     "starts_at": "2032-01-10 10:00+00", "ends_at": "2032-01-10 11:00+00"},
        "resources": {**base, "name": "nova"},
        "ledger_entries": {**base, "direction": "in", "amount_cents": 500, "source_type": "venda", "source_id": "9"},
        "payment_references": {**base, "provider": "manual", "external_id": "p-9"},
    }


def refused_insert(db, user, table, values):
    cols = ", ".join(values)
    marks = ", ".join(["%s"] * len(values))
    message = db.fails("55000", user, f"insert into public.{table} ({cols}) values ({marks})", list(values.values()))
    assert "account is blocked" in message or "unit is closing" in message, message


# ───────────────────────── escolha do alcance e autoridade ─────────────────────────

def test_unit_scope_is_the_default_and_creates_no_wider_block(db, a):
    t, owner = a["tenant"], a["owner"]
    db.platform(FORCE, [t, a["unit2"]])
    assert blocks(db, t) == [] and flags(db, t) == {False}
    assert db.admin("select block_scope from public.unit_closures where unit_id = %s", [a["unit2"]]) == [("unit",)]
    db.new_unit(t, owner, "outra")
    insert(db, owner, "service_requests", commercial(a)["service_requests"])
    close(db, a, db.new_unit(t, owner, "comum"))
    assert db.admin("select count(*) from public.unit_closures where tenant_id = %s and not forced "
                    "and block_scope is not null", [t])[0][0] == 0


@pytest.mark.parametrize("scope", SCOPES)
def test_scope_is_recorded_and_audited_with_the_reason(db, a, scope):
    t = a["tenant"]
    force(db, a, scope)
    assert db.admin("select block_scope, reason from public.unit_closures where unit_id = %s", [a["unit2"]]) == [
        (scope, "fraude em análise")]
    assert db.admin("""select actor_user_id::text, after ->> 'block_scope', reason from public.audit_events
        where tenant_id = %s and action = 'force_close'""", [t]) == [(PLATFORM, scope, "fraude em análise")]
    audit = db.admin("""select actor_user_id::text, after ->> 'scope', reason from public.audit_events
        where tenant_id = %s and action = 'block_operations'""", [t])
    assert audit == ([] if scope == "unit" else [(PLATFORM, scope, "fraude em análise")])
    assert [r[1:] for r in blocks(db, t)] == ([] if scope == "unit" else [(scope, "active")])


@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_only_the_bortys_owner_applies_a_wider_block(db, a, scope):
    t, unit = a["tenant"], a["unit2"]
    op = operator(db)
    for user, aal in [(op, "aal2"), (SUPPORT, "aal2"), (a["owner"], "aal2"), (PLATFORM, "aal1"), (None, "aal2")]:
        db.fails("42501", user, SCOPED, [t, unit, scope], aal=aal)
    assert state(db, unit) == "active" and blocks(db, t) == [] and flags(db, t) == {False}
    db.run(op, SCOPED, [t, unit, "unit"], aal="aal2")  # o operador continua podendo o da unidade
    assert state(db, unit) == "closed"


def test_invalid_scope_or_reason_closes_nothing(db, a):
    t, unit = a["tenant"], a["unit2"]
    for scope in [None, "", "tenant", "ACCOUNT", "unit "]:
        db.fails("22023", PLATFORM, SCOPED, [t, unit, scope], aal="aal2")
        db.fails("42501", a["owner"], SCOPED, [t, unit, scope], aal="aal2")  # autoriza antes de validar
    for scope in SCOPES:
        db.fails("22023", PLATFORM, "select public.platform_close_unit(%s, %s, ' ', %s)", [t, unit, scope],
                 aal="aal2")
    assert state(db, unit) == "active" and blocks(db, t) == []


def test_closed_unit_accepts_wider_blocks_without_new_closure_or_retention(db, a):
    t = a["tenant"]
    unit = a["unit2"]
    close(db, a, unit)
    before = db.admin("select retain_until, closing_deadline from public.units where tenant_id = %s and id = %s",
                      [t, unit])
    for scope in ["legal_entity", "account"]:
        db.platform(SCOPED, [t, unit, scope])
    db.fails("22023", PLATFORM, SCOPED, [t, uid(999), "legal_entity"], aal="aal2")
    assert state(db, unit) == "closed"
    assert db.admin("select retain_until, closing_deadline from public.units where tenant_id = %s and id = %s",
                    [t, unit]) == before
    assert len(blocks(db, t)) == 2 and flags(db, t) == {True}


# ───────────────────────── empresa legal ─────────────────────────

def test_entity_block_refuses_opening_and_reopening_in_that_company_only(db, a):
    t, owner = a["tenant"], a["owner"]
    other = second_company(db, a)
    resting = db.new_unit(t, owner, "Parada")
    close(db, a, resting)
    leaving = db.new_unit(t, owner, "Saindo")
    db.run(owner, START, [t, leaving])
    force(db, a, "legal_entity")
    denied(db, owner, NEW_UNIT, [t, "Nova", entity_of_a(db, a), cnpj(a["tax_root"], "0009")])
    denied(db, owner, REOPEN, [t, resting])   # reativar uma encerrada pelo caminho comum
    denied(db, owner, REOPEN, [t, leaving])   # desistir de um encerramento em curso
    db.run(owner, RESUME, [t, resting])       # resolver pendências continua possível
    denied(db, owner, REOPEN, [t, resting])
    # quem já operava segue operando; a outra empresa legal não é afetada
    insert(db, owner, "service_requests", commercial(a)["service_requests"])
    assert flags(db, t) == {False}
    db.new_unit(t, owner, "Loja B2", other["entity"])
    close(db, a, other["unit"])
    db.run(owner, REOPEN, [t, other["unit"]])
    allowed(db, owner, NEW_ENTITY, [t, OTHER_ROOT])


def entity_of_a(db, a):
    return str(db.admin("select legal_entity_id from public.units where id = %s", [a["unit"]])[0][0])


def test_entity_block_follows_the_tax_root_into_other_registrations(db, a, b):
    force(db, a, "legal_entity")
    t, owner, root = b["tenant"], b["owner"], a["tax_root"]
    denied(db, owner, NEW_ENTITY, [t, root])
    blank = str(db.one(owner, NEW_ENTITY, [t, None]))
    denied(db, owner, "select public.update_legal_entity(%s, %s, 'x', %s, true)", [t, blank, root])
    spare = str(db.one(owner, NEW_ENTITY, [t, OTHER_ROOT]))
    target = str(db.one(owner, NEW_UNIT, [t, "Corrigível", spare, cnpj(OTHER_ROOT, "0001")]))
    # nem a Bortys, por correção em outra conta, sem antes liberar
    denied(db, PLATFORM, "select public.platform_correct_tax_root(%s, %s, %s, '{}', 'correção', true)",
           [t, blank, root], aal="aal2")
    denied(db, PLATFORM, "select public.platform_correct_tax_root(%s, %s, %s, %s, 'correção', true)",
           [t, spare, root, json.dumps({target: cnpj(root, "0007")})], aal="aal2")
    refused_provision(db, "mesma-raiz", uid(700), root)
    assert db.admin("select count(*) from public.legal_entities where tax_root = %s", [root])[0][0] == 1
    assert db.admin("select count(*) from public.tenants where slug = 'mesma-raiz'")[0][0] == 0


def test_entity_block_and_new_accounts_of_the_same_owner(db, a):
    force(db, a, "legal_entity")
    owner = a["owner"]
    refused_provision(db, "sem-raiz", owner)                           # não dá para saber que é outra empresa
    refused_provision(db, "autonomo", owner, kind="self_employed")
    provision(db, "outra-empresa", owner, OTHER_ROOT)                  # outra empresa de verdade
    provision(db, "terceiro", uid(701))


def test_entity_block_of_a_self_employed_reaches_any_new_account_of_the_person(db):
    owner, t, _ = self_employed(db, 960)
    unit = str(db.one(owner, NEW_UNIT, [t, "Única", None, None]))
    db.platform(SCOPED, [t, unit, "legal_entity"])
    for slug, root, kind in [("n1", None, "self_employed"), ("n2", OTHER_ROOT, "company"), ("n3", None, "company")]:
        refused_provision(db, slug, owner, root, kind)
    provision(db, "alheio", uid(702), OTHER_ROOT)
    denied(db, owner, REGULARIZE, [t, str(db.admin(
        "select id from public.legal_entities where tenant_id = %s", [t])[0][0]), cnpj("40000004")])


def test_co_owner_added_after_the_block_is_covered_and_the_original_stays_covered(db, a):
    t, owner = a["tenant"], a["owner"]
    force(db, a, "account")
    partner, membership, _ = db.member(t, owner, 720, ["units.manage"])
    owner_role = str(db.admin("select id from public.roles where tenant_id = %s and is_owner", [t])[0][0])
    allowed(db, PLATFORM, PROVISION, ["s1", partner, "company", OTHER_ROOT], aal="aal2")  # ainda não é dono
    db.run(owner, "select public.assign_role(%s, %s, %s, null)", [t, membership, owner_role])
    refused_provision(db, "s2", partner, OTHER_ROOT)
    # o dono original sai da conta: continua identificado pelo retrato do bloqueio
    first = str(db.admin("select id from public.memberships where tenant_id = %s and user_id = %s",
                         [t, owner])[0][0])
    db.run(partner, "select public.set_membership_status(%s, %s, 'revoked')", [t, first])
    refused_provision(db, "s3", owner, OTHER_ROOT)


# ───────────────────────── conta ─────────────────────────

def test_account_block_refuses_every_opening_registration_and_reopening(db, a, b):
    t, owner = a["tenant"], a["owner"]
    other = second_company(db, a)
    close(db, a, other["unit"])
    force(db, a, "account")
    assert flags(db, t) == {True} and flags(db, b["tenant"]) == {False}
    denied(db, owner, NEW_UNIT, [t, "x", entity_of_a(db, a), cnpj(a["tax_root"], "0009")])
    denied(db, owner, NEW_ENTITY, [t, OTHER_ROOT])
    denied(db, owner, NEW_ENTITY, [t, None])
    denied(db, owner, REOPEN, [t, other["unit"]])
    db.run(owner, START, [t, a["unit"]])
    denied(db, owner, REOPEN, [t, a["unit"]])
    for slug, root, kind in [("c1", None, "company"), ("c2", OTHER_ROOT, "company"),
                             ("c3", None, "self_employed")]:
        refused_provision(db, slug, owner, root, kind)
    refused_provision(db, "c4", uid(703), a["tax_root"])
    provision(db, "c5", uid(704), "50000005")
    # a outra conta segue normal, menos com o CNPJ bloqueado
    db.new_unit(b["tenant"], b["owner"], "normal")
    denied(db, b["owner"], NEW_ENTITY, [b["tenant"], a["tax_root"]])
    insert(db, b["owner"], "service_requests", commercial(b, b["unit"])["service_requests"])


@pytest.mark.parametrize("table", list(commercial({"tenant": "", "unit": "", "customer": "", "resource": ""})))
def test_account_block_stops_new_commercial_operations_in_active_units(db, a, table):
    owner = a["owner"]
    force(db, a, "account")
    assert state(db, a["unit"]) == "active"
    refused_insert(db, owner, table, commercial(a)[table])


def test_account_block_stops_commitments_on_what_already_exists(db, a):
    owner = a["owner"]
    approved = approved_quote(db, a)
    base = {"tenant_id": a["tenant"], "unit_id": a["unit"]}
    sent = insert(db, owner, "quotes", {**base, "customer_id": a["customer"]})
    insert(db, owner, "quote_lines", {**base, "quote_id": sent, "description": "item", "quantity": 1,
                                      "unit_price_cents": 100})
    db.run(owner, "update public.quotes set status = 'sent', valid_until = now() + interval '1 day' where id = %s",
           [sent])
    force(db, a, "account")
    for sql, target in [
        ("update public.quotes set status = 'approved' where id = %s", sent),
        ("update public.quotes set status = 'sent', valid_until = now() + interval '1 day' where id = %s", a["quote"]),
        ("update public.quote_lines set quantity = 5 where id = %s", a["line"]),
        ("delete from public.quote_lines where id = %s", a["line"]),
        ("update public.work_orders set quote_id = %s where id = '" + a["work_order"] + "'", approved),
        ("update public.bookings set starts_at = starts_at + interval '1 day', "
         "ends_at = ends_at + interval '1 day' where id = %s", a["booking"]),
    ]:
        db.fails("55000", owner, sql, [target])
    refused_insert(db, owner, "work_orders", {**base, "customer_id": a["customer"], "quote_id": approved})
    # a unidade está operando: o cancelamento especial não vale nela
    db.fails("55000", owner, CANCEL, [a["tenant"], a["unit"], approved])


def test_account_block_still_lets_the_account_resolve_what_exists(db, a):
    t, owner = a["tenant"], a["owner"]
    force(db, a, "account")
    for sql, target in [
        ("update public.work_orders set status = 'in_progress' where id = %s", a["work_order"]),
        ("update public.work_orders set status = 'done' where id = %s", a["work_order"]),
        ("update public.bookings set status = 'cancelled' where id = %s", a["booking"]),
        ("update public.quotes set status = 'cancelled' where id = %s", a["quote"]),
        ("update public.payment_references set status = 'confirmed' where id = %s", a["payment"]),
    ]:
        assert db.run(owner, sql, [target]) == 1, sql
    base = {"tenant_id": t, "unit_id": a["unit"]}
    insert(db, owner, "messages", {**base, "conversation_id": a["conversation"], "direction": "outbound",
                                   "body": "retorno"})
    insert(db, owner, "ledger_entries", {**base, "direction": "out", "amount_cents": 10000, "source_type": "x",
                                         "source_id": "1", "reverses_id": a["ledger"]})
    insert(db, owner, "customers", {"tenant_id": t, "name": "cadastro não é operação comercial"})
    assert db.run(owner, "update public.conversations set status = 'closed' where id = %s",
                  [a["conversation"]]) == 1


def test_account_block_does_not_leak_through_a_normal_closing(db, a):
    """Em encerramento comum o aprovado ainda ganharia ordem; sob bloqueio de conta, não."""
    t, owner = a["tenant"], a["owner"]
    quote = approved_quote(db, a)
    force(db, a, "account")
    db.run(owner, START, [t, a["unit"]])
    refused_insert(db, owner, "work_orders", {"tenant_id": t, "unit_id": a["unit"], "customer_id": a["customer"],
                                              "quote_id": quote})
    overdue(db, a["unit"])
    db.run(owner, CANCEL, [t, a["unit"], quote])  # vencido, a conta resolve
    assert db.admin(QUOTE, [quote])[0][0] == "cancelled"


def test_blocked_account_can_still_close_and_resume_its_units(db, a):
    t, owner = a["tenant"], a["owner"]
    force(db, a, "account")
    unit = db.admin("select id::text from public.units where id = %s", [a["unit2"]])[0][0]
    db.run(owner, RESUME, [t, unit])
    db.run(owner, CLOSE, [t, unit])
    assert state(db, unit) == "closed" and flags(db, t) == {True}


# ───────────────────────── liberação no mesmo alcance ─────────────────────────

@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_only_the_bortys_owner_releases_or_revokes_a_wider_block(db, a, b, scope):
    t = a["tenant"]
    force(db, a, scope)
    block = the_block(db, t)
    op = operator(db)
    for user, aal in [(op, "aal2"), (SUPPORT, "aal2"), (a["owner"], "aal2"), (PLATFORM, "aal1"), (None, "aal2")]:
        for sql in (LIFT, UNDO):
            db.fails("42501", user, sql, [t, block], aal=aal)
    for reason in [None, "", "ok"]:
        db.fails("22023", PLATFORM, "select public.platform_release_operation_block(%s, %s, %s)",
                 [t, block, reason], aal="aal2")
    db.fails("22023", PLATFORM, UNDO, [t, block], aal="aal2")  # nada a revogar
    for tenant, target in [(b["tenant"], block), (t, uid(999)), (t, None)]:
        db.fails("22023", PLATFORM, LIFT, [tenant, target], aal="aal2")
    assert situation(db, t) == ["active"]
    db.platform(LIFT, [t, block])
    assert situation(db, t) == ["released"]
    db.fails("22023", PLATFORM, LIFT, [t, block], aal="aal2")
    assert db.admin("""select actor_user_id::text, reason, after ->> 'scope' from public.audit_events
        where tenant_id = %s and action = 'release_operation_block'""", [t]) == [
        (PLATFORM, "análise concluída", scope)]
    assert db.admin("select count(*) from app.write_grants")[0][0] == 0


@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_releasing_the_block_does_not_release_the_closed_unit_and_vice_versa(db, a, scope):
    t, owner = a["tenant"], a["owner"]
    unit = force(db, a, scope)
    block = the_block(db, t)
    db.platform(RELEASE, [t, unit])            # só a unidade: o bloqueio amplo continua
    denied(db, owner, REOPEN, [t, unit])
    assert db.admin("select operation_release from public.units where id = %s", [unit])[0][0] == "granted"
    db.platform("select public.platform_revoke_unit_operation_release(%s, %s, 'só o amplo')", [t, unit])
    db.platform(LIFT, [t, block])              # só o amplo: a unidade continua exigindo a dela
    message = denied(db, owner, REOPEN, [t, unit])
    assert "return to operation" in message
    assert situation(db, t) == ["released"]    # tentativa recusada não gasta a liberação
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    assert state(db, unit) == "active" and situation(db, t) == ["used"] and flags(db, t) == {False}
    db.fails("22023", PLATFORM, UNDO, [t, block], aal="aal2")
    db.fails("22023", PLATFORM, LIFT, [t, block], aal="aal2")


@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_unused_block_release_can_be_revoked(db, a, scope):
    t, owner = a["tenant"], a["owner"]
    force(db, a, scope)
    block = the_block(db, t)
    db.platform(LIFT, [t, block])
    allowed(db, owner, NEW_UNIT, new_unit_args(a))  # desfeito: não conta como uso
    db.platform(UNDO, [t, block])
    assert situation(db, t) == ["active"] and flags(db, t) == {scope == "account"}
    denied(db, owner, NEW_UNIT, new_unit_args(a))
    assert db.admin("""select reason from public.audit_events where tenant_id = %s
        and action = 'revoke_operation_block_release'""", [t]) == [("surgiu fato novo",)]


@pytest.mark.parametrize("use", ["open_unit", "new_account"])
def test_first_use_of_an_entity_release_makes_it_final(db, a, use):
    t, owner = a["tenant"], a["owner"]
    force(db, a, "legal_entity")
    block = the_block(db, t)
    db.platform(LIFT, [t, block])
    insert(db, owner, "service_requests", commercial(a)["service_requests"])  # não dependia da liberação
    assert situation(db, t) == ["released"]
    if use == "open_unit":
        db.run(owner, NEW_UNIT, new_unit_args(a))
    else:
        provision(db, "depois", owner)
    assert situation(db, t) == ["used"]
    db.fails("22023", PLATFORM, UNDO, [t, block], aal="aal2")


def test_closed_unit_can_receive_a_unit_block_without_a_new_closure_cycle(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    close(db, a, unit)
    before = db.admin("""select retain_until, closing_deadline, closed_at,
        (select count(*) from public.unit_closures c where c.tenant_id = u.tenant_id and c.unit_id = u.id)
        from public.units u where id = %s""", [unit])
    db.platform(SCOPED, [t, unit, "unit"])
    after = db.admin("""select retain_until, closing_deadline, closed_at, operation_release,
        (select count(*) from public.unit_closures c where c.tenant_id = u.tenant_id and c.unit_id = u.id)
        from public.units u where id = %s""", [unit])
    assert after == [(before[0][0], before[0][1], before[0][2], "required", before[0][3])]
    assert state(db, unit) == "closed"
    db.fails("55000", owner, REOPEN, [t, unit])
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    assert state(db, unit) == "active"
    assert db.admin("""select count(*) from public.audit_events
        where tenant_id = %s and entity_type = 'units' and entity_id = %s
          and action = 'block_closed_unit'""", [t, unit]) == [(1,)]


def test_closed_unit_can_receive_a_wider_block_without_reopening_or_changing_retention(db, a):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    close(db, a, unit)
    before = db.admin("""select retain_until, closing_deadline, closed_at,
        (select count(*) from public.unit_closures c where c.tenant_id = u.tenant_id and c.unit_id = u.id)
        from public.units u where id = %s""", [unit])
    db.platform(SCOPED, [t, unit, "legal_entity"])
    block = the_block(db, t)
    after = db.admin("""select retain_until, closing_deadline, closed_at, operation_release,
        (select count(*) from public.unit_closures c where c.tenant_id = u.tenant_id and c.unit_id = u.id)
        from public.units u where id = %s""", [unit])
    assert after == [(before[0][0], before[0][1], before[0][2], "required", before[0][3])]
    assert state(db, unit) == "closed" and situation(db, t) == ["active"]
    db.fails("55000", owner, REOPEN, [t, unit])
    db.platform(RELEASE, [t, unit])
    db.platform(LIFT, [t, block])
    db.run(owner, REOPEN, [t, unit])
    assert state(db, unit) == "active" and situation(db, t) == ["used"]


def test_operator_cannot_apply_a_new_block_to_an_already_closed_unit(db, a):
    t, unit = a["tenant"], a["unit2"]
    close(db, a, unit)
    op = operator(db)
    db.fails("42501", op, SCOPED, [t, unit, "unit"], aal="aal2")
    assert state(db, unit) == "closed"
    assert db.admin("select operation_release from public.units where id = %s", [unit]) == [(None,)]


def block_closed(db, tenant, unit, scope="unit"):
    db.platform(SHARED, [tenant, unit, scope, True])  # a resposta só pesa com CNPJ em outra conta


def closed_self_employed(db, n):
    """Autônomo com a única unidade encerrada normalmente, sem nenhum bloqueio."""
    owner, t, _ = self_employed(db, n)
    unit = str(db.one(owner, NEW_UNIT, [t, "Única", None, None]))
    db.run(owner, START, [t, unit])
    db.run(owner, CLOSE, [t, unit])
    return owner, t, unit


def hand_over(db, tenant, owner, n):
    """O proprietário passa a conta a outra pessoa e sai."""
    heir, membership, _ = db.member(tenant, owner, n, ["units.manage"])
    db.run(owner, "select public.assign_role(%s, %s, %s, null)", [tenant, membership, role_of_owner(db, tenant)])
    db.run(heir, "select public.set_membership_status(%s, %s, 'revoked')",
           [tenant, membership_of(db, tenant, owner)])
    return heir


def test_block_on_a_closed_unit_remembers_who_owned_the_account(db):
    owner, t, unit = closed_self_employed(db, 971)
    block_closed(db, t, unit)
    heir = hand_over(db, t, owner, 731)
    for user, slug in [(owner, "q1"), (heir, "q2")]:
        refused_provision(db, slug, user, OTHER_ROOT)
    db.platform(RELEASE, [t, unit])
    refused_provision(db, "q3", owner, OTHER_ROOT)  # liberada e ainda não usada
    db.run(heir, REOPEN, [t, unit])
    provision(db, "q4", owner, OTHER_ROOT)


@pytest.mark.parametrize("how", ["force_again", "block_again"])
def test_owners_of_a_closed_unit_block_follow_later_decisions(db, how):
    owner, t, unit = closed_self_employed(db, 972)
    block_closed(db, t, unit)
    heir = hand_over(db, t, owner, 732)
    if how == "force_again":
        db.run(heir, RESUME, [t, unit])
        db.platform(FORCE, [t, unit])
    else:
        db.platform(RELEASE, [t, unit])
        block_closed(db, t, unit)
    refused_provision(db, "r1", owner, OTHER_ROOT)


@pytest.mark.parametrize("scope", ["unit", "account"])
def test_block_on_a_closed_unit_does_not_revive_owners_of_a_finished_cycle(db, scope):
    owner, t, _ = self_employed(db, 973)
    unit = str(db.one(owner, NEW_UNIT, [t, "Única", None, None]))
    db.platform(FORCE, [t, unit])
    heir = hand_over(db, t, owner, 733)
    db.platform(RELEASE, [t, unit])
    db.run(heir, REOPEN, [t, unit])
    db.run(heir, START, [t, unit])
    db.run(heir, CLOSE, [t, unit])
    block_closed(db, t, unit, scope)
    refused_provision(db, "s1", heir, OTHER_ROOT)
    provision(db, "s2", owner, OTHER_ROOT)


def test_block_on_a_closed_unit_reaches_a_registration_released_earlier(db, a, b):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    twin = twins(db, a, b)
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    db.run(b["owner"], START, [b["tenant"], twin])
    db.run(b["owner"], CLOSE, [b["tenant"], twin])
    db.run(owner, START, [t, unit])
    db.run(owner, REOPEN, [t, unit])  # sem bloqueio novo, o retorno anterior continua valendo
    db.run(owner, START, [t, unit])
    block_closed(db, b["tenant"], twin)
    denied(db, owner, REOPEN, [t, unit])


def test_closed_unit_block_decisions_are_private_and_immutable(db):
    owner, t, unit = closed_self_employed(db, 974)
    block_closed(db, t, unit)
    assert db.admin("select owner_ids::text[], reason from public.closed_unit_blocks where unit_id = %s",
                    [unit]) == [([owner], "fraude em análise")]
    for sql in ["select * from public.closed_unit_blocks", "delete from public.closed_unit_blocks",
                "select * from app.last_unit_block(gen_random_uuid(), gen_random_uuid())"]:
        db.fails("42501", owner, sql, aal="aal2")
    for sql in ["delete from public.closed_unit_blocks", "truncate public.closed_unit_blocks",
                "update public.closed_unit_blocks set owner_ids = '{}'"]:
        db.admin_fails("42501", sql)
    assert db.admin("""select count(*) from public.audit_events
        where tenant_id = %s and entity_type = 'closed_unit_blocks'""", [t]) == [(1,)]


def test_third_party_cannot_use_or_consume_another_account_release(db, a, b):
    t = a["tenant"]
    force(db, a, "legal_entity")
    block = the_block(db, t)
    db.platform(LIFT, [t, block])
    # A liberação de A não autoriza uma conta de titular distinto só porque compartilha a raiz.
    db.fails("55000", b["owner"], NEW_ENTITY, [b["tenant"], a["tax_root"]])
    db.fails("55000", PLATFORM, PROVISION,
             ["terceiro-release", b["owner"], "company", a["tax_root"]], aal="aal2")
    assert situation(db, t) == ["released"]
    db.platform(UNDO, [t, block])
    assert situation(db, t) == ["active"]
    assert db.admin("select used_at from public.operation_blocks where tenant_id = %s and id = %s",
                    [t, block]) == [(None,)]


def test_existing_account_of_a_frozen_owner_can_use_and_consume_the_release(db, a):
    t, owner, root = a["tenant"], a["owner"], a["tax_root"]
    same_owner_tenant = provision(db, "same-owner", owner, root)
    entity = str(db.admin(
        "select id from public.legal_entities where tenant_id = %s and tax_root = %s",
        [same_owner_tenant, root])[0][0])
    force(db, a, "legal_entity", shared=True)
    block = the_block(db, t)
    db.platform(LIFT, [t, block])
    db.run(owner, NEW_UNIT, [same_owner_tenant, "Nova unidade", entity, cnpj(root, "0013")])
    assert situation(db, t) == ["used"]
    db.fails("22023", PLATFORM, UNDO, [t, block], aal="aal2")


@pytest.mark.parametrize("use", ["service_requests", "quotes", "work_orders", "conversations", "bookings",
                                 "ledger_entries"])
def test_first_commercial_operation_uses_an_account_release(db, a, use):
    t, owner = a["tenant"], a["owner"]
    force(db, a, "account")
    block = the_block(db, t)
    db.platform(LIFT, [t, block])
    assert flags(db, t) == {False}
    # resolver o que existe não gasta a liberação
    db.run(owner, "update public.work_orders set status = 'in_progress' where id = %s", [a["work_order"]])
    db.run(owner, "update public.bookings set status = 'cancelled' where id = %s", [a["booking"]])
    assert situation(db, t) == ["released"]
    insert(db, owner, use, commercial(a)[use])
    assert situation(db, t) == ["used"]
    db.fails("22023", PLATFORM, UNDO, [t, block], aal="aal2")
    assert db.admin("""select count(*) from public.audit_events where tenant_id = %s
        and entity_type = 'operation_blocks' and actor_user_id = %s""", [t, owner])[0][0] == 1


def test_order_in_a_closing_unit_also_uses_an_account_release(db, a):
    t, owner = a["tenant"], a["owner"]
    quote = approved_quote(db, a)
    db.run(owner, START, [t, a["unit"]])
    force(db, a, "account")
    db.platform(LIFT, [t, the_block(db, t)])
    order(db, a, quote)
    assert situation(db, t) == ["used"]


def test_each_block_is_released_on_its_own(db, a):
    t, owner = a["tenant"], a["owner"]
    force(db, a, "account")
    force(db, a, "account", unit=a["unit"])
    first, second = [r[0] for r in blocks(db, t)]
    db.platform(LIFT, [t, first])
    assert flags(db, t) == {True}
    denied(db, owner, NEW_UNIT, new_unit_args(a))
    assert sorted(situation(db, t)) == ["active", "released"]  # recusa pelo outro não gasta este
    db.platform(LIFT, [t, second])
    assert flags(db, t) == {False}
    db.run(owner, NEW_UNIT, new_unit_args(a))
    assert situation(db, t) == ["used", "used"]


def test_freeing_slots_or_extending_deadlines_lifts_no_block(db, a):
    t, owner = a["tenant"], a["owner"]
    unit = force(db, a, "account")
    db.platform("select public.platform_release_unit_slot(%s, %s, 'cadastro duplicado')", [t, unit])
    db.run(owner, RESUME, [t, unit])
    db.platform(EXTEND, [t, unit])
    assert situation(db, t) == ["active"] and flags(db, t) == {True}
    denied(db, owner, REOPEN, [t, unit])


# ───────────────────────── mesmo CNPJ em outra conta ─────────────────────────

@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_shared_tax_root_needs_an_explicit_decision(db, a, b, scope):
    t, root = a["tenant"], a["tax_root"]
    entity, unit = unit_of(db, b["owner"], b["tenant"], root, "0005")
    db.fails("55000", PLATFORM, SCOPED, [t, a["unit2"], scope], aal="aal2")
    assert state(db, a["unit2"]) == "active" and blocks(db, t) == [] and flags(db, t) == {False}
    force(db, a, scope, shared=False)  # a raiz pode ser de terceiro: a outra conta segue
    assert db.admin("select excluded_roots from public.operation_blocks") == [([root],)]
    db.run(b["owner"], NEW_UNIT, [b["tenant"], "x", entity, cnpj(root, "0006")])
    close(db, b, unit)
    db.run(b["owner"], REOPEN, [b["tenant"], unit])


def test_account_block_needs_a_decision_for_a_root_shared_through_another_entity(db, a, b):
    # a raiz da unidade encerrada é só desta conta; a repetida está em outra empresa legal dela
    t, other = a["tenant"], "77888999"
    unit_of(db, a["owner"], t, other)
    unit_of(db, b["owner"], b["tenant"], other, "0005")
    db.fails("55000", PLATFORM, SCOPED, [t, a["unit2"], "account"], aal="aal2")
    assert state(db, a["unit2"]) == "active" and blocks(db, t) == [] and flags(db, t) == {False}
    force(db, a, "account", shared=False)
    assert db.admin("select excluded_roots from public.operation_blocks") == [([other],)]


def test_shared_root_spares_only_accounts_with_disjoint_known_owners(db, a, b):
    root, owner = a["tax_root"], a["owner"]
    b_entity, _ = unit_of(db, b["owner"], b["tenant"], root, "0005")
    same_owner_tenant = provision(db, "same-owner", owner, root)
    same_owner_entity = str(db.admin(
        "select id from public.legal_entities where tenant_id = %s and tax_root = %s",
        [same_owner_tenant, root])[0][0])

    force(db, a, "account", shared=False)
    block = the_block(db, a["tenant"])
    excluded_tenants, excluded_roots = db.admin(
        "select excluded_tenants, excluded_roots from public.operation_blocks where id = %s",
        [block])[0]
    excluded_tenants = {str(x) for x in excluded_tenants}
    assert b["tenant"] in excluded_tenants
    assert same_owner_tenant not in excluded_tenants
    assert root in excluded_roots

    # Titularidade disjunta conhecida: a conta B permanece operando.
    db.run(b["owner"], NEW_UNIT, [b["tenant"], "Nova B", b_entity, cnpj(root, "0011")])
    # Mesmo titular: não ganha exceção apenas por compartilhar o CNPJ.
    db.fails("55000", owner, NEW_UNIT,
             [same_owner_tenant, "Nova C", same_owner_entity, cnpj(root, "0012")])


@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_shared_tax_root_reached_by_the_block_when_decided(db, a, b, scope):
    root = a["tax_root"]
    entity, unit = unit_of(db, b["owner"], b["tenant"], root, "0005")
    close(db, b, unit)
    force(db, a, scope, shared=True)
    denied(db, b["owner"], REOPEN, [b["tenant"], unit])
    denied(db, b["owner"], NEW_UNIT, [b["tenant"], "x", entity, cnpj(root, "0006")])
    db.new_unit(b["tenant"], b["owner"], "a empresa própria segue")


@pytest.mark.parametrize("origin", ["new", "reopen"])
def test_unit_scope_keeps_that_establishment_out_of_other_accounts(db, a, b, origin):
    t, root = a["tenant"], a["tax_root"]
    entity, twin = unit_of(db, b["owner"], b["tenant"], root, "0002")  # mesmo CNPJ da Filial de A
    sibling = str(db.one(b["owner"], NEW_UNIT, [b["tenant"], "Irmã", entity, cnpj(root, "0004")]))
    close(db, b, twin)
    db.platform(REACH, [t, a["unit2"]])
    if origin == "reopen":
        denied(db, b["owner"], REOPEN, [b["tenant"], twin])
        db.run(b["owner"], RESUME, [b["tenant"], twin])
    else:
        third = provision(db, "terceira", uid(705), None)
        denied(db, PLATFORM, "select public.platform_correct_unit_tax_id(%s, %s, %s, 'correção', true)",
               [b["tenant"], sibling, cnpj(root, "0002")], aal="aal2")
        mine = str(db.one(uid(705), "select id::text from public.legal_entities where tenant_id = %s", [third]))
        db.run(uid(705), "select public.update_legal_entity(%s, %s, 'x', %s, true)", [third, mine, root])
        denied(db, uid(705), NEW_UNIT, [third, "x", None, cnpj(root, "0002")])
        db.run(uid(705), NEW_UNIT, [third, "outro estabelecimento", None, cnpj(root, "0008")])
    db.platform(RELEASE, [t, a["unit2"]])
    if origin == "reopen":
        db.run(b["owner"], CLOSE, [b["tenant"], twin])
        denied(db, b["owner"], REOPEN, [b["tenant"], twin])  # liberada e ainda não usada
    db.run(a["owner"], REOPEN, [t, a["unit2"]])
    if origin == "reopen":
        db.run(b["owner"], REOPEN, [b["tenant"], twin])


def test_self_employed_blocked_by_unit_cannot_start_another_account(db):
    owner, t, _ = self_employed(db, 961)
    unit = str(db.one(owner, NEW_UNIT, [t, "Única", None, None]))
    db.platform(FORCE, [t, unit])
    for slug, root, kind in [("u1", None, "self_employed"), ("u2", OTHER_ROOT, "company")]:
        refused_provision(db, slug, owner, root, kind)
    provision(db, "u3", uid(706))
    db.platform(RELEASE, [t, unit])
    refused_provision(db, "u4", owner)
    db.run(owner, REOPEN, [t, unit])
    provision(db, "u5", owner)


def test_replacing_the_owner_does_not_free_a_blocked_self_employed(db):
    owner, t, _ = self_employed(db, 962)
    unit = str(db.one(owner, NEW_UNIT, [t, "Única", None, None]))
    db.platform(FORCE, [t, unit])
    heir, membership, _ = db.member(t, owner, 725, ["units.manage"])
    owner_role = str(db.admin("select id from public.roles where tenant_id = %s and is_owner", [t])[0][0])
    db.run(owner, "select public.assign_role(%s, %s, %s, null)", [t, membership, owner_role])
    first = str(db.admin("select id from public.memberships where tenant_id = %s and user_id = %s",
                         [t, owner])[0][0])
    db.run(heir, "select public.set_membership_status(%s, %s, 'revoked')", [t, first])
    for user, slug in [(owner, "o1"), (heir, "o2")]:
        refused_provision(db, slug, user, OTHER_ROOT)
    db.platform(RELEASE, [t, unit])
    db.run(heir, REOPEN, [t, unit])
    provision(db, "o3", owner)  # liberada e em operação, o vínculo acaba


@pytest.mark.parametrize("scope", SCOPES)
def test_operator_cannot_free_the_tax_id_of_a_blocked_unit(db, a, scope):
    t, entity = a["tenant"], entity_of_a(db, a)
    unit = force(db, a, scope)
    op = operator(db)
    one = "select public.platform_correct_unit_tax_id(%s, %s, %s, 'troca de número', true)"
    db.fails("42501", op, one, [t, unit, cnpj(a["tax_root"], "0077")], aal="aal2")
    every = "select public.platform_correct_tax_root(%s, %s, %s, %s, 'troca de raiz', true)"
    for new in (cnpj(OTHER_ROOT, "0002"), None):
        units = json.dumps({a["unit"]: cnpj(OTHER_ROOT, "0001"), unit: new})
        db.fails("42501", op, every, [t, entity, OTHER_ROOT, units], aal="aal2")
    assert db.admin("select tax_id from public.units where id = %s", [unit]) == [(cnpj(a["tax_root"], "0002"),)]
    db.platform(RELEASE, [t, unit])  # liberada e sem uso continua bloqueada
    db.fails("42501", op, one, [t, unit, cnpj(a["tax_root"], "0077")], aal="aal2")
    db.run(PLATFORM, one, [t, unit, cnpj(a["tax_root"], "0077")], aal="aal2")


def test_operator_still_corrects_units_without_a_block(db, a):
    db.platform(FORCE, [a["tenant"], a["unit2"]])
    db.run(operator(db), "select public.platform_correct_unit_tax_id(%s, %s, %s, 'troca de número', true)",
           [a["tenant"], a["unit"], cnpj(a["tax_root"], "0077")], aal="aal2")


@pytest.mark.parametrize("to", ["company", "self_employed"])
def test_operator_cannot_change_the_kind_of_a_blocked_account(db, a, to):
    if to == "company":
        owner, t, _ = self_employed(db, 963)
        unit = str(db.one(owner, NEW_UNIT, [t, "Única", None, None]))
        entity = str(db.admin("select id from public.legal_entities where tenant_id = %s", [t])[0][0])
        tax_id = cnpj("40000004")
    else:
        t, entity, unit, tax_id = a["tenant"], entity_of_a(db, a), a["unit"], None
        close(db, a, a["unit2"])
        db.platform("select public.platform_release_unit_slot(%s, %s, 'cadastro duplicado')", [t, a["unit2"]])
    db.platform(FORCE, [t, unit])
    sql = "select public.platform_set_entity_kind(%s, %s, %s, %s, 'tipo errado', true)"
    db.fails("42501", operator(db), sql, [t, entity, to, tax_id], aal="aal2")
    db.run(PLATFORM, sql, [t, entity, to, tax_id], aal="aal2")


def test_company_owner_blocked_by_unit_may_have_another_account(db, a):
    db.platform(FORCE, [a["tenant"], a["unit2"]])
    provision(db, "outra", a["owner"], OTHER_ROOT)


def test_platform_correction_inside_the_blocked_account_extends_the_block(db, a, b):
    t = a["tenant"]
    unit = force(db, a, "account")
    entity = entity_of_a(db, a)
    units = {a["unit"]: cnpj(OTHER_ROOT, "0001"), unit: cnpj(OTHER_ROOT, "0002")}
    db.platform("select public.platform_correct_tax_root(%s, %s, %s, %s, 'raiz digitada errada')",
                [t, entity, OTHER_ROOT, json.dumps(units)])
    for root in (OTHER_ROOT, a["tax_root"]):  # a corrigida e a anterior
        denied(db, b["owner"], NEW_ENTITY, [b["tenant"], root])


def test_client_cannot_set_registration_data_inside_a_blocked_scope(db, a):
    t, owner = a["tenant"], a["owner"]
    limits(db, t)
    blank = str(db.one(owner, NEW_ENTITY, [t, None]))
    db.platform(SCOPED, [t, a["unit2"], "account"])
    denied(db, owner, "select public.update_legal_entity(%s, %s, 'x', %s, true)", [t, blank, OTHER_ROOT])
    db.run(owner, "select public.update_legal_entity(%s, %s, 'só o nome', null, true)", [t, blank])


# ───────────────────────── o registro do bloqueio ─────────────────────────

def test_block_history_cannot_be_rewritten_or_read_by_the_account(db, a):
    t = a["tenant"]
    force(db, a, "account")
    for sql in ["select * from public.operation_blocks", "delete from public.operation_blocks",
                "update public.operation_blocks set released_at = now()",
                "update app.block_registry set revision = 0", "select app.enforce_blocks(null, null, null, null, true)",
                "select app.mark_account_blocked(gen_random_uuid(), false)",
                "select app.block_operations(gen_random_uuid(), gen_random_uuid(), 'account', true, 'xxxxx')",
                "select app.set_block_release(gen_random_uuid(), gen_random_uuid(), true, 'xxxxx')",
                "select public.platform_operation_blocks(null)"]:
        db.fails("42501", a["owner"], sql, aal="aal2")
    for sql in ["delete from public.operation_blocks", "truncate public.operation_blocks",
                "update public.operation_blocks set reason = 'outro motivo'",
                "update public.operation_blocks set tax_roots = '{}'",
                "update public.operation_blocks set owner_ids = '{}'",
                "update public.operation_blocks set scope = 'legal_entity'",
                "update public.operation_blocks set used_at = now()"]:
        with pytest.raises(psycopg.Error) as err:
            db.admin(sql)
        assert err.value.sqlstate in ("42501", "23514"), (sql, err.value)
    db.platform(LIFT, [t, the_block(db, t)])
    insert(db, a["owner"], "service_requests", commercial(a)["service_requests"])
    db.admin_fails("42501", "update public.operation_blocks set released_at = null, released_by = null, "
                            "release_reason = null, used_at = null")


def test_account_flag_is_visible_but_not_writable(db, a):
    t, owner = a["tenant"], a["owner"]
    force(db, a, "account")
    assert db.run(owner, "select distinct account_blocked from public.units") == [(True,)]
    db.fails("42501", owner, "update public.units set account_blocked = false")
    db.admin("update public.units set account_blocked = false where tenant_id = %s", [t])
    assert flags(db, t) == {True}


def test_platform_listing_needs_a_platform_role_with_mfa(db, a):
    force(db, a, "account")
    db.run(operator(db), BLOCKS, [None], aal="aal2")
    for user, aal in [(SUPPORT, "aal2"), (PLATFORM, "aal1"), (a["owner"], "aal2")]:
        db.fails("42501", user, BLOCKS, [None], aal=aal)


def test_contract_declares_the_scopes(db):
    spec = json.loads((ROOT / "contracts" / "state-machines.json").read_text())["unitLifecycle"]
    scopes = spec["forcedClosure"]["scopes"]
    assert [k for k, v in scopes.items() if v.get("default")] == ["unit"]
    assert scopes["unit"]["platformRoles"] == ["owner", "operator"]
    assert scopes["legal_entity"]["platformRoles"] == scopes["account"]["platformRoles"] == ["owner"]
    declared = db.admin("""select pg_get_constraintdef(oid) from pg_constraint
        where conrelid = 'public.unit_closures'::regclass and pg_get_constraintdef(oid) like '%%block_scope = ANY%%'""")
    assert all(f"'{s}'" in declared[0][0] for s in scopes)
    blocks_spec = spec["operationBlocks"]
    for key, function in [("release", "platform_release_operation_block"),
                          ("revoke", "platform_revoke_operation_block_release")]:
        assert (blocks_spec[key]["function"], blocks_spec[key]["platformRoles"]) == (function, ["owner"])
    callers = db.admin("""select proname from pg_proc where pronamespace = 'public'::regnamespace
        and prosrc like '%%app.require_correction_authority(%%'""")
    assert {r[0] for r in callers} == set(blocks_spec["corrections"]["functions"])
    table, column = blocks_spec["unitReleaseMemory"].split(".")
    assert db.admin("""select count(*) from information_schema.columns where table_schema = 'public'
        and table_name = %s and column_name = %s""", [table, column])[0][0] == 1


# ───────────────────────── corridas ─────────────────────────

ISOLATIONS = {"read committed": psycopg.IsolationLevel.READ_COMMITTED,
              "repeatable read": psycopg.IsolationLevel.REPEATABLE_READ,
              "serializable": psycopg.IsolationLevel.SERIALIZABLE}


def act_as(conn, user, aal="aal1"):
    conn.execute("set local role authenticated")
    conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps({"sub": user, "aal": aal})])


@contextlib.contextmanager
def waiting(db, user, sql, params, isolation, aal="aal1"):
    """Transação que tira o retrato agora e executa `sql` em paralelo; devolve o código do resultado."""
    conn = db.connect(autocommit=False)
    conn.isolation_level = ISOLATIONS[isolation]
    result = []
    try:
        act_as(conn, user, aal)
        conn.execute("select count(*) from public.units")

        def run():
            try:
                conn.execute(sql, params)
                conn.commit()
                result.append("ok")
            except psycopg.Error as err:
                result.append(err.sqlstate)

        thread = threading.Thread(target=run)
        yield thread, result
        thread.join(30)
        assert not thread.is_alive()
    finally:
        conn.close()


def blocked_by_a_lock(thread):
    thread.start()
    time.sleep(1.0)
    return thread.is_alive()


def race_against_open_transaction(db, first, second, isolation):
    """`first` grava e segura a transação; `second` precisa esperar e só então decidir."""
    user, sql, params, aal = second
    with waiting(db, user, sql, params, isolation, aal) as (thread, result):
        with db.session(first[0], aal=first[3]) as conn:
            conn.execute(first[1], first[2])
            assert blocked_by_a_lock(thread), result
    return result[0]


def insert_sql(table, values):
    cols = ", ".join(values)
    marks = ", ".join(["%s"] * len(values))
    return f"insert into public.{table} ({cols}) values ({marks})", list(values.values())


@pytest.mark.parametrize("isolation", list(ISOLATIONS))
@pytest.mark.parametrize("table", ["service_requests", "work_orders", "ledger_entries"])
def test_commercial_write_cannot_slip_past_an_account_block(db, a, isolation, table):
    sql, params = insert_sql(table, commercial(a)[table])
    result = race_against_open_transaction(
        db, (PLATFORM, SCOPED, [a["tenant"], a["unit2"], "account"], "aal2"), (a["owner"], sql, params, "aal1"),
        isolation)
    assert result == ("55000" if isolation == "read committed" else "40001")


@pytest.mark.parametrize("isolation", list(ISOLATIONS))
@pytest.mark.parametrize("scope", SCOPES)
def test_registration_in_another_account_cannot_slip_past_a_block(db, a, b, scope, isolation):
    root = a["tax_root"]
    limits(db, b["tenant"])
    entity = str(db.one(b["owner"], NEW_ENTITY, [b["tenant"], OTHER_ROOT]))
    if scope == "unit":
        db.platform("select public.platform_correct_tax_root(%s, %s, %s, '{}', 'preparo', true)",
                    [b["tenant"], entity, root])
        second = (b["owner"], NEW_UNIT, [b["tenant"], "x", entity, cnpj(root, "0002")], "aal1")
    else:
        second = (b["owner"], "select public.update_legal_entity(%s, %s, 'x', null, true), "
                              "public.create_legal_entity(%s, 'y', %s)",
                  [b["tenant"], entity, b["tenant"], root], "aal1")
    result = race_against_open_transaction(
        db, (PLATFORM, SHARED, [a["tenant"], a["unit2"], scope, True], "aal2"), second, isolation)
    assert result == ("55000" if isolation == "read committed" else "40001")


@pytest.mark.parametrize("isolation", list(ISOLATIONS))
def test_new_account_cannot_slip_past_a_block(db, a, isolation):
    result = race_against_open_transaction(
        db, (PLATFORM, SCOPED, [a["tenant"], a["unit2"], "account"], "aal2"),
        (PLATFORM, PROVISION, ["corrida", a["owner"], "company", OTHER_ROOT], "aal2"), isolation)
    assert result == ("55000" if isolation == "read committed" else "40001")


@pytest.mark.parametrize("isolation", list(ISOLATIONS))
def test_new_account_cannot_slip_past_a_block_on_a_closed_unit(db, isolation):
    owner, t, unit = closed_self_employed(db, 975)
    result = race_against_open_transaction(
        db, (PLATFORM, SCOPED, [t, unit, "unit"], "aal2"),
        (PLATFORM, PROVISION, ["corrida", owner, "company", OTHER_ROOT], "aal2"), isolation)
    assert result == ("55000" if isolation == "read committed" else "40001")
    assert db.admin("select count(*) from public.tenants where slug = 'corrida'") == [(0,)]


@pytest.mark.parametrize("isolation", list(ISOLATIONS))
def test_return_cannot_slip_past_a_block_on_a_closed_twin(db, a, b, isolation):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    twin = twins(db, a, b)
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    db.run(b["owner"], START, [b["tenant"], twin])
    db.run(b["owner"], CLOSE, [b["tenant"], twin])
    db.run(owner, START, [t, unit])
    result = race_against_open_transaction(
        db, (PLATFORM, REACH, [b["tenant"], twin], "aal2"), (owner, REOPEN, [t, unit], "aal1"),
        isolation)
    assert result == ("55000" if isolation == "read committed" else "40001")
    assert state(db, unit) == "closing"


@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_block_waits_for_a_registration_already_under_way(db, a, scope):
    """O que já estava sendo gravado vale como anterior ao bloqueio; nada fica pela metade."""
    result = race_against_open_transaction(
        db, (a["owner"], NEW_UNIT, new_unit_args(a), "aal1"),
        (PLATFORM, SCOPED, [a["tenant"], a["unit2"], scope], "aal2"), "read committed")
    assert result == "ok"
    assert db.admin("select account_blocked from public.units where tax_id = %s",
                    [cnpj(a["tax_root"], "0009")]) == [(scope == "account",)]


@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_revocation_waits_for_the_operation_that_uses_the_release(db, a, scope):
    t = a["tenant"]
    force(db, a, scope)
    block = the_block(db, t)
    db.platform(LIFT, [t, block])
    if scope == "account":
        first = (a["owner"], *insert_sql("service_requests", commercial(a)["service_requests"]), "aal1")
    else:
        first = (a["owner"], NEW_UNIT, new_unit_args(a), "aal1")
    result = race_against_open_transaction(db, first, (PLATFORM, UNDO, [t, block], "aal2"), "read committed")
    assert result == "22023" and situation(db, t) == ["used"]


@pytest.mark.parametrize("isolation", list(ISOLATIONS))
def test_operation_cannot_use_a_release_being_revoked(db, a, isolation):
    t = a["tenant"]
    force(db, a, "account")
    block = the_block(db, t)
    db.platform(LIFT, [t, block])
    sql, params = insert_sql("service_requests", commercial(a)["service_requests"])
    result = race_against_open_transaction(
        db, (PLATFORM, UNDO, [t, block], "aal2"), (a["owner"], sql, params, "aal1"), isolation)
    assert result == ("55000" if isolation == "read committed" else "40001")
    assert situation(db, t) == ["active"]


def test_two_operations_use_one_release_without_leftovers(db, a):
    t = a["tenant"]
    force(db, a, "account")
    db.platform(LIFT, [t, the_block(db, t)])
    sql, params = insert_sql("service_requests", commercial(a)["service_requests"])
    result = race_against_open_transaction(
        db, (a["owner"], sql, params, "aal1"), (a["owner"], sql, params, "aal1"), "read committed")
    assert result == "ok" and situation(db, t) == ["used"]
    assert db.admin("select count(*) from app.write_grants")[0][0] == 0


# ───────────────────────── orçamento aprovado no encerramento comum vencido ─────────────────────────

def overdue_with_quote(db, a):
    quote = approved_quote(db, a)
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    overdue(db, a["unit"])
    return quote


def test_account_cancels_its_approved_quote_after_the_deadline(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = approved_quote(db, a)
    approval = db.admin("select approved_at, approved_by, total_cents from public.quotes where id = %s", [quote])
    db.run(owner, START, [t, unit])
    db.fails("55000", owner, CANCEL, [t, unit, quote])  # dentro do prazo
    overdue(db, unit)
    assert db.admin("select resolution_only from public.units where id = %s", [unit])[0][0] is False
    money = hashes(db, t, MONEY)
    record = str(db.one(owner, CANCEL, [t, unit, quote]))
    assert db.admin(QUOTE, [quote])[0][0] == "cancelled"
    assert db.admin("select approved_at, approved_by, total_cents from public.quotes where id = %s",
                    [quote]) == approval
    assert db.admin("""select quote_id::text, reason, actor_id::text, occurred_at is not null
        from public.quote_cancellations where id = %s""", [record]) == [(quote, "cliente desistiu", owner, True)]
    assert hashes(db, t, MONEY) == money
    db.fails("22023", owner, CANCEL, [t, unit, quote])


def test_quote_cancelled_after_the_deadline_never_becomes_an_order(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = overdue_with_quote(db, a)
    db.run(owner, CANCEL, [t, unit, quote])
    values = {"tenant_id": t, "unit_id": unit, "customer_id": a["customer"], "quote_id": quote}
    db.platform(EXTEND, [t, unit])            # prazo novo
    db.fails("23514", owner, *insert_sql("work_orders", values))
    db.run(owner, REOPEN, [t, unit])          # unidade operando de novo
    db.fails("23514", owner, *insert_sql("work_orders", values))
    db.fails("23514", owner, "update public.work_orders set quote_id = %s where id = %s", [quote, a["work_order"]])
    for target in ("approved", "sent", "draft"):
        with pytest.raises(psycopg.Error):
            status(db, a, "quotes", quote, target)


def test_extension_closes_the_door_on_a_normal_closing(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = overdue_with_quote(db, a)
    db.platform(EXTEND, [t, unit])
    db.fails("55000", owner, CANCEL, [t, unit, quote])
    assert db.admin(QUOTE, [quote])[0][0] == "approved"


@pytest.mark.parametrize("steps", [[], ["in_progress"], ["cancelled"]])
def test_overdue_quote_with_any_order_is_not_cancelled(db, a, steps):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = approved_quote(db, a)
    order(db, a, quote, steps)
    db.run(owner, START, [t, unit])
    overdue(db, unit)
    db.fails("22023", owner, CANCEL, [t, unit, quote])
    assert db.admin(QUOTE, [quote])[0][0] == "approved"


def test_overdue_cancellation_keeps_every_other_restriction(db, a, b):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = overdue_with_quote(db, a)
    writer, _, _ = db.member(t, owner, 910, ["quotes.read", "quotes.write", "units.manage", "finance.write"])
    elsewhere, _, _ = db.member(t, owner, 911, ["quotes.approve", "quotes.read"], unit=a["unit2"])
    before = hashes(db, t, ["quotes", "quote_cancellations"] + MONEY)
    for user in (writer, elsewhere, b["owner"], PLATFORM, None):
        db.fails("42501", user, CANCEL, [t, unit, quote], aal="aal2")
    for reason in (None, "", "ok"):
        db.fails("22023", owner, "select public.cancel_approved_quote(%s, %s, %s, %s)", [t, unit, quote, reason])
    for target in (a["quote"], b["quote"], uid(999), None):
        db.fails("22023", owner, CANCEL, [t, unit, target])
    with pytest.raises(psycopg.Error):
        db.run(owner, "update public.quotes set status = 'cancelled' where id = %s", [quote])
    assert hashes(db, t, ["quotes", "quote_cancellations"] + MONEY) == before
    db.platform("select public.platform_set_entitlement(%s, 'sales', now() - interval '1 second', 'motivo de teste')", [t])
    db.fails("42501", owner, CANCEL, [t, unit, quote])


def test_overdue_unit_closes_after_the_cancellation(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = overdue_with_quote(db, a)
    db.run(owner, CANCEL, [t, unit, quote])
    pendings = db.one(owner, "select public.unit_pendings(%s, %s)", [t, unit])
    assert pendings["quotes"] == 1  # só o rascunho da semente
    db.fails("55000", owner, CLOSE, [t, unit])


def test_order_started_before_the_deadline_wins_over_the_cancellation(db, a):
    """A ordem gravada antes do vencimento, ainda sem confirmar, não pode ser ignorada."""
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = approved_quote(db, a)
    db.run(owner, START, [t, unit])
    db.admin("update public.units set closing_deadline = clock_timestamp() + interval '1500 milliseconds' "
             "where id = %s", [unit])
    sql, params = insert_sql("work_orders", {"tenant_id": t, "unit_id": unit, "customer_id": a["customer"],
                                             "quote_id": quote})
    result = []

    def cancel():
        try:
            db.run(owner, CANCEL, [t, unit, quote])
            result.append("ok")
        except psycopg.Error as err:
            result.append(err.sqlstate)

    thread = threading.Thread(target=cancel)
    with db.session(owner) as conn:
        conn.execute(sql, params)
        time.sleep(1.6)  # o prazo vence com a ordem ainda sem confirmar
        assert blocked_by_a_lock(thread), result
    thread.join(30)
    assert result == ["22023"]
    assert db.admin(QUOTE, [quote])[0][0] == "approved"


def test_order_attempted_during_the_cancellation_is_refused(db, a):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = overdue_with_quote(db, a)
    sql, params = insert_sql("work_orders", {"tenant_id": t, "unit_id": unit, "customer_id": a["customer"],
                                             "quote_id": quote})
    result = race_against_open_transaction(
        db, (owner, CANCEL, [t, unit, quote], "aal1"), (owner, sql, params, "aal1"), "read committed")
    assert result in ("23514", "55000")
    assert db.admin("select count(*) from public.work_orders where quote_id = %s", [quote])[0][0] == 0


# ───────────────────────── achados da revisão separada ─────────────────────────
# Cada teste abaixo nasceu de um caminho que contornava o bloqueio ou travava quem tinha direito.

FIX_ROOT = "select public.platform_correct_tax_root(%s, %s, %s, %s, 'correção cadastral', true)"
FIX_UNIT = "select public.platform_correct_unit_tax_id(%s, %s, %s, 'correção cadastral', true)"
SET_KIND = "select public.platform_set_entity_kind(%s, %s, %s, %s, 'tipo errado', true)"
SUFFIX = {"legal_entity": "0005", "account": "0005", "unit": "0002"}  # 0002 é a Filial bloqueada


def role_of_owner(db, tenant):
    return str(db.admin("select id from public.roles where tenant_id = %s and is_owner", [tenant])[0][0])


def membership_of(db, tenant, user):
    return str(db.admin("select id from public.memberships where tenant_id = %s and user_id = %s",
                        [tenant, user])[0][0])


def covered_other_account(db, a, b, scope):
    entity, unit = unit_of(db, b["owner"], b["tenant"], a["tax_root"], SUFFIX[scope])
    close(db, b, unit)
    force(db, a, scope, shared=True)
    denied(db, b["owner"], REOPEN, [b["tenant"], unit])
    return entity, unit


@pytest.mark.parametrize("how", ["tax_root", "unit_tax_id"])
@pytest.mark.parametrize("scope", SCOPES)
def test_operator_cannot_free_another_account_by_correcting_it(db, a, b, scope, how):
    t = b["tenant"]
    entity, unit = covered_other_account(db, a, b, scope)
    if how == "tax_root":
        sql, params = FIX_ROOT, [t, entity, OTHER_ROOT, json.dumps({unit: cnpj(OTHER_ROOT, "0005")})]
    else:
        sql, params = FIX_UNIT, [t, unit, cnpj(a["tax_root"], "0099")]
    db.fails("42501", operator(db), sql, params, aal="aal2")
    denied(db, b["owner"], REOPEN, [t, unit])
    if how == "unit_tax_id" and scope != "unit":  # continua na raiz bloqueada: só liberando
        denied(db, PLATFORM, sql, params, aal="aal2")
    else:
        db.run(PLATFORM, sql, params, aal="aal2")  # o proprietário da Bortys decide


@pytest.mark.parametrize("scope", SCOPES)
def test_operator_cannot_free_another_account_by_changing_its_kind(db, a, scope):
    """Virar autônomo apaga o CNPJ: numa conta alcançada, seria sair do bloqueio."""
    owner, root = uid(713), a["tax_root"]
    twin = provision(db, "gemea", owner, root)
    entity = str(db.admin("select id from public.legal_entities where tenant_id = %s", [twin])[0][0])
    unit = str(db.one(owner, NEW_UNIT, [twin, "x", None, cnpj(root, SUFFIX[scope])]))
    close(db, {"tenant": twin, "owner": owner}, unit)
    force(db, a, scope, shared=True)
    denied(db, owner, REOPEN, [twin, unit])
    params = [twin, entity, "self_employed", None]
    db.fails("42501", operator(db), SET_KIND, params, aal="aal2")
    denied(db, owner, REOPEN, [twin, unit])
    db.run(PLATFORM, SET_KIND, params, aal="aal2")


@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_operator_cannot_extend_a_block_to_a_third_party(db, a, b, scope):
    t = a["tenant"]
    limits(db, t)
    spare = str(db.one(a["owner"], NEW_ENTITY, [t, OTHER_ROOT]))
    force(db, a, scope, shared=False)
    db.fails("42501", operator(db), FIX_ROOT, [t, spare, b["tax_root"], "{}"], aal="aal2")
    db.new_unit(b["tenant"], b["owner"], "segue normal")


def test_operator_authority_returns_once_the_release_is_used(db, a):
    t, owner = a["tenant"], a["owner"]
    limits(db, t)
    spare = str(db.one(owner, NEW_ENTITY, [t, OTHER_ROOT]))
    force(db, a, "account")
    op = operator(db)
    params = [t, spare, "40000004", "{}"]
    db.fails("42501", op, FIX_ROOT, params, aal="aal2")
    db.platform(LIFT, [t, the_block(db, t)])
    db.fails("42501", op, FIX_ROOT, params, aal="aal2")  # liberado e sem uso: ainda é do proprietário
    insert(db, owner, "service_requests", commercial(a)["service_requests"])
    db.run(op, FIX_ROOT, params, aal="aal2")


@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_a_spared_root_is_spared_only_for_who_already_had_it(db, a, b, scope):
    root = a["tax_root"]
    entity, _ = unit_of(db, b["owner"], b["tenant"], root, "0005")
    other_owner = uid(714)
    other = provision(db, "sem-a-raiz", other_owner, None)
    force(db, a, scope, shared=False)
    assert db.run(PLATFORM, "select excluded_tenants::text[] from public.platform_operation_blocks(%s)",
                  [a["tenant"]], aal="aal2") == [([b["tenant"]],)]
    refused_provision(db, "criada-depois", uid(715), root)
    mine = str(db.admin("select id from public.legal_entities where tenant_id = %s", [other])[0][0])
    denied(db, other_owner, "select public.update_legal_entity(%s, %s, 'x', %s, true)", [other, mine, root])
    db.run(b["owner"], NEW_UNIT, [b["tenant"], "x", entity, cnpj(root, "0006")])
    denied(db, PLATFORM, "select public.platform_correct_tax_root(%s, %s, %s, '{}', 'correção', true)",
           [other, mine, root], aal="aal2")


def test_sparing_a_shared_root_does_not_trap_the_owner_in_new_companies(db, a, b):
    unit_of(db, b["owner"], b["tenant"], a["tax_root"], "0005")
    force(db, a, "legal_entity", shared=False)
    refused_provision(db, "mesma", a["owner"], a["tax_root"])
    provision(db, "outra-de-verdade", a["owner"], OTHER_ROOT)


def test_audit_says_whether_the_shared_root_was_reached(db, a, b):
    unit_of(db, b["owner"], b["tenant"], a["tax_root"], "0005")
    force(db, a, "account", shared=False)
    assert db.admin("""select after ->> 'include_shared_roots' from public.audit_events
        where tenant_id = %s and action = 'block_operations'""", [a["tenant"]]) == [("false",)]


@pytest.mark.parametrize("second_by", ["owner", "operator"])
def test_a_second_forced_closure_remembers_the_first_owners(db, second_by):
    owner, t, _ = self_employed(db, 964)
    unit = str(db.one(owner, NEW_UNIT, [t, "Única", None, None]))
    db.platform(FORCE, [t, unit])
    heir, membership, _ = db.member(t, owner, 726, ["units.manage"])
    db.run(owner, "select public.assign_role(%s, %s, %s, null)", [t, membership, role_of_owner(db, t)])
    db.run(heir, "select public.set_membership_status(%s, %s, 'revoked')", [t, membership_of(db, t, owner)])
    db.run(heir, RESUME, [t, unit])
    db.run(PLATFORM if second_by == "owner" else operator(db), FORCE, [t, unit], aal="aal2")
    for user, slug in [(owner, "p1"), (heir, "p2")]:
        refused_provision(db, slug, user, OTHER_ROOT)
    # liberada e reativada, o ciclo termina: um forçado novo não ressuscita o proprietário antigo
    db.platform(RELEASE, [t, unit])
    db.run(heir, REOPEN, [t, unit])
    db.platform(FORCE, [t, unit])
    refused_provision(db, "p3", heir, OTHER_ROOT)
    provision(db, "p4", owner, OTHER_ROOT)


def test_suspended_owner_is_still_an_owner_for_the_block(db, a):
    t, owner = a["tenant"], a["owner"]
    partner, membership, _ = db.member(t, owner, 727, ["units.manage"])
    db.run(owner, "select public.assign_role(%s, %s, %s, null)", [t, membership, role_of_owner(db, t)])
    db.run(partner, "select public.set_membership_status(%s, %s, 'suspended')", [t, membership])
    force(db, a, "account")
    refused_provision(db, "do-suspenso", partner, OTHER_ROOT)


def test_two_blocked_units_with_one_tax_id_return_as_they_are_released(db, a, b):
    t, root = a["tenant"], a["tax_root"]
    _, twin = unit_of(db, b["owner"], b["tenant"], root, "0002")
    db.platform(REACH, [t, a["unit2"]])
    db.platform(REACH, [b["tenant"], twin])
    db.platform(RELEASE, [t, a["unit2"]])
    denied(db, b["owner"], REOPEN, [b["tenant"], twin])  # a liberação de uma não vale para a outra
    db.run(a["owner"], REOPEN, [t, a["unit2"]])
    db.platform(RELEASE, [b["tenant"], twin])
    db.run(b["owner"], REOPEN, [b["tenant"], twin])
    assert state(db, a["unit2"]) == state(db, twin) == "active"


def test_both_released_twins_return_in_any_order(db, a, b):
    t, root = a["tenant"], a["tax_root"]
    _, twin = unit_of(db, b["owner"], b["tenant"], root, "0002")
    db.platform(REACH, [t, a["unit2"]])
    db.platform(REACH, [b["tenant"], twin])
    db.platform(RELEASE, [t, a["unit2"]])
    db.platform(RELEASE, [b["tenant"], twin])
    db.run(b["owner"], REOPEN, [b["tenant"], twin])
    db.run(a["owner"], REOPEN, [t, a["unit2"]])


@pytest.mark.parametrize("operation", ["cancel", "restore"])
def test_named_operations_under_a_block_do_not_use_up_the_release(db, a, operation):
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    if operation == "cancel":
        quote = approved_quote(db, a)
        db.run(owner, START, [t, unit])
        overdue(db, unit)
        sql, params = CANCEL, [t, unit, quote]
    else:
        reversal = str(insert(db, owner, "ledger_entries", {
            "tenant_id": t, "unit_id": unit, "direction": "out", "amount_cents": 10000,
            "source_type": "chargeback", "source_id": "c1", "reverses_id": a["ledger"]}))
        db.run(owner, START, [t, unit])
        sql = "select public.post_closure_restore(%s, %s, %s, 'disputa ganha', 'chave-0001-x')"
        params = [t, unit, reversal]
        db.platform(FORCE, [t, unit])  # a restauração é operação de unidade encerrada
    force(db, a, "account", unit=a["unit2"])
    block = the_block(db, t)
    db.platform(LIFT, [t, block])
    db.run(owner, sql, params)
    assert situation(db, t) == ["released"]
    db.platform(UNDO, [t, block])


def test_staff_who_is_also_a_customer_gets_no_shortcut(db):
    tenant = provision(db, "do-pessoal", PLATFORM, "70000007")
    limits(db, tenant)
    blank = str(db.one(PLATFORM, NEW_ENTITY, [tenant, None]))
    entity = str(db.admin("select id from public.legal_entities where tenant_id = %s and tax_root = '70000007'",
                          [tenant])[0][0])
    unit = str(db.one(PLATFORM, NEW_UNIT, [tenant, "Loja", entity, cnpj("70000007")]))
    db.platform(SCOPED, [tenant, unit, "account"])
    denied(db, PLATFORM, "select public.update_legal_entity(%s, %s, 'x', %s, true)", [tenant, blank, OTHER_ROOT],
           aal="aal2")


def test_bortys_member_of_the_account_cannot_number_a_unit_around_the_block(db, a):
    """Só uma função de correção da Bortys atravessa o bloqueio; o papel de quem grava não basta."""
    t, unit, owner = a["tenant"], a["unit2"], a["owner"]
    close(db, a, unit)
    db.platform(FIX_UNIT, [t, unit, None])
    staff, _, _ = db.member(t, owner, 930, ["units.manage"])
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'operator')", [staff])
    force(db, a, "account", unit=a["unit"])
    denied(db, staff, SET_TAX_ID, [t, unit, cnpj(a["tax_root"], "0058")], aal="aal2")


@pytest.mark.parametrize("isolation", list(ISOLATIONS))
@pytest.mark.parametrize("correction", ["tax_root", "unit_tax_id", "kind"])
def test_a_correction_that_moves_a_block_cannot_be_overtaken(db, a, b, correction, isolation):
    t, root = a["tenant"], a["tax_root"]
    limits(db, t)
    limits(db, b["tenant"])
    if correction == "tax_root":
        spare = str(db.one(a["owner"], NEW_ENTITY, [t, OTHER_ROOT]))
        force(db, a, "account")
        first = (PLATFORM, FIX_ROOT, [t, spare, "40000004", "{}"], "aal2")
        second = (b["owner"], NEW_ENTITY, [b["tenant"], "40000004"], "aal1")
    elif correction == "kind":
        owner, mine, entity = self_employed(db, 966)
        unit = str(db.one(owner, NEW_UNIT, [mine, "Única", None, None]))
        db.platform(SCOPED, [mine, unit, "account"])
        first = (PLATFORM, SET_KIND, [mine, entity, "company", cnpj("40000004")], "aal2")
        second = (b["owner"], NEW_ENTITY, [b["tenant"], "40000004"], "aal1")
    else:
        entity = str(db.one(b["owner"], NEW_ENTITY, [b["tenant"], None]))
        db.platform("select public.platform_correct_tax_root(%s, %s, %s, '{}', 'preparo', true)",
                    [b["tenant"], entity, root])
        db.platform(REACH, [t, a["unit2"]])
        first = (PLATFORM, FIX_UNIT, [t, a["unit2"], cnpj(root, "0055")], "aal2")
        second = (b["owner"], NEW_UNIT, [b["tenant"], "x", entity, cnpj(root, "0055")], "aal1")
    result = race_against_open_transaction(db, first, second, isolation)
    assert result == ("55000" if isolation == "read committed" else "40001")


@pytest.mark.parametrize("isolation", list(ISOLATIONS))
def test_third_party_registration_cannot_slip_past_a_revocation(db, a, b, isolation):
    t = a["tenant"]
    force(db, a, "legal_entity")
    block = the_block(db, t)
    db.platform(LIFT, [t, block])
    limits(db, b["tenant"])
    result = race_against_open_transaction(
        db, (PLATFORM, UNDO, [t, block], "aal2"),
        (b["owner"], NEW_ENTITY, [b["tenant"], a["tax_root"]], "aal1"), isolation)
    assert result == ("55000" if isolation == "read committed" else "40001")
    assert situation(db, t) == ["active"]


def test_registrations_arriving_after_a_decision_wait_behind_it(db, a, b):
    """Sem fila, cadastros que chegam um atrás do outro adiariam o bloqueio para sempre."""
    limits(db, b["tenant"])
    other_owner = uid(716)
    other = provision(db, "terceira", other_owner, "50000005")
    limits(db, other)
    with waiting(db, PLATFORM, SCOPED, [a["tenant"], a["unit2"], "account"], "read committed",
                 "aal2") as (decision, decided):
        with waiting(db, other_owner, NEW_ENTITY, [other, "60000006"], "read committed") as (late, arrived):
            with db.session(b["owner"]) as conn:
                conn.execute(NEW_ENTITY, [b["tenant"], OTHER_ROOT])
                assert blocked_by_a_lock(decision), decided
                assert blocked_by_a_lock(late), arrived
    assert decided == ["ok"] and arrived == ["ok"]


def test_cancellation_locks_the_unit_in_a_way_an_order_in_progress_accepts(db, a):
    """Ordem trava o orçamento e depois a unidade; o cancelamento, a ordem inversa. Não pode empatar."""
    t, unit, owner = a["tenant"], a["unit"], a["owner"]
    quote = overdue_with_quote(db, a)
    result = []

    def cancel():
        try:
            db.run(owner, CANCEL, [t, unit, quote])
            result.append("ok")
        except psycopg.Error as err:
            result.append(err.sqlstate)

    thread = threading.Thread(target=cancel)
    conn = db.connect(autocommit=False)
    try:
        conn.execute("select 1 from public.quotes where id = %s for share", [quote])
        assert blocked_by_a_lock(thread), result
        conn.execute("set local lock_timeout = '5s'")
        conn.execute("select 1 from public.units where id = %s for share", [unit])
        conn.commit()
    finally:
        conn.close()
    thread.join(30)
    assert result == ["ok"]


# ───────────────────────── segunda rodada da revisão ─────────────────────────

SET_TAX_ID = "select public.set_unit_tax_id(%s, %s, %s)"
CONVERSE = "insert into public.conversations (tenant_id, unit_id, customer_id, channel) values (%s, %s, %s, 'phone') returning id"
SAY = ("insert into public.messages (tenant_id, unit_id, conversation_id, direction, body) "
       "values (%s, %s, %s, 'outbound', 'retorno')")


def conversation_in(db, a, unit):
    """Mensagem em conversa que já existe: gravação permitida mesmo sob bloqueio, não consome liberação."""
    return [a["tenant"], unit, str(db.one(a["owner"], CONVERSE, [a["tenant"], unit, a["customer"]]))]


def write_while_deciding(db, a, first, second, decision):
    """A conta grava e segura a transação, a decisão começa e a mesma transação segue gravando.
    Devolve o resultado da segunda gravação e o da decisão: ninguém pode cair por impasse."""
    user, sql, params, aal = decision
    written = None
    with waiting(db, user, sql, params, "read committed", aal) as (thread, result):
        with db.session(a["owner"]) as conn:
            conn.execute(*first)
            assert blocked_by_a_lock(thread), result
            conn.execute("set local lock_timeout = '10s'")
            try:
                with conn.transaction():
                    conn.execute(*second)
                written = "ok"
            except psycopg.Error as err:
                written = err.sqlstate
    return written, result


def with_tax_ids(db, a, units):
    for i, unit in enumerate(units):
        if db.admin("select tax_id is null from public.units where id = %s", [unit])[0][0]:
            db.run(a["owner"], SET_TAX_ID, [a["tenant"], unit, cnpj(a["tax_root"], f"{i + 31:04d}")])


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("decision", ["close_account", "release", "revoke", "tax_root"])
def test_writes_across_units_do_not_deadlock_with_a_decision(db, a, decision, reverse):
    t = a["tenant"]
    third = db.new_unit(t, a["owner"], "terceira")
    pair = sorted([a["unit"], third], reverse=reverse)
    first, second = (conversation_in(db, a, unit) for unit in pair)
    if decision == "close_account":
        sql, params = SCOPED, [t, a["unit2"], "account"]
    elif decision == "tax_root":
        with_tax_ids(db, a, pair)
        entity = entity_of_a(db, a)
        tax_ids = dict(db.admin("""select id::text, tax_id from public.units where tenant_id = %s
            and legal_entity_id = %s and tax_id is not null""", [t, entity]))
        new = {unit: cnpj(OTHER_ROOT, value[8:12]) for unit, value in tax_ids.items()}
        sql, params = FIX_ROOT, [t, entity, OTHER_ROOT, json.dumps(new)]
    else:
        force(db, a, "account")
        block = the_block(db, t)
        sql, params = LIFT, [t, block]
        if decision == "revoke":
            db.platform(LIFT, [t, block])
            sql = UNDO
    written, result = write_while_deciding(db, a, (SAY, first), (SAY, second), (PLATFORM, sql, params, "aal2"))
    assert (written, result) == ("ok", ["ok"])


@pytest.mark.parametrize("decision", ["reopen", "set_tax_id", "correct_tax_id"])
def test_using_a_release_does_not_deadlock_with_a_change_to_another_unit(db, a, decision):
    """A gravação que consome a liberação segura o registro do bloqueio e depois grava em outra unidade;
    a mudança nessa outra unidade quer os dois na ordem inversa."""
    t, owner = a["tenant"], a["owner"]
    other = db.new_unit(t, owner, "terceira")
    origin = db.new_unit(t, owner, "origem")
    # a unidade mudada é a que recebe a segunda gravação; ao reabrir, ela está encerrada
    closed = decision in ("reopen", "set_tax_id")  # a unidade mudada está encerrada
    if closed:
        second = ("insert into public.resources (tenant_id, unit_id, name) values (%s, %s, 'tarde')", [t, other])
    else:
        second = (SAY, conversation_in(db, a, other))
    if closed:
        close(db, a, other)
    if decision == "set_tax_id":
        db.platform(FIX_UNIT, [t, other, None])
    force(db, a, "account", unit=origin)
    db.platform(LIFT, [t, the_block(db, t)])
    if decision == "reopen":
        change = (owner, REOPEN, [t, other], "aal1")
    elif decision == "set_tax_id":
        change = (owner, SET_TAX_ID, [t, other, cnpj(a["tax_root"], "0041")], "aal1")
    else:
        change = (PLATFORM, FIX_UNIT, [t, other, cnpj(a["tax_root"], "0042")], "aal2")
    consume = insert_sql("service_requests", commercial(a)["service_requests"])
    written, result = write_while_deciding(db, a, consume, second, change)
    # na unidade encerrada a gravação é recusada pelo motivo certo, não por impasse
    assert (written, result) == ("55000" if closed else "ok", ["ok"])
    assert situation(db, t) == ["used"]


@pytest.mark.parametrize("decision", ["close_account", "release", "tax_root", "kind", "tax_id"])
def test_a_decision_waiting_for_an_account_does_not_hold_up_the_others(db, a, b, decision):
    """A decisão espera as gravações da conta antes de entrar na fila geral dos bloqueios."""
    t, unit = a["tenant"], a["unit"]
    message = (SAY, conversation_in(db, a, unit))
    if decision == "close_account":
        sql, params = SCOPED, [t, a["unit2"], "account"]
    elif decision == "release":
        force(db, a, "account")
        sql, params = LIFT, [t, the_block(db, t)]
    elif decision == "kind":
        close(db, a, a["unit2"])
        db.platform("select public.platform_release_unit_slot(%s, %s, 'duplicada')", [t, a["unit2"]])
        sql, params = SET_KIND, [t, entity_of_a(db, a), "self_employed", None]
    elif decision == "tax_root":
        with_tax_ids(db, a, [unit])
        entity = entity_of_a(db, a)
        tax_ids = dict(db.admin("""select id::text, tax_id from public.units where tenant_id = %s
            and legal_entity_id = %s and tax_id is not null""", [t, entity]))
        new = {u: cnpj(OTHER_ROOT, value[8:12]) for u, value in tax_ids.items()}
        sql, params = FIX_ROOT, [t, entity, OTHER_ROOT, json.dumps(new)]
    else:
        with_tax_ids(db, a, [unit])
        sql, params = FIX_UNIT, [t, unit, cnpj(a["tax_root"], "0043")]
    limits(db, b["tenant"])
    with waiting(db, PLATFORM, sql, params, "read committed", "aal2") as (thread, result):
        with db.session(a["owner"]) as conn:
            conn.execute(*message)
            assert blocked_by_a_lock(thread), result
            with db.session(b["owner"]) as other:
                other.execute("set local statement_timeout = '5s'")
                other.execute(NEW_ENTITY, [b["tenant"], "80000008"])
    assert result == ["ok"]


def test_every_operational_table_goes_through_the_account_queue(db):
    guarded, gated = (
        {r[0] for r in db.admin("select tgrelid::regclass::text from pg_trigger where tgname = %s", [name])}
        for name in ("q_unit_state", "a0_account_gate"))
    assert guarded == gated and len(gated) == 12


def twins(db, a, b):
    entity, twin = unit_of(db, b["owner"], b["tenant"], a["tax_root"], "0002")  # CNPJ da Filial de A
    db.platform(REACH, [a["tenant"], a["unit2"]])
    return twin


def test_a_returned_unit_keeps_its_release_in_later_cycles(db, a, b):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    twin = twins(db, a, b)
    db.platform(REACH, [b["tenant"], twin])
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    db.run(owner, START, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    close(db, a, unit)
    db.run(owner, REOPEN, [t, unit])
    denied(db, b["owner"], REOPEN, [b["tenant"], twin])  # a outra segue bloqueada


def test_a_block_decided_after_the_return_reaches_the_unit_again(db, a, b):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    twin = twins(db, a, b)
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    db.platform(REACH, [b["tenant"], twin])
    db.run(owner, START, [t, unit])
    denied(db, owner, REOPEN, [t, unit])
    # saída: a Bortys força de novo esta unidade e libera
    db.platform(REACH, [t, unit])
    denied(db, owner, REOPEN, [t, unit])
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])


def test_a_release_does_not_travel_to_another_registration_of_the_same_tax_id(db, a, b):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    twin = twins(db, a, b)
    db.platform(REACH, [b["tenant"], twin])
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    third = uid(722)
    account = provision(db, "terceira", third, "90000009")
    limits(db, account)
    entity = str(db.one(third, NEW_ENTITY, [account, a["tax_root"]]))
    denied(db, third, NEW_UNIT, [account, "copia", entity, cnpj(a["tax_root"], "0002")])


def test_release_memory_is_written_only_by_the_lifecycle(db, a):
    t, unit = a["tenant"], a["unit"]
    limits(db, t)
    db.admin("update public.units set released_tax_id = %s, released_at = now() where id = %s",
             [cnpj(a["tax_root"], "0044"), unit])
    assert db.admin("select released_tax_id, released_at from public.units where id = %s", [unit]) == [(None, None)]
    entity = entity_of_a(db, a)
    number = cnpj(a["tax_root"], "0045")
    db.admin("""insert into public.units (tenant_id, legal_entity_id, name, tax_id, released_tax_id, released_at)
        values (%s, %s, 'direta', %s, %s, now())""", [t, entity, number, number])
    assert db.admin("select released_tax_id, released_at from public.units where name = 'direta'") == [(None, None)]


def test_a_unit_is_born_without_any_lifecycle_mark(db, a):
    """Mesmo uma gravação direta não cria unidade já bloqueada, liberada ou com datas próprias."""
    t = a["tenant"]
    limits(db, t)
    db.admin("""insert into public.units (tenant_id, legal_entity_id, name, tax_id, account_blocked,
            operation_release, closing_started_at, closing_deadline, closed_at, retain_until)
        values (%s, %s, 'marcada', %s, true, 'granted', now(), now(), now(), now())""",
             [t, entity_of_a(db, a), cnpj(a["tax_root"], "0046")])
    assert db.admin("""select account_blocked, operation_release, closing_started_at, closing_deadline,
            closed_at, retain_until from public.units where name = 'marcada'""") == [(False,) + (None,) * 5]


def test_a_spared_account_is_spared_only_for_the_roots_it_had(db, a, b):
    t, second_root = a["tenant"], "40000004"
    limits(db, t)
    db.one(a["owner"], NEW_ENTITY, [t, second_root])
    entity, _ = unit_of(db, b["owner"], b["tenant"], a["tax_root"], "0005")  # B só tem a primeira raiz
    c_owner = uid(723)
    c = provision(db, "conta-c", c_owner, second_root)                       # C só tem a segunda
    limits(db, c)
    force(db, a, "account", shared=False)
    denied(db, b["owner"], NEW_ENTITY, [b["tenant"], second_root])
    denied(db, c_owner, NEW_ENTITY, [c, a["tax_root"]])
    db.one(b["owner"], NEW_UNIT, [b["tenant"], "segue", entity, cnpj(a["tax_root"], "0006")])
    db.new_unit(c, c_owner, "segue")


def test_a_wider_block_on_a_second_closure_remembers_the_first_owners(db, a):
    t, owner = a["tenant"], a["owner"]
    db.run(operator(db), FORCE, [t, a["unit2"]], aal="aal2")
    heir, membership, _ = db.member(t, owner, 724, ["units.manage"])
    db.run(owner, "select public.assign_role(%s,%s,%s,null)", [t, membership, role_of_owner(db, t)])
    db.run(heir, "select public.set_membership_status(%s,%s,'revoked')", [t, membership_of(db, t, owner)])
    db.run(heir, RESUME, [t, a["unit2"]])
    force(db, a, "account")
    refused_provision(db, "outra-do-primeiro-dono", owner, OTHER_ROOT)


@pytest.mark.parametrize("how", ["unit_tax_id", "tax_root"])
def test_operator_cannot_put_a_tax_id_on_a_blocked_unit(db, a, b, how):
    """Gravar CNPJ numa unidade bloqueada estende o bloqueio a quem usa o mesmo número."""
    t = a["tenant"]
    entity = entity_of_a(db, a)
    db.platform(FORCE, [t, a["unit2"]])
    db.platform("select public.platform_correct_unit_tax_id(%s,%s,null,'associação errada')", [t, a["unit2"]])
    if how == "unit_tax_id":
        sql, params = FIX_UNIT, [t, a["unit2"], cnpj(a["tax_root"], "0055")]
    else:
        tax_ids = dict(db.admin("""select id::text, tax_id from public.units where tenant_id = %s
            and legal_entity_id = %s and tax_id is not null""", [t, entity]))
        new = {u: cnpj(OTHER_ROOT, value[8:12]) for u, value in tax_ids.items()}
        new[a["unit2"]] = cnpj(OTHER_ROOT, "0055")
        sql, params = FIX_ROOT, [t, entity, OTHER_ROOT, json.dumps(new)]
    db.fails("42501", operator(db), sql, params, aal="aal2")
    db.run(PLATFORM, sql, params, aal="aal2")


def test_writes_of_the_same_account_do_not_queue_behind_each_other(db, a):
    first, second = (conversation_in(db, a, unit) for unit in (a["unit"], a["unit2"]))
    with db.session(a["owner"]) as one:
        one.execute(SAY, first)
        with db.session(a["owner"]) as other:
            other.execute("set local lock_timeout = '3s'")
            other.execute(SAY, second)
            other.execute(SAY, first)


def test_a_release_memory_holds_only_for_the_number_it_was_given_for(db, a, b):
    t, owner, unit = a["tenant"], a["owner"], a["unit2"]
    twin = twins(db, a, b)
    entity = db.admin("select legal_entity_id from public.units where id = %s", [twin])[0][0]
    blocked = str(db.one(b["owner"], NEW_UNIT, [b["tenant"], "outra", entity, cnpj(a["tax_root"], "0060")]))
    db.platform(REACH, [b["tenant"], blocked])
    db.platform(RELEASE, [t, unit])
    db.run(owner, REOPEN, [t, unit])
    denied(db, PLATFORM, FIX_UNIT, [t, unit, cnpj(a["tax_root"], "0060")], aal="aal2")


@pytest.mark.parametrize("released", [False, True])
def test_account_cannot_put_a_tax_id_on_its_blocked_unit(db, a, b, released):
    """Gravar na unidade bloqueada o número de outra conta estenderia o bloqueio a ela."""
    t, unit = a["tenant"], a["unit2"]
    _, other = unit_of(db, b["owner"], b["tenant"], a["tax_root"], "0055")
    close(db, b, other)
    db.platform(REACH, [t, unit])
    db.platform(FIX_UNIT, [t, unit, None])
    if released:
        db.platform(RELEASE, [t, unit])
    for number in (cnpj(a["tax_root"], "0055"), cnpj(a["tax_root"], "0056")):
        denied(db, a["owner"], SET_TAX_ID, [t, unit, number])
    db.run(b["owner"], REOPEN, [b["tenant"], other])
    db.platform(FIX_UNIT, [t, unit, cnpj(a["tax_root"], "0056")])  # o proprietário da Bortys grava


def test_account_still_fills_the_tax_id_of_an_unblocked_unit(db, a):
    t, unit = a["tenant"], a["unit2"]
    close(db, a, unit)
    db.platform(FIX_UNIT, [t, unit, None])
    db.run(a["owner"], SET_TAX_ID, [t, unit, cnpj(a["tax_root"], "0057")])
