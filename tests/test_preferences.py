"""Idioma e tema: cada pessoa guarda a própria escolha e não alcança a de ninguém."""
import threading

import psycopg
import pytest

from conftest import OWNER_A, OWNER_B, PLATFORM, uid

MINE = "select locale, theme from public.my_preferences()"
SET = "select public.set_my_preferences(%s, %s)"
STORED = "select user_id::text, locale, theme from public.user_preferences order by user_id"
SAVE_ROLE = "select public.save_role(%s, %s, %s, %s)"


@pytest.fixture(autouse=True)
def clean(db):
    db.admin("delete from public.user_preferences")
    yield
    db.admin("delete from public.user_preferences")


def test_who_never_chose_has_no_row(db):
    assert db.run(OWNER_A, MINE) == []


def test_each_person_reads_and_changes_only_their_own(db):
    db.run(OWNER_A, SET, ["en", "dark"])
    db.run(OWNER_B, SET, ["pt-BR", "light"])
    assert db.run(OWNER_A, MINE) == [("en", "dark")]
    assert db.run(OWNER_B, MINE) == [("pt-BR", "light")]
    db.run(OWNER_A, SET, ["pt-BR", "system"])
    assert db.run(OWNER_A, MINE) == [("pt-BR", "system")]
    assert db.run(OWNER_B, MINE) == [("pt-BR", "light")]
    assert db.admin("select count(*) from public.user_preferences")[0][0] == 2


def test_the_platform_team_does_not_see_other_peoples_choice(db):
    db.run(OWNER_A, SET, ["en", "dark"])
    assert db.run(PLATFORM, MINE) == []


def test_the_choice_is_the_person_s_even_without_any_membership(db):
    db.run(uid(986), SET, ["en", "light"])
    assert db.run(uid(986), MINE) == [("en", "light")]


@pytest.mark.parametrize("locale, theme", [
    ("es", "dark"), ("EN", "dark"), ("pt", "dark"), ("", "dark"), ("en ", "dark"),
    ("en", "Dark"), ("en", "auto"), ("en", ""), ("en'; drop table public.tenants; --", "dark"),
])
def test_unknown_values_are_refused_by_the_database(db, locale, theme):
    db.fails("23514", OWNER_A, SET, [locale, theme])
    assert db.admin(STORED) == []


@pytest.mark.parametrize("locale, theme", [(None, "dark"), ("en", None), (None, None)])
def test_a_missing_value_is_refused(db, locale, theme):
    db.fails("22023", OWNER_A, SET, [locale, theme])
    assert db.admin(STORED) == []


def test_saving_the_same_choice_changes_nothing(db):
    db.run(OWNER_A, SET, ["en", "dark"])
    db.admin("update public.user_preferences set updated_at = '2020-06-15T12:00:00Z'")
    db.run(OWNER_A, SET, ["en", "dark"])
    assert db.admin("select extract(year from updated_at)::int from public.user_preferences")[0][0] == 2020
    db.run(OWNER_A, SET, ["en", "light"])
    assert db.admin("select extract(year from updated_at)::int from public.user_preferences")[0][0] > 2020


def test_no_identity_cannot_write(db):
    db.fails("42501", None, SET, ["en", "dark"])
    assert db.run(None, MINE) == []
    assert db.admin(STORED) == []


def test_an_anonymous_session_is_nobody(db):
    db.run(OWNER_A, SET, ["en", "dark"])
    claims = """select set_config('request.jwt.claims', '{"sub": "%s", "is_anonymous": true}', true)""" % OWNER_A
    with db.session(OWNER_A) as conn:
        conn.execute(claims)
        assert conn.execute(MINE).fetchall() == []
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with db.session(OWNER_A) as conn:
            conn.execute(claims)
            conn.execute(SET, ["pt-BR", "light"])
    assert db.run(OWNER_A, MINE) == [("en", "dark")]


@pytest.mark.parametrize("role", ["anon", "service_role"])
@pytest.mark.parametrize("statement", [MINE, "select public.set_my_preferences('en', 'dark')"])
def test_other_roles_cannot_call_it(db, role, statement):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(OWNER_A, statement, role=role)


@pytest.mark.parametrize("role", ["authenticated", "anon", "service_role"])
@pytest.mark.parametrize("statement", [
    "select * from public.user_preferences",
    "insert into public.user_preferences (user_id, locale, theme) values (gen_random_uuid(), 'en', 'dark')",
    "update public.user_preferences set locale = 'en'",
    "delete from public.user_preferences",
])
def test_the_table_itself_is_closed(db, role, statement):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(OWNER_A, statement, role=role)


def test_row_level_security_stays_on_even_if_a_grant_slips_in(db):
    db.run(OWNER_A, SET, ["en", "dark"])
    db.admin("grant select on public.user_preferences to authenticated")
    try:
        assert db.run(OWNER_B, "select * from public.user_preferences") == []
    finally:
        db.admin("revoke select on public.user_preferences from authenticated")


def test_concurrent_first_saves_leave_one_row(db):
    errors = []

    def save(theme):
        try:
            db.run(OWNER_A, SET, ["en", theme])
        except psycopg.Error as error:
            errors.append(error)

    threads = [threading.Thread(target=save, args=[t]) for t in ["light", "dark", "system"] * 4]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert db.admin("select count(*) from public.user_preferences")[0][0] == 1


# ───────── o nome do dono, em qualquer idioma ─────────

@pytest.mark.parametrize("name", [
    "Owner", "OWNER", " owner ", "Ow ner", "Proprietário", "PROPRIETÁRIO", "proprietario",
    "Proprieta\u0301rio", "Ow\u200bner", "Own\u00ader", "\uff2f\uff57\uff4e\uff45\uff52", "Owner\u00a0",
])
def test_no_other_role_passes_for_the_owner_in_any_language(db, a, name):
    db.fails("23514", a["owner"], SAVE_ROLE, [a["tenant"], "impostor", name, ["customers.read"]])
    db.run(a["owner"], SAVE_ROLE, [a["tenant"], "leitor_x", "Leitor X", ["customers.read"]])
    db.fails("23514", a["owner"], SAVE_ROLE, [a["tenant"], "leitor_x", name, ["customers.read"]])
    assert db.admin("select count(*) from public.roles where tenant_id = %s and not is_owner and name = %s",
                    [a["tenant"], name])[0][0] == 0


def test_names_that_only_mention_the_owner_are_fine(db, a):
    for number, name in enumerate(["Owner assistant", "Co-owner", "Proprietário da loja", "Dono"]):
        db.run(a["owner"], SAVE_ROLE, [a["tenant"], f"ok_{number}", name, ["customers.read"]])


def test_the_owner_role_itself_keeps_its_name(db, a):
    assert db.admin("select name from public.roles where tenant_id = %s and is_owner", [a["tenant"]]) == [
        ("Proprietário",)]
