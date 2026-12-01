"""Falhas encontradas na revisão independente, reproduzidas como ataque.

Cada teste tenta repetir o abuso e confere também que o uso legítimo continua funcionando.
"""
import contextlib
import json

import psycopg
import pytest

from conftest import OWNER_A, uid
from test_organization_limits import REOPEN, START
from test_post_closure import RECEIPT, RESTORE, key
from test_unit_lifecycle import approved_quote, order

MOVE = """insert into public.stock_movements (tenant_id, unit_id, stock_item_id, delta, reason, source_type, source_id)
          values (%s, %s, %s, %s, %s, 'venda', %s)"""
ENTRY = """insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents, currency, source_type,
           source_id, reverses_id) values (%s, %s, %s, %s, %s, %s, %s, %s) returning id::text"""
PAYMENT = """insert into public.payment_references (tenant_id, unit_id, provider, external_id)
             values (%s, %s, 'psp', %s)"""


def entry(a, source_type, source_id, amount=7000, direction="in", unit=None, reverses=None, currency="BRL"):
    return [a["tenant"], unit or a["unit"], direction, amount, currency, source_type, source_id, reverses]


def done_order(db, a, quote=True):
    return order(db, a, approved_quote(db, a) if quote else None, ["in_progress", "done"])


def stock(db, a):
    return db.admin("""select s.on_hand, (select coalesce(sum(m.delta), 0) from public.stock_movements m
                       where m.stock_item_id = s.id) from public.stock_items s where s.id = %s""", [a["stock"]])[0]


# ───────────── estoque: saldo só muda junto do movimento ─────────────

def test_discarded_movement_never_changes_the_balance(db, a):
    clerk, _, _ = db.member(a["tenant"], a["owner"], 500, ["stock.write", "stock.read"], unit=a["unit"])
    base = [a["tenant"], a["unit"], a["stock"]]
    db.run(clerk, MOVE, base + [2, "receipt", "nota-1"])
    assert stock(db, a) == (7, 7)
    for suffix in [" on conflict do nothing",
                   " on conflict (tenant_id, stock_item_id, source_type, source_id) do nothing"]:
        for delta, reason in [(1000, "receipt"), (-6, "sale")]:
            assert db.run(clerk, MOVE + suffix, base + [delta, reason, "nota-1"]) == 0
            assert stock(db, a) == (7, 7)
    bulk = MOVE + ", (%s, %s, %s, %s, %s, 'venda', %s) on conflict do nothing"
    assert db.run(clerk, bulk, (base + [5, "receipt", "lote"]) * 2) == 1
    assert stock(db, a) == (12, 12)
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    assert db.run(clerk, MOVE + " on conflict do nothing", base + [50, "receipt", "nota-1"]) == 0
    assert stock(db, a) == (12, 12)


def test_no_before_insert_trigger_moves_values_in_other_tables(db):
    """Gatilho "before" roda mesmo quando a linha é descartada: não pode escrever fora dela."""
    found = db.admin(r"""
        select distinct c.relname, p.proname from pg_trigger t
        join pg_proc p on p.oid = t.tgfoid join pg_class c on c.oid = t.tgrelid
        join pg_namespace n on n.oid = c.relnamespace
        where n.nspname = 'public' and not t.tgisinternal and (t.tgtype & 2) = 2 and (t.tgtype & 4) = 4
          and p.prosrc ~* '(update|insert\s+into|delete\s+from)\s+(public|app)\.'""")
    # a única exceção libera reservas vencidas, e isso vale com ou sem a nova reserva
    assert found == [("bookings", "release_expired_holds")]


# ───────────── financeiro: uma unidade não ocupa a origem de outra ─────────────

def two_clerks(db, a):
    here, _, _ = db.member(a["tenant"], a["owner"], 510, ["finance.write", "finance.read"], unit=a["unit"])
    other, _, _ = db.member(a["tenant"], a["owner"], 511, ["finance.write", "finance.read"], unit=a["unit2"])
    return here, other


def test_other_unit_cannot_occupy_ledger_or_payment_sources(db, a):
    here, other = two_clerks(db, a)
    db.run(other, ENTRY, entry(a, "caixa", "cupom-1", unit=a["unit2"]))
    db.run(here, ENTRY, entry(a, "caixa", "cupom-1"))
    db.fails("23505", here, ENTRY, entry(a, "caixa", "cupom-1"))
    db.run(other, PAYMENT, [a["tenant"], a["unit2"], "ch_1"])
    db.run(here, PAYMENT, [a["tenant"], a["unit"], "ch_1"])
    db.fails("23505", here, PAYMENT, [a["tenant"], a["unit"], "ch_1"])


def test_other_unit_cannot_claim_the_receipt_of_an_order(db, a):
    here, other = two_clerks(db, a)
    first, second = done_order(db, a), done_order(db, a)
    # mesmo com o valor certo
    db.fails("23514", other, ENTRY, entry(a, "work_order", first, unit=a["unit2"]))
    db.run(here, ENTRY, entry(a, "work_order", first))
    db.fails("23505", here, ENTRY, entry(a, "work_order", first))
    pending = "select app.unit_pending_items(%s, %s) -> 'unreceived_orders'"
    params = [a["tenant"], a["unit"]]
    assert [p["id"] for p in db.admin(pending, params)[0][0]] == [second]
    db.run(a["owner"], START, params)
    db.one(a["owner"], RECEIPT, params + [second, key()])
    assert not db.admin(pending, params)[0][0]


def test_receipt_of_another_unit_does_not_settle_the_order(db, a):
    """Defesa extra: mesmo gravada por fora das regras, a linha de outra unidade não quita a ordem."""
    done = done_order(db, a)
    db.admin("alter table public.ledger_entries disable trigger user")
    db.admin("""insert into public.ledger_entries (tenant_id, unit_id, legal_entity_id, direction, amount_cents,
                source_type, source_id)
                select tenant_id, id, legal_entity_id, 'in', 7000, 'work_order', %s
                from public.units where id = %s""", [done, a["unit2"]])
    pending = db.admin("select app.unit_pending_items(%s, %s) -> 'unreceived_orders'", [a["tenant"], a["unit"]])
    assert [p["id"] for p in pending[0][0]] == [done]


@pytest.mark.parametrize("change", [
    {"amount": 1}, {"amount": 7001}, {"currency": "USD"}, {"direction": "out"}, {"source_id": "nao-existe"},
])
def test_order_receipt_must_match_the_order(db, a, change):
    done = done_order(db, a)
    values = {"source_type": "work_order", "source_id": done, **change}
    db.fails("23514", a["owner"], ENTRY, entry(a, **values))
    db.run(a["owner"], ENTRY, entry(a, "work_order", done))


def test_order_receipt_needs_a_finished_order_and_is_not_a_reversal(db, a):
    unfinished = order(db, a, approved_quote(db, a), ["in_progress"])
    db.fails("23514", a["owner"], ENTRY, entry(a, "work_order", unfinished))
    done = done_order(db, a)
    original = db.one(a["owner"], ENTRY, entry(a, "caixa", "venda", direction="out"))
    db.fails("23514", a["owner"], ENTRY, entry(a, "work_order", done, reverses=original))
    # ordem sem orçamento não tem valor combinado
    free = done_order(db, a, quote=False)
    db.run(a["owner"], ENTRY, entry(a, "work_order", free, amount=123))


def test_order_receipt_needs_the_quote_to_be_approved(db, a):
    done = done_order(db, a)
    db.admin("alter table public.quotes disable trigger user")
    db.admin("update public.quotes set status = 'sent' where tenant_id = %s", [a["tenant"]])
    db.fails("23514", a["owner"], ENTRY, entry(a, "work_order", done))


def test_post_closure_sources_are_reserved(db, a):
    for source in ["post_closure_refund", "post_closure_chargeback", "post_closure_x"]:
        db.fails("23514", a["owner"], ENTRY, entry(a, source, "1"))
        db.admin_fails("23514", """insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents,
                       source_type, source_id) values (%s, %s, 'in', 1, %s, '1')""", [a["tenant"], a["unit"], source])


def charged_back(db, a, name="cb", amount=500, kind="chargeback"):
    base = db.one(a["owner"], ENTRY, entry(a, "caixa", f"{name}-origem", amount=amount))
    return db.one(a["owner"], ENTRY, entry(a, kind, name, amount=amount, direction="out", reverses=base))


def test_dispute_won_only_restores_a_charged_back_receipt(db, a):
    owner = a["owner"]
    chargeback = charged_back(db, a)
    clerk, _, _ = db.member(a["tenant"], owner, 520, ["finance.write", "finance.read"], unit=a["unit"])
    other, _, _ = db.member(a["tenant"], owner, 521, ["finance.write", "finance.read", "finance.reverse"],
                            unit=a["unit2"])
    db.fails("42501", clerk, ENTRY, entry(a, "dispute_won", chargeback, amount=500))
    db.fails("23514", other, ENTRY, entry(a, "dispute_won", chargeback, amount=500, unit=a["unit2"]))
    refund = charged_back(db, a, "estorno", kind="refund")
    loose = db.one(owner, ENTRY, entry(a, "chargeback", "solto", amount=500, direction="out"))
    spare = db.one(owner, ENTRY, entry(a, "caixa", "avulso", amount=500, direction="out"))
    paid = db.one(owner, ENTRY, entry(a, "caixa", "despesa", amount=500, direction="out"))
    inbound = db.one(owner, ENTRY, entry(a, "chargeback", "inverso", amount=500, reverses=paid))
    for bad in [entry(a, "dispute_won", inbound, amount=500),
                entry(a, "dispute_won", refund, amount=500), entry(a, "dispute_won", loose, amount=500),
                entry(a, "dispute_won", chargeback, amount=501),
                entry(a, "dispute_won", chargeback, amount=500, currency="USD"),
                entry(a, "dispute_won", chargeback, amount=500, direction="out"),
                entry(a, "dispute_won", chargeback, amount=500, reverses=spare)]:
        db.fails("23514", owner, ENTRY, bad)
    db.run(owner, ENTRY, entry(a, "dispute_won", chargeback, amount=500))
    db.fails("23505", owner, ENTRY, entry(a, "dispute_won", chargeback, amount=500))


def test_closed_period_restore_still_works(db, a):
    chargeback = charged_back(db, a)
    db.run(a["owner"], START, [a["tenant"], a["unit"]])
    db.one(a["owner"], RESTORE, [a["tenant"], a["unit"], chargeback, key()])
    db.run(a["owner"], REOPEN, [a["tenant"], a["unit"]])


# ───────────── papéis: editar um papel alcança quem o tem ─────────────

def test_editing_a_role_requires_covering_everyone_who_holds_it(db, a):
    t, owner = a["tenant"], a["owner"]
    admin, _, _ = db.member(t, owner, 530, ["access.manage", "customers.read"])
    manager, membership, shared = db.member(t, owner, 531, ["customers.read"], role_key="leitura")
    finance = db.one(owner, "select public.save_role(%s, 'fin', 'Fin', %s)", [t, ["finance.read"]])
    db.run(owner, "select public.assign_role(%s, %s, %s, null)", [t, membership, finance])
    for permissions in [[], ["customers.read"]]:
        db.fails("42501", admin, "select public.save_role(%s, 'leitura', 'x', %s)", [t, permissions])
    assert db.one(manager, "select count(*) from public.customers where tenant_id = %s", [t]) == 1
    # papel só de quem a pessoa alcança continua editável
    db.member(t, owner, 532, ["customers.read"], role_key="balcao")
    db.run(admin, "select public.save_role(%s, 'balcao', 'Balcão', %s)", [t, ["customers.read"]])


# ───────────── sessão anônima não é ninguém ─────────────

@contextlib.contextmanager
def anonymous(db, user):
    with db.pooled() as conn, conn.transaction():
        conn.execute("set local role authenticated")
        claims = {"sub": user, "aal": "aal1", "is_anonymous": True}
        conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps(claims)])
        yield conn


def readable_tables(db):
    return [row[0] for row in db.admin("""
        select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
        where n.nspname = 'public' and c.relkind in ('r', 'p')
          and has_table_privilege('authenticated', c.oid, 'select') order by 1""")]


def test_anonymous_session_sees_nothing(db, a):
    tables = readable_tables(db)
    assert len(tables) > 20
    # nem com o identificador de quem é proprietário
    for user in (OWNER_A, uid(900)):
        with anonymous(db, user) as conn:
            for table in tables:
                assert conn.execute(f"select count(*) from public.{table}").fetchone()[0] == 0, (user, table)


def test_anonymous_session_cannot_accept_an_invitation(db, a):
    guest = uid(901)
    db.run(a["owner"], "select public.invite_member(%s, %s)", [a["tenant"], guest])
    with pytest.raises(psycopg.errors.InsufficientPrivilege), anonymous(db, guest) as conn:
        conn.execute("select public.accept_invitation(%s)", [a["tenant"]])
    db.run(guest, "select public.accept_invitation(%s)", [a["tenant"]])


# ───────────── tamanho dos textos ─────────────

def test_every_text_a_client_writes_has_a_limit(db):
    open_columns = db.admin("""
        select c.relname, a.attname from pg_class c join pg_namespace n on n.oid = c.relnamespace
        join pg_attribute a on a.attrelid = c.oid
        where n.nspname = 'public' and c.relkind in ('r', 'p') and a.attnum > 0 and not a.attisdropped
          and a.atttypid in ('text'::regtype, 'varchar'::regtype, 'jsonb'::regtype, 'text[]'::regtype)
          and (has_column_privilege('authenticated', c.oid, a.attnum, 'insert')
               or has_column_privilege('authenticated', c.oid, a.attnum, 'update')
               or a.attname in ('reason', 'release_reason', 'resolution'))
          and not exists (select 1 from pg_constraint k where k.conrelid = c.oid and k.contype = 'c'
                          and a.attnum = any (k.conkey)
                          and pg_get_constraintdef(k.oid) ~ '(length\\(|pg_column_size\\(| ~ |= ANY)')
        order by 1, 2""")
    # a situação é limitada pela máquina de estados (teste abaixo)
    assert [row for row in open_columns if row[1] != "status"] == []


@pytest.mark.parametrize("table", ["bookings", "conversations", "customers", "payment_references", "quotes",
                                   "service_requests", "work_orders"])
def test_state_columns_refuse_free_text(db, a, table):
    record = {"bookings": "booking", "conversations": "conversation", "customers": "customer",
              "payment_references": "payment", "quotes": "quote", "service_requests": "request",
              "work_orders": "work_order"}[table]
    with pytest.raises(psycopg.errors.CheckViolation):
        db.run(a["owner"], f"update public.{table} set status = repeat('x', 100000) where id = %s", [a[record]])


@pytest.mark.parametrize("table,column,limit", [
    ("resources", "name", 200), ("roles", "name", 120), ("stock_movements", "source_type", 60),
    ("ledger_entries", "source_type", 60), ("consent_records", "version", 40), ("consent_records", "origin", 120),
])
def test_client_text_limits(db, a, table, column, limit):
    t, u = a["tenant"], a["unit"]
    statements = {
        "resources": ("insert into public.resources (tenant_id, unit_id, name) values (%s, %s, %s)", [t, u]),
        "roles": ("select public.save_role(%s, %s, %s, '{}')", [t, "longo"]),
        "stock_movements": ("""insert into public.stock_movements (tenant_id, unit_id, stock_item_id, delta, reason,
                            source_id, source_type) values (%s, %s, %s, 1, 'receipt', 'n', %s)""", [t, u, a["stock"]]),
        "ledger_entries": ("""insert into public.ledger_entries (tenant_id, unit_id, direction, amount_cents,
                           source_id, source_type) values (%s, %s, 'in', 1, 'n', %s)""", [t, u]),
        "consent_records": (f"""insert into public.consent_records (tenant_id, customer_id, purpose, channel, granted,
                            {column}, {'origin' if column == 'version' else 'version'})
                            values (%s, %s, 'marketing', 'email', false, %s, '1')""", [t, a["customer"]]),
    }
    sql, params = statements[table]
    db.fails("23514", a["owner"], sql, params + ["x" * (limit + 1)])
    db.run(a["owner"], sql, params + ["x" * limit])


@pytest.mark.parametrize("sql", [
    "select public.platform_set_tenant_status(%s, 'suspended', %s)",
    "select public.platform_set_limits(%s, 20, 80, 5, %s)",
])
def test_long_reasons_are_refused(db, a, sql):
    db.fails("22023", uid(1), sql, [a["tenant"], "m" * 2001], aal="aal2")
    db.run(uid(1), sql, [a["tenant"], "m" * 2000], aal="aal2")


def test_module_reasons_are_limited(db):
    for sql in ["select public.platform_set_module_rollout('crm', 'general', %s)",
                "select public.platform_set_module_lifecycle('crm', 'deprecated', %s)",
                "select public.platform_suspend_module('crm', true, %s)"]:
        db.fails("22023", uid(1), sql, ["m" * 2001], aal="aal2")


def test_long_reason_is_refused_when_closing_and_cancelling(db, a):
    t, u = a["tenant"], a["unit"]
    quote = approved_quote(db, a)
    db.run(a["owner"], START, [t, u])
    db.fails("22023", a["owner"], "select public.cancel_approved_quote(%s, %s, %s, %s)", [t, u, quote, "m" * 2001])
    with pytest.raises(psycopg.Error) as err:
        db.platform("select public.platform_close_unit(%s, %s, %s)", [t, u, "m" * 2001])
    assert err.value.sqlstate == "22023", err.value


def test_every_stored_reason_has_an_upper_limit(db):
    open_columns = db.admin("""
        select c.relname, a.attname from pg_class c join pg_namespace n on n.oid = c.relnamespace
        join pg_attribute a on a.attrelid = c.oid
        where n.nspname = 'public' and c.relkind in ('r', 'p') and not a.attisdropped
          and a.attname in ('reason', 'release_reason', 'resolution') and a.atttypid = 'text'::regtype
          and not exists (select 1 from pg_constraint k where k.conrelid = c.oid and k.contype = 'c'
                          and a.attnum = any (k.conkey)
                          and pg_get_constraintdef(k.oid) ~ '(<= 2000|= ANY)')
        order by 1, 2""")
    assert open_columns == []


# ───────────── desempenho: autorização calculada uma vez por consulta ─────────────

def test_policies_do_not_call_authorization_once_per_row(db):
    slow = db.admin(r"""
        select tablename, policyname from pg_policies where schemaname = 'public'
          and coalesce(qual, '') || coalesce(with_check, '') ~ 'app\.(has_perm\w*|member_active|module_enabled|is_owner)\('
        order by 1, 2""")
    assert slow == []


def sets(db, user, code):
    """O que cada conjunto usado pelas políticas devolve para a pessoa."""
    return db.run(user, """select app.perm_tenants(%(c)s)::text[], app.perm_any_tenants(%(c)s)::text[],
        (select array_agg(unit_id::text) from app.perm_units(%(c)s)),
        (select array_agg(legal_entity_id::text) from app.perm_entities(%(c)s)), app.owner_tenants()::text[]""",
                  {"c": code})[0]


def test_each_set_grants_only_what_the_permission_functions_grant(db, a):
    t, u, owner = a["tenant"], a["unit"], a["owner"]
    entity = db.admin("select legal_entity_id::text from public.units where id = %s", [u])[0][0]
    nobody, _, _ = db.member(t, owner, 540, [])
    wide, _, _ = db.member(t, owner, 541, ["finance.read"])
    local, _, _ = db.member(t, owner, 542, ["finance.read"], unit=u)
    nothing = ([], [], None, None, [])
    assert sets(db, nobody, "finance.read") == nothing
    assert sets(db, wide, "finance.read") == ([t], [t], None, None, [])
    assert sets(db, local, "finance.read") == ([], [t], [u], [entity], [])
    for user in (wide, local):
        assert sets(db, user, "finance.write") == nothing
    assert sets(db, owner, "finance.read")[::4] == ([t], [t])
    modules = "select app.module_tenants('connect')::text[]"
    assert db.one(owner, modules) == [t]
    db.run(owner, "select public.set_tenant_module(%s, 'connect', false)", [t])
    assert db.one(owner, modules) == []


def test_every_policy_computes_each_set_once(db):
    """Fora de `(select ...)`, o conjunto seria recalculado a cada linha da tabela."""
    sets_used = r"app\.(my_tenants|perm_tenants|perm_any_tenants|owner_tenants|module_tenants|uid)\("
    repeated = db.admin("""
        with p as (select tablename, policyname, coalesce(qual, '') || ' ' || coalesce(with_check, '') as body
                   from pg_policies where schemaname = 'public')
        select tablename, policyname from p
        where regexp_count(body, %s) <> regexp_count(body, 'SELECT ' || %s) order by 1, 2""", [sets_used, sets_used])
    assert repeated == []


def test_no_view_bypasses_row_security(db):
    """Visão comum roda com o dono e ignora as políticas: só `security_invoker`, e nunca materializada."""
    open_views = db.admin("""
        select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
        where n.nspname = 'public' and (c.relkind = 'm' or c.relkind = 'v'
              and not coalesce(c.reloptions::text ~ 'security_invoker=(true|on)', false))""")
    assert open_views == []


def authorization_calls(db, user, table):
    with db.connect(autocommit=False) as conn:
        conn.execute("set local track_functions = 'all'")
        conn.execute("set local role authenticated")
        conn.execute("select set_config('request.jwt.claims', %s, true)",
                     [json.dumps({"sub": user, "aal": "aal1"})])
        visible = conn.execute(f"select count(*) from public.{table}").fetchone()[0]
        calls = conn.execute("""select coalesce(sum(calls), 0) from pg_stat_xact_user_functions
                                where schemaname = 'app'""").fetchone()[0]
        conn.rollback()
    return visible, calls


@pytest.mark.parametrize("table", ["customers", "ledger_entries", "resources"])
def test_authorization_cost_does_not_grow_with_rows(db, a, b, table):
    users = [a["owner"], b["owner"], uid(999)]
    before = {user: authorization_calls(db, user, table) for user in users}
    columns = {"customers": ("tenant_id, legal_entity_id, name", "tenant_id, legal_entity_id, 'massa'"),
               "ledger_entries": ("tenant_id, unit_id, legal_entity_id, direction, amount_cents, source_type, source_id",
                                  "tenant_id, unit_id, legal_entity_id, 'in', 1, 'massa', gen_random_uuid()::text"),
               "resources": ("tenant_id, unit_id, name", "tenant_id, unit_id, 'massa'")}[table]
    db.admin(f"alter table public.{table} disable trigger user")
    db.admin(f"""insert into public.{table} ({columns[0]}) select {columns[1]} from public.{table} t,
                 generate_series(1, 300) where t.tenant_id = %s""", [b["tenant"]])
    assert before[a["owner"]][1] > 0, "a medição não registrou chamadas"
    for user in users:
        visible, calls = authorization_calls(db, user, table)
        assert calls == before[user][1], (user, table, before[user], (visible, calls))
    assert authorization_calls(db, b["owner"], table)[0] > 300
    assert authorization_calls(db, uid(999), table)[0] == 0
