"""O papel de plataforma que o app consulta: só o da própria pessoa, e sem abrir porta nenhuma."""
import psycopg
import pytest

from conftest import OWNER_A, PLATFORM, SUPPORT, uid

MINE = "select public.my_platform_role()"


def test_each_person_learns_only_their_own_role(db, a):
    assert db.one(PLATFORM, MINE) == "owner"
    assert db.one(SUPPORT, MINE) == "support"
    assert db.one(OWNER_A, MINE) is None
    assert db.one(uid(987), MINE) is None


def test_inactive_staff_have_no_role(db):
    db.admin("update public.platform_staff set active = false where user_id = %s", [SUPPORT])
    try:
        assert db.one(SUPPORT, MINE) is None
        assert db.one(PLATFORM, MINE) == "owner"
    finally:
        db.admin("update public.platform_staff set active = true where user_id = %s", [SUPPORT])


def test_no_identity_and_anonymous_session_are_nobody(db):
    assert db.one(None, MINE) is None
    with db.session(PLATFORM) as conn:
        conn.execute("""select set_config('request.jwt.claims',
                        '{"sub": "%s", "is_anonymous": true}', true)""" % PLATFORM)
        assert conn.execute(MINE).fetchone()[0] is None


def test_the_public_role_cannot_call_it(db):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(None, MINE, role="anon")


def test_knowing_the_role_is_not_having_it_without_second_factor(db):
    assert db.one(PLATFORM, MINE, aal="aal1") == "owner"
    db.fails("42501", PLATFORM, "select * from public.platform_shared_tax_roots()", aal="aal1")
    assert db.run(PLATFORM, "select * from public.platform_shared_tax_roots()", aal="aal2") is not None
