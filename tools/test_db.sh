#!/usr/bin/env bash
# Sobe um PostgreSQL descartável, roda os testes e remove tudo.
set -euo pipefail
BIN="${PG_BIN:-/usr/lib/postgresql/16/bin}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$(mktemp -d)"
PORT="${PGTEST_PORT:-55432}"
as_pg() { if [ "$(id -u)" = 0 ]; then su postgres -c "$*"; else bash -c "$*"; fi; }
[ "$(id -u)" = 0 ] && chown postgres "$DIR"
cleanup() { as_pg "$BIN/pg_ctl -D $DIR/data -m immediate stop" >/dev/null 2>&1 || true; rm -rf "$DIR"; }
trap cleanup EXIT
as_pg "$BIN/initdb --no-sync -D $DIR/data -U postgres -A trust -E UTF8 --locale=C.UTF-8" >/dev/null
# o banco é descartável: sem gravação segura em disco, os testes rodam bem mais rápido
as_pg "$BIN/pg_ctl -D $DIR/data -l $DIR/log -o '-p $PORT -k $DIR -c listen_addresses= -c max_connections=100 -c fsync=off -c synchronous_commit=off -c full_page_writes=off' -w start" >/dev/null
BORTYS_PGHOST="$DIR" BORTYS_PGPORT="$PORT" python3 -m pytest ${BORTYS_TARGETS:-"$ROOT/tests"} -q -p no:cacheprovider "$@"
