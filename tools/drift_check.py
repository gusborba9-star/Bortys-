#!/usr/bin/env python3
"""Controle de divergência entre repositório e banco hospedado (somente leitura).

  ledger  <migrations_hospedadas.json> [--base REF]   migrations do repositório × histórico hospedado
  local   <saida.json>                                  aplica as migrations num PG descartável e grava a impressão digital
  compare <local.json> <hospedado.json>                 compara as duas impressões digitais (sai 1 se houver divergência)

A impressão digital do banco hospedado vem de `tools/drift/fingerprint.sql` executado só com SELECT
(MCP ou SQL Editor); o shell da sessão não alcança o Supabase. Nada aqui altera banco hospedado.
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "supabase" / "migrations"
FINGERPRINT = ROOT / "tools" / "drift" / "fingerprint.sql"


def repo_versions():
    out = {}
    for p in sorted(MIGRATIONS.glob("*.sql")):
        m = re.match(r"^(\d{14})_(.+)\.sql$", p.name)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def hosted_versions(path):
    data = json.loads(pathlib.Path(path).read_text())
    rows = data["migrations"] if isinstance(data, dict) else data
    return {r["version"]: r["name"] for r in rows}


def ledger(path):
    repo, host = repo_versions(), hosted_versions(path)
    pending = [v for v in repo if v not in host]
    extra = [v for v in host if v not in repo]
    renamed = [v for v in repo if v in host and repo[v] != host[v]]
    last_host = max(host) if host else None
    behind = [v for v in pending if last_host and v < last_host]
    print(f"repositório: {len(repo)} migrations | hospedado: {len(host)} | última hospedada: {last_host}")
    print("PENDENTES de aplicação (no repositório, não no hospedado):", pending or "nenhuma")
    print("EXTRAS no hospedado (sem arquivo no repositório):", extra or "nenhuma")
    print("NOME DIVERGENTE:", renamed or "nenhuma")
    if behind:
        print("ATENÇÃO: pendentes com versão menor que a última hospedada (aplicar fora de ordem):", behind)
    bad = bool(extra or renamed or behind)
    return 1 if bad else 0


def local(out):
    sys.path.insert(0, str(ROOT / "tests"))
    import conftest  # noqa: E402  (papéis e privilégios padrão do Supabase, iguais aos da suíte)
    import psycopg

    pg_bin = os.environ.get("PG_BIN", "/usr/lib/postgresql/17/bin")
    port = os.environ.get("PGTEST_PORT", "55433")
    with tempfile.TemporaryDirectory() as tmp:
        run_as = (lambda c: ["su", "postgres", "-c", c]) if os.getuid() == 0 else (lambda c: ["bash", "-c", c])
        if os.getuid() == 0:
            subprocess.run(["chown", "postgres", tmp], check=True)
        subprocess.run(run_as(f"{pg_bin}/initdb --no-sync -D {tmp}/data -U postgres -A trust -E UTF8 --locale=C.UTF-8"), check=True, capture_output=True)
        subprocess.run(run_as(f"{pg_bin}/pg_ctl -D {tmp}/data -l {tmp}/log -o '-p {port} -k {tmp} -c listen_addresses= -c fsync=off' -w start"), check=True, capture_output=True)
        try:
            def connect(user, db="postgres"):
                return psycopg.connect(host=tmp, port=port, user=user, dbname=db, autocommit=True)
            with connect("postgres") as c:
                c.execute(conftest.SUPABASE_ROLES)
                c.execute("create database bortys_drift owner bortys_dono")
            with connect("postgres", "bortys_drift") as c:
                c.execute(conftest.SUPABASE_DEFAULTS)
            with connect("bortys_dono", "bortys_drift") as c:
                c.execute("alter default privileges in schema public grant all on tables to anon, authenticated, service_role")
                for p in sorted(MIGRATIONS.glob("*.sql")):
                    c.execute(p.read_text(encoding="utf-8"))
                row = c.execute(FINGERPRINT.read_text(encoding="utf-8")).fetchone()
                defs = c.execute("select n.nspname || '.' || p.proname, pg_get_functiondef(p.oid) from pg_proc p join pg_namespace n on n.oid = p.pronamespace "
                                 "where n.nspname in ('public','app') and p.prokind in ('f','p') and not exists (select 1 from pg_depend d where d.objid = p.oid and d.deptype = 'e')").fetchall()
                pathlib.Path(out + ".defs.json").write_text(json.dumps(dict(defs), indent=1, sort_keys=True))
            pathlib.Path(out).write_text(json.dumps(row[0], indent=1, sort_keys=True))
            print("impressão digital local gravada em", out, {k: len(v) for k, v in row[0].items()})
        finally:
            subprocess.run(run_as(f"{pg_bin}/pg_ctl -D {tmp}/data -m immediate stop"), capture_output=True)
    return 0


def load_fingerprint(path):
    text = pathlib.Path(path).read_text()
    data = json.loads(text)
    if isinstance(data, dict) and isinstance(data.get("result"), str):  # envelope do MCP: texto com o JSON entre as marcas
        m = re.search(r"<untrusted-data-[^>]+>\s*(\[.*\])\s*</untrusted-data-", data["result"], re.S)
        if not m:
            raise SystemExit("envelope do MCP sem dados")
        data = json.loads(m.group(1))
    if isinstance(data, list):  # saída do MCP: [{"fingerprint": {...}}]
        data = data[0]["fingerprint"]
    elif "fingerprint" in data:
        data = data["fingerprint"]
    return data


def compare(a_path, b_path):
    a, b = load_fingerprint(a_path), load_fingerprint(b_path)
    bad = 0
    for cat in sorted(set(a) | set(b)):
        x, y = a.get(cat, {}), b.get(cat, {})
        missing = sorted(k for k in x if k not in y)      # esperado pelo repositório, ausente no hospedado
        extra = sorted(k for k in y if k not in x)        # existe só no hospedado
        changed = sorted(k for k in x if k in y and x[k] != y[k])
        print(f"[{cat}] repositório={len(x)} hospedado={len(y)} ausentes={len(missing)} extras={len(extra)} diferentes={len(changed)}")
        for label, items in (("AUSENTE no hospedado", missing), ("EXTRA no hospedado", extra), ("DIFERENTE", changed)):
            for k in items[:25]:
                print(f"    {label}: {k}")
            if len(items) > 25:
                print(f"    … e mais {len(items) - 25}")
        bad += len(missing) + len(extra) + len(changed)
    print("RESULTADO:", "sem divergência" if not bad else f"{bad} divergência(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "ledger" and len(sys.argv) == 3:
        sys.exit(ledger(sys.argv[2]))
    if cmd == "local" and len(sys.argv) == 3:
        sys.exit(local(sys.argv[2]))
    if cmd == "compare" and len(sys.argv) == 4:
        sys.exit(compare(sys.argv[2], sys.argv[3]))
    print(__doc__)
    sys.exit(2)
