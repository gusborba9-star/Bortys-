"""Redução de contrato: recusada acima da ocupação, agendada sem exclusões, cancelada por aumento."""
import uuid

import pytest

from conftest import NEW_UNIT, PLATFORM, SUPPORT, uid
from test_organization_limits import CLOSE, FORCE, SET_LIMITS, START, limits, race

SCHEDULE = "select public.platform_schedule_reduction(%s, %s, %s, %s, now() + interval '1 day', %s)::text"
SCHEDULE_AT = "select public.platform_schedule_reduction(%s, %s, %s, %s, %s, %s)::text"
APPLY = "select public.platform_apply_reduction(%s)"
CANCEL = "select public.platform_cancel_reduction(%s, %s)"
CURRENT = "select max_units, max_members, max_legal_entities from public.tenant_limits where tenant_id = %s"


def schedule(db, t, units, members=60, entities=3):
    return db.platform(SCHEDULE, [t, units, members, entities, "novo contrato"])[0][0]


def due(db, change):
    # por classe e não por nome: o preparo não pode reprovar só porque um gatilho saiu
    db.admin("alter table public.limit_changes disable trigger user")
    db.admin("update public.limit_changes set effective_at = now() - interval '1 second' where id = %s", [change])
    db.admin("alter table public.limit_changes enable trigger user")


def counts(db, t):
    return tuple(db.admin(f"select count(*) from public.{x} where tenant_id = %s", [t])[0][0]
                 for x in ("units", "memberships", "legal_entities", "customers", "ledger_entries"))


@pytest.mark.parametrize("new", [(1, 60, 3), (10, 1, 3), (10, 60, 1)])
def test_immediate_reduction_below_occupation_is_refused(db, a, new):
    t = a["tenant"]
    db.member(t, a["owner"], 700, ["catalog.read"])
    db.run(a["owner"], "select public.create_legal_entity(%s, 'B')", [t])
    message = db.fails("55000", PLATFORM, SET_LIMITS, [t, *new], aal="aal2")
    assert "occupation exceeds" in message
    assert db.admin(CURRENT, [t]) == [(10, 60, 3)]


def test_closing_units_and_pending_invitations_count_against_a_reduction(db, a):
    t = a["tenant"]
    db.run(a["owner"], START, [t, a["unit2"]])
    db.fails("55000", PLATFORM, SET_LIMITS, [t, 1, 60, 3], aal="aal2")
    db.one(a["owner"], "select public.invite_member(%s, %s)", [t, uid(701)])
    db.fails("55000", PLATFORM, SET_LIMITS, [t, 10, 1, 3], aal="aal2")


def test_retained_slots_do_not_block_a_reduction(db, a):
    t = a["tenant"]
    db.run(a["owner"], START, [t, a["unit2"]])
    db.run(a["owner"], CLOSE, [t, a["unit2"]])
    limits(db, t, units=1)
    assert db.admin(CURRENT, [t])[0][0] == 1


def test_scheduled_reduction_waits_for_the_date_and_for_the_occupation(db, a):
    t = a["tenant"]
    before = counts(db, t)
    change = schedule(db, t, 1)
    db.fails("55000", PLATFORM, APPLY, [change], aal="aal2")  # antes da data
    due(db, change)
    assert db.platform(APPLY, [change])[0][0] == "blocked"
    assert db.platform(APPLY, [change])[0][0] == "blocked"
    assert db.admin(CURRENT, [t]) == [(10, 60, 3)] and counts(db, t) == before
    db.platform(FORCE, [t, a["unit2"]])  # vaga retida não impede
    assert db.platform(APPLY, [change])[0][0] == "applied"
    assert db.platform(APPLY, [change])[0][0] == "applied"
    assert db.admin(CURRENT, [t]) == [(1, 60, 3)] and counts(db, t) == before
    trail = db.admin("""select action, actor_user_id::text, before ->> 'max_units', after ->> 'max_units'
        from public.audit_events where tenant_id = %s and action in ('limits', 'reduction_blocked')
        order by id""", [t])
    assert [r[0] for r in trail] == ["reduction_blocked", "reduction_blocked", "limits"]
    assert trail[-1] == ("limits", PLATFORM, "10", "1")


def test_scheduled_reduction_never_removes_anything(db, a):
    t = a["tenant"]
    for n in range(3):
        db.member(t, a["owner"], 710 + n, ["catalog.read"])
    before = counts(db, t)
    change = schedule(db, t, 1, 1, 1)
    due(db, change)
    assert db.platform(APPLY, [change])[0][0] == "blocked"
    assert counts(db, t) == before
    assert db.admin("select count(*) from public.memberships where tenant_id = %s and status = 'active'",
                    [t])[0][0] == 4


@pytest.mark.parametrize("new", [(11, 60, 3), (10, 61, 3), (9, 60, 4), (10, 60, 3), (None, 60, 3)])
def test_a_reduction_lowers_something_and_raises_nothing(db, a, new):
    db.fails("22023", PLATFORM, SCHEDULE, [a["tenant"], *new, "inválida"], aal="aal2")


def test_reduction_history_cannot_be_rewritten(db, a):
    t = a["tenant"]
    row = "select to_jsonb(c) from public.limit_changes c where id = %s"
    change = schedule(db, t, 5)
    pending = db.admin(row, [change])
    # pendente: só a resolução pode ser gravada
    db.admin_fails("42501", "update public.limit_changes set max_units = 1 where id = %s", [change])
    db.admin_fails("42501", "delete from public.limit_changes where id = %s", [change])
    assert db.admin(row, [change]) == pending
    db.platform(CANCEL, [change, "cliente desistiu"])
    resolved = db.admin(row, [change])
    db.admin_fails("42501", "update public.limit_changes set resolution = 'outra' where id = %s", [change])
    db.admin_fails("42501", """update public.limit_changes set status = 'pending', resolved_by = null,
        resolved_at = null, resolution = null where id = %s""", [change])
    db.admin_fails("42501", "delete from public.limit_changes where id = %s", [change])
    assert db.admin(row, [change]) == resolved


def test_schedule_validation_and_single_pending(db, a):
    t = a["tenant"]
    for bad in ["2000-01-01", None]:
        db.fails("22023", PLATFORM, SCHEDULE_AT, [t, 5, 60, 3, bad, "data errada"], aal="aal2")
    db.fails("23514", PLATFORM, SCHEDULE_AT, [t, 5, 60, 3, "infinity", "sem fim"], aal="aal2")
    db.fails("23514", PLATFORM, SCHEDULE, [t, 0, 60, 3, "sem unidades"], aal="aal2")
    args = [t, 5, 60, 3, "2031-01-01", "contrato"]
    first = db.platform(SCHEDULE_AT, args)[0][0]
    assert db.platform(SCHEDULE_AT, args)[0][0] == first  # repetir não duplica
    db.fails("55000", PLATFORM, SCHEDULE_AT, [t, 4, 60, 3, "2031-01-01", "outra"], aal="aal2")
    assert db.admin("select count(*) from public.limit_changes where tenant_id = %s", [t])[0][0] == 1
    db.platform(CANCEL, [first, "cliente desistiu"])
    db.fails("22023", PLATFORM, CANCEL, [first, "de novo"], aal="aal2")
    assert db.platform(APPLY, [first])[0][0] == "cancelled"
    schedule(db, t, 4)


def test_increase_cancels_the_pending_reduction_and_says_what_changed(db, a):
    t = a["tenant"]
    change = schedule(db, t, 5)
    limits(db, t, units=12)
    row = db.admin("select status, resolution, resolved_by::text, resolved_at is not null "
                   "from public.limit_changes where id = %s", [change])[0]
    assert row == ("cancelled", "cancelled by a limit increase", PLATFORM, True)
    trail = db.admin("""select actor_user_id::text, before ->> 'max_units', after ->> 'max_units',
        after -> 'cancelled_reduction' ->> 'id', after -> 'cancelled_reduction' ->> 'max_units'
        from public.audit_events where tenant_id = %s and action = 'limits'""", [t])
    assert trail == [(PLATFORM, "10", "12", change, "5")]
    assert db.platform(APPLY, [change])[0][0] == "cancelled"
    assert db.admin(CURRENT, [t])[0][0] == 12


def test_a_mixed_change_with_any_increase_cancels(db, a):
    change = schedule(db, a["tenant"], 5)
    limits(db, a["tenant"], units=9, members=70)
    assert db.admin("select status from public.limit_changes where id = %s", [change]) == [("cancelled",)]


@pytest.mark.parametrize("new,expected", [
    ((10, 60, 3), "pending"),    # nada mudou
    ((8, 60, 3), "pending"),     # redução parcial: a agendada continua sendo uma redução
    ((5, 60, 3), "cancelled"),   # já é o que estava agendado
    ((4, 60, 3), "cancelled"),   # a agendada passaria a ser aumento
    ((10, 40, 3), "cancelled"),  # a agendada devolveria acessos
])
def test_immediate_change_only_cancels_what_stops_making_sense(db, a, new, expected):
    t = a["tenant"]
    change = schedule(db, t, 5)
    db.platform(SET_LIMITS, [t, *new])
    assert db.admin("select status from public.limit_changes where id = %s", [change]) == [(expected,)]


def test_a_refused_change_does_not_cancel_the_pending_reduction(db, a):
    t = a["tenant"]
    change = schedule(db, t, 5)
    db.fails("55000", PLATFORM, SET_LIMITS, [t, 1, 70, 3], aal="aal2")
    assert db.admin("select status from public.limit_changes where id = %s", [change]) == [("pending",)]


def test_reductions_are_platform_only_private_and_immutable(db, a, b):
    t = a["tenant"]
    change = schedule(db, t, 5)
    for user, aal in [(a["owner"], "aal2"), (SUPPORT, "aal2"), (PLATFORM, "aal1"), (None, "aal2")]:
        db.fails("42501", user, SCHEDULE, [t, 4, 60, 3, "ataque"], aal=aal)
        db.fails("42501", user, APPLY, [change], aal=aal)
        db.fails("42501", user, CANCEL, [change, "ataque"], aal=aal)
    manager, _, _ = db.member(t, a["owner"], 720, ["units.manage"])
    plain, _, _ = db.member(t, a["owner"], 721, ["catalog.read"])
    count = "select count(*) from public.limit_changes"
    assert db.one(a["owner"], count) == 1 and db.one(manager, count) == 1
    assert db.one(plain, count) == 0 and db.one(b["owner"], count) == 0
    for sql in ["update public.limit_changes set max_units = 99", "delete from public.limit_changes",
                "select app.lock_quota(gen_random_uuid())", "select app.over_limits(gen_random_uuid(), 1, 1, 1)",
                "select app.units_occupied(gen_random_uuid())"]:
        db.fails("42501", a["owner"], sql)
    db.admin_fails("42501", "update public.limit_changes set max_units = 99")
    db.admin_fails("42501", "delete from public.limit_changes")
    db.admin_fails("42501", "truncate public.limit_changes")
    db.platform(CANCEL, [change, "fim do teste"])
    db.admin_fails("42501", "update public.limit_changes set status = 'pending', resolved_at = null")
    db.fails("22023", PLATFORM, APPLY, [str(uuid.uuid4())], aal="aal2")


@pytest.mark.parametrize("isolation", ["read committed", "repeatable read", "serializable"])
def test_reduction_and_new_units_never_end_over_the_limit(db, a, isolation):
    t, owner = a["tenant"], a["owner"]
    change = schedule(db, t, 2)
    due(db, change)
    calls = [(PLATFORM, APPLY, [change])] + [(owner, NEW_UNIT, db.unit_args(t, f"c{n}")) for n in range(7)]
    results = race(db, calls, isolation)
    assert set(results) <= {"ok", "53400", "40001"}, results
    limit = db.admin(CURRENT, [t])[0][0]
    used = db.admin("select count(*) from public.units where tenant_id = %s and state <> 'closed'", [t])[0][0]
    assert used <= limit, (used, limit, results)
