"""CNPJ usado por mais de uma conta: um bloqueio não prende o titular verdadeiro sem saída, a recusa
a quem só coincide no número não revela o bloqueio, e a exceção não vira atalho para o bloqueado.
"""
import psycopg
import pytest

from conftest import NEW_UNIT, PLATFORM, SUPPORT, cnpj, uid
from test_block_scopes import PROVISION, SCOPED, SHARED, blocks, provision, unit_of
from test_forced_closure import operator
from test_organization_limits import FORCE, REOPEN, limits
from test_unit_lifecycle import close, state

SPARE = "select public.platform_set_block_exception(%s, %s, %s, %s, 'titularidade verificada')"
ROOT_V = "70000007"
NEUTRAL = "tax id requires verification by Bortys"
OWN = "blocked by Bortys: release required"
ROWS = "select other_tenant_id::text, exempt from public.block_exceptions where tenant_id = %s order by decided_at"


def refusal(db, user, sql, params=None, **kw):
    """Mensagem principal da recusa, a única que a API devolve ao cliente."""
    with pytest.raises(psycopg.Error) as err:
        db.run(user, sql, params, **kw)
    assert err.value.sqlstate == "55000", err.value
    return err.value.diag.message_primary


def spare(db, source, other, exempt=True, root=ROOT_V):
    db.platform(SPARE, [source, other, root, exempt])


def squat(db, a, scope=None):
    """A conta A cadastra o número de outra empresa e a Bortys o bloqueia."""
    entity, unit = unit_of(db, a["owner"], a["tenant"], ROOT_V)
    if scope is None:
        db.platform(FORCE, [a["tenant"], unit])
    else:
        db.platform(SCOPED, [a["tenant"], unit, scope])
    return entity, unit


def register(db, who, branch="0001", root=ROOT_V):
    """Empresa legal com a raiz (uma só por conta) e uma unidade com o número."""
    t, owner = who["tenant"], who["owner"]
    limits(db, t)
    found = db.admin("select id::text from public.legal_entities where tenant_id = %s and tax_root = %s", [t, root])
    entity = found[0][0] if found else str(db.one(owner, "select public.create_legal_entity(%s, 'Titular', %s)",
                                                  [t, root]))
    return [t, "Titular", entity, cnpj(root, branch)]


def try_unit(db, who, branch="0001", root=ROOT_V):
    return refusal(db, who["owner"], NEW_UNIT, register(db, who, branch, root))


def open_unit(db, who, branch="0001", root=ROOT_V):
    return str(db.one(who["owner"], NEW_UNIT, register(db, who, branch, root)))


@pytest.fixture
def c(db):
    owner = uid(30)
    return {"tenant": provision(db, "terceira", owner, "80000008"), "owner": owner}


# ───────────────────────── quem chega depois do bloqueio ─────────────────────────

def test_the_true_holder_is_refused_neutrally_and_freed_without_freeing_the_blocked_account(db, a, b, c):
    t, other = a["tenant"], b["tenant"]
    _, squatted = squat(db, a)
    assert try_unit(db, b) == NEUTRAL
    spare(db, t, other)
    open_unit(db, b)
    assert try_unit(db, c) == NEUTRAL          # a decisão vale só para a conta verificada
    assert refusal(db, a["owner"], REOPEN, [t, squatted]) != NEUTRAL
    assert state(db, squatted) == "closed"


def test_withdrawing_the_exception_refuses_again(db, a, b):
    squat(db, a)
    spare(db, a["tenant"], b["tenant"])
    unit = open_unit(db, b)
    close(db, b, unit)
    spare(db, a["tenant"], b["tenant"], False)
    assert refusal(db, b["owner"], REOPEN, [b["tenant"], unit]) == NEUTRAL
    spare(db, a["tenant"], b["tenant"], True)  # vale a decisão mais recente
    db.run(b["owner"], REOPEN, [b["tenant"], unit])
    assert db.admin(ROWS, [a["tenant"]]) == [(b["tenant"], v) for v in (True, False, True)]


@pytest.mark.parametrize("scope", ["legal_entity", "account"])
def test_wider_blocks_also_accept_the_individual_decision(db, a, b, c, scope):
    squat(db, a, scope)
    for who in (b, c):
        limits(db, who["tenant"])
        assert refusal(db, who["owner"], "select public.create_legal_entity(%s, 'x', %s)",
                       [who["tenant"], ROOT_V]) == NEUTRAL
    spare(db, a["tenant"], b["tenant"])
    open_unit(db, b)
    assert refusal(db, c["owner"], "select public.create_legal_entity(%s, 'x', %s)",
                   [c["tenant"], ROOT_V]) == NEUTRAL
    assert [r[1:] for r in blocks(db, a["tenant"])] == [(scope, "active")]


def test_a_root_reached_only_by_an_account_block_can_be_excepted(db, a, b):
    """Nenhuma unidade bloqueada tem a raiz: só o bloqueio ampliado a alcança."""
    t = a["tenant"]
    limits(db, t)
    db.run(a["owner"], "select public.create_legal_entity(%s, 'Outra', %s)", [t, ROOT_V])
    db.platform(SCOPED, [t, a["unit2"], "account"])
    limits(db, b["tenant"])
    assert refusal(db, b["owner"], "select public.create_legal_entity(%s, 'x', %s)",
                   [b["tenant"], ROOT_V]) == NEUTRAL
    spare(db, t, b["tenant"])
    open_unit(db, b)


def test_a_blocked_account_is_told_that_it_is_blocked(db, a):
    t, owner = a["tenant"], a["owner"]
    entity, squatted = squat(db, a, "legal_entity")
    assert refusal(db, owner, REOPEN, [t, squatted]) in (OWN, "return to operation requires Bortys release")
    assert refusal(db, owner, NEW_UNIT, [t, "x", entity, cnpj(ROOT_V, "0002")]) == OWN


def test_a_new_owner_of_a_blocked_account_is_told_too(db, a):
    """Os donos mudaram por inteiro: a conta continua sendo a bloqueada."""
    t, owner = a["tenant"], a["owner"]
    entity, _ = squat(db, a, "legal_entity")
    heir = uid(740)
    make_owner(db, a, heir)
    first = str(db.admin("select id from public.memberships where tenant_id = %s and user_id = %s", [t, owner])[0][0])
    db.run(heir, "select public.set_membership_status(%s, %s, 'revoked')", [t, first])
    assert refusal(db, heir, NEW_UNIT, [t, "x", entity, cnpj(ROOT_V, "0002")]) == OWN


def test_new_owners_repeating_the_blocked_number_are_told_it_is_their_block(db, a):
    t, owner = a["tenant"], a["owner"]
    entity, _ = squat(db, a)
    heir = uid(741)
    make_owner(db, a, heir)
    first = str(db.admin("select id from public.memberships where tenant_id = %s and user_id = %s", [t, owner])[0][0])
    db.run(heir, "select public.set_membership_status(%s, %s, 'revoked')", [t, first])
    assert refusal(db, heir, NEW_UNIT, [t, "x", entity, cnpj(ROOT_V, "0001")]) == OWN


def test_an_owner_of_the_blocked_account_is_told_in_a_second_account(db, a):
    squat(db, a)
    second = {"tenant": provision(db, "segunda", a["owner"], None), "owner": a["owner"]}
    assert try_unit(db, second) == OWN


def test_a_former_owner_frozen_in_the_block_is_told_too(db, a):
    t, owner = a["tenant"], a["owner"]
    squat(db, a)
    partner, membership, _ = db.member(t, owner, 720, ["units.manage"])
    role = str(db.admin("select id from public.roles where tenant_id = %s and is_owner", [t])[0][0])
    db.run(owner, "select public.assign_role(%s, %s, %s, null)", [t, membership, role])
    first = str(db.admin("select id from public.memberships where tenant_id = %s and user_id = %s", [t, owner])[0][0])
    db.run(partner, "select public.set_membership_status(%s, %s, 'revoked')", [t, first])
    mine = {"tenant": provision(db, "antigo-dono", owner, None), "owner": owner}
    assert try_unit(db, mine) == OWN
    theirs = {"tenant": provision(db, "dono-atual", partner, None), "owner": partner}
    assert try_unit(db, theirs) == OWN


def test_provisioning_for_the_blocked_person_says_so_and_for_a_stranger_stays_neutral(db, a):
    squat(db, a, "legal_entity")
    assert refusal(db, PLATFORM, PROVISION, ["p1", a["owner"], "company", ROOT_V], aal="aal2") == OWN
    assert refusal(db, PLATFORM, PROVISION, ["p2", uid(900), "company", ROOT_V], aal="aal2") == NEUTRAL


# ───────────────────────── a exceção não é atalho ─────────────────────────

def test_only_the_bortys_owner_with_mfa_decides(db, a, b):
    squat(db, a)
    params = [a["tenant"], b["tenant"], ROOT_V, True]
    for user, aal in [(operator(db), "aal2"), (SUPPORT, "aal2"), (PLATFORM, "aal1"), (a["owner"], "aal2"),
                      (b["owner"], "aal2"), (None, "aal2")]:
        db.fails("42501", user, SPARE, params, aal=aal)
    db.fails("42501", None, SPARE, params, role="anon")
    for sql in ["select * from public.block_exceptions",
                "insert into public.block_exceptions (tenant_id, other_tenant_id, tax_root, exempt, reason, "
                "decided_by) values (gen_random_uuid(), gen_random_uuid(), '70000007', true, 'xxxxx', "
                "gen_random_uuid())"]:
        for user in (b["owner"], PLATFORM):
            db.fails("42501", user, sql, aal="aal2")
    assert db.admin("select count(*) from public.block_exceptions")[0][0] == 0


def test_invalid_decisions_record_nothing(db, a, b, c):
    t, other = a["tenant"], b["tenant"]
    squat(db, a)
    for source, target, root, exempt in [
        (t, t, ROOT_V, True), (t, t, ROOT_V, False), (t, uid(999), ROOT_V, True), (t, None, ROOT_V, True), (t, other, ROOT_V, None),
        (t, other, None, True), (t, other, "80000008", True), (c["tenant"], other, ROOT_V, True),
        (None, other, ROOT_V, True),
    ]:
        db.fails("22023", PLATFORM, SPARE, [source, target, root, exempt], aal="aal2")
    db.fails("22023", PLATFORM, "select public.platform_set_block_exception(%s, %s, %s, true, ' ')",
             [t, other, ROOT_V], aal="aal2")
    assert db.admin("select count(*) from public.block_exceptions")[0][0] == 0


def test_a_unit_that_returned_to_operation_has_nothing_to_except(db, a, b):
    t = a["tenant"]
    _, unit = squat(db, a)
    db.platform("select public.platform_release_unit_operation(%s, %s, 'análise concluída')", [t, unit])
    spare(db, t, b["tenant"], False)           # liberada e ainda sem uso: o bloqueio existe
    db.run(a["owner"], REOPEN, [t, unit])
    db.fails("22023", PLATFORM, SPARE, [t, b["tenant"], ROOT_V, True], aal="aal2")


def test_no_exception_for_an_account_that_shares_an_owner(db, a):
    t = a["tenant"]
    squat(db, a)
    second = provision(db, "mesmo-dono", a["owner"], None)
    db.fails("22023", PLATFORM, SPARE, [t, second, ROOT_V, True], aal="aal2")
    spare(db, t, second, False)                # retirar não depende de titularidade


def owner_role(db, tenant):
    return str(db.admin("select id from public.roles where tenant_id = %s and is_owner", [tenant])[0][0])


def make_owner(db, who, person):
    t, owner = who["tenant"], who["owner"]
    membership = str(db.one(owner, "select public.invite_member(%s, %s)", [t, person]))
    db.run(person, "select public.accept_invitation(%s)", [t])
    db.run(owner, "select public.assign_role(%s, %s, %s, null)", [t, membership, owner_role(db, t)])


@pytest.mark.parametrize("scope", [None, "legal_entity"])
def test_the_exception_dies_when_the_accounts_come_to_share_an_owner(db, a, b, scope):
    squat(db, a, scope)
    spare(db, a["tenant"], b["tenant"])
    unit = open_unit(db, b)
    close(db, b, unit)
    make_owner(db, b, a["owner"])
    assert refusal(db, b["owner"], REOPEN, [b["tenant"], unit]) == OWN


def test_a_frozen_owner_never_gets_an_exception_through_another_account(db, a, b):
    t, owner = a["tenant"], a["owner"]
    squat(db, a)
    partner = uid(731)
    make_owner(db, a, partner)
    first = str(db.admin("select id from public.memberships where tenant_id = %s and user_id = %s", [t, owner])[0][0])
    db.run(partner, "select public.set_membership_status(%s, %s, 'revoked')", [t, first])
    mine = provision(db, "dono-antigo", owner, None)
    db.fails("22023", PLATFORM, SPARE, [t, mine, ROOT_V, True], aal="aal2")
    theirs = provision(db, "dono-novo", partner, None)
    db.fails("22023", PLATFORM, SPARE, [t, theirs, ROOT_V, True], aal="aal2")


def test_unknown_ownership_is_never_treated_as_distinct(db, a, b):
    distinct = "select app.distinct_ownership(%s, %s, '{}')"
    assert db.admin(distinct, [a["tenant"], b["tenant"]]) == [(True,)]
    assert db.admin(distinct, [a["tenant"], uid(999)]) == [(False,)]      # conta sem proprietário conhecido


def test_a_later_block_needs_a_new_decision(db, a, b):
    t = a["tenant"]
    _, squatted = squat(db, a)
    spare(db, t, b["tenant"])
    unit = open_unit(db, b)
    close(db, b, unit)
    db.platform(SHARED, [t, squatted, "legal_entity", True])    # decisão nova sobre a mesma unidade
    assert refusal(db, b["owner"], REOPEN, [b["tenant"], unit]) == NEUTRAL
    spare(db, t, b["tenant"])
    db.run(b["owner"], REOPEN, [b["tenant"], unit])


def test_an_exception_covers_only_the_account_it_names(db, a, b, c):
    squat(db, a)
    spare(db, a["tenant"], c["tenant"])
    assert try_unit(db, b) == NEUTRAL
    open_unit(db, c)


def test_each_blocking_account_needs_its_own_decision(db, a, b, c):
    squat(db, a)
    spare(db, a["tenant"], b["tenant"])
    spare(db, a["tenant"], c["tenant"])
    theirs = open_unit(db, c)
    db.platform(SHARED, [c["tenant"], theirs, "unit", True])
    spare(db, a["tenant"], b["tenant"])        # decisão posterior de a não responde pelo bloqueio de c
    assert try_unit(db, b) == NEUTRAL
    spare(db, c["tenant"], b["tenant"])
    open_unit(db, b)


def test_an_exception_covers_only_the_root_it_names(db, a, b):
    t = a["tenant"]
    squat(db, a)
    _, second = unit_of(db, a["owner"], t, "90000019")
    db.platform(FORCE, [t, second])
    spare(db, t, b["tenant"])
    assert try_unit(db, b, root="90000019") == NEUTRAL
    open_unit(db, b)


def test_the_decision_is_audited_only_for_the_platform(db, a, b):
    squat(db, a)
    spare(db, a["tenant"], b["tenant"])
    rows = db.admin("""select tenant_id, actor_user_id::text, reason, after ->> 'tenant_id', after ->> 'other_tenant_id',
        after ->> 'exempt' from public.audit_events where entity_type = 'block_exceptions'""")
    assert rows == [(None, PLATFORM, "titularidade verificada", a["tenant"], b["tenant"], "true")]
    for who in (a, b):
        assert db.run(who["owner"], "select count(*) from public.audit_events "
                                    "where entity_type = 'block_exceptions'") == [(0,)]


def test_decisions_cannot_be_rewritten_even_by_the_database_owner(db, a, b):
    squat(db, a)
    spare(db, a["tenant"], b["tenant"])
    for sql in ["update public.block_exceptions set exempt = false", "delete from public.block_exceptions",
                "truncate public.block_exceptions"]:
        db.admin_fails("42501", sql)
    db.admin_fails("23514", """insert into public.block_exceptions (tenant_id, other_tenant_id, tax_root, exempt,
        reason, decided_by) values (%s, %s, %s, true, repeat('x', 2001), %s)""",
                   [a["tenant"], b["tenant"], ROOT_V, PLATFORM])
    assert db.admin(ROWS, [a["tenant"]]) == [(b["tenant"], True)]


def test_a_registration_with_an_old_snapshot_does_not_use_a_withdrawn_exception(db, a, b):
    squat(db, a)
    spare(db, a["tenant"], b["tenant"])
    params = register(db, b)
    with db.connect(autocommit=False) as conn:
        conn.execute("set transaction isolation level repeatable read")
        conn.execute("set local role authenticated")
        conn.execute("select set_config('request.jwt.claims', %s, true)", ['{"sub": "%s"}' % b["owner"]])
        conn.execute("select count(*) from public.units").fetchone()
        spare(db, a["tenant"], b["tenant"], False)
        with pytest.raises(psycopg.errors.SerializationFailure):
            conn.execute(NEW_UNIT, params)
        conn.rollback()


# ───────────────────────── CNPJ já compartilhado no momento do bloqueio ─────────────────────────

def shared_squat(db, a, b):
    _, unit = unit_of(db, a["owner"], a["tenant"], ROOT_V)
    theirs = open_unit(db, b, "0002")
    return unit, theirs


@pytest.mark.parametrize("closed_before", [False, True])
def test_shared_root_asks_the_bortys_owner_even_for_the_unit_scope(db, a, b, closed_before):
    t = a["tenant"]
    unit, _ = shared_squat(db, a, b)
    if closed_before:
        close(db, a, unit)
    before = state(db, unit)
    op = operator(db)
    db.fails("42501", op, SHARED, [t, unit, "unit", True], aal="aal2")
    db.fails("42501", op, FORCE, [t, unit], aal="aal2")
    message = refusal(db, PLATFORM, FORCE, [t, unit], aal="aal2")
    assert message.startswith("tax root is registered in another account")
    assert state(db, unit) == before and db.admin(ROWS, [t]) == []
    assert db.admin("select operation_release from public.units where id = %s", [unit]) == [(None,)]


@pytest.mark.parametrize("closed_before", [False, True])
@pytest.mark.parametrize("scope", ["unit", "legal_entity", "account"])
def test_sparing_at_closing_frees_who_already_had_the_root_and_nobody_else(db, a, b, c, scope, closed_before):
    t = a["tenant"]
    unit, _ = shared_squat(db, a, b)
    mine = {"tenant": provision(db, "do-mesmo-dono", a["owner"], None), "owner": a["owner"]}
    register(db, mine)
    if closed_before:
        close(db, a, unit)
    db.platform(SHARED, [t, unit, scope, False])
    assert db.admin(ROWS, [t]) == [(b["tenant"], True)]
    open_unit(db, b, "0001")                   # o mesmo número da unidade bloqueada
    assert try_unit(db, mine, "0001") == OWN
    limits(db, c["tenant"])
    message = refusal(db, c["owner"], NEW_UNIT, register(db, c)) if scope == "unit" else \
        refusal(db, c["owner"], "select public.create_legal_entity(%s, 'x', %s)", [c["tenant"], ROOT_V])
    assert message == NEUTRAL


@pytest.mark.parametrize("closed_before", [False, True])
def test_reaching_at_closing_refuses_the_other_holder_neutrally(db, a, b, closed_before):
    t = a["tenant"]
    unit, _ = shared_squat(db, a, b)
    if closed_before:
        close(db, a, unit)
    db.platform(SHARED, [t, unit, "unit", True])
    assert db.admin(ROWS, [t]) == []
    assert try_unit(db, b, "0001") == NEUTRAL


def test_unshared_root_still_closes_by_the_operator_without_a_question(db, a):
    db.run(operator(db), FORCE, [a["tenant"], a["unit2"]], aal="aal2")
    assert state(db, a["unit2"]) == "closed"
