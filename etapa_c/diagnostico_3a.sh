#!/usr/bin/env bash
# 3A: DIAGNÓSTICO SOMENTE LEITURA do Supabase hospedado (não é backup; não lê linhas de dados; não grava nada).
# A sessão é forçada a read-only no cliente E conferida no servidor antes de qualquer consulta; se não estiver, aborta.
#   export PGHOST=<Session pooler> PGPORT=5432 PGUSER=<papel de leitura> PGDATABASE=postgres PGSSLMODE=require
#   PGPASSFILE=<arquivo 0600>   (nunca PGPASSWORD, URL com senha nem argumento)
#   ./diagnostico_3a.sh > diagnostico_3a_AAAAMMDD.txt
# Saída 0 = diagnóstico completo e o papel consegue exportar tudo; 2 = erro de uso/ambiente; 3 = limitação que impede um pg_dump completo.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${PGHOST:?defina PGHOST}"; : "${PGUSER:?defina PGUSER}"
export PGDATABASE="${PGDATABASE:-postgres}" PGPORT="${PGPORT:-5432}" PGSSLMODE="${PGSSLMODE:-require}"
[ -z "${PGPASSWORD:-}" ] || { echo "ERRO: PGPASSWORD definido; use PGPASSFILE (0600)." >&2; exit 2; }
unset PGSERVICE DATABASE_URL
[ -n "${PGPASSFILE:-}" ] && [ -f "$PGPASSFILE" ] || { echo "ERRO: informe PGPASSFILE (arquivo 0600) com a senha do papel de leitura." >&2; exit 2; }
case "$(stat -c '%a' "$PGPASSFILE" 2>/dev/null || stat -f '%Lp' "$PGPASSFILE")" in 600|400) ;; *) echo "ERRO: PGPASSFILE precisa ter permissão 0600." >&2; exit 2;; esac
BIN="${PG_BIN:-}"; pgx() { if [ -n "$BIN" ]; then "$BIN/$1" "${@:2}"; else "$@"; fi; }
# o cliente força read-only e limite de tempo, qualquer que seja o PGOPTIONS do ambiente
export PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=60000 -c idle_in_transaction_session_timeout=60000 -c lock_timeout=5000"
PSQL=(pgx psql -X -w -At -F'|' -v ON_ERROR_STOP=1)
RO="$("${PSQL[@]}" -c "show transaction_read_only")"
[ "$RO" = "on" ] || { echo "ERRO: a sessão NÃO está somente leitura ($RO). Nada foi executado." >&2; exit 2; }
OUT="$(mktemp)"; trap 'rm -f "$OUT"' EXIT
"${PSQL[@]}" -f "$HERE/diagnostico_3a.sql" > "$OUT"
if grep -q '^leitura.supabase_migrations.schema_migrations|true' "$OUT"; then
  "${PSQL[@]}" -c "select 'migracoes.total', count(*) from supabase_migrations.schema_migrations" -c "select 'migracoes.ultima', max(version) from supabase_migrations.schema_migrations" >> "$OUT"
fi
cat "$OUT"
# veredito: o que impede (ou não) um pg_dump completo
get() { grep -m1 "^$1|" "$OUT" | cut -d'|' -f2-; }
rc=0
SRV="$(get servidor.versao_num)"; CLI="$(pgx pg_dump --version | sed -E 's/[^0-9]*([0-9]+).*/\1/')"
[ "$CLI" -ge $((SRV/10000)) ] || { echo "veredito|BLOQUEIO: pg_dump $CLI mais antigo que o servidor $((SRV/10000))"; rc=3; }
[ "$(get sessao.superuser)" = "true" ] && echo "veredito|AVISO: credencial é superusuária; use o papel de leitura mínimo (docs/CONTROLE_DE_IMPLANTACAO.md §8.10)"
for t in auth.users auth.identities storage.buckets storage.objects supabase_migrations.schema_migrations; do
  [ "$(get "leitura.$t")" = "true" ] || { echo "veredito|BLOQUEIO: sem SELECT em $t"; rc=3; }
done
[ "$(get escopo.tabelas_sem_leitura)" = "nenhuma" ] || { echo "veredito|BLOQUEIO: tabelas sem leitura: $(get escopo.tabelas_sem_leitura)"; rc=3; }
[ "$(get sessao.bypassrls)" = "true" ] || [ "$(get sessao.superuser)" = "true" ] || { echo "veredito|BLOQUEIO: sem BYPASSRLS o pg_dump falha em tabelas com RLS"; rc=3; }
[ "$rc" -ne 0 ] || echo "veredito|OK: o papel '$(get sessao.usuario)' consegue ler todo o escopo do backup lógico"
exit "$rc"
