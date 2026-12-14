#!/usr/bin/env bash
# Teste de VOLUME da verificação: compara o método antigo (string_agg da tabela inteira) com o método em fluxo (SHA-256 por linha,
# memória constante), medindo duração e pico de memória do processo do servidor (VmHWM em /proc). Banco descartável próprio.
#   ./volume.sh [PG_BIN] [LINHAS_GRANDE=4000000] [LINHAS_MEDIA=1000000]
set -uo pipefail
PGBIN="${1:-/usr/lib/postgresql/16/bin}"; GRANDE="${2:-4000000}"; MEDIA="${3:-1000000}"
E="$(cd "$(dirname "$0")" && pwd)"; C="$(cd "$E/.." && pwd)"; W="${VOL_DIR:-/tmp/ensaio_volume}"; PORT=55603
as_pg() { if [ "$(id -u)" = 0 ]; then su postgres -c "$*"; else bash -c "$*"; fi; }
rm -rf "$W"; mkdir -p "$W"; chmod 777 "$W"
as_pg "$PGBIN/initdb --no-sync -D $W/d -U postgres -A trust -E UTF8 --locale=C.UTF-8" >/dev/null
as_pg "$PGBIN/pg_ctl -D $W/d -l $W/log -o '-p $PORT -k $W -c listen_addresses= -c fsync=off -c max_wal_size=8GB -c shared_buffers=512MB' -w start" >/dev/null
trap 'as_pg "$PGBIN/pg_ctl -D $W/d -m immediate stop" >/dev/null 2>&1' EXIT
P="$PGBIN/psql -X -q -h $W -p $PORT -U postgres -d postgres -v ON_ERROR_STOP=1"
mk() { $P -c "create table public.$1 (id bigserial primary key, uid uuid default gen_random_uuid(), nome text, texto text, dados jsonb, valor numeric(12,2), criado timestamptz);
 insert into public.$1 (nome, texto, dados, valor, criado) select 'cliente ' || n, repeat(md5(n::text), 8), jsonb_build_object('n', n, 'tags', array['a','b', (n % 7)::text]), (n % 100000) / 100.0, now() - (n % 3650) * interval '1 day' from generate_series(1, $2) n;"; }
$P -c "create schema supabase_migrations; create table supabase_migrations.schema_migrations (version text, name text)"
mk vol_media "$MEDIA"; mk vol_grande "$GRANDE"
$P -Atc "select 'tamanho vol_media=' || pg_size_pretty(pg_total_relation_size('public.vol_media')) || ' vol_grande=' || pg_size_pretty(pg_total_relation_size('public.vol_grande'))"
NOVO="select count(*)::text || ':' || encode(sha256(convert_to(count(*)::text || ',' || coalesce(sum(l0), 0)::text || ',' || coalesce(sum(l1), 0)::text || ',' || coalesce(sum(l2), 0)::text || ',' || coalesce(sum(l3), 0)::text, 'UTF8')), 'hex')
  from (select ('x' || encode(substring(d from 1 for 8), 'hex'))::bit(64)::bigint::numeric l0, ('x' || encode(substring(d from 9 for 8), 'hex'))::bit(64)::bigint::numeric l1, ('x' || encode(substring(d from 17 for 8), 'hex'))::bit(64)::bigint::numeric l2, ('x' || encode(substring(d from 25 for 8), 'hex'))::bit(64)::bigint::numeric l3
        from (select sha256(convert_to(t::text, 'UTF8')) d from public.%s t) r) z"
ANTIGO="select count(*), md5(coalesce(string_agg(t::text, E'\\\\n' order by t::text), '')) from public.%s t"
medir() { # rótulo, sql  -> imprime: rótulo | duração | pico de memória do servidor | resultado
  rm -f "$W/pid" "$W/fim" "$W/out"; local s0 s1 pid hwm
  { echo "\\o $W/pid"; echo "select pg_backend_pid();"; echo "\\o $W/out"; if [ "${2:0:1}" = "@" ]; then echo "\\i ${2:1}"; else echo "$2;"; fi; echo "\\o"; echo "\\! date +%s.%N > $W/fim"; echo "select pg_sleep(3);"; } > "$W/q.sql"
  s0=$(date +%s.%N); $P -A -t -f "$W/q.sql" > "$W/err" 2>&1 & local jp=$!
  while [ ! -s "$W/pid" ]; do sleep 0.05; done; pid=$(tr -d ' \n' < "$W/pid" | grep -o '[0-9]*' | head -1)
  local pico=0; while [ ! -s "$W/fim" ] && kill -0 $jp 2>/dev/null; do h=$(awk '/VmHWM/{print $2}' /proc/$pid/status 2>/dev/null || echo 0); [ "${h:-0}" -gt "$pico" ] && pico=$h; sleep 0.2; done
  h=$(awk '/VmHWM/{print $2}' /proc/$pid/status 2>/dev/null || echo 0); [ "${h:-0}" -gt "$pico" ] && pico=$h
  s1=$( [ -s "$W/fim" ] && cat "$W/fim" || date +%s.%N ); wait $jp 2>/dev/null
  local res; if grep -q "ERROR" "$W/err"; then res="ERRO: $(grep -m1 ERROR "$W/err" | cut -c1-110)"; else res="$(tr -d '\n' < "$W/out" | cut -c1-70)"; fi
  case "$1" in NOVO*|verify.sql*) case "$res" in ERRO*) NERR=$((NERR+1));; esac;; esac; LAST="$res"; printf '%-34s | %7.1f s | pico servidor %6d MB | %s\n' "$1" "$(echo "$s1 - $s0" | bc -l)" "$((pico/1024))" "$res"; }
NERR=0; FV=0
echo "linhas: vol_media=$MEDIA vol_grande=$GRANDE (~400 bytes por linha em texto)"
medir "ANTIGO  string_agg  $MEDIA linhas" "$(printf "$ANTIGO" vol_media)"
medir "ANTIGO  string_agg  $GRANDE linhas" "$(printf "$ANTIGO" vol_grande)"
medir "NOVO    em fluxo    $MEDIA linhas" "$(printf "$NOVO" vol_media)"
medir "NOVO    em fluxo    $GRANDE linhas" "$(printf "$NOVO" vol_grande)"; D0="$LAST"
medir "NOVO    repetição (determinismo)" "$(printf "$NOVO" vol_grande)"; D1="$LAST"
$P -c "update public.vol_grande set valor = valor + 0.01 where id = $((GRANDE/2))"
medir "NOVO    após alterar 1 célula" "$(printf "$NOVO" vol_grande)"; D2="$LAST"
$P -c "delete from public.vol_grande where id = 7"
medir "NOVO    após apagar 1 linha" "$(printf "$NOVO" vol_grande)"; D3="$LAST"
$P -c "insert into public.vol_grande (nome, texto, dados, valor, criado) values ('extra', 'x', '{}', 1, now())"
medir "NOVO    após incluir 1 linha" "$(printf "$NOVO" vol_grande)"; D4="$LAST"
medir "verify.sql COMPLETO (todas as tabelas)" "@$C/verify.sql"

ok() { if [ "$2" = "$3" ]; then echo "VOLUME OK    $1"; else echo "VOLUME FALHA $1 (esperado: $2, obtido: $3)"; FV=1; fi; }
ok "resumo repetido é idêntico (determinismo)" "$D0" "$D1"
ok "alterar 1 célula muda o resumo" 7 "$([ "$D2" != "$D1" ] && echo 1 || echo 0)"
ok "apagar 1 linha muda o resumo" 1 "$([ "$D3" != "$D2" ] && [ "$D3" != "$D1" ] && echo 1 || echo 0)"
ok "incluir 1 linha muda o resumo" 1 "$([ "$D4" != "$D3" ] && [ "$D4" != "$D1" ] && echo 1 || echo 0)"
ok "método novo e verify.sql completo terminam sem erro" 0 "$NERR"
[ "$FV" = 0 ]
