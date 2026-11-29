"""CNPJ numérico e alfanumérico, autônomo sem CNPJ, regularização e correção auditada."""
import random
import string
import uuid

import pytest

from conftest import NEW_UNIT, PLATFORM, SUPPORT, cnpj, uid
from test_organization_limits import CLOSE, FORCE, REOPEN, START, entity_of

SET_TAX = "select public.set_unit_tax_id(%s, %s, %s)"
CORRECT_UNIT = "select public.platform_correct_unit_tax_id(%s, %s, %s, %s)"
CORRECT_SHARED = "select public.platform_correct_unit_tax_id(%s, %s, %s, %s, true)"
CORRECT_ROOT = "select public.platform_correct_tax_root(%s, %s, %s, %s::jsonb, %s, %s)"
KIND = "select public.platform_set_entity_kind(%s, %s, %s, %s, %s)"
REGULARIZE = "select public.regularize_self_employed(%s, %s, %s)"


def valid(db, number):
    return db.admin("select app.cnpj_valid(%s)", [number])[0][0]


def self_employed(db, n=950, units=5, entities=3):
    owner = uid(n)
    t = str(db.platform("select public.platform_provision_tenant('Autônoma', %s, %s, %s, 5, %s, 'self_employed')",
                        [f"auto{n}", owner, units, entities])[0][0])
    entity = str(db.admin("select id from public.legal_entities where tenant_id = %s", [t])[0][0])
    return owner, t, entity


# ───────────────────────── dígitos verificadores ─────────────────────────

@pytest.mark.parametrize("number", ["12ABC34501DE35", "00000000000191", "11222333000181"])
def test_known_numbers_are_valid(db, number):
    assert valid(db, number) is True


@pytest.mark.parametrize("number", [
    "12ABC34501DE36", "12ABC34501DE45", "00000000000000", "00000000000192", "11222333000180",
    "12abc34501de35", "12.ABC.345/01DE-35", "12ABC34501DE3", "12ABC34501DE355", "12ABC34501DEA5",
    " 0000000000019", "0000000000019 ", "", "١١٢٢٢٣٣٣٠٠٠١٨١", "12ABÇ34501DE35", "11222333000181\n",
])
def test_invalid_numbers_are_refused(db, number):
    assert valid(db, number) is False


def test_database_agrees_with_an_independent_implementation(db):
    rng = random.Random(2026)
    alphabet = string.digits + string.ascii_uppercase
    good = []
    for n in range(1500):
        chars = string.digits if n % 2 else alphabet
        good.append(cnpj("".join(rng.choice(chars) for _ in range(8)), "".join(rng.choice(chars) for _ in range(4))))
    assert db.admin("select bool_and(app.cnpj_valid(x)) from unnest(%s::text[]) x", [good])[0][0] is True
    # cada número com outro par de dígitos é recusado
    wrong = [n[:12] + f"{(int(n[12:]) + 1 + i % 98) % 100:02d}" for i, n in enumerate(good)]
    assert db.admin("select bool_or(app.cnpj_valid(x)) from unnest(%s::text[]) x", [wrong])[0][0] is False


def test_units_only_accept_valid_numbers_of_their_company(db, a):
    t, owner = a["tenant"], a["owner"]
    entity = entity_of(db, a["unit"])
    good = cnpj(a["tax_root"], "0009")
    bad_digit = good[:13] + str((int(good[13]) + 1) % 10)
    for number, state in [(None, "23514"), (bad_digit, "23514"), (cnpj("33333333"), "23514"),
                          (cnpj(a["tax_root"], "0001"), "23505")]:
        db.fails(state, owner, NEW_UNIT, [t, "x", entity, number])
    # inclusive por gravação direta no banco
    db.admin_fails("23514", "insert into public.units (tenant_id, legal_entity_id, name, tax_id) "
                            "values (%s, %s, 'x', %s)", [t, entity, bad_digit])
    db.admin_fails("23514", "insert into public.units (tenant_id, legal_entity_id, name) values (%s, %s, 'x')",
                   [t, entity])
    db.run(owner, NEW_UNIT, [t, "Alfanumérica", entity, cnpj(a["tax_root"], "AB1C")])


def test_company_without_a_root_cannot_open_units_yet(db):
    owner = uid(951)
    t = str(db.platform("select public.platform_provision_tenant('Sem CNPJ', 'semcnpj', %s, 3, 3)", [owner])[0][0])
    entity = str(db.admin("select id from public.legal_entities where tenant_id = %s", [t])[0][0])
    db.fails("23514", owner, NEW_UNIT, [t, "x", None, None])
    db.fails("23514", owner, NEW_UNIT, [t, "x", None, cnpj("44444444")])
    db.run(owner, "select public.update_legal_entity(%s, %s, 'Empresa', '44444444', true)", [t, entity])
    db.run(owner, NEW_UNIT, [t, "x", None, cnpj("44444444")])


def test_customer_writes_registration_data_only_once(db, a):
    t, owner = a["tenant"], a["owner"]
    entity = entity_of(db, a["unit"])
    update = "select public.update_legal_entity(%s, %s, 'Empresa', %s, true)"
    db.run(owner, update, [t, entity, None])  # nulo mantém
    db.run(owner, update, [t, entity, a["tax_root"]])
    db.fails("23514", owner, update, [t, entity, "99999999"])
    db.fails("23514", owner, SET_TAX, [t, a["unit"], cnpj(a["tax_root"], "0007")])
    db.fails("22023", owner, SET_TAX, [t, a["unit"], None])
    db.fails("23505", owner, "select public.create_legal_entity(%s, 'Duplicada', %s)", [t, a["tax_root"]])
    for bad in ["12345678901", "12abc345", "1234567"]:
        db.fails("23514", owner, "select public.create_legal_entity(%s, 'x', %s)", [t, bad])
    for sql in ["select app.grant_write('units', gen_random_uuid(), 'identity')",
                "select app.make_company(gen_random_uuid(), gen_random_uuid(), 'x')"]:
        db.fails("42501", owner, sql)
    db.admin_fails("23514", "update public.units set tax_id = %s where id = %s",
                   [cnpj(a["tax_root"], "0007"), a["unit"]])
    db.admin_fails("23514", "update public.legal_entities set kind = 'self_employed', tax_root = null "
                            "where id = %s", [entity])


# ───────────────────────── autônomo ─────────────────────────

def test_self_employed_has_exactly_one_unit_whatever_was_contracted(db):
    owner, t, entity = self_employed(db)
    unit = db.one(owner, NEW_UNIT, [t, "Meu espaço", None, None])
    db.fails("53400", owner, NEW_UNIT, [t, "Filial", None, None])
    db.fails("53400", owner, "select public.create_legal_entity(%s, 'Outra')", [t])
    db.fails("23514", owner, SET_TAX, [t, unit, cnpj("55555555")])
    db.fails("23514", owner, "select public.update_legal_entity(%s, %s, 'x', '55555555', true)", [t, entity])
    capacity = {r[0]: r[1:] for r in db.run(owner, "select * from public.account_capacity(%s)", [t])}
    assert capacity["unit"] == (5, 1, 0, 0) and capacity["legal_entity"] == (3, 1, 0, 0)
    # encerrar não abre vaga para substituta durante a retenção
    db.run(owner, START, [t, unit])
    db.run(owner, CLOSE, [t, unit])
    db.fails("53400", owner, NEW_UNIT, [t, "Nova", None, None])
    db.admin("update public.units set retain_until = clock_timestamp() where id = %s", [unit])
    db.run(owner, NEW_UNIT, [t, "Nova", None, None])
    db.fails("53400", owner, REOPEN, [t, unit])


def test_deactivating_the_self_employed_entity_does_not_open_a_second_one(db):
    owner, t, entity = self_employed(db, 952)
    db.run(owner, "select public.update_legal_entity(%s, %s, 'x', null, false)", [t, entity])
    db.fails("53400", owner, "select public.create_legal_entity(%s, 'Outra')", [t])


def test_self_employed_cannot_be_provisioned_with_a_tax_root(db):
    for kind, root, state in [("self_employed", "55555555", "23514"), ("person", None, "23514"),
                              (None, None, "23502")]:
        db.fails(state, PLATFORM, "select public.platform_provision_tenant('x', 'xx', %s, 1, 1, 1, %s, %s)",
                 [uid(953), kind, root], aal="aal2")


def test_expansion_requires_regularization(db):
    owner, t, entity = self_employed(db, 954)
    unit = db.one(owner, NEW_UNIT, [t, "Meu espaço", None, None])
    number = cnpj("66666666")
    manager, _, _ = db.member(t, owner, 955, ["units.manage"])
    for user in (manager, uid(10), PLATFORM):
        db.fails("42501", user, REGULARIZE, [t, entity, number], aal="aal2")
    db.fails("23514", owner, REGULARIZE, [t, entity, "66666666000100"])
    db.fails("23514", owner, REGULARIZE, [t, entity, None])
    db.run(owner, REGULARIZE, [t, entity, number])
    assert db.run(owner, "select kind, tax_root from public.legal_entities where id = %s", [entity]) \
        == [("company", "66666666")]
    assert db.run(owner, "select tax_id from public.units where id = %s", [unit]) == [(number,)]
    db.fails("22023", owner, REGULARIZE, [t, entity, number])
    db.fails("23514", owner, NEW_UNIT, [t, "Filial", None, None])
    db.run(owner, NEW_UNIT, [t, "Filial", None, cnpj("66666666", "0002")])
    assert db.admin("select count(*) from app.write_grants")[0][0] == 0


def test_unit_closed_as_self_employed_needs_a_number_to_reopen_as_a_company(db):
    owner, t, entity = self_employed(db, 956)
    old = db.one(owner, NEW_UNIT, [t, "Antiga", None, None])
    db.run(owner, START, [t, old])
    db.run(owner, CLOSE, [t, old])
    db.run(owner, REGULARIZE, [t, entity, cnpj("77777777")])
    db.fails("23514", owner, REOPEN, [t, old])
    db.run(owner, SET_TAX, [t, old, cnpj("77777777", "0002")])
    db.run(owner, REOPEN, [t, old])


# ───────────────────────── correção auditada ─────────────────────────

def test_only_the_platform_corrects_and_must_say_why(db, a):
    t, unit = a["tenant"], a["unit"]
    number = cnpj(a["tax_root"], "0050")
    for user, aal in [(a["owner"], "aal2"), (SUPPORT, "aal2"), (PLATFORM, "aal1"), (None, "aal2")]:
        db.fails("42501", user, CORRECT_UNIT, [t, unit, number, "digitado errado"], aal=aal)
        db.fails("42501", user, CORRECT_ROOT, [t, entity_of(db, unit), "99999999", "{}", "erro", False], aal=aal)
        db.fails("42501", user, KIND, [t, entity_of(db, unit), "self_employed", None, "erro de cadastro"], aal=aal)
    for reason in [None, "", "ok"]:
        db.fails("22023", PLATFORM, CORRECT_UNIT, [t, unit, number, reason], aal="aal2")


def test_unit_correction_keeps_the_old_value_and_the_history(db, a):
    t, unit = a["tenant"], a["unit"]
    old = cnpj(a["tax_root"], "0001")
    new = cnpj(a["tax_root"], "0050")
    history = db.admin("select count(*) from public.ledger_entries where unit_id = %s", [unit])
    db.fails("22023", PLATFORM, CORRECT_UNIT, [t, unit, old, "sem mudança"], aal="aal2")
    db.fails("23514", PLATFORM, CORRECT_UNIT, [t, unit, new[:13] + "X", "dígito"], aal="aal2")
    db.fails("23514", PLATFORM, CORRECT_UNIT, [t, unit, cnpj("33333333"), "outra raiz"], aal="aal2")
    db.fails("23505", PLATFORM, CORRECT_UNIT, [t, unit, cnpj(a["tax_root"], "0002"), "repetido"], aal="aal2")
    db.platform(CORRECT_UNIT, [t, unit, new, "digitado errado"])
    assert db.admin("select tax_id from public.units where id = %s", [unit]) == [(new,)]
    assert db.admin("select count(*) from public.ledger_entries where unit_id = %s", [unit]) == history
    trail = db.admin("""select actor_user_id::text, reason, before ->> 'tax_id', after ->> 'tax_id',
        occurred_at is not null from public.audit_events
        where tenant_id = %s and action = 'correct_tax_id'""", [t])
    assert trail == [(PLATFORM, "digitado errado", old, new, True)]
    assert db.admin("select count(*) from app.write_grants")[0][0] == 0


def test_releasing_a_wrong_association_requires_a_closed_company_unit(db, a):
    t, unit = a["tenant"], a["unit2"]
    old = cnpj(a["tax_root"], "0002")
    db.fails("23514", PLATFORM, CORRECT_UNIT, [t, unit, None, "associação errada"], aal="aal2")
    db.run(a["owner"], START, [t, unit])
    db.run(a["owner"], CLOSE, [t, unit])
    db.platform(CORRECT_UNIT, [t, unit, None, "associação errada"])
    db.platform("select public.platform_release_unit_slot(%s, %s, 'associação errada')", [t, unit])
    db.run(a["owner"], NEW_UNIT, [t, "Correta", None, old])  # o número não ficou preso
    db.fails("23514", a["owner"], REOPEN, [t, unit])


def test_correction_cannot_silently_take_another_accounts_root(db, a, b):
    t, entity = a["tenant"], entity_of(db, a["unit"])
    root = b["tax_root"]
    units = {a["unit"]: cnpj(root, "0101"), a["unit2"]: cnpj(root, "0102")}
    import json
    db.fails("55000", PLATFORM, CORRECT_ROOT, [t, entity, root, json.dumps(units), "pedido do cliente", False],
             aal="aal2")
    db.platform(CORRECT_ROOT, [t, entity, root, json.dumps(units), "comprovado por documento", True])
    db.fails("55000", PLATFORM, CORRECT_UNIT, [b["tenant"], b["unit"], cnpj(root, "0103"), "x" * 6], aal="aal2")


def test_root_correction_updates_every_unit_or_nothing(db, a):
    import json
    t, entity = a["tenant"], entity_of(db, a["unit"])
    root = "88888888"
    full = {a["unit"]: cnpj(root, "0001"), a["unit2"]: cnpj(root, "0002")}
    attempts = [
        ({a["unit"]: full[a["unit"]]}, "22023"),                          # falta uma
        ({**full, str(uuid.uuid4()): cnpj(root, "0003")}, "22023"),       # unidade que não é daqui
        ({**full, a["unit2"]: None}, "23514"),                            # libera unidade em operação
        ({**full, a["unit2"]: cnpj("33333333")}, "23514"),                # raiz diferente
        ({**full, a["unit2"]: root + "000200"}, "23514"),                 # dígito inválido
        ({**full, a["unit2"]: full[a["unit"]]}, "23505"),                 # repetido
    ]
    before = db.admin("select id, tax_id from public.units where tenant_id = %s order by id", [t])
    for units, state in attempts:
        db.fails(state, PLATFORM, CORRECT_ROOT, [t, entity, root, json.dumps(units), "teste", False], aal="aal2")
    assert db.admin("select id, tax_id from public.units where tenant_id = %s order by id", [t]) == before
    db.platform(CORRECT_ROOT, [t, entity, root, json.dumps(full), "raiz digitada errada", False])
    assert dict((str(i), v) for i, v in db.admin(
        "select id, tax_id from public.units where tenant_id = %s", [t])) == full
    trail = db.admin("""select before ->> 'tax_root', after ->> 'tax_root', before -> 'units' ->> %s,
        reason from public.audit_events where tenant_id = %s and action = 'correct_tax_root'""", [a["unit"], t])
    assert trail == [(a["tax_root"], root, cnpj(a["tax_root"], "0001"), "raiz digitada errada")]
    assert db.admin("select count(*) from app.write_grants")[0][0] == 0


def test_platform_changes_the_kind_with_the_same_guarantees(db, a):
    t, entity = a["tenant"], entity_of(db, a["unit"])
    to_self = [t, entity, "self_employed", None, "cadastrada como empresa por engano"]
    db.fails("55000", PLATFORM, KIND, to_self, aal="aal2")  # duas unidades
    db.platform(FORCE, [t, a["unit2"]])
    db.fails("55000", PLATFORM, KIND, to_self, aal="aal2")  # a vaga retida ainda conta
    db.platform("select public.platform_release_unit_slot(%s, %s, 'engano')", [t, a["unit2"]])
    db.platform(KIND, to_self)
    assert db.admin("select kind, tax_root from public.legal_entities where id = %s", [entity]) \
        == [("self_employed", None)]
    assert db.admin("select count(*) from public.units where tenant_id = %s and tax_id is not null", [t])[0][0] == 0
    trail = db.admin("""select before ->> 'tax_root', before -> 'units' ->> %s from public.audit_events
        where tenant_id = %s and action = 'correct_kind'""", [a["unit"], t])
    assert trail == [(a["tax_root"], cnpj(a["tax_root"], "0001"))]
    db.fails("22023", PLATFORM, KIND, to_self, aal="aal2")
    number = cnpj("99999999")
    db.platform(KIND, [t, entity, "company", number, "enviou o cartão CNPJ"])
    assert db.admin("select tax_id from public.units where id = %s", [a["unit"]]) == [(number,)]
    assert db.admin("select count(*) from app.write_grants")[0][0] == 0


def test_kind_correction_cannot_silently_take_another_accounts_root(db, a, b):
    owner, t, entity = self_employed(db, 957)
    number = cnpj(b["tax_root"], "0200")
    db.fails("55000", PLATFORM, KIND, [t, entity, "company", number, "enviou o cartão"], aal="aal2")
    db.platform("select public.platform_set_entity_kind(%s, %s, 'company', %s, 'comprovado', true)",
                [t, entity, number])
    shared = db.platform("select tax_root from public.platform_shared_tax_roots()")
    assert shared == [(b["tax_root"],)]


def test_account_with_two_companies_cannot_become_self_employed(db, a):
    db.run(a["owner"], "select public.create_legal_entity(%s, 'Segunda')", [a["tenant"]])
    db.platform(FORCE, [a["tenant"], a["unit2"]])
    db.platform("select public.platform_release_unit_slot(%s, %s, 'teste')", [a["tenant"], a["unit2"]])
    db.fails("55000", PLATFORM, KIND, [a["tenant"], entity_of(db, a["unit"]), "self_employed", None, "teste"],
             aal="aal2")
