"""Empresa legal, unidades e quantidades contratadas: cada teste tenta burlar uma regra."""
import threading
import uuid

import psycopg
import pytest

from conftest import NEW_UNIT, PLATFORM, SUPPORT, cnpj, insert, uid

UNIT_TABLES = ["service_requests", "quotes", "quote_lines", "resources", "bookings", "work_orders",
               "stock_items", "stock_movements", "ledger_entries", "payment_references", "conversations", "messages"]
SET_LIMITS = "select public.platform_set_limits(%s, %s, %s, %s, 'contrato de teste')"
START = "select public.start_unit_closing(%s, %s)"
CLOSE = "select public.close_unit(%s, %s)"
REOPEN = "select public.reopen_unit(%s, %s)"
RESUME = "select public.reopen_unit_for_closing(%s, %s)"
FORCE = "select public.platform_close_unit(%s, %s, 'encerramento de teste')"
RELEASE = "select public.platform_release_unit_operation(%s, %s, 'liberação de teste')"


def limits(db, tenant, units=10, members=60, entities=3):
    db.platform(SET_LIMITS, [tenant, units, members, entities])


def entity_of(db, unit):
    return str(db.admin("select legal_entity_id from public.units where id = %s", [unit])[0][0])


def second_company(db, a):
    """Segunda empresa legal na mesma conta, com unidade, funcionário local e cliente próprios."""
    t, owner = a["tenant"], a["owner"]
    entity = str(db.one(owner, "select public.create_legal_entity(%s, 'Outra Empresa Ltda')", [t]))
    unit = db.new_unit(t, owner, "Loja B", entity)
    perms = ["customers.read", "customers.write", "requests.read", "requests.write", "quotes.read", "quotes.write",
             "schedule.read", "schedule.write", "workorders.read", "workorders.write",
             "conversations.read", "conversations.write", "catalog.read", "catalog.write"]
    user, membership, role = db.member(t, owner, 300, perms, unit=unit)
    customer = insert(db, owner, "customers", {"tenant_id": t, "legal_entity_id": entity, "name": "Cliente B"})
    return {"entity": entity, "unit": unit, "user": user, "membership": membership, "role": role,
            "customer": customer}


# ───────────────────────── hierarquia ─────────────────────────

def test_account_starts_with_one_legal_entity_and_its_limits(db):
    owner = uid(500)
    t = str(db.platform("select public.platform_provision_tenant('Rede', 'rede', %s, 2, 3)", [owner])[0][0])
    assert db.run(owner, "select name from public.legal_entities where tenant_id = %s", [t]) == [("Rede",)]
    assert db.run(owner, """select max_legal_entities, max_units, max_members from public.tenant_limits
                            where tenant_id = %s""", [t]) == [(1, 2, 3)]
    db.new_unit(t, owner, "Loja 1")
    db.fails("53400", owner, "select public.create_legal_entity(%s, 'Segunda')", [t])


@pytest.mark.parametrize("units,members,entities,state", [
    (None, 5, 1, "22023"), (5, None, 1, "22023"), (5, 5, None, "22023"),
    (0, 5, 1, "23514"), (5, 0, 1, "23514"), (5, 5, 0, "23514"), (-1, 5, 1, "23514"),
])
def test_account_cannot_be_provisioned_without_valid_limits(db, units, members, entities, state):
    db.fails(state, PLATFORM, "select public.platform_provision_tenant('X', 'xx', %s, %s, %s, %s)",
             [uid(501), units, members, entities], aal="aal2")
    assert db.admin("select count(*) from public.tenants where slug = 'xx'")[0][0] == 0


def test_unit_needs_an_explicit_legal_entity_when_there_are_two(db, a, b):
    t, owner = a["tenant"], a["owner"]
    other = second_company(db, a)
    db.fails("22023", owner, "select public.create_unit(%s, 'Sem empresa')", [t])
    foreign = entity_of(db, b["unit"])
    for target in (foreign, str(uuid.uuid4())):
        db.fails("22023", owner, "select public.create_unit(%s, 'x', %s)", [t, target])
    unit = db.new_unit(t, owner, "Loja B2", other["entity"])
    assert entity_of(db, unit) == other["entity"]


def test_only_the_account_owner_manages_legal_entities(db, a, b):
    t = a["tenant"]
    manager, _, _ = db.member(t, a["owner"], 301, ["units.manage", "access.manage"])
    entity = entity_of(db, a["unit"])
    for user, aal in [(manager, "aal1"), (b["owner"], "aal1"), (PLATFORM, "aal2")]:
        db.fails("42501", user, "select public.create_legal_entity(%s, 'x')", [t], aal=aal)
        db.fails("42501", user, "select public.update_legal_entity(%s, %s, 'x', null, true)", [t, entity], aal=aal)
    for target in (entity_of(db, b["unit"]), str(uuid.uuid4())):
        db.fails("22023", a["owner"], "select public.update_legal_entity(%s, %s, 'x', null, true)", [t, target])


def test_branches_of_the_same_company_share_customers(db, a):
    user, _, _ = db.member(a["tenant"], a["owner"], 302, ["customers.read", "customers.write"], unit=a["unit2"])
    assert db.run(user, "select id::text from public.customers") == [(a["customer"],)]
    insert(db, user, "customers", {"tenant_id": a["tenant"], "name": "novo na filial"})


def test_other_legal_entity_cannot_see_or_change_customers(db, a):
    other = second_company(db, a)
    t, user = a["tenant"], other["user"]
    for table in ["customers", "customer_assets", "consent_records"]:
        seen = db.run(user, f"select distinct legal_entity_id::text from public.{table}")
        assert seen in ([], [(other["entity"],)]), table
    assert db.run(user, "select id::text from public.customers") == [(other["customer"],)]
    assert db.run(user, "update public.customers set name = 'x' where id = %s", [a["customer"]]) == 0
    assert db.run(user, "update public.customer_assets set label = 'x' where id = %s", [a["asset"]]) == 0
    mine = entity_of(db, a["unit"])
    # a própria função de autorização, usada pelas gravações, nega a outra empresa legal
    check = "select app.has_perm_entity(%s, 'customers.read', %s)"
    assert [db.one(user, check, [t, entity]) for entity in (other["entity"], mine)] == [True, False]
    for sql, params in [
        ("insert into public.customers (tenant_id, legal_entity_id, name) values (%s, %s, 'x')", [t, mine]),
        # empresa legal forjada: o gatilho usa a do cliente
        ("""insert into public.customer_assets (tenant_id, legal_entity_id, customer_id, kind, label)
            values (%s, %s, %s, 'pet', 'x')""", [t, other["entity"], a["customer"]]),
        ("""insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel,
            version, granted, origin) values (%s, %s, %s, 'marketing', 'email', '1', true, 'x')""",
         [t, other["entity"], a["customer"]]),
    ]:
        with pytest.raises(psycopg.Error) as err:
            db.run(user, sql, params)
        assert err.value.sqlstate in ("42501", "23502"), err.value
    # sem informar a empresa legal, com duas ativas, nada é presumido
    db.fails("42501", user, "insert into public.customers (tenant_id, name) values (%s, 'x')", [t])
    assert db.admin("select count(*) from public.customers where tenant_id = %s", [t])[0][0] == 2


def test_probing_another_legal_entity_looks_like_probing_nothing(db, a):
    other = second_company(db, a)
    for sql in ["""insert into public.customer_assets (tenant_id, customer_id, kind, label)
                   values (%(t)s, %(x)s, 'pet', 'x')""",
                """insert into public.service_requests (tenant_id, unit_id, customer_id, summary)
                   values (%(t)s, %(u)s, %(x)s, 'x')"""]:
        answers = []
        for target in (a["customer"], str(uuid.uuid4())):
            with pytest.raises(psycopg.Error) as err:
                db.run(other["user"], sql, {"t": a["tenant"], "u": other["unit"], "x": target})
            answers.append((err.value.sqlstate, err.value.diag.message_primary))
        assert answers[0] == answers[1]


def test_no_operation_links_records_of_two_legal_entities(db, a):
    other = second_company(db, a)
    base = {"tenant_id": a["tenant"], "unit_id": other["unit"], "customer_id": a["customer"]}
    resource = insert(db, a["owner"], "resources", {"tenant_id": a["tenant"], "unit_id": other["unit"], "name": "r"})
    for table, extra in [("service_requests", {"summary": "x"}), ("quotes", {}), ("work_orders", {}),
                         ("conversations", {"channel": "phone"}),
                         ("bookings", {"resource_id": resource, "starts_at": "2031-02-01 10:00+00",
                                       "ends_at": "2031-02-01 11:00+00", "status": "confirmed"})]:
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            insert(db, a["owner"], table, {**base, **extra})
        # nem informando a empresa legal do cliente
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            insert(db, a["owner"], table, {**base, **extra, "legal_entity_id": entity_of(db, a["unit"])})


def test_every_record_carries_the_entity_of_its_unit_or_customer(db, a):
    other = second_company(db, a)
    req = insert(db, a["owner"], "service_requests", {
        "tenant_id": a["tenant"], "unit_id": other["unit"], "customer_id": other["customer"], "summary": "x",
        "legal_entity_id": entity_of(db, a["unit"])})
    assert db.admin("select legal_entity_id::text from public.service_requests where id = %s", [req])[0][0] \
        == other["entity"]
    for table in ["service_requests", "quotes", "bookings", "work_orders", "conversations", "ledger_entries",
                  "payment_references"]:
        wrong = db.admin(f"""select count(*) from public.{table} x join public.units u
            on u.tenant_id = x.tenant_id and u.id = x.unit_id where u.legal_entity_id <> x.legal_entity_id""")
        assert wrong[0][0] == 0, table


def test_customers_and_units_never_change_legal_entity(db, a):
    other = second_company(db, a)
    db.fails("23514", a["owner"], "update public.customers set legal_entity_id = %s where id = %s",
             [other["entity"], a["customer"]])
    # unidade sem registros: a recusa precisa vir da posse imutável, não do CNPJ nem de uma chave estrangeira
    with pytest.raises(psycopg.errors.CheckViolation, match="column legal_entity_id is immutable"):
        db.admin("update public.units set legal_entity_id = %s where id = %s", [other["entity"], a["unit"]])
    db.admin_fails("23514", "update public.customer_assets set legal_entity_id = %s where id = %s",
                   [other["entity"], a["asset"]])
    db.admin_fails("23503", "update public.customer_assets set customer_id = %s where id = %s",
                   [other["customer"], a["asset"]])
    for sql in ["update public.units set name = 'x'", "update public.legal_entities set name = 'x'",
                "delete from public.units", "delete from public.legal_entities"]:
        db.fails("42501", a["owner"], sql)


# ───────────────────────── CNPJ ─────────────────────────

def test_same_tax_root_in_two_accounts_is_a_platform_signal_not_an_oracle(db, a, b):
    sql = "select public.create_legal_entity(%s, 'Empresa', '11222333')"
    db.run(a["owner"], sql, [a["tenant"]])
    db.run(b["owner"], sql, [b["tenant"]])  # aceita sem revelar nada
    rows = db.platform("select tax_root, tenant_ids::text[] from public.platform_shared_tax_roots()")
    assert rows == [("11222333", sorted([a["tenant"], b["tenant"]]))]
    for user, aal in [(a["owner"], "aal2"), (SUPPORT, "aal2"), (PLATFORM, "aal1")]:
        db.fails("42501", user, "select * from public.platform_shared_tax_roots()", aal=aal)


# ───────────────────────── limites contratados ─────────────────────────

def test_customer_cannot_exceed_or_raise_the_unit_limit(db, a):
    t, owner = a["tenant"], a["owner"]
    limits(db, t, units=2)
    db.fails("53400", owner, NEW_UNIT, db.unit_args(t, "Terceira"))
    # vale para qualquer caminho, inclusive gravação direta no banco
    _, name, entity, tax_id = db.unit_args(t)
    db.admin_fails("53400", """insert into public.units (tenant_id, legal_entity_id, name, tax_id)
                               values (%s, %s, %s, %s)""", [t, entity, name, tax_id])
    attacks = [
        "update public.tenant_limits set max_units = 999",
        "insert into public.tenant_limits (tenant_id, max_legal_entities, max_units, max_members) values (gen_random_uuid(), 9, 9, 9)",
        "delete from public.tenant_limits",
        "delete from public.quota_events",
        "update public.quota_events set occupied = false",
        "insert into public.quota_events (tenant_id, kind, subject_id, occupied) values (gen_random_uuid(), 'unit', gen_random_uuid(), false)",
        "select * from app.quota_locks",
        "update app.quota_locks set revision = 0",
        "select app.enforce_quota()",
    ]
    for sql in attacks:
        db.fails("42501", owner, sql)
    for user, aal in [(owner, "aal2"), (SUPPORT, "aal2"), (PLATFORM, "aal1"), (None, "aal2")]:
        db.fails("42501", user, SET_LIMITS, [t, 999, 999, 999], aal=aal)
    assert db.admin("select max_units from public.tenant_limits where tenant_id = %s", [t])[0][0] == 2


def test_platform_changes_limits_with_reason_and_trail(db, a):
    t = a["tenant"]
    for reason in [None, "", "    ", "ok"]:
        db.fails("22023", PLATFORM, "select public.platform_set_limits(%s, 5, 5, 1, %s)", [t, reason], aal="aal2")
    for bad in [(0, 5, 1), (5, 0, 1), (5, 5, 0)]:
        db.fails("55000", PLATFORM, SET_LIMITS, [t, *bad], aal="aal2")  # abaixo do uso
    db.fails("23502", PLATFORM, SET_LIMITS, [t, None, 5, 1], aal="aal2")
    db.fails("22023", PLATFORM, SET_LIMITS, [str(uuid.uuid4()), 5, 5, 1], aal="aal2")
    limits(db, t, 7, 8, 2)
    trail = db.admin("""select reason, after ->> 'max_units' from public.audit_events
                        where tenant_id = %s and action = 'limits' and actor_user_id = %s""", [t, PLATFORM])
    assert trail == [("contrato de teste", "7")]


def test_seats_count_invitations_and_suspensions_until_revoked(db, a):
    t, owner = a["tenant"], a["owner"]
    limits(db, t, members=2)  # o proprietário ocupa uma
    invite = "select public.invite_member(%s, %s)"
    membership = db.one(owner, invite, [t, uid(600)])  # convite pendente ocupa
    db.fails("53400", owner, invite, [t, uid(601)])
    db.run(uid(600), "select public.accept_invitation(%s)", [t])
    db.run(owner, "select public.set_membership_status(%s, %s, 'suspended')", [t, membership])
    db.fails("53400", owner, invite, [t, uid(601)])  # suspender não libera vaga
    assert db.admin("""select bool_and(occupied) from public.quota_events
                       where kind = 'member' and subject_id = %s""", [membership])[0][0] is True
    db.run(owner, "select public.set_membership_status(%s, %s, 'revoked')", [t, membership])
    db.run(owner, invite, [t, uid(601)])
    db.fails("53400", owner, invite, [t, uid(600)])  # reconvidar revogado também conta
    db.admin_fails("53400", "update public.memberships set status = 'active' where id = %s", [membership])
    db.admin_fails("53400", """insert into public.memberships (tenant_id, user_id, status)
                               values (%s, %s, 'active')""", [t, uid(602)])


def test_expired_access_still_occupies_the_seat_until_revoked(db, a):
    t = a["tenant"]
    _, membership, _ = db.member(t, a["owner"], 603, ["catalog.read"])
    db.admin("""update public.memberships set valid_from = now() - interval '2 days',
                valid_until = now() - interval '1 day' where id = %s""", [membership])
    limits(db, t, members=2)
    db.fails("53400", a["owner"], "select public.invite_member(%s, %s)", [t, uid(604)])


def test_legal_entity_limit_and_reactivation(db, a):
    t, owner = a["tenant"], a["owner"]
    limits(db, t, entities=2)
    entity = db.one(owner, "select public.create_legal_entity(%s, 'B')", [t])
    db.fails("53400", owner, "select public.create_legal_entity(%s, 'C')", [t])
    toggle = "select public.update_legal_entity(%s, %s, 'B', null, %s)"
    db.run(owner, toggle, [t, entity, False])
    db.run(owner, "select public.create_legal_entity(%s, 'C')", [t])
    db.fails("53400", owner, toggle, [t, entity, True])


def test_account_already_over_the_limit_keeps_what_exists_and_blocks_new_occupation(db, a):
    """Regressão: mesmo que o contrato fique abaixo do uso (ajuste direto no banco), nada novo entra."""
    t, owner = a["tenant"], a["owner"]
    db.admin("update public.tenant_limits set max_units = 1 where tenant_id = %s", [t])
    assert db.one(owner, "select count(*) from public.units where state = 'active'") == 2
    request = insert(db, owner, "service_requests", {"tenant_id": t, "unit_id": a["unit2"],
                                                     "customer_id": a["customer"], "summary": "segue em uso"})
    db.fails("53400", owner, NEW_UNIT, db.unit_args(t))
    db.run(owner, START, [t, a["unit2"]])  # encerrar continua possível
    db.run(owner, "update public.service_requests set status = 'cancelled' where id = %s", [request])
    db.run(owner, CLOSE, [t, a["unit2"]])
    db.fails("53400", owner, REOPEN, [t, a["unit2"]])
    rows = db.platform("""select contracted, in_use from public.platform_usage(%s, now() - interval '1 day',
                          now() + interval '1 day') where kind = 'unit'""", [t])
    assert rows == [(1, 1)]


def test_account_without_a_limit_record_cannot_grow(db, a):
    t = a["tenant"]
    db.admin("delete from public.tenant_limits where tenant_id = %s", [t])
    db.fails("53400", a["owner"], NEW_UNIT, db.unit_args(t))
    db.fails("53400", a["owner"], "select public.invite_member(%s, %s)", [t, uid(605)])
    db.fails("53400", a["owner"], "select public.create_legal_entity(%s, 'x')", [t])


def test_limits_and_history_are_private(db, a, b):
    t = a["tenant"]
    plain, _, _ = db.member(t, a["owner"], 606, ["catalog.read"])
    manager, _, _ = db.member(t, a["owner"], 607, ["units.manage"])
    count = "select count(*) from public.{} where tenant_id = %s"
    assert db.one(manager, count.format("tenant_limits"), [t]) == 1
    assert db.one(plain, count.format("tenant_limits"), [t]) == 0
    assert db.one(a["owner"], count.format("quota_events"), [t]) > 0
    for user in (plain, manager, b["owner"]):
        assert db.one(user, count.format("quota_events"), [t]) == 0
    for table in ["tenant_limits", "legal_entities"]:
        assert db.one(b["owner"], count.format(table), [t]) == 0
    db.admin_fails("42501", "delete from public.quota_events")  # nem o administrador do banco apaga
    db.admin_fails("42501", "truncate public.quota_events")
    for user, aal in [(a["owner"], "aal2"), (PLATFORM, "aal1")]:
        db.fails("42501", user, "select * from public.platform_usage(%s, now() - interval '1 day', now())", [t], aal=aal)


# ───────────────────────── rodízio ─────────────────────────

def test_rotation_shows_up_in_usage(db, a):
    t, owner = a["tenant"], a["owner"]
    def close(unit):
        db.run(owner, START, [t, unit])
        db.run(owner, CLOSE, [t, unit])

    limits(db, t, units=10, members=2)
    close(a["unit2"])
    middle = db.admin("select clock_timestamp()")[0][0]
    for n in range(3):
        close(db.new_unit(t, owner, f"rodízio {n}"))
        m = db.one(owner, "select public.invite_member(%s, %s)", [t, uid(610 + n)])
        db.run(owner, "select public.set_membership_status(%s, %s, 'revoked')", [t, m])
    usage = """select kind, contracted, in_use, distinct_in_period, peak_in_period
               from public.platform_usage(%s, %s, clock_timestamp() + interval '1 second') order by kind"""
    whole = {r[0]: r[1:] for r in db.platform(usage, [t, "2000-01-01"])}
    assert whole["unit"] == (10, 1, 5, 2)
    assert whole["member"] == (2, 1, 4, 2)
    assert whole["legal_entity"] == (3, 1, 1, 1)
    recent = {r[0]: r[1:] for r in db.platform(usage, [t, middle])}
    assert recent["unit"] == (10, 1, 4, 2)  # a que seguia ativa mais três de passagem
    assert recent["member"] == (2, 1, 4, 2)
    later = db.platform("""select kind, distinct_in_period, peak_in_period from public.platform_usage(
        %s, clock_timestamp(), clock_timestamp() + interval '1 hour') order by kind""", [t])
    assert later == [("legal_entity", 1, 1), ("member", 1, 1), ("unit", 1, 1)]
    for bad in [("2031-01-02", "2031-01-01"), (None, "2031-01-01")]:
        db.fails("22023", PLATFORM, "select * from public.platform_usage(%s, %s, %s)", [t, *bad], aal="aal2")


# ───────────────────────── unidade encerrada ─────────────────────────

def attempts_on_unit(a):
    """Uma gravação em cada tabela de unidade, com dados novos e válidos."""
    base = {"tenant_id": a["tenant"], "unit_id": a["unit"]}
    cust = {**base, "customer_id": a["customer"]}
    return {
        "service_requests": {**cust, "summary": "x"},
        "quotes": cust,
        "quote_lines": {**base, "quote_id": a["quote"], "description": "x", "quantity": 1, "unit_price_cents": 1},
        "resources": {**base, "name": "x"},
        "bookings": {**cust, "resource_id": a["resource"], "starts_at": "2031-03-01 10:00+00",
                     "ends_at": "2031-03-01 11:00+00", "status": "confirmed"},
        "work_orders": cust,
        "stock_items": {**base, "catalog_item_id": str(uuid.uuid4())},
        "stock_movements": {**base, "stock_item_id": a["stock"], "delta": 1, "reason": "receipt",
                            "source_type": "t", "source_id": "9"},
        "ledger_entries": {**base, "direction": "in", "amount_cents": 1, "source_type": "t", "source_id": "9"},
        "payment_references": {**base, "provider": "manual", "external_id": "p-9"},
        "conversations": {**cust, "channel": "phone"},
        "messages": {**base, "conversation_id": a["conversation"], "direction": "inbound", "body": "x"},
    }


def test_closed_unit_accepts_no_write_by_any_path(db, a):
    t, owner = a["tenant"], a["owner"]
    a = {**a}
    # um segundo produto, para o item de estoque novo ser válido
    item = insert(db, owner, "catalog_items", {"tenant_id": t, "kind": "product", "name": "p2", "price_cents": 1})
    attempts = attempts_on_unit(a)
    attempts["stock_items"]["catalog_item_id"] = item
    assert sorted(attempts) == sorted(UNIT_TABLES)
    db.platform(FORCE, [t, a["unit"]])
    for table, values in attempts.items():
        with pytest.raises(psycopg.Error) as err:
            insert(db, owner, table, values)
        assert err.value.sqlstate == "55000", f"{table}: {err.value}"
        cols, marks = ", ".join(values), ", ".join(["%s"] * len(values))
        db.admin_fails("55000", f"insert into public.{table} ({cols}) values ({marks})", list(values.values()))
    updates = [
        ("update public.service_requests set summary = 'y' where id = %s", a["request"]),
        ("update public.quotes set valid_until = now() + interval '1 day' where id = %s", a["quote"]),
        ("update public.quote_lines set quantity = 9 where id = %s", a["line"]),
        ("delete from public.quote_lines where id = %s", a["line"]),
        ("update public.resources set name = 'y' where id = %s", a["resource"]),
        ("update public.bookings set status = 'cancelled' where id = %s", a["booking"]),
        ("update public.work_orders set status = 'in_progress' where id = %s", a["work_order"]),
        ("update public.payment_references set status = 'confirmed' where id = %s", a["payment"]),
        ("update public.conversations set status = 'closed' where id = %s", a["conversation"]),
    ]
    for sql, target in updates:
        db.fails("55000", owner, sql, [target])
    # histórico continua legível
    for table in UNIT_TABLES:
        assert db.one(owner, f"select count(*) from public.{table} where unit_id = %s", [a["unit"]]) >= 1, table
    db.platform(RELEASE, [t, a["unit"]])
    db.run(owner, REOPEN, [t, a["unit"]])
    insert(db, owner, "service_requests", attempts["service_requests"])


def test_every_table_with_a_unit_is_guarded(db):
    """Tabela nova com unidade precisa do bloqueio; este teste falha se for esquecida."""
    rows = db.admin("""select c.relname from pg_class c join pg_attribute a on a.attrelid = c.oid
        where c.relnamespace = 'public'::regnamespace and c.relkind = 'r' and a.attname = 'unit_id'
          and not a.attisdropped
          -- registros sobre o próprio encerramento, gravados só por funções do banco
          and c.relname not in ('role_assignments', 'unit_closures', 'post_closure_operations',
                                'quote_cancellations', 'operation_blocks', 'closed_unit_blocks',
                                -- configuração do canal: unidade que deixa de estar ativa fecha o QR (app.open_entry)
                                'channel_entries')
          and not exists (select 1 from pg_trigger g where g.tgrelid = c.oid and g.tgname = 'q_unit_state'
                          and g.tgenabled = 'O')""")
    assert rows == []


def test_staff_of_a_closed_unit_loses_the_shared_registries(db, a):
    t = a["tenant"]
    user, _, _ = db.member(t, a["owner"], 620, ["customers.read", "customers.write", "catalog.read",
                                                "catalog.write", "requests.read"], unit=a["unit"])
    assert db.one(user, "select count(*) from public.customers") == 1
    db.run(a["owner"], START, [t, a["unit"]])  # em encerramento: consulta sim, alteração não
    assert db.one(user, "select count(*) from public.customers") == 1
    assert db.one(user, "select count(*) from public.catalog_items") == 1
    assert db.run(user, "update public.customers set name = 'x'") == 0
    db.fails("42501", user, "insert into public.customers (tenant_id, name) values (%s, 'x')", [t])
    db.fails("42501", user, """insert into public.catalog_items (tenant_id, kind, name, price_cents)
                               values (%s, 'service', 'x', 1)""", [t])
    db.platform(FORCE, [t, a["unit"]])
    assert db.one(user, "select count(*) from public.customers") == 0
    assert db.one(user, "select count(*) from public.catalog_items") == 0
    assert db.one(user, "select count(*) from public.service_requests") == 1  # histórico da própria unidade
    db.fails("42501", user, "insert into public.customers (tenant_id, name) values (%s, 'x')", [t])
    db.fails("42501", user, """insert into public.catalog_items (tenant_id, kind, name, price_cents)
                               values (%s, 'service', 'x', 1)""", [t])


def test_inactive_legal_entity_stops_new_records_but_not_revocation(db, a):
    t, owner = a["tenant"], a["owner"]
    entity = entity_of(db, a["unit"])
    close = "select public.update_legal_entity(%s, %s, 'Empresa', null, false)"
    db.fails("55000", owner, close, [t, entity])  # ainda há unidades ativas
    for unit in (a["unit"], a["unit2"]):
        db.run(owner, START, [t, unit])
    db.fails("55000", owner, close, [t, entity])  # em encerramento também conta
    for unit in (a["unit"], a["unit2"]):
        db.platform(FORCE, [t, unit])
    db.run(owner, close, [t, entity])
    consent = """insert into public.consent_records (tenant_id, customer_id, purpose, channel, version,
                 granted, origin) values (%s, %s, 'marketing', 'email', '1', %s, 'pedido do titular')"""
    db.run(owner, consent, [t, a["customer"], False])
    db.fails("55000", owner, consent, [t, a["customer"], True])
    db.fails("55000", owner, """insert into public.customers (tenant_id, legal_entity_id, name)
                                values (%s, %s, 'x')""", [t, entity])
    db.fails("55000", owner, "update public.customers set name = 'x' where id = %s", [a["customer"]])
    db.fails("55000", owner, "update public.customer_assets set label = 'x' where id = %s", [a["asset"]])
    db.fails("22023", owner, NEW_UNIT, db.unit_args(t, entity=entity))
    db.fails("22023", owner, REOPEN, [t, a["unit"]])
    db.fails("22023", owner, RESUME, [t, a["unit"]])


def test_unit_state_is_not_revealed_to_outsiders(db, a, b):
    db.platform(FORCE, [a["tenant"], a["unit"]])
    outsider, _, _ = db.member(a["tenant"], a["owner"], 621, ["catalog.read"])
    for user in (b["owner"], outsider):
        answers = []
        for unit in (a["unit"], a["unit2"], str(uuid.uuid4())):
            with pytest.raises(psycopg.Error) as err:
                db.run(user, "insert into public.resources (tenant_id, unit_id, name) values (%s, %s, 'x')",
                       [a["tenant"], unit])
            answers.append((err.value.sqlstate, err.value.diag.message_primary))
        assert len(set(answers)) == 1 and answers[0][0] == "42501", answers
    for sql in (START, CLOSE, REOPEN, RESUME, "select public.unit_pendings(%s, %s)"):
        for unit in (a["unit"], str(uuid.uuid4())):
            db.fails("42501", b["owner"], sql, [a["tenant"], unit])
            db.fails("42501", outsider, sql, [a["tenant"], unit])
            db.fails("22023", b["owner"], sql, [b["tenant"], unit])


# ───────────────────────── concorrência ─────────────────────────

def race(db, calls, isolation="read committed"):
    """Executa as chamadas ao mesmo tempo, todas com a transação já aberta."""
    barrier = threading.Barrier(len(calls))
    results = [None] * len(calls)

    def work(i, user, sql, params):
        try:
            with db.connect() as conn, conn.transaction():
                conn.execute(f"set transaction isolation level {isolation}")
                conn.execute("set local role authenticated")
                conn.execute("select set_config('request.jwt.claims', %s, true)",
                             [f'{{"sub": "{user}", "aal": "aal2"}}'])
                conn.execute("select count(*) from public.units")  # fixa a leitura antes da disputa
                barrier.wait(timeout=20)
                conn.execute(sql, params)
            results[i] = "ok"
        except psycopg.Error as err:
            results[i] = err.sqlstate

    threads = [threading.Thread(target=work, args=(i, *c)) for i, c in enumerate(calls)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=60)
    return results


@pytest.mark.parametrize("isolation", ["read committed", "repeatable read", "serializable"])
@pytest.mark.parametrize("kind", ["unit", "member", "entity"])
def test_dispute_for_the_last_slot_has_one_winner(db, a, kind, isolation):
    t, owner = a["tenant"], a["owner"]
    limits(db, t, units=3, members=2, entities=2)
    sql = {"unit": NEW_UNIT,
           "member": "select public.invite_member(%s, %s)",
           "entity": "select public.create_legal_entity(%s, %s)"}[kind]
    calls = [(owner, sql, db.unit_args(t, f"c{n}") if kind == "unit"
              else [t, uid(700 + n) if kind == "member" else f"c{n}"]) for n in range(12)]
    results = race(db, calls, isolation)
    assert results.count("ok") == 1, results
    assert set(results) <= {"ok", "53400", "40001"}, results
    table, where, cap = {"unit": ("units", "state <> 'closed'", 3), "member": ("memberships", "status <> 'revoked'", 2),
                         "entity": ("legal_entities", "active", 2)}[kind]
    assert db.admin(f"select count(*) from public.{table} where tenant_id = %s and {where}", [t])[0][0] == cap


@pytest.mark.parametrize("isolation", ["read committed", "repeatable read"])
def test_write_cannot_slip_past_a_closing_in_progress(db, a, isolation):
    t, owner = a["tenant"], a["owner"]
    outcome = []

    def write():
        try:
            insert_sql = "insert into public.resources (tenant_id, unit_id, name) values (%s, %s, 'tarde')"
            with db.connect() as conn, conn.transaction():
                conn.execute(f"set transaction isolation level {isolation}")
                conn.execute("set local role authenticated")
                conn.execute("select set_config('request.jwt.claims', %s, true)", [f'{{"sub": "{owner}"}}'])
                conn.execute(insert_sql, [t, a["unit"]])
            outcome.append("ok")
        except psycopg.Error as err:
            outcome.append(err.sqlstate)

    with db.connect(autocommit=False) as closer:
        closer.execute("set local role authenticated")
        closer.execute("select set_config('request.jwt.claims', %s, true)", [f'{{"sub": "{owner}"}}'])
        closer.execute(START, [t, a["unit"]])
        th = threading.Thread(target=write)
        th.start()
        th.join(timeout=1.5)
        assert th.is_alive(), f"gravação não esperou a desativação: {outcome}"
        closer.commit()
    th.join(timeout=30)
    assert outcome[0] in ("55000", "40001"), outcome
    assert db.admin("select count(*) from public.resources where name = 'tarde'")[0][0] == 0


def test_transaction_opened_before_a_reduction_cannot_use_the_old_limit(db, a):
    t, owner = a["tenant"], a["owner"]
    limits(db, t, units=3)
    args = db.unit_args(t, "atrasada")
    with db.connect(autocommit=False) as old:
        old.execute("set transaction isolation level repeatable read")
        old.execute("set local role authenticated")
        old.execute("select set_config('request.jwt.claims', %s, true)", [f'{{"sub": "{owner}"}}'])
        assert old.execute("select max_units from public.tenant_limits").fetchone()[0] == 3
        limits(db, t, units=2)
        with pytest.raises(psycopg.errors.SerializationFailure):
            old.execute(NEW_UNIT, args)
    assert db.admin("select count(*) from public.units where tenant_id = %s", [t])[0][0] == 2
