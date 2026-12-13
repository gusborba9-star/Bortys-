#!/usr/bin/env bash
# CÓPIA LÓGICA DO BANCO POSTGRES do projeto Supabase (NÃO é cópia integral do projeto: veja LEIAME_ESCOPO.md).
# Inclui: esquemas public e app (dados da Bortys); auth (contas, identidades, MFA, sessões, tokens); storage (apenas os metadados
# em SQL, não os arquivos); supabase_migrations (histórico); pg_cron (lista de agendamentos); papéis (nomes e atributos, sem
# senha) e permissões; extensões; e um manifesto de verificação gerado no MESMO snapshot das cópias.
# SOMENTE LEITURA no banco de origem. Rode no SEU computador. Segredos nunca vão em linha de comando, chat ou arquivo do repositório:
#   export PGHOST=<host do Session pooler>  PGPORT=5432  PGUSER=postgres.<ref>  PGDATABASE=postgres
#   export PGSSLMODE=require                       # a senha é pedida no terminal (sem eco) ou lida de PGPASSFILE (0600)
#   export BACKUP_AGE_RECIPIENT=age1...            # chave PÚBLICA (age-keygen); a chave privada fica fora desta máquina
#   ./backup_full.sh ~/bortys-backup-AAAAMMDD
# Tudo que sai do banco é cifrado ao ser gravado (age): nenhum arquivo em claro com hashes de senha chega ao disco.
set -euo pipefail
umask 077
OUT="${1:?informe a pasta de saída (nova ou vazia)}"; HERE="$(cd "$(dirname "$0")" && pwd)"
: "${PGHOST:?defina PGHOST}"; : "${PGUSER:?defina PGUSER}"; : "${BACKUP_AGE_RECIPIENT:?defina BACKUP_AGE_RECIPIENT (chave pública age1...)}"
export PGDATABASE="${PGDATABASE:-postgres}" PGPORT="${PGPORT:-5432}" PGSSLMODE="${PGSSLMODE:-require}"
unset PGPASSWORD PGSERVICE DATABASE_URL BACKUP_DB_URL   # nada de senha em variável de ambiente nem em URL
BIN="${PG_BIN:-}"; pgx() { if [ -n "$BIN" ]; then "$BIN/$1" "${@:2}"; else "$@"; fi; }
command -v age >/dev/null || { echo "ERRO: instale 'age' (https://age-encryption.org). Sem cifra o backup não é gravado."; exit 2; }
case "$BACKUP_AGE_RECIPIENT" in age1*) ;; *) echo "ERRO: BACKUP_AGE_RECIPIENT precisa ser uma chave pública age1..."; exit 2;; esac
mkdir -p "$OUT"; chmod 700 "$OUT"; [ -z "$(ls -A "$OUT")" ] || { echo "ERRO: a pasta de saída precisa estar vazia"; exit 2; }
WORK="$(mktemp -d)"; chmod 700 "$WORK"
cleanup() { [ -n "${SNAP_PID:-}" ] && kill "$SNAP_PID" 2>/dev/null || true; rm -rf "$WORK"; }
trap cleanup EXIT
touch "$OUT/INCOMPLETO"   # só some quando tudo terminar; se o script falhar, a pasta continua marcada e NÃO vale como backup
# senha: arquivo de senhas do libpq (0600), nunca argumento; se não houver, pergunta sem eco
if [ -z "${PGPASSFILE:-}" ] || [ ! -f "$PGPASSFILE" ]; then
  read -rsp "Senha do banco (não aparece e não vai para a lista de processos): " PW; echo
  esc="${PW//\\/\\\\}"; esc="${esc//:/\\:}"; printf '%s:%s:%s:%s:%s\n' "$PGHOST" "$PGPORT" '*' "$PGUSER" "$esc" > "$WORK/pgpass"
  chmod 600 "$WORK/pgpass"; export PGPASSFILE="$WORK/pgpass"; unset PW esc
fi
PSQL=(psql -X -w -v ON_ERROR_STOP=1)
# versão: pg_dump precisa ser >= servidor (senão recusa e a cópia seria parcial)
SRV="$(pgx "${PSQL[@]}" -Atc "show server_version_num")"; SRVMAJ=$((SRV/10000))
CLI="$(pgx pg_dump --version | sed -E 's/[^0-9]*([0-9]+).*/\1/')"
[ "$CLI" -ge "$SRVMAJ" ] || { echo "ERRO: pg_dump $CLI é mais antigo que o servidor $SRVMAJ. Use as ferramentas do PostgreSQL $SRVMAJ (PG_BIN=...)."; exit 2; }
pgx "${PSQL[@]}" -Atc "select version()" > "$WORK/versao.txt"; cat "$WORK/versao.txt"
# snapshot único: os dois pg_dump e a verificação enxergam exatamente o mesmo estado, mesmo com gente usando o sistema
coproc SNAP { pgx "${PSQL[@]}" -qAt; }
echo "begin isolation level repeatable read read only; select pg_export_snapshot();" >&"${SNAP[1]}"
read -r SNAPID <&"${SNAP[0]}"
[[ "$SNAPID" =~ ^[0-9A-F-]+$ ]] || { echo "ERRO: snapshot não obtido (use o Session pooler, porta 5432, não o Transaction pooler)"; exit 2; }
R="$BACKUP_AGE_RECIPIENT"
EXPECTED=(bortys_public_app.dump plataforma_auth_storage_ledger.dump cron_jobs.csv papeis.sql acl_plataforma.sql propriedade.sql extensoes.txt versao.txt verificacao_origem.txt)
VAZIO_SHA="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
die() { echo "ERRO: $*  (backup INCOMPLETO: a pasta continua marcada e não vale como cópia)" >&2; exit 1; }
# SÍNCRONO: o texto em claro passa por um FIFO para o sha256sum enquanto segue para a cifra; o script espera (wait) os dois
# lados e confere o resultado. Qualquer falha de comando, de cifra, de hash ou arquivo vazio aborta.
emit() {
  local n="$1"; shift; local fifo="$WORK/$n.fifo"; mkfifo "$fifo"
  sha256sum < "$fifo" | cut -d' ' -f1 > "$WORK/$n.sha" & local hp=$!
  if ! ( set -o pipefail; "$@" | tee "$fifo" | age -r "$R" -o "$OUT/$n.age" ); then wait "$hp" 2>/dev/null || true; die "falha ao gerar/cifrar '$n'"; fi
  wait "$hp" || die "hash de '$n' não foi gerado"
  rm -f "$fifo"
  grep -Eq '^[0-9a-f]{64}$' "$WORK/$n.sha" || die "hash inválido para '$n'"
  [ "$(cat "$WORK/$n.sha")" != "$VAZIO_SHA" ] || die "conteúdo vazio em '$n'"
  [ -s "$OUT/$n.age" ] && [ "$(head -c 21 "$OUT/$n.age")" = "age-encryption.org/v1" ] || die "arquivo cifrado inválido para '$n'"
}
# 1) dados da Bortys (mesmas opções de tools/backup.py: formato custom, só public e app, com permissões)
emit bortys_public_app.dump pgx pg_dump -Fc -n public -n app --no-owner --snapshot="$SNAPID"
# 2) plataforma: contas/MFA/sessões (auth), metadados do Storage, histórico de migrations. Esquema + dados.
emit plataforma_auth_storage_ledger.dump pgx pg_dump -Fc -n auth -n storage -n supabase_migrations --no-owner --no-privileges --snapshot="$SNAPID"
# 3) agendamentos do pg_cron (não vêm nos dumps de esquema)
emit cron_jobs.csv pgx "${PSQL[@]}" -Atc "\copy (select coalesce(jobname, '#' || jobid::text) as jobname, schedule, command, active, username, database from cron.job order by 1) to stdout csv header"
# 4) papéis (atributos e participação, SEM senha), permissões de plataforma e extensões, como SQL de reaplicação
emit papeis.sql pgx "${PSQL[@]}" -At -f "$HERE/papeis.sql"
emit acl_plataforma.sql pgx "${PSQL[@]}" -At -f "$HERE/acl_plataforma.sql"
emit propriedade.sql pgx "${PSQL[@]}" -At -f "$HERE/propriedade.sql"
emit extensoes.txt pgx "${PSQL[@]}" -Atc "select e.extname||' '||e.extversion||' schema='||n.nspname from pg_extension e join pg_namespace n on n.oid = e.extnamespace order by 1"
emit versao.txt cat "$WORK/versao.txt"
# 5) verificação de origem, dentro do MESMO snapshot das cópias: precisa ser idêntica à do banco restaurado
{ echo "begin isolation level repeatable read read only;"; echo "set transaction snapshot '$SNAPID';"; cat "$HERE/verify.sql"; echo "commit;"; } > "$WORK/verify_snap.sql"
emit verificacao_origem.txt pgx "${PSQL[@]}" -q -At -F '|' -f "$WORK/verify_snap.sql"
cp "$HERE/LEIAME_ESCOPO.md" "$OUT/LEIAME_ESCOPO.md"
# manifesto: uma linha por parte esperada (hash do conteúdo em claro), conferido contra a lista EXPECTED antes de cifrar
: > "$WORK/manifesto.txt"
for n in "${EXPECTED[@]}"; do
  [ -s "$OUT/$n.age" ] || die "arquivo esperado ausente: $n.age"
  [ -s "$WORK/$n.sha" ] || die "hash ausente: $n"
  printf '%s  %s\n' "$(cat "$WORK/$n.sha")" "$n" >> "$WORK/manifesto.txt"
done
[ "$(wc -l < "$WORK/manifesto.txt")" -eq "${#EXPECTED[@]}" ] || die "manifesto incompleto"
extra="$(cd "$OUT" && ls ./*.age | sed 's|^\./||; s|\.age$||' | sort | comm -13 <(printf '%s\n' "${EXPECTED[@]}" | sort) -)"
[ -z "$extra" ] || die "arquivo inesperado na pasta: $extra"
age -r "$R" -o "$OUT/manifesto_conteudo.txt.age" "$WORK/manifesto.txt" || die "cifra do manifesto falhou"
( cd "$OUT" && sha256sum ./*.age > SHA256SUMS && [ "$(wc -l < SHA256SUMS)" -eq $((${#EXPECTED[@]}+1)) ] && sha256sum -c --quiet SHA256SUMS ) || die "SHA256SUMS incompleto ou inválido"
rm -f "$OUT/INCOMPLETO"
echo "backup concluído e cifrado em $OUT (a chave privada NÃO está aqui)"; ls -l "$OUT"
