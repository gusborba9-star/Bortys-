"""O registro de esquemas é a fonte descritiva; o banco não pode divergir dele."""
import copy
import json
import re

import pytest

import remote

import schema_check
from conftest import ROOT, SQL_FILES, Db, create_copy, drop_database, sql_text

REG = json.loads((ROOT / "contracts" / "schema-registry.json").read_text())
RPC_ALLOWLIST = json.loads((ROOT / "contracts" / "rpc-exposure-allowlist.json").read_text())
BY_TABLE = {e["table"]: (name, e) for name, e in REG["entities"].items()}


def test_entities_and_fields_match_the_database(db):
    rows = db.admin("""select c.relname, a.attname, format_type(a.atttypid, a.atttypmod),
        a.attnotnull and not (a.atthasdef or a.attidentity <> '')
        from pg_attribute a join pg_class c on c.oid = a.attrelid
        where c.relnamespace = 'public'::regnamespace and c.relkind = 'r' and a.attnum > 0 and not a.attisdropped""")
    got = {(r[0], r[1]): (r[2], r[3]) for r in rows}
    want = {(e["table"], f): (s["type"], s["required"]) for e in REG["entities"].values() for f, s in e["fields"].items()}
    assert got == want


def test_relations_match_foreign_keys(db):
    rows = db.admin("""select con.conname from pg_constraint con join pg_class f on f.oid = con.conrelid
        where con.contype = 'f' and f.relnamespace = 'public'::regnamespace""")
    assert sorted(r[0] for r in rows) == sorted(r["name"] for r in REG["relations"])
    for rel in REG["relations"]:
        assert set(rel["columns"]) <= set(REG["entities"][rel["from"]]["fields"])
        assert set(rel["references"]) <= set(REG["entities"][rel["to"]]["fields"])


def test_classifications_and_consumers_are_valid():
    for entity in REG["entities"].values():
        assert {f["classification"] for f in entity["fields"].values()} <= set(REG["classifications"])
    for consumer in REG["consumers"]:
        assert consumer["kind"] in schema_check.CONSUMER_KINDS
        for used in consumer["fields"]:
            entity, field = used.split(".")
            assert field in REG["entities"][entity]["fields"], used


def test_every_next_route_page_and_handler_is_registered():
    app_root = ROOT / "web" / "src" / "app"
    page_names = {"page.tsx", "page.ts", "page.jsx", "page.js"}
    handler_names = {"route.ts", "route.tsx", "route.js", "route.jsx"}

    def route_ref(path):
        segments = path.parent.relative_to(app_root).parts
        # Next.js route groups and parallel slots organize files but are not URL segments.
        segments = [part for part in segments if not (part.startswith("(") and part.endswith(")")) and not part.startswith("@")]
        return "web:/" + "/".join(segments)

    page_files = [path for path in app_root.rglob("page.*") if path.name in page_names]
    expected_pages = {route_ref(path) for path in page_files}
    assert len(expected_pages) == len(page_files), "two page files resolve to the same public route"
    registered_pages = {
        consumer["ref"] for consumer in REG["consumers"] if consumer["kind"] == "screen"
    }
    assert registered_pages == expected_pages

    handler_files = [path for path in app_root.rglob("route.*") if path.name in handler_names]
    expected_handlers = {route_ref(path) for path in handler_files}
    assert len(expected_handlers) == len(handler_files), "two route handlers resolve to the same route"
    registered_handlers = {
        consumer["ref"] for consumer in REG["consumers"]
        if consumer["kind"] in {"integration", "workflow"} and consumer["ref"].startswith("web:")
    }
    assert registered_handlers == expected_handlers


def test_every_literal_web_rpc_is_registered_as_a_consumer():
    used = set()
    for path in (ROOT / "web" / "src").rglob("*"):
        if path.suffix not in {".ts", ".tsx"}:
            continue
        source = path.read_text(encoding="utf-8")
        used.update(re.findall(r"\.rpc\(\s*[\"']([a-z][a-z0-9_]*)[\"']", source))

    declared = {
        function
        for consumer in REG["consumers"]
        for function in consumer.get("functions", []) + consumer.get("anonymousFunctions", [])
    }
    assert used <= declared, f"RPCs missing from Schema Registry: {sorted(used - declared)}"


def test_consumer_identity_is_unique():
    identities = [(consumer["kind"], consumer["ref"]) for consumer in REG["consumers"]]
    assert len(identities) == len(set(identities))


def test_registered_rpc_functions_exist_and_have_safe_execution_boundary(db):
    declared = {
        function
        for consumer in REG["consumers"]
        for function in consumer.get("functions", [])
    }
    rows = db.admin("""select p.proname, bool_or(p.prosecdef),
        bool_or(has_function_privilege('anon', p.oid, 'EXECUTE')),
        bool_and(has_function_privilege('authenticated', p.oid, 'EXECUTE')),
        bool_and(not p.prosecdef or coalesce(array_to_string(p.proconfig, ','), '') like '%search_path=""%')
        from pg_proc p join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public'
        group by p.proname""")
    actual = {row[0]: row[1:] for row in rows}

    assert declared <= actual.keys()
    for function in declared:
        _, anon_exec, auth_exec, safe_search_path = actual[function]
        assert not anon_exec, f"{function} is executable by anon"
        assert auth_exec, f"{function} is not executable by authenticated"
        assert safe_search_path, f"{function} SECURITY DEFINER has an unsafe or implicit search_path"


def test_authenticated_public_rpc_surface_is_fully_classified(db):
    registered = {
        function
        for consumer in REG["consumers"]
        for function in consumer.get("functions", [])
    }
    groups = RPC_ALLOWLIST["groups"]
    allowlisted = {name for group in groups for name in group["names"]}

    assert RPC_ALLOWLIST["version"] == 2
    assert RPC_ALLOWLIST["policy"] == "deny_unclassified_authenticated_public_rpc"
    assert all(group.get("status") == "static_reviewed_guarded" for group in groups)
    assert len(allowlisted) == sum(len(group["names"]) for group in groups)
    assert not registered & allowlisted
    assert all(
        group["category"] and group["reason"] and group["review_before"] == "negative_tests_and_registered_consumer_before_commercial_exposure"
        for group in groups
    )

    rows = db.admin("""select p.proname, bool_or(p.prosecdef),
        bool_or(has_function_privilege('anon', p.oid, 'EXECUTE')),
        bool_or(has_function_privilege('authenticated', p.oid, 'EXECUTE'))
        from pg_proc p
        where p.pronamespace = 'public'::regnamespace
        group by p.proname""")
    actual = {
        name: (is_definer, anon_exec, auth_exec)
        for name, is_definer, anon_exec, auth_exec in rows
    }
    exposed = {name for name, (_, _, auth_exec) in actual.items() if auth_exec}
    assert exposed == registered | allowlisted, (
        f"unclassified authenticated RPCs: {sorted(exposed - registered - allowlisted)}; "
        f"stale allowlist entries: {sorted(allowlisted - exposed)}"
    )
    for name in allowlisted:
        is_definer, anon_exec, auth_exec = actual[name]
        assert is_definer and not anon_exec and auth_exec, f"{name} has an invalid exposure boundary"

def test_every_authenticated_public_security_definer_has_an_identity_or_domain_guard(db):
    rows = db.admin("""select p.proname, lower(pg_get_functiondef(p.oid))
        from pg_proc p
        where p.pronamespace = 'public'::regnamespace
          and p.prosecdef
          and has_function_privilege('authenticated', p.oid, 'EXECUTE')""")
    assert rows
    guard_calls = (
        "app.require_", "app.has_perm", "app.is_owner", "app.can_",
        "app.my_active_link", "app.my_membership", "app.uid()", "auth.uid()",
        "app.is_platform", "app.perm_tenants", "app.post_closure_begin",
        "app.is_responsible", "app.open_entry",
        "app.set_block_release", "app.set_operation_release", "app.export_guard", "app.finance_gate", "app.stock_gate", "app.closing_gate", "app.document_gate", "app.outbox_gate",
    )
    missing = [name for name, body in rows if not any(token in body for token in guard_calls)]
    assert not missing, f"SECURITY DEFINER sem guarda reconhecida: {sorted(missing)}"


def test_all_public_security_definer_functions_are_non_anonymous_and_pin_search_path(db):
    rows = db.admin("""select p.proname, p.prosecdef,
        has_function_privilege('anon', p.oid, 'EXECUTE'),
        coalesce(array_to_string(p.proconfig, ','), '')
        from pg_proc p
        where p.pronamespace = 'public'::regnamespace""")
    definers = [row for row in rows if row[1]]
    assert definers, "expected public SECURITY DEFINER functions"
    # a única exceção é a leitura pública declarada no registro (anonymousFunctions); tudo o mais é fechado a anon
    anonymous = {fn for c in REG["consumers"] for fn in c.get("anonymousFunctions", [])}
    assert anonymous == {"acceptance_view", "acceptance_accept", "acceptance_request_change", "acceptance_deposit", "acceptance_request_payment", "link_view", "link_pay", "link_message", "link_answer", "link_booking_slots", "link_booking_change", "link_booking_cancel", "public_profile", "request_public_contact", "public_booking_slots", "public_booking_status", "request_public_booking"}
    for name, _, anon_exec, config in definers:
        assert anon_exec == (name in anonymous), f"{name}: anon execution does not match the declared anonymous surface"
        assert 'search_path=""' in config, f"{name} has an implicit or unsafe search_path"


def changed(mutate):
    new = copy.deepcopy(REG)
    new["registryVersion"] += 1
    mutate(new["entities"]["customer"])
    return new


def test_registry_version_tracks_consumer_metadata_changes():
    new = copy.deepcopy(REG)
    new["consumers"].append({"kind": "report", "ref": "report:customer", "fields": ["customer.id"]})
    _, safe, errors = schema_check.compat(REG, new)
    assert "consumidor novo: report report:customer" in safe
    assert "registro: mudou sem incrementar registryVersion" in errors

    new["registryVersion"] += 1
    assert schema_check.compat(REG, new)[2] == []


def test_consumer_removal_and_dependency_change_are_breaking():
    new = copy.deepcopy(REG)
    removed = new["consumers"].pop()
    new["registryVersion"] += 1
    breaking, _, errors = schema_check.compat(REG, new)
    assert f"consumidor removido: {removed['kind']} {removed['ref']}" in breaking
    assert errors == []

    new = copy.deepcopy(REG)
    consumer = new["consumers"][0]
    consumer["fields"] = ["customer.id"]
    new["registryVersion"] += 1
    breaking, _, errors = schema_check.compat(REG, new)
    assert f"consumidor alterado: {consumer['kind']} {consumer['ref']}" in breaking
    assert errors == []

def test_incompatible_changes_need_version_and_rollback_plan():
    breaking, _, errors = schema_check.compat(REG, changed(lambda e: e["fields"].pop("phone")))
    assert breaking == ["campo removido: customer.phone"]
    assert len(errors) == 2

    def planned(e):
        e["fields"].pop("phone")
        e["version"] += 1
        e["migration"] = {"up": "x.sql", "rollback": "x.down.sql"}

    assert schema_check.compat(REG, changed(planned))[2] == []


@pytest.mark.parametrize("mutate", [
    lambda e: e["fields"]["phone"].update(type="integer"),
    lambda e: e["fields"]["phone"].update(required=True),
    lambda e: e["fields"]["name"].update(classification="public"),
    lambda e: e["fields"].update(cpf={"type": "text", "required": True, "classification": "personal"}),
    lambda e: e.update(sourceOfTruth="external"),
])
def test_breaking_changes_are_detected(mutate):
    assert schema_check.compat(REG, changed(mutate))[0]


def test_optional_field_is_compatible_but_needs_version():
    def add(e):
        e["fields"]["note"] = {"type": "text", "required": False, "classification": "personal"}

    breaking, safe, errors = schema_check.compat(REG, changed(add))
    assert breaking == [] and safe == ["campo novo: customer.note"] and errors
    assert schema_check.compat(REG, REG) == ([], [], [])


def test_removed_relation_is_breaking():
    new = copy.deepcopy(REG)
    new["relations"].pop()
    assert schema_check.compat(REG, new)[0]


@pytest.mark.parametrize("field", ["name", "Nome", "telefone", "WhatsApp", "e-mail", "empresa_id"])
def test_extension_cannot_duplicate_a_source_of_truth(field):
    assert schema_check.extension(REG, "customer", field)


def test_new_extension_is_allowed_and_bad_names_are_not():
    assert schema_check.extension(REG, "customer", "tamanho_do_porte") == []
    assert schema_check.extension(REG, "customer", "'; drop table x; --") == ["nome de campo inválido"]
    assert schema_check.extension(REG, "customer", "1abc") == ["nome de campo inválido"]
    assert schema_check.extension(REG, "nada", "x")


def test_impact_lists_consumers():
    hits = schema_check.impact(REG, "booking.starts_at")
    assert ("automation", "booking-conflict-constraint") in hits
    assert any(kind == "relation" for kind, _ in schema_check.impact(REG, "customer"))
    with pytest.raises(KeyError):
        schema_check.impact(REG, "customer.inexistente")


def test_impact_reaches_every_kind_of_consumer():
    new = copy.deepcopy(REG)
    new["consumers"] = [{"kind": k, "ref": f"x-{k}", "fields": ["customer.phone"]} for k in schema_check.CONSUMER_KINDS]
    new["consumers"].append({"kind": "screen", "ref": "outra-tela", "fields": ["customer.name"]})
    hits = set(schema_check.impact(new, "customer.phone"))
    assert hits == {(k, f"x-{k}") for k in schema_check.CONSUMER_KINDS}


def test_rollback_removes_everything_and_the_model_applies_again(db):
    name = "bortys_rollback_check"
    if remote.RESET:  # o próprio banco do projeto é revertido e reinstalado
        target = db
    else:
        create_copy(Db("postgres"), name)
        target = Db(name)
    try:
        with target.owner(autocommit=False) as conn:
            conn.execute(sql_text("down.sql"))
        assert target.admin("""select count(*) from pg_class where relnamespace = 'public'::regnamespace""")[0][0] == 0
        assert target.admin("""select count(*) from pg_proc where pronamespace = 'public'::regnamespace""")[0][0] == 0
        assert target.admin("select count(*) from pg_namespace where nspname = 'app'")[0][0] == 0
        # a reversão devolve os privilégios padrão que o projeto tinha antes da instalação
        with target.owner() as conn:
            restored = conn.execute("""select d.defaclobjtype::text, g.rolname::text from pg_default_acl d,
                aclexplode(d.defaclacl) x join pg_roles g on g.oid = x.grantee
                where d.defaclrole = current_user::regrole and d.defaclnamespace = 'public'::regnamespace
                  and g.rolname <> current_user""").fetchall()
        assert set(restored) == {(k, r) for k in "rSf" for r in ("anon", "authenticated", "service_role")}
        with target.owner() as conn:
            for file in SQL_FILES:
                with conn.transaction():
                    conn.execute(sql_text(file))
        assert target.admin("select count(*) from public.permissions")[0][0] > 0
    finally:
        if not remote.RESET:
            remote.forget(name)
            drop_database(Db("postgres"), name)
