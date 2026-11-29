"""Execução da suíte num projeto Supabase **descartável**.

Apaga o modelo inteiro antes de cada teste. Só liga quando todas as travas conferem:

- BORTYS_REMOTE=1 e BORTYS_REMOTE_REF=<referência do projeto>;
- o usuário da conexão (pooler de sessão) termina com `.<referência>`;
- o banco tem a marca `bortys_disposable.marker` com a mesma referência, criada à mão;
- não existe nenhum usuário cadastrado em `auth.users`.

Demais variáveis: BORTYS_PGHOST, BORTYS_PGPORT, BORTYS_PGUSER, PGPASSWORD, PGSSLMODE.
Marca (rodar uma única vez, só no projeto de teste):

    create schema bortys_disposable;
    create table bortys_disposable.marker (project_ref text primary key);
    insert into bortys_disposable.marker values ('<referência>');
"""
import contextlib
import os
import threading

ENABLED = os.environ.get("BORTYS_REMOTE") == "1"
_local = threading.local()
_checked = set()


def check(db):
    """Recusa qualquer banco que não tenha sido declarado descartável."""
    if db.name in _checked:
        return
    ref = os.environ.get("BORTYS_REMOTE_REF", "")
    user = os.environ.get("BORTYS_PGUSER", "")
    if len(ref) < 10 or not user.endswith("." + ref):
        raise RuntimeError("remote tests refused: user does not belong to BORTYS_REMOTE_REF")
    with db.connect() as conn:
        if conn.execute("select to_regclass('bortys_disposable.marker')").fetchone()[0] is None \
                or conn.execute("select project_ref from bortys_disposable.marker").fetchall() != [(ref,)]:
            raise RuntimeError("remote tests refused: database is not marked as disposable")
        if conn.execute("select exists (select 1 from auth.users)").fetchone()[0]:
            raise RuntimeError("remote tests refused: project has registered users")
    _checked.add(db.name)


@contextlib.contextmanager
def reused(db):
    """Uma conexão por linha de execução; descartada se ficar em estado ruim."""
    conn = getattr(_local, "conn", None)
    if conn is None or conn.closed or conn.broken:
        conn = _local.conn = db.connect()
    try:
        yield conn
    finally:
        if conn.broken or conn.info.transaction_status != 0:
            conn.close()


def wipe(db, down_sql):
    check(db)
    with db.connect(autocommit=False) as conn:
        if conn.execute("select to_regnamespace('app')").fetchone()[0] is not None:
            conn.execute(down_sql)


def allow_test_roles(db):
    """No Supabase quem cria um papel não pode assumi-lo sem concessão explícita; o teste precisa."""
    db.admin("grant bortys_worker to current_user with set true")
