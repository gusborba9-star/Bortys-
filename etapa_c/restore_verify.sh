#!/usr/bin/env bash
# Restaura a cópia cifrada num banco DESCARTÁVEL e confere tudo que a cópia contém. SEGURO POR PADRÃO: só prossegue se o destino
# provar, de forma positiva, que é descartável. Nunca aponte para o projeto hospedado.
#   export PGHOST=localhost PGPORT=54322 PGUSER=postgres PGDATABASE=restaurado   # banco novo e vazio, LOCAL
#   export PGPASSFILE=~/.pgpass-restore (opcional; nunca senha em linha de comando)
#   export AGE_IDENTITY_FILE=~/chave-privada-age.txt
#   export RESTORE_SELO=$(uuidgen)             # segredo desta restauração (>= 16 caracteres)
#   psql -c "comment on database restaurado is 'bortys-descartavel:$RESTORE_SELO'"    # "selo": só o operador o coloca
#   export RESTORE_CONFIRMO="destruir:restaurado"                                       # confirmação explícita (ou digite ao ser pedido)
#   export RESTORE_MODE=banco_vazio            # PostgreSQL puro: a cópia cria auth/storage (padrão)
#           RESTORE_MODE=plataforma_existente  # Supabase local (supabase start): auth/storage já criados; só dados. Exige SUPERUSUÁRIO local.
#   export PAPEL_DIVERGENCIA_ACEITA=papel1,papel2   # (opcional, raro) aceita, com justificativa, divergência de papel PRÉ-EXISTENTE no destino; sem isto a divergência interrompe (saída 2)
#   ./restore_verify.sh ~/bortys-backup-AAAAMMDD  <caminho do repositório (para tools/backup.py)>
# Códigos de saída: 0 tudo aprovado | 1 dados REPROVADOS | 2 uso/pré-requisito | 3 destino NÃO comprovado descartável | 4 dados aprovados
# mas pg_cron não equivalente (recriação manual pendente). Aprova só se SHA256 e manifesto conferirem, a restauração rodar sem erro
# e a verificação (estrutura, propriedade, permissões, papéis, extensões e TODAS as linhas) for idêntica à da origem.
set -euo pipefail
umask 077
IN="${1:?pasta da cópia}"; REPO="${2:?repositório}"; HERE="$(cd "$(dirname "$0")" && pwd)"
: "${PGHOST:?defina PGHOST}"; : "${PGDATABASE:?defina PGDATABASE}"; : "${AGE_IDENTITY_FILE:?defina AGE_IDENTITY_FILE}"
export PGPORT="${PGPORT:-5432}" PGUSER="${PGUSER:-postgres}" PGOPTIONS="-c client_min_messages=warning"; unset PGPASSWORD PGSERVICE
MODE="${RESTORE_MODE:-banco_vazio}"; case "$MODE" in banco_vazio|plataforma_existente) ;; *) echo "RESTORE_MODE inválido"; exit 2;; esac
BIN="${PG_BIN:-}"; pgx() { if [ -n "$BIN" ]; then "$BIN/$1" "${@:2}"; else "$@"; fi; }
PSQL=(psql -X -w -v ON_ERROR_STOP=1)
recusa() { echo "RECUSADO (destino não comprovado descartável): $*" >&2; exit 3; }

# ---------- 1. VALIDAÇÃO POSITIVA DO DESTINO (nada é alterado aqui) ----------
case "$PGHOST$PGDATABASE" in *supabase.co*|*supabase.com*|*pooler*) recusa "o nome do destino é de projeto hospedado";; esac
RS="${RESTORE_SELO:-}"; [ "${#RS}" -ge 16 ] || recusa "defina RESTORE_SELO (>= 16 caracteres) e coloque o selo no banco (veja o cabeçalho)"
if [ "${PGHOST:0:1}" != "/" ]; then   # soquete Unix é local; nome ou IP precisa resolver SÓ para loopback
  ips="$(python3 -I -c 'import socket,sys; print(" ".join(sorted({a[4][0] for a in socket.getaddrinfo(sys.argv[1], None)})))' "$PGHOST" 2>/dev/null)" || recusa "não resolvi $PGHOST"
  for ip in $ips; do case "$ip" in 127.*|::1) ;; *) [ "${RESTORE_HOST_PERMITIDO:-}" = "$PGHOST" ] || recusa "$PGHOST resolve para $ip (não é loopback). Sandbox remoto exige RESTORE_HOST_PERMITIDO=$PGHOST, mantendo o selo e a confirmação";; esac; done
fi
ID="$(pgx "${PSQL[@]}" -At -F '|' -c "select current_database(), coalesce(inet_server_addr()::text,'soquete'), pg_is_in_recovery(), current_setting('server_version'),
  coalesce(shobj_description(d.oid, 'pg_database'), '') from pg_database d where d.datname = current_database()")" || recusa "não consegui consultar o destino"
IFS='|' read -r DB SADDR RECOV SVER SELO_BANCO <<< "$ID"
[ "$RECOV" = "f" ] || recusa "o destino é réplica (pg_is_in_recovery)"
[ "$SELO_BANCO" = "bortys-descartavel:$RESTORE_SELO" ] || recusa "o banco '$DB' não tem o selo 'bortys-descartavel:<RESTORE_SELO>' (comment on database)"
if [ "$MODE" = banco_vazio ]; then
  N="$(pgx "${PSQL[@]}" -Atc "select count(*) from pg_tables where schemaname in ('public','app','auth','storage','supabase_migrations')")"
  [ "$N" = 0 ] || recusa "o banco não está vazio ($N tabelas em public/app/auth/storage/supabase_migrations)"
fi
LINHAS="$(pgx "${PSQL[@]}" -Atc "select case when to_regclass('auth.users') is null then 0 else coalesce((xpath('/row/c/text()', query_to_xml('select count(*) c from auth.users', false, true, '')))[1]::text::int, 0) end")"
[ "$LINHAS" = 0 ] || recusa "auth.users tem $LINHAS contas: destino com dados reais"
if [ "$MODE" = plataforma_existente ]; then
  D="$(pgx "${PSQL[@]}" -Atc "select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind='r' and n.nspname in ('public','app')")"
  [ "$D" = 0 ] || recusa "public/app já têm tabelas ($D)"
fi
EU_SUPER="$(pgx "${PSQL[@]}" -Atc "select rolsuper from pg_roles where rolname = current_user")"
[ "$EU_SUPER" = t ] || { echo "ERRO: o papel $PGUSER precisa ser superusuário no banco DESCARTÁVEL (para reaplicar propriedade)"; exit 2; }
echo "DESTINO: banco=$DB host=${PGHOST} (servidor $SADDR, PostgreSQL $SVER) modo=$MODE selo=ok vazio=ok"
CONF="destruir:$DB"
if [ -n "${RESTORE_CONFIRMO:-}" ]; then [ "$RESTORE_CONFIRMO" = "$CONF" ] || recusa "RESTORE_CONFIRMO diferente de '$CONF'"
elif [ -t 0 ]; then read -rp "Digite exatamente '$CONF' para restaurar neste banco: " r; [ "$r" = "$CONF" ] || recusa "confirmação não conferiu"
else recusa "sem confirmação explícita (RESTORE_CONFIRMO=$CONF)"; fi

# ---------- 2. ARQUIVOS: cifrados, conteúdo e manifesto (antes de alterar o destino) ----------
[ -f "$IN/INCOMPLETO" ] && { echo "RECUSADO: backup marcado INCOMPLETO"; exit 2; }
( cd "$IN" && sha256sum -c --quiet SHA256SUMS ) || { echo "REPROVADO: arquivo cifrado alterado ou ausente"; exit 1; }
BASE="/dev/shm"; [ -w "$BASE" ] || BASE="${TMPDIR:-/tmp}"
WORK="$(mktemp -d -p "$BASE")"; chmod 700 "$WORK"
cleanup() { find "$WORK" -type f -exec shred -u {} + 2>/dev/null || true; rm -rf "$WORK"; }
trap cleanup EXIT
EXPECTED=(bortys_public_app.dump plataforma_auth_storage_ledger.dump cron_jobs.csv papeis.sql acl_plataforma.sql propriedade.sql extensoes.txt versao.txt verificacao_origem.txt)
for n in "${EXPECTED[@]}" manifesto_conteudo.txt; do [ -s "$IN/$n.age" ] || { echo "REPROVADO: falta $n.age"; exit 1; }; age -d -i "$AGE_IDENTITY_FILE" -o "$WORK/$n" "$IN/$n.age"; done
[ "$(wc -l < "$WORK/manifesto_conteudo.txt")" -eq "${#EXPECTED[@]}" ] || { echo "REPROVADO: manifesto incompleto"; exit 1; }
for n in "${EXPECTED[@]}"; do grep -q "  $n\$" "$WORK/manifesto_conteudo.txt" || { echo "REPROVADO: $n fora do manifesto"; exit 1; }; done
( cd "$WORK" && sha256sum -c --quiet manifesto_conteudo.txt ) || { echo "REPROVADO: conteúdo decifrado não confere com o manifesto"; exit 1; }

# ---------- 3. PREPARO ----------
# Papéis que JÁ EXISTEM no destino (plataforma) nunca são alterados: o papeis.sql só cria os ausentes. Antes de qualquer alteração,
# cada papel pré-existente é conferido atributo a atributo e por participação contra a origem; divergência interrompe (saída 2).
pgx "${PSQL[@]}" -q -At -F '|' -c "select r.rolname, concat_ws(':', r.rolsuper, r.rolinherit, r.rolcreaterole, r.rolcreatedb, r.rolcanlogin, r.rolreplication, r.rolbypassrls, r.rolconnlimit) || ':' || coalesce((select string_agg(pg_get_userbyid(m.roleid), ',' order by pg_get_userbyid(m.roleid)) from pg_auth_members m where m.member = r.oid), '') from pg_roles r where r.rolname !~ '^pg_' order by 1" > "$WORK/papeis_destino.txt"
python3 -I "$HERE/papeis_confere.py" pre "$WORK/verificacao_origem.txt" "$WORK/papeis_destino.txt" "$MODE" "${PAPEL_DIVERGENCIA_ACEITA:-}" || exit $?
pgx "${PSQL[@]}" -q -f "$WORK/papeis.sql" > /dev/null
pgx "${PSQL[@]}" -q -c "create schema if not exists extensions"
# extensões: as de usuário PRECISAM instalar e conferir; as geridas pela plataforma precisam existir no modo plataforma_existente
GERIDAS=" pg_cron supabase_vault pg_stat_statements plpgsql "
while read -r e v s; do
  [ -z "$e" ] && continue; sch="${s#schema=}"; case "$sch" in pg_*) sch=extensions;; esac
  if [[ "$GERIDAS" == *" $e "* ]]; then
    ha="$(pgx "${PSQL[@]}" -Atc "select count(*) from pg_extension where extname = '$e'")"
    if [ "$ha" = 0 ] && [ "$MODE" = plataforma_existente ]; then echo "ERRO: extensão gerida pela plataforma ausente no destino: $e"; exit 2; fi
    [ "$ha" = 0 ] && echo "aviso (esperado em PostgreSQL puro): extensão gerida pela plataforma ausente: $e"
    continue
  fi
  disp="$(pgx "${PSQL[@]}" -Atc "select count(*) from pg_available_extensions where name = '$e'")"
  [ "$disp" = 1 ] || { echo "ERRO: extensão necessária não existe neste destino: $e"; exit 2; }
  pgx "${PSQL[@]}" -q -c "create schema if not exists \"$sch\"" -c "create extension if not exists \"$e\" schema \"$sch\""
  got="$(pgx "${PSQL[@]}" -Atc "select extversion from pg_extension where extname = '$e'")"
  if [ "$got" != "$v" ]; then
    case ",${EXT_VERSAO_ACEITA:-}," in *",$e,"*) echo "aviso: $e versão $got no destino, $v na origem (aceito explicitamente)";; *) echo "ERRO: extensão $e na versão $got; a origem usa $v (para aceitar: EXT_VERSAO_ACEITA=$e)"; exit 2;; esac
  fi
done < "$WORK/extensoes.txt"
# ---------- 4. RESTAURAÇÃO ----------
if [ "$MODE" = banco_vazio ]; then
  pgx pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -d "$PGDATABASE" "$WORK/plataforma_auth_storage_ledger.dump"
else
  # O Supabase local só cria o schema supabase_migrations quando aplica migrations: num destino novo ele não existe. Constatado no
  # Supabase CLI real (pg_restore: schema "supabase_migrations" does not exist). Nesse caso a cópia restaura estrutura e dados dele;
  # se já existir, só os dados (como antes).
  EXCLUI='TABLE DATA auth schema_migrations|TABLE DATA storage migrations'
  if [ "$(pgx "${PSQL[@]}" -Atc "select to_regclass('supabase_migrations.schema_migrations') is null")" = t ]; then
    pgx "${PSQL[@]}" -q -c "create schema if not exists supabase_migrations"
    pgx pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -n supabase_migrations -d "$PGDATABASE" "$WORK/plataforma_auth_storage_ledger.dump"
    EXCLUI="$EXCLUI|supabase_migrations"
  fi
  pgx pg_restore -l "$WORK/plataforma_auth_storage_ledger.dump" | grep -v -E "$EXCLUI" > "$WORK/itens"
  pgx pg_restore --data-only --disable-triggers --no-owner --exit-on-error --single-transaction -L "$WORK/itens" -d "$PGDATABASE" "$WORK/plataforma_auth_storage_ledger.dump"
fi
pgx "${PSQL[@]}" -q -f "$WORK/acl_plataforma.sql" > /dev/null          # padrões de permissão da origem, antes de criar public/app
pgx "${PSQL[@]}" -q -f "$HERE/limpa_defaults.sql" > /dev/null          # public/app nascem só com as permissões da cópia (os defaults da origem voltam no fim)
( cd "$REPO" && PG_BIN="${PG_BIN:-/usr/lib/postgresql/16/bin}" python3 tools/backup.py restore "$WORK/bortys_public_app.dump" "$PGDATABASE" )
# --no-owner entregou tudo ao usuário que restaurou: reaplica o dono de origem (funções SECURITY DEFINER executam como o dono)
pgx "${PSQL[@]}" -q -f "$WORK/propriedade.sql" > /dev/null
pgx "${PSQL[@]}" -q -f "$WORK/acl_plataforma.sql" > /dev/null          # reafirma as permissões da plataforma depois da troca de donos
# ---------- 5. VERIFICAÇÃO ----------
pgx "${PSQL[@]}" -q -At -F '|' -f "$HERE/verify.sql" > "$WORK/verificacao_restaurado.txt"
RC=0
python3 -I "$HERE/papeis_confere.py" norm "$WORK/verificacao_origem.txt" "$WORK/verificacao_origem.txt" "$MODE" "${PAPEL_DIVERGENCIA_ACEITA:-}" > "$WORK/vo.n" || exit 1
python3 -I "$HERE/papeis_confere.py" norm "$WORK/verificacao_restaurado.txt" "$WORK/verificacao_origem.txt" "$MODE" "${PAPEL_DIVERGENCIA_ACEITA:-}" > "$WORK/vr.n" 2>/dev/null || exit 1
if diff -u "$WORK/vo.n" "$WORK/vr.n"; then
  echo "DADOS: APROVADO (verificação idêntica à da origem: $(wc -l < "$WORK/verificacao_origem.txt") linhas de conferência)"
else echo "DADOS: REPROVADO (divergências acima; cada linha é uma categoria ou tabela, só contagens e somas)"; RC=1; fi
# pg_cron: comparação job a job; nada é agendado automaticamente
if [ "$(pgx "${PSQL[@]}" -Atc "select to_regclass('cron.job') is not null")" = t ]; then
  pgx "${PSQL[@]}" -q -c "\copy (select coalesce(jobname, '#' || jobid::text) as jobname, schedule, command, active, username, database from cron.job order by 1) to '$WORK/cron_destino.csv' csv header"
else printf 'jobname,schedule,command,active,username,database\n' > "$WORK/cron_destino.csv"; echo "cron: o destino não tem pg_cron (todos os jobs aparecerão como AUSENTE)"; fi
CRC=0; python3 -I "$HERE/cron_compare.py" "$WORK/cron_jobs.csv" "$WORK/cron_destino.csv" || CRC=$?
[ "$CRC" = 0 ] && echo "CRON: EQUIVALENTE" || echo "CRON: NÃO EQUIVALENTE (recriar/ajustar manualmente os jobs listados; o comando completo está em cron_jobs.csv.age; nada foi agendado)"
[ "$RC" = 0 ] || exit 1
if [ "$CRC" != 0 ]; then [ "${ACEITAR_CRON_PENDENTE:-}" = sim ] && { echo "cron pendente ACEITO explicitamente (ACEITAR_CRON_PENDENTE=sim)"; exit 0; }; exit 4; fi
echo "RESULTADO FINAL: APROVADO"
