#!/usr/bin/env python3
"""Cópia de segurança e restauração do que a Bortys possui (esquemas `public` e `app`).

É a receita ensaiada em `tests/test_backup_restore.py` e descrita em `docs/onda-2/07-copia-e-restauracao.md`.
Este arquivo só monta os comandos; quem os roda é o teste ou a pessoa que restaura. O esquema `auth`, com as contas,
é do Supabase e tem a cópia do plano dele.

    python3 tools/backup.py dump <banco> <arquivo>
    python3 tools/backup.py restore <arquivo> <banco-novo>

Usa as variáveis padrão do PostgreSQL (PGHOST, PGPORT, PGUSER, PGPASSWORD).
"""
import os
import pathlib
import subprocess
import sys
import tempfile

BIN = pathlib.Path(os.environ.get("PG_BIN", "/usr/lib/postgresql/16/bin"))
SCHEMAS = ["-n", "public", "-n", "app"]
DUMP_FLAGS = ["-Fc", *SCHEMAS]
# tudo ou nada; nada de dono da cópia; parar no primeiro erro
RESTORE_FLAGS = ["--no-owner", "--exit-on-error", "--single-transaction"]
# O esquema `public` já existe no banco novo, com as permissões da plataforma: a cópia não o recria.
SKIP_ITEM = " SCHEMA - public "
# O que a primeira migração faz antes de criar qualquer coisa: nada nasce concedido. A cópia só diz o que cada objeto
# tem; se o banco novo der tudo por padrão, a restauração deixaria objetos com acesso a mais. Este passo vem antes de
# restaurar, e a conferência de estrutura vem depois.
NOTHING_BY_DEFAULT = """
alter default privileges revoke execute on functions from public;
alter default privileges in schema public revoke all on tables from anon, authenticated, service_role;
alter default privileges in schema public revoke all on sequences from anon, authenticated, service_role;
alter default privileges in schema public revoke all on functions from anon, authenticated, service_role;
"""


def dump_args(database, path):
    return [str(BIN / "pg_dump"), *DUMP_FLAGS, "-d", database, "-f", str(path)]


def kept_items(listing):
    """A lista de itens da cópia, sem o que o banco novo já tem."""
    return [line for line in listing.splitlines() if SKIP_ITEM not in line]


def restore_args(database, path, items_file):
    return [str(BIN / "pg_restore"), *RESTORE_FLAGS, "-L", str(items_file), "-d", database, str(path)]


def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, **kw)


def restore(path, database):
    """Restaura `path` num banco novo e vazio, já preparado. Devolve o resultado do `pg_restore`."""
    path = pathlib.Path(path)
    listed = run([str(BIN / "pg_restore"), "--list", str(path)])
    if listed.returncode:
        return listed
    with tempfile.TemporaryDirectory() as folder:
        items = pathlib.Path(folder) / "itens"
        items.write_text(chr(10).join(kept_items(listed.stdout)) + chr(10), encoding="utf-8")
        return run(restore_args(database, path, items))


def main(argv):
    if len(argv) == 4 and argv[1] == "dump":
        done = run(dump_args(argv[2], argv[3]))
    elif len(argv) == 4 and argv[1] == "restore":
        done = restore(argv[2], argv[3])
    else:
        print(__doc__)
        return 2
    sys.stderr.write(done.stderr)
    return done.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv))
