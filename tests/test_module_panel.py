"""Painéis de módulos (Blueprint §44): o que cada um vê, o que pode fazer e o que fica registrado.

O módulo de exemplo `exemplo` depende de `base`; os dois só existem nos testes.
"""
import itertools
import threading

import psycopg
import pytest

from conftest import PLATFORM, SUPPORT, release, uid

COLUMNS = "select module_key, state, enabled, entitled, rollout, allowlisted, waiting_on, required_by"
STATUS = COLUMNS + " from public.tenant_module_status(%s)"
STAFF = COLUMNS + " from public.platform_tenant_modules(%s)"


def example(db, rollout="general"):
    db.admin("insert into public.modules (key, name) values ('base', 'Base'), ('exemplo', 'Exemplo')")
    db.admin("insert into public.module_dependencies (module_key, depends_on) values ('exemplo', 'base')")
    for module in ("base", "exemplo"):
        release(db, module, rollout)


def grant(db, company, *modules, until=None):
    for module in modules:
        db.platform("select public.platform_set_entitlement(%s, %s, %s, 'contrato de teste')",
                    [company["tenant"], module, until])


def toggle(db, company, module, on, user=None):
    db.run(user or company["owner"], "select public.set_tenant_module(%s, %s, %s)", [company["tenant"], module, on])


def status(db, user, company, sql=STATUS, **kw):
    rows = db.run(user, sql, [company["tenant"]], **kw)
    keys = ["state", "enabled", "entitled", "rollout", "allowlisted", "waiting_on", "required_by"]
    return {row[0]: dict(zip(keys, row[1:])) for row in rows}


def snapshot(db, table):
    """Conteúdo inteiro de uma tabela: prova de que nada sumiu nem mudou."""
    return db.admin(f"select md5(coalesce(string_agg(t::text, '|' order by t::text), '')), count(*) "
                    f"from public.{table} t")[0]


# ───────────────────────── a regra ─────────────────────────

CASES = list(itertools.product(
    ["unreleased", "none", "other", "listed", "general"], [False, True], ["valid", "expired", "never"],
    [False, True], [True, False]))


def test_state_follows_one_precedence_and_matches_enforcement(db, a):
    """Todas as combinações: a situação mostrada é "ativo" se, e só se, o banco libera o módulo."""
    example(db)
    t = a["tenant"]
    grant(db, a, "base")
    toggle(db, a, "base", True)
    wrong = []
    with db.pooled() as conn:
        for released, suspended, right, enabled, dependency in CASES:
            conn.execute("update public.modules set lifecycle = %s, rollout = %s, suspended = %s where key = 'exemplo'",
                         ["tested" if released == "unreleased" else "released",
                          {"unreleased": "none", "other": "allowlist", "listed": "allowlist"}.get(released, released),
                          suspended])
            conn.execute("delete from public.module_allowlist where tenant_id = %s", [t])
            if released == "listed":
                conn.execute("insert into public.module_allowlist values ('exemplo', %s)", [t])
            conn.execute("delete from public.tenant_entitlements where tenant_id = %s and module_key = 'exemplo'", [t])
            if right != "never":
                conn.execute("""insert into public.tenant_entitlements (tenant_id, module_key, valid_from, valid_until)
                    values (%s, 'exemplo', now() - interval '2 days', case %s when 'expired'
                            then now() - interval '1 day' end)""", [t, right])
            conn.execute("""insert into public.tenant_modules (tenant_id, module_key, enabled)
                values (%s, 'exemplo', %s) on conflict (tenant_id, module_key) do update set enabled = excluded.enabled""",
                         [t, enabled])
            conn.execute("update public.modules set suspended = %s where key = 'base'", [not dependency])
            offered = released in ("listed", "general")
            if not offered:
                expected = "unavailable"
            elif suspended:
                expected = "suspended"
            elif right != "valid":
                expected = "not_entitled"
            elif not enabled:
                expected = "disabled"
            elif not dependency:
                expected = "blocked"
            else:
                expected = "active"
            seen = status(db, a["owner"], a).get("exemplo")
            enforced = db.one(a["owner"], "select app.module_enabled(%s, 'exemplo')", [t])
            # a empresa só vê o que lhe é oferecido ou o que continua ligado
            listed = offered or enabled
            if (seen is not None) != listed or (seen and seen["state"] != expected) or enforced != (expected == "active"):
                wrong.append((released, suspended, right, enabled, dependency, expected, seen, enforced))
    assert len(CASES) == 120 and wrong == []


# ───────────────────────── ativar e desativar sem vazamento nem perda ─────────────────────────

def test_example_module_goes_on_and_off_without_touching_data_or_the_other_company(db, a, b):
    example(db)
    for company in (a, b):
        grant(db, company, "base", "exemplo")
    toggle(db, b, "base", True)
    toggle(db, b, "exemplo", True)
    tables = ["customers", "service_requests", "quotes", "ledger_entries", "messages"]
    before = {table: snapshot(db, table) for table in tables}
    other = status(db, b["owner"], b)
    for on in (True, False, True):
        if on:
            toggle(db, a, "base", True)
            toggle(db, a, "exemplo", True)
            assert status(db, a["owner"], a)["exemplo"]["state"] == "active"
        else:
            toggle(db, a, "exemplo", False)
            toggle(db, a, "base", False)
            assert status(db, a["owner"], a)["exemplo"]["state"] == "disabled"
        assert status(db, b["owner"], b) == other
    assert {table: snapshot(db, table) for table in tables} == before
    assert db.admin("select count(*) from public.tenant_modules where module_key = 'exemplo'")[0][0] == 2


def test_dependencies_are_explained(db, a):
    example(db)
    grant(db, a, "base", "exemplo")
    seen = status(db, a["owner"], a)
    assert seen["exemplo"]["waiting_on"] == ["Base"] and seen["base"]["required_by"] == []
    db.fails("23514", a["owner"], "select public.set_tenant_module(%s, 'exemplo', true)", [a["tenant"]])
    toggle(db, a, "base", True)
    toggle(db, a, "exemplo", True)
    seen = status(db, a["owner"], a)
    assert seen["exemplo"]["waiting_on"] == [] and seen["base"]["required_by"] == ["Exemplo"]
    db.fails("23514", a["owner"], "select public.set_tenant_module(%s, 'base', false)", [a["tenant"]])


def test_missing_choice_is_refused(db, a):
    db.fails("22023", a["owner"], "select public.set_tenant_module(%s, 'crm', null)", [a["tenant"]])
    db.fails("22023", PLATFORM, "select public.platform_set_tenant_module(%s, 'crm', null, 'motivo de teste')",
             [a["tenant"]], aal="aal2")


# ───────────────────────── quem vê e quem age ─────────────────────────

def test_only_the_company_manager_reads_the_company_panel(db, a, b):
    t = a["tenant"]
    reader, _, _ = db.member(t, a["owner"], 170, ["customers.read", "access.manage"])
    manager, membership, _ = db.member(t, a["owner"], 171, ["modules.manage"])
    assert "crm" in status(db, manager, a)
    # a equipe da Bortys não entra pela porta da empresa, nem com o segundo fator
    for user, aal in [(reader, "aal1"), (b["owner"], "aal2"), (PLATFORM, "aal2"), (SUPPORT, "aal2"),
                      (uid(999), "aal2")]:
        db.fails("42501", user, STATUS, [t], aal=aal)
    db.fails("42501", None, STATUS, [t], role="anon")
    db.run(a["owner"], "select public.set_membership_status(%s, %s, 'suspended')", [t, membership])
    db.fails("42501", manager, STATUS, [t])


def test_only_verified_staff_read_the_bortys_panel(db, a, b):
    t = a["tenant"]
    for user, aal in [(a["owner"], "aal2"), (b["owner"], "aal2"), (PLATFORM, "aal1"), (SUPPORT, "aal1"),
                      (uid(999), "aal2")]:
        db.fails("42501", user, STAFF, [t], aal=aal)
    db.fails("42501", None, STAFF, [t], role="anon")
    assert status(db, SUPPORT, a, STAFF, aal="aal2")["crm"]["state"] == "active"
    db.admin("update public.platform_staff set active = false where user_id = %s", [SUPPORT])
    db.fails("42501", SUPPORT, STAFF, [t], aal="aal2")
    db.fails("22023", PLATFORM, STAFF, [uid(998)], aal="aal2")


def test_a_manager_who_is_also_staff_sees_only_the_company_view(db, a):
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'owner')", [a["owner"]])
    for row in status(db, a["owner"], a, aal="aal2").values():
        assert row["rollout"] is None and row["allowlisted"] is None


def test_a_manager_limited_to_one_unit_does_not_manage_modules(db, a):
    manager, _, _ = db.member(a["tenant"], a["owner"], 172, ["modules.manage"], unit=a["unit"])
    db.fails("42501", manager, STATUS, [a["tenant"]])
    db.fails("42501", manager, "select public.set_tenant_module(%s, 'connect', false)", [a["tenant"]])


def test_what_is_not_offered_looks_like_what_does_not_exist(db, a, b):
    t = a["tenant"]
    db.admin("insert into public.modules (key, name) values ('secreto', 'Plano secreto')")
    db.admin("insert into public.modules (key, name) values ('piloto', 'Piloto fechado')")
    release(db, "piloto", "allowlist")
    db.platform("select public.platform_allow_module(%s, 'piloto', true, 'cliente piloto')", [b["tenant"]])
    # nem o direito lançado antes da hora revela o módulo
    grant(db, a, "secreto", "piloto")
    seen = status(db, a["owner"], a)
    assert "secreto" not in seen and "piloto" not in seen
    assert "piloto" in status(db, b["owner"], b)
    for on in (True, False):
        answers = {db.fails("22023", a["owner"], "select public.set_tenant_module(%s, %s, %s)", [t, key, on])
                   .splitlines()[0] for key in ("secreto", "piloto", "nunca_existiu")}
        assert answers == {"unknown module"}
    assert db.admin("select count(*) from public.tenant_modules where module_key in ('secreto', 'piloto')")[0][0] == 0


def test_the_company_never_sees_the_exposure_controls(db, a):
    for row in status(db, a["owner"], a).values():
        assert row["rollout"] is None and row["allowlisted"] is None
    staff = status(db, PLATFORM, a, STAFF, aal="aal2")
    assert staff["crm"]["rollout"] == "general" and staff["crm"]["allowlisted"] is False


def test_neighbour_names_stay_within_the_list(db, a):
    """Um módulo escondido do qual um visível depende não aparece nem pelo nome."""
    db.admin("insert into public.modules (key, name) values ('oculto', 'Nome reservado')")
    db.admin("insert into public.module_dependencies (module_key, depends_on) values ('connect', 'oculto')")
    rows = db.run(a["owner"], "select * from public.tenant_module_status(%s)", [a["tenant"]])
    assert "Nome reservado" not in str(rows)
    assert status(db, a["owner"], a)["connect"]["state"] == "blocked"


def test_a_regressed_module_can_still_be_switched_off(db, a):
    t = a["tenant"]
    db.platform("select public.platform_set_module_lifecycle('connect', 'tested', 'defeito encontrado')")
    assert status(db, a["owner"], a)["connect"]["state"] == "unavailable"
    db.fails("23514", a["owner"], "select public.set_tenant_module(%s, 'connect', true)", [t])
    toggle(db, a, "connect", False)
    assert "connect" not in status(db, a["owner"], a)


def test_staff_without_the_second_factor_sees_no_hidden_catalogue(db, a):
    db.admin("insert into public.modules (key, name) values ('secreto', 'Plano secreto')")
    sql = "select count(*) from public.modules where key = 'secreto'"
    for user in (PLATFORM, SUPPORT):
        assert db.one(user, sql, aal="aal1") == 0
        assert db.one(user, sql, aal="aal2") == 1
    for user, aal, expected in [(PLATFORM, "aal1", False), (PLATFORM, "aal2", True), (SUPPORT, "aal2", False)]:
        assert db.one(user, "select app.module_enabled(%s, 'crm')", [a["tenant"]], aal=aal) is expected


@pytest.mark.parametrize("call", [
    "select app.module_effective(%s, 'crm')",
    "select app.module_offered(%s, 'crm')",
    "select app.write_tenant_module(%s, 'crm', false)",
    "select * from app.module_report(%s, true)",
])
def test_internal_rules_cannot_be_called_directly(db, a, b, call):
    db.fails("42501", b["owner"], call, [a["tenant"]], aal="aal2")
    db.fails("42501", a["owner"], call, [a["tenant"]])


# ───────────────────────── ações da Bortys ─────────────────────────

ACTIONS = {
    "ciclo": ("select public.platform_set_module_lifecycle('crm', 'homologated', %s)", ["owner"]),
    "exposição": ("select public.platform_set_module_rollout('crm', 'allowlist', %s)", ["owner"]),
    "suspensão": ("select public.platform_suspend_module('crm', true, %s)", ["owner"]),
    "piloto": ("select public.platform_allow_module(%(t)s, 'crm', true, %(r)s)", ["owner", "operator"]),
    "direito": ("select public.platform_set_entitlement(%(t)s, 'crm', null, %(r)s)", ["owner", "operator"]),
    "ativação": ("select public.platform_set_tenant_module(%(t)s, 'connect', false, %(r)s)", ["owner", "operator"]),
}


def call(sql, tenant, reason):
    return (sql, {"t": tenant, "r": reason}) if "%(r)s" in sql else (sql, [reason])


@pytest.mark.parametrize("name", ACTIONS)
def test_each_platform_action_needs_role_second_factor_and_reason(db, a, name):
    sql, roles = ACTIONS[name]
    t = a["tenant"]
    operator = uid(180)
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'operator')", [operator])
    staff = {"owner": PLATFORM, "operator": operator, "support": SUPPORT}
    trail = "select count(*) from public.audit_events"
    before = db.admin(trail)[0][0]
    for role, user in staff.items():
        if role not in roles:
            db.fails("42501", user, *call(sql, t, "tentativa fora do papel"), aal="aal2")
        db.fails("42501", user, *call(sql, t, "sem segundo fator"), aal="aal1")
    db.fails("42501", a["owner"], *call(sql, t, "dono da empresa"), aal="aal2")
    for reason in (None, "", "   ", "oi", "m" * 2001):
        db.fails("22023", PLATFORM, *call(sql, t, reason), aal="aal2")
    assert db.admin(trail)[0][0] == before
    actor = staff[roles[-1]]
    db.run(actor, *call(sql, t, f"motivo registrado {name}"), aal="aal2")
    assert db.admin("select distinct actor_user_id::text from public.audit_events where reason = %s",
                    [f"motivo registrado {name}"]) == [(actor,)]
    scoped = db.admin("select distinct tenant_id::text from public.audit_events where reason = %s",
                      [f"motivo registrado {name}"])
    assert scoped == [(t if "%(t)s" in sql else None,)]


def test_a_stale_screen_cannot_move_a_module(db, a):
    state = "select lifecycle, rollout, suspended from public.modules where key = 'crm'"
    # a tela mostrava "tested"; o módulo já está liberado: avançar "um passo" o derrubaria
    db.fails("55000", PLATFORM,
             "select public.platform_set_module_lifecycle('crm', 'security_reviewed', 'tela antiga', 'tested')",
             aal="aal2")
    db.fails("55000", PLATFORM, "select public.platform_set_module_rollout('crm', 'none', 'tela antiga', 'allowlist')",
             aal="aal2")
    assert db.admin(state)[0] == ("released", "general", False)
    db.platform("select public.platform_set_module_rollout('crm', 'allowlist', 'tela atual', 'general')")
    db.platform("select public.platform_set_module_lifecycle('crm', 'homologated', 'tela atual', 'released')")
    assert db.admin(state)[0] == ("homologated", "none", False)


def test_changing_exposure_never_lifts_a_suspension(db, a):
    db.platform("select public.platform_suspend_module('crm', true, 'defeito em produção')")
    db.platform("select public.platform_set_module_rollout('crm', 'allowlist', 'ajuste de piloto')")
    db.platform("select public.platform_set_module_rollout('crm', 'general', 'ajuste de piloto')")
    assert db.admin("select suspended from public.modules where key = 'crm'")[0][0] is True
    db.platform("select public.platform_suspend_module('crm', false, 'corrigido e conferido')")
    assert status(db, a["owner"], a)["crm"]["state"] == "active"


@pytest.mark.parametrize("sql", [
    "select public.platform_suspend_module('nada', true, 'motivo de teste')",
    "select public.platform_suspend_module('crm', null, 'motivo de teste')",
    "select public.platform_set_module_rollout('nada', 'general', 'motivo de teste')",
    "select public.platform_set_module_rollout('crm', null, 'motivo de teste')",
    "select public.platform_allow_module(gen_random_uuid(), 'crm', null, 'motivo de teste')",
    "select public.platform_set_tenant_module(gen_random_uuid(), 'crm', true, 'motivo de teste')",
])
def test_nonsense_requests_change_nothing(db, a, sql):
    with pytest.raises(Exception) as err:
        db.platform(sql)
    assert err.value.sqlstate in ("22023", "23502"), err.value


def test_staff_activation_obeys_the_same_rules(db, a):
    t = a["tenant"]
    db.fails("23514", PLATFORM, "select public.platform_set_tenant_module(%s, 'crm', false, 'motivo de teste')",
             [t], aal="aal2")
    db.platform("select public.platform_suspend_module('connect', true, 'motivo de teste')")
    db.platform("select public.platform_set_tenant_module(%s, 'connect', false, 'motivo de teste')", [t])
    db.fails("23514", PLATFORM, "select public.platform_set_tenant_module(%s, 'connect', true, 'motivo de teste')",
             [t], aal="aal2")


# ───────────────────────── listas da Bortys ─────────────────────────

def test_catalogue_is_for_verified_staff(db, a, b):
    sql = "select module_key, lifecycle, rollout, suspended, depends_on, tenants_enabled from public.platform_modules()"
    for user, aal in [(a["owner"], "aal2"), (PLATFORM, "aal1"), (uid(997), "aal2")]:
        db.fails("42501", user, sql, aal=aal)
    rows = {r[0]: r[1:] for r in db.run(SUPPORT, sql, aal="aal2")}
    assert rows["sales"] == ("released", "general", False, ["Clientes, itens atendidos, catálogo e conversas"], 2)
    toggle(db, a, "connect", False)
    assert {r[0]: r[5] for r in db.platform(sql)}["connect"] == 1


def test_company_list_is_minimal_searchable_and_paged(db, a, b):
    sql = "select * from public.platform_tenants(%s, %s, %s)"
    for user, aal in [(a["owner"], "aal2"), (PLATFORM, "aal1"), (None, "aal2")]:
        db.fails("42501", user, sql, [None, None, None], aal=aal)
    with db.session(SUPPORT, aal="aal2") as conn:
        cursor = conn.execute(sql, [None, None, None])
        assert [c.name for c in cursor.description] == ["id", "name", "slug", "status", "members", "units"]
        rows = cursor.fetchall()
    assert [(r[2], r[4], r[5]) for r in rows] == [("a", 1, 2), ("b", 1, 2)]
    assert [r[2] for r in db.platform(sql, ["  EMPRESA B ", None, None])] == ["b"]
    # curingas são texto
    for search in ("%", "_", "\\", "Empresa%b", "x' or '1'='1"):
        assert db.platform(sql, [search, None, None]) == []
    assert [r[2] for r in db.platform(sql, [None, None, 1])] == ["a"]
    assert [r[2] for r in db.platform(sql, [None, "a", 1])] == ["b"]
    one = "select slug from public.platform_tenants(p_id => %s)"
    assert db.platform(one, [b["tenant"]]) == [("b",)] and db.platform(one, [uid(996)]) == []
    assert len(db.platform(sql, [None, None, 0])) == 1
    db.fails("22023", PLATFORM, sql, ["x" * 201, None, None], aal="aal2")
    db.fails("22023", PLATFORM, sql, [None, "x" * 64, None], aal="aal2")


def test_company_list_never_returns_more_than_one_hundred(db):
    db.admin("""insert into public.tenants (name, slug)
                select 'Conta ' || n, 'conta-' || n from generate_series(1, 130) n""")
    db.admin("""insert into public.tenant_limits (tenant_id, max_legal_entities, max_units, max_members)
                select id, 1, 1, 1 from public.tenants where slug like 'conta-%'""")
    assert len(db.platform("select * from public.platform_tenants(null, null, 100000)")) == 100


# ───────────────────────── concorrência ─────────────────────────

def overlapping(db, first, second):
    """`second` começa com `first` ainda sem confirmar; devolve como `second` terminou."""
    result = []

    def run():
        try:
            second()
            result.append("ok")
        except psycopg.Error as err:
            result.append(err.sqlstate)

    thread = threading.Thread(target=run)
    with db.session(first[0], aal="aal2") as conn:
        conn.execute(first[1], first[2])
        thread.start()
        thread.join(1)  # tempo para terminar, se nada a segurar
    thread.join(30)
    return result


def test_a_dependent_cannot_be_enabled_while_its_dependency_is_being_disabled(db, a):
    example(db)
    grant(db, a, "base", "exemplo")
    toggle(db, a, "base", True)
    off = (a["owner"], "select public.set_tenant_module(%s, 'base', false)", [a["tenant"]])
    assert overlapping(db, off, lambda: toggle(db, a, "exemplo", True)) == ["23514"]
    assert status(db, a["owner"], a)["exemplo"]["enabled"] is False


def test_staff_and_company_cannot_cross_each_other(db, a):
    example(db)
    grant(db, a, "base", "exemplo")
    toggle(db, a, "base", True)
    on = (a["owner"], "select public.set_tenant_module(%s, 'exemplo', true)", [a["tenant"]])
    off = lambda: db.platform("select public.platform_set_tenant_module(%s, 'base', false, 'motivo de teste')",
                              [a["tenant"]])
    assert overlapping(db, on, off) == ["23514"]
    assert status(db, a["owner"], a)["exemplo"]["state"] == "active"


@pytest.mark.parametrize("sql", [
    "select public.platform_set_module_lifecycle('lab', 'implemented', 'motivo de teste', 'designed')",
    "select public.platform_set_module_rollout('crm', 'allowlist', 'motivo de teste', 'general')",
])
def test_two_people_acting_on_the_same_screen_act_once(db, sql):
    db.admin("insert into public.modules (key, name) values ('lab', 'Laboratório')")
    assert overlapping(db, (PLATFORM, sql, None), lambda: db.platform(sql)) == ["55000"]
