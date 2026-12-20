"""Identidade e privilégio mínimo do trabalhador: `set local role bortys_worker` dentro de uma transação por consulta,
exatamente como `web/src/lib/worker-role.ts` faz. O papel é NOLOGIN: ninguém entra como ele, só assume."""
import pytest
import psycopg


def as_worker(db, *statements):
    """Executa como o código do trabalhador: begin, set local role, a consulta, commit; devolve o resultado da última."""
    with db.connect(autocommit=True) as conn:
        conn.execute("begin")
        try:
            conn.execute("set local role bortys_worker")
            out = None
            for sql, params in statements:
                out = conn.execute(sql, params).fetchall()
            conn.execute("commit")
            return out
        except Exception:
            conn.execute("rollback")
            raise


def test_the_worker_role_cannot_log_in_and_is_the_only_one_with_the_worker_functions(db):
    assert db.admin("select rolcanlogin, rolsuper, rolbypassrls from pg_roles where rolname = 'bortys_worker'") == [(False, False, False)]
    grantees = {r[0] for r in db.admin(
        "select grantee::regrole::text from information_schema.routine_privileges "
        "where routine_schema = 'public' and routine_name = 'worker_claim_emails' and grantee not in ('postgres')")}
    assert "bortys_worker" in grantees and not ({"anon", "authenticated", "PUBLIC", "public"} & grantees)


def test_a_worker_query_runs_as_the_worker_and_the_identity_does_not_outlive_the_transaction(db):
    assert as_worker(db, ("select current_user", None)) == [("bortys_worker",)]
    assert as_worker(db, ("select count(*) from public.worker_claim_emails(1, 120)", None)) == [(0,)]
    with db.connect() as conn:
        assert conn.execute("select current_user").fetchone()[0] != "bortys_worker"


def test_the_worker_has_no_access_to_tables_and_no_other_function(db):
    for sql in ("select count(*) from public.tenants", "select count(*) from public.customers", "select count(*) from public.outbound_messages",
                "select count(*) from app.rate_hits"):
        with pytest.raises(psycopg.Error) as err:
            as_worker(db, (sql, None))
        assert err.value.sqlstate == "42501", sql
    # o conjunto de funções que o papel executa é exatamente o das `worker_*`: nenhuma função de equipe, de cliente anônimo ou de plataforma
    allowed = {r[0] for r in db.admin(
        "select p.proname from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public', 'app') "
        "and has_function_privilege('bortys_worker', p.oid, 'execute') and p.prokind = 'f' and p.proowner <> 0 "
        "and p.oid > 16384")}
    assert allowed and all(name.startswith("worker_") for name in allowed), sorted(n for n in allowed if not n.startswith("worker_"))


def test_a_connection_user_that_is_not_a_member_cannot_assume_the_role_so_the_worker_fails_closed(db):
    """`set role` vale pelo usuário da SESSÃO: o teste entra como um login comum, que não é membro de `bortys_worker`."""
    db.admin("drop role if exists probe_not_worker")
    db.admin("create role probe_not_worker login")
    try:
        with db.connect(autocommit=True, user="probe_not_worker") as conn:
            conn.execute("begin")
            with pytest.raises(psycopg.Error) as err:
                conn.execute("set local role bortys_worker")
            assert err.value.sqlstate == "42501"
            conn.execute("rollback")
        db.admin("grant bortys_worker to probe_not_worker")
        with db.connect(autocommit=True, user="probe_not_worker") as conn:  # membro: assume o papel e só isso
            conn.execute("begin")
            conn.execute("set local role bortys_worker")
            assert conn.execute("select current_user").fetchone()[0] == "bortys_worker"
            conn.execute("rollback")
    finally:
        db.admin("drop role if exists probe_not_worker")
