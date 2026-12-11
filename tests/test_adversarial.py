"""Segunda rodada de ataque ao próprio modelo: vazamentos por mensagens de erro,
sondagem entre unidades, travas por estranhos e datas forjadas."""
import json

import psycopg
import pytest

from conftest import insert, uid


def answer(db, user, sql, params):
    with pytest.raises(psycopg.Error) as err:
        db.run(user, sql, params)
    return err.value.sqlstate, err.value.diag.message_primary, err.value.diag.message_detail


def test_booking_conflicts_do_not_reveal_another_units_agenda(db, a):
    user, _, _ = db.member(a["tenant"], a["owner"], 201, ["schedule.read", "schedule.write"], unit=a["unit2"])
    sql = """insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at, status)
             values (%s, %s, %s, %s, %s, %s, 'confirmed')"""
    busy = answer(db, user, sql, [a["tenant"], a["unit2"], a["resource"], a["customer"],
                                  "2031-01-10 10:00+00", "2031-01-10 11:00+00"])
    free = answer(db, user, sql, [a["tenant"], a["unit2"], a["resource"], a["customer"],
                                  "2032-01-10 10:00+00", "2032-01-10 11:00+00"])
    assert busy == free and busy[0] == "23503", (busy, free)


def test_booking_cannot_be_moved_to_probe_another_unit(db, a):
    user, _, _ = db.member(a["tenant"], a["owner"], 202, ["schedule.read", "schedule.write"], unit=a["unit2"])
    resource = insert(db, a["owner"], "resources", {"tenant_id": a["tenant"], "unit_id": a["unit2"], "name": "S2"})
    own = insert(db, user, "bookings", {"tenant_id": a["tenant"], "unit_id": a["unit2"], "resource_id": resource,
                 "customer_id": a["customer"], "starts_at": "2031-01-10 10:00+00", "ends_at": "2031-01-10 11:00+00",
                 "status": "confirmed"})
    got = answer(db, user, "update public.bookings set resource_id = %s where id = %s", [a["resource"], own])
    assert got[0] == "23503", got


def test_stock_sources_of_another_unit_cannot_be_probed(db, a):
    user, _, _ = db.member(a["tenant"], a["owner"], 203, ["stock.read", "stock.write"], unit=a["unit2"])
    sql = """insert into public.stock_movements (tenant_id, unit_id, stock_item_id, delta, reason, source_type, source_id)
             values (%s, %s, %s, 1, 'receipt', 'seed', %s)"""
    existing = answer(db, user, sql, [a["tenant"], a["unit2"], a["stock"], "1"])
    missing = answer(db, user, sql, [a["tenant"], a["unit2"], a["stock"], "nao-existe"])
    assert existing == missing and existing[0] == "23503", (existing, missing)


def test_module_state_of_another_company_is_not_disclosed(db, a, b):
    assert db.one(a["owner"], "select app.module_enabled(%s, 'crm')", [a["tenant"]]) is True
    assert db.one(b["owner"], "select app.module_enabled(%s, 'crm')", [a["tenant"]]) is False


@pytest.mark.parametrize("who,locks", [("outsider", False), ("owner", True)])
def test_only_people_of_the_company_can_hold_its_lock(db, a, b, who, locks):
    user = a["owner"] if who == "owner" else b["owner"]
    with db.connect() as holder, holder.transaction():
        holder.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps({"sub": user})])
        holder.execute("select app.lock_tenant(%s)", [a["tenant"]])
        probe = "select 1 from public.tenants where id = %s for update nowait"
        if locks:
            with pytest.raises(psycopg.errors.LockNotAvailable):
                db.admin(probe, [a["tenant"]])
        else:
            assert db.admin(probe, [a["tenant"]]) == [(1,)]


@pytest.mark.parametrize("table,extra", [
    ("customers", {"name": "x"}),
    ("service_requests", {"unit_id": "unit", "customer_id": "customer", "summary": "x"}),
    ("quotes", {"unit_id": "unit", "customer_id": "customer"}),
    ("work_orders", {"unit_id": "unit", "customer_id": "customer"}),
    ("conversations", {"unit_id": "unit", "customer_id": "customer", "channel": "phone"}),
    ("bookings", {"unit_id": "unit", "customer_id": "customer", "resource_id": "resource", "status": "confirmed",
                  "starts_at": "2033-01-01 10:00+00", "ends_at": "2033-01-01 11:00+00"}),
])
def test_creation_date_cannot_be_forged(db, a, table, extra):
    values = {k: a.get(v, v) if k.endswith("_id") else v for k, v in extra.items()}
    new = insert(db, a["owner"], table, {"tenant_id": a["tenant"], **values, "created_at": "2000-01-01"})
    assert db.admin(f"select created_at > now() - interval '1 minute' from public.{table} where id = %s", [new])[0][0]


def test_hostile_text_is_stored_as_data(db, a):
    hostile = "'; drop table public.customers; --"
    new = insert(db, a["owner"], "customers", {"tenant_id": a["tenant"], "name": hostile})
    assert db.admin("select name from public.customers where id = %s", [new])[0][0] == hostile
    db.fails("23514", a["owner"], "insert into public.customers (tenant_id, name) values (%s, %s)",
             [a["tenant"], "x" * 201])
    # o validador de campos recusa antes (22023: chave sem definição); a trava de tamanho da tabela continua como segunda defesa
    db.fails("22023", a["owner"], "update public.customer_assets set attributes = jsonb_build_object('a', "
             "(select string_agg(md5(i::text), '') from generate_series(1, 2000) i)) where id = %s", [a["asset"]])
    assert db.admin("select count(*) from pg_constraint where conrelid = 'public.customer_assets'::regclass and contype = 'c' "
                    "and pg_get_constraintdef(oid) like '%%pg_column_size(attributes)%%'")[0][0] >= 1


def test_extreme_amounts_fail_closed(db, a):
    sql = """insert into public.quote_lines (tenant_id, unit_id, quote_id, description, quantity, unit_price_cents)
             values (%s, %s, %s, 'x', %s, %s)"""
    db.fails("22003", a["owner"], sql, [a["tenant"], a["unit"], a["quote"], 999999999, 1000000000000])
    for quantity, price in [(0, 1), (-1, 1), (1, -1), ("NaN", 1)]:
        with pytest.raises(psycopg.Error):
            db.run(a["owner"], sql, [a["tenant"], a["unit"], a["quote"], quantity, price])
    assert db.admin("select total_cents from public.quotes where id = %s", [a["quote"]])[0][0] == 10000


def test_non_finite_dates_are_refused(db, a):
    sql = """insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at, status)
             values (%s, %s, %s, %s, %s, %s, 'confirmed')"""
    for start, end in [("-infinity", "2031-05-01 11:00+00"), ("2031-05-01 10:00+00", "infinity"),
                       ("infinity", "infinity")]:
        with pytest.raises(psycopg.Error):
            db.run(a["owner"], sql, [a["tenant"], a["unit"], a["resource"], a["customer"], start, end])
    db.fails("23514", a["owner"], "update public.quotes set status = 'sent', valid_until = 'infinity' where id = %s",
             [a["quote"]])


def test_random_user_has_no_foothold(db, a):
    stranger = uid(666)
    assert db.run(stranger, "select id from public.tenants") == []
    for call in ["select public.create_unit(%s, 'x')", "select public.accept_invitation(%s)",
                 "select public.save_role(%s, 'x', 'x', '{}')"]:
        db.fails("42501", stranger, call, [a["tenant"]])
