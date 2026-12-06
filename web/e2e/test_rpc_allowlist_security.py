"""Negative authorization coverage for the 49 reviewed privileged RPC exceptions."""
import uuid

import psycopg
import pytest


import json
import uuid
from pathlib import Path

import psycopg
import pytest


ALLOWLIST_PATH = Path(__file__).resolve().parents[2] / "contracts" / "rpc-exposure-allowlist.json"
ALLOWLIST = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
RPCS = tuple(sorted({
    function
    for group in ALLOWLIST["groups"]
    for function in group["functions"]
}))


def test_unconsumed_privileged_rpcs_reject_cross_tenant_authenticated_user(backend, world):
    """A tenant-B owner cannot invoke privileged RPCs against tenant A."""
    tenant_a = world["accounts"]["a"]["id"]
    attacker = world["ids"]["dono-b"]

    metadata = backend.sql(
        """
        select p.proname, p.proargnames, p.pronargs,
               has_function_privilege('anon', p.oid, 'EXECUTE') as anon_exec,
               has_function_privilege('authenticated', p.oid, 'EXECUTE') as auth_exec
        from pg_proc p
        join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public' and p.proname = any(%s)
        order by p.proname
        """,
        [list(RPCS)],
    )
    assert len(metadata) == len(RPCS)
    assert all(not row[3] and row[4] for row in metadata), "RPC grants changed unexpectedly"

    for name, arg_names, arg_count, _, _ in metadata:
        args = ["NULL"] * arg_count
        for index, arg_name in enumerate(arg_names or []):
            if arg_name == "p_tenant":
                args[index] = f"'{tenant_a}'::uuid"
            elif arg_name == "p_link":
                args[index] = f"'{uuid.uuid4()}'::uuid"

        statement = f"select public.{name}({', '.join(args)})"
        with pytest.raises(psycopg.Error) as denied:
            backend.sql(statement, user=attacker, aal="aal2")
        assert denied.value.sqlstate in {"42501", "22023"}, (
            name, denied.value.sqlstate, str(denied.value)
        )


def test_reviewed_privileged_rpc_exceptions_are_never_anon_executable(backend):
    rows = backend.sql(
        """
        select p.proname, has_function_privilege('anon', p.oid, 'EXECUTE')
        from pg_proc p
        join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public' and p.proname = any(%s)
        """,
        [list(RPCS)],
    )
    assert len(rows) == len(RPCS)
    assert all(not executable for _, executable in rows)
