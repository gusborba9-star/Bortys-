"""Cópia de segurança e restauração: a cópia sai de um banco com dados, volta para um banco novo e o
resultado é igual no que importa (estrutura, dados, permissões, sequências) e funciona.

É a cópia lógica do que a Bortys tem (esquemas `public` e `app`). O esquema `auth` do Supabase, com as
contas, é do próprio Supabase: a cópia dele é a do plano; nada do modelo aponta para ele.
"""
import os
import pathlib
import shutil
import subprocess
import tempfile
import time

import psycopg
import pytest

import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))

import backup  # noqa: E402
from conftest import OWNER_A, OWNER_B, OWNER_ROLE, SUPABASE_DEFAULTS, Db, drop_database  # noqa: E402

FINGERPRINT = (pathlib.Path(__file__).parent / "structure_fingerprint.sql").read_text(encoding="utf-8")
VOLUME = 3000


def tool(name, *args, check=True, **kw):
    env = {**os.environ, "PGHOST": os.environ["BORTYS_PGHOST"], "PGPORT": os.environ["BORTYS_PGPORT"],
           "PGUSER": OWNER_ROLE}
    done = subprocess.run([str(backup.BIN / name), *args], env=env, capture_output=True, text=True, **kw)
    if check:
        assert done.returncode == 0, f"{name}: {done.stderr[-800:]}"
    return done


def structure(db):
    return db.admin(FINGERPRINT)


def tables(db):
    return [f"{s}.{t}" for s, t in db.admin(
        "select schemaname, tablename from pg_tables where schemaname in ('public', 'app') order by 1, 2")]


def contents(db):
    """Resumo de cada tabela: quantas linhas e a soma de controle do conteúdo, na ordem do texto."""
    out = {}
    for name in tables(db):
        out[name] = db.admin(f"select count(*), md5(coalesce(string_agg(t::text, E'\\n' order by t::text), '')) from {name} t")[0]
    return out


def sequences(db):
    return db.admin("""select schemaname || '.' || sequencename, last_value from pg_sequences
                       where schemaname in ('public', 'app') order by 1""")


def fresh(root, name, nothing_by_default=True):
    """Banco novo e vazio, como o Supabase entrega: esquema `public` e permissões padrão da plataforma, e as
    extensões que o modelo usa já instaladas."""
    drop_database(root, name)
    root.admin(f"create database {name} owner {OWNER_ROLE}")
    db = Db(name)
    with db.owner() as conn:
        conn.execute(SUPABASE_DEFAULTS)
        if nothing_by_default:
            conn.execute(backup.NOTHING_BY_DEFAULT)
    db.admin("create schema extensions")
    db.admin("create extension btree_gist schema extensions")
    return db


@pytest.fixture
def source(prepared):
    """Banco com dados dos dois cenários e um volume maior de clientes e eventos."""
    db, world = prepared
    a = world["A"]["tenant"]
    db.admin("""insert into public.customers (tenant_id, name)
                select %s, 'Cliente de volume ' || n from generate_series(1, %s) n""", [a, VOLUME])
    db.run(OWNER_A, "select public.set_my_preferences('en', 'dark')")
    db.admin("select app.run_outbox(500, 20)")
    return db, world


@pytest.fixture
def workdir():
    path = pathlib.Path(tempfile.mkdtemp(prefix="bortys-copia-"))
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def target():
    root = Db("postgres")
    names = []

    def make(**kw):
        name = f"bortys_restaurado_{len(names)}_{os.getpid()}"
        names.append(name)
        return fresh(root, name, **kw)

    yield make
    for name in names:
        drop_database(root, name)


def make_dump(db, workdir):
    path = workdir / "copia.dump"
    with_env(subprocess.run, backup.dump_args(db.name, path), capture_output=True, text=True, check=True)
    return path


def with_env(call, args, **kw):
    env = {**os.environ, "PGHOST": os.environ["BORTYS_PGHOST"], "PGPORT": os.environ["BORTYS_PGPORT"],
           "PGUSER": OWNER_ROLE}
    return call(args, env=env, **kw)


def restore(path, db, check=True):
    done = with_env(subprocess.run, [sys.executable, str(pathlib.Path(backup.__file__)), "restore", str(path), db.name],
                    capture_output=True, text=True)
    if check:
        assert done.returncode == 0, done.stderr[-800:]
    return done


def test_a_restored_copy_is_the_same_database(source, workdir, target):
    db, _ = source
    started = time.monotonic()
    path = make_dump(db, workdir)
    restored = target()
    restore(path, restored)
    assert time.monotonic() - started < 120
    q = "select n.nspname, coalesce(r.rolname,'PUBLIC'), a.privilege_type from pg_namespace n cross join lateral aclexplode(coalesce(n.nspacl, acldefault('n', n.nspowner))) a left join pg_roles r on r.oid=a.grantee where n.nspname in ('public','app') order by 1,2,3"
    assert restored.admin(q) == db.admin(q)
    assert structure(restored) == structure(db)
    assert contents(restored) == contents(db)
    assert sequences(restored) == sequences(db)
    assert contents(restored)["public.customers"][0] >= VOLUME


def test_the_restored_copy_works_as_the_original_did(source, workdir, target):
    db, world = source
    restored = target()
    restore(make_dump(db, workdir), restored)
    a, b = world["A"], world["B"]
    # cada empresa continua vendo só o que é seu
    mine = restored.run(OWNER_A, "select count(*) from public.customers")[0][0]
    assert mine >= VOLUME
    assert restored.run(OWNER_B, "select count(*) from public.customers where tenant_id = %s", [a["tenant"]])[0][0] == 0
    # a escolha de idioma voltou, e só para quem a fez
    assert restored.run(OWNER_A, "select locale, theme from public.my_preferences()") == [("en", "dark")]
    assert restored.run(OWNER_B, "select locale, theme from public.my_preferences()") == []
    # quem não deve alcançar continua sem alcançar
    for role, sql in [("anon", "select count(*) from public.customers"),
                      ("service_role", "select count(*) from public.customers"),
                      ("authenticated", "select count(*) from public.user_preferences")]:
        with pytest.raises(psycopg.Error) as err:
            with restored.session(None, role=role) as conn:
                conn.execute(sql)
        assert err.value.sqlstate == "42501", (role, sql)
    # escrita e fila continuam funcionando
    restored.run(OWNER_B, "select public.set_my_preferences('pt-BR', 'light')")
    restored.admin("""select app.emit_event(%s, 'copia.ocorreu', 'copia', gen_random_uuid(), '{}'::jsonb)""", [b["tenant"]])
    assert restored.admin("select app.run_outbox(100, 10)")[0][0]["done"] >= 1


def test_the_copy_is_a_photograph_of_its_moment(source, workdir, target):
    db, world = source
    path = make_dump(db, workdir)
    before = contents(db)
    db.admin("insert into public.customers (tenant_id, name) values (%s, 'Depois da cópia')", [world["A"]["tenant"]])
    restored = target()
    restore(path, restored)
    assert contents(restored) == before
    assert contents(restored) != contents(db)


def test_a_truncated_copy_restores_nothing(source, workdir, target):
    db, _ = source
    path = make_dump(db, workdir)
    data = path.read_bytes()
    path.write_bytes(data[: len(data) // 2])
    restored = target()
    # a lista de itens vem do começo da cópia; sem o final, a restauração falha ou não acha nada
    done = tool("pg_restore", "--no-owner", "--exit-on-error", "--single-transaction", "-d", restored.name, str(path),
                check=False)
    assert done.returncode != 0
    # tudo ou nada: o banco novo não fica com metade do modelo
    assert tables(restored) == []


def test_an_empty_or_foreign_file_restores_nothing(workdir, target):
    restored = target()
    for content in [b"", b"isto nao e uma copia", b"PGDMP"]:
        path = workdir / "estranho.dump"
        path.write_bytes(content)
        done = tool("pg_restore", "--no-owner", "--exit-on-error", "--single-transaction", "-d", restored.name,
                    str(path), check=False)
        assert done.returncode != 0
        assert tables(restored) == []


def test_restoring_over_a_database_that_has_the_model_changes_nothing(source, workdir, target):
    db, _ = source
    path = make_dump(db, workdir)
    restored = target()
    restore(path, restored)
    before = (contents(restored), structure(restored))
    assert restore(path, restored, check=False).returncode != 0
    assert (contents(restored), structure(restored)) == before


def test_the_copy_holds_what_the_model_owns_and_nothing_of_the_platform_accounts(source, workdir):
    db, _ = source
    db.admin("create schema if not exists auth; create table auth.accounts_probe (id int)")
    listing = tool("pg_restore", "--list", str(make_dump(db, workdir))).stdout
    assert "accounts_probe" not in listing
    assert "TABLE public customers" in listing and "TABLE app event_handlers" in listing
    assert " auth " not in listing and "SCHEMA auth" not in listing
    assert "ROW SECURITY" in listing or "POLICY" in listing


def test_restoring_into_a_database_that_grants_everything_by_default_is_caught_by_the_check(source, workdir, target):
    """Sem o passo de preparo, a restauração dá certo mas deixa acesso a mais: a conferência de estrutura reprova."""
    db, _ = source
    restored = target(nothing_by_default=False)
    restore(make_dump(db, workdir), restored)
    assert structure(restored) != structure(db)
    extra = restored.admin("""select count(*) from information_schema.routine_privileges
                              where routine_schema = 'public' and grantee = 'anon'""")[0][0]
    assert extra > 0


def test_a_restore_that_meets_a_conflict_is_all_or_nothing(source, workdir, target):
    """Se algo já existe no banco novo, a restauração para e não deixa meio banco para trás."""
    db, _ = source
    restored = target()
    restored.admin("create table public.customers (id int)")
    done = restore(make_dump(db, workdir), restored, check=False)
    assert done.returncode != 0
    assert tables(restored) == ["public.customers"]
    assert restored.admin("select count(*) from public.customers")[0][0] == 0
