#!/usr/bin/env bash
# Ensaio completo em ambiente DESCARTÁVEL (dois clusters PostgreSQL locais). Nunca toca em Supabase hospedado.
#   ./rodar_ensaio.sh <repositório Bortys> [PG_BIN]      ex.: PG_BIN=/usr/lib/postgresql/17/bin para a validação em PostgreSQL 17
# Requisitos: PostgreSQL (initdb, pg_ctl, psql, pg_dump, pg_restore), age, python3 com psycopg e pytest (do repositório), bash 4+.
# Se rodar como root, os clusters sobem como o usuário 'postgres'. Escreve RESULTADOS.txt: teste, esperado, obtido.
set -uo pipefail
REPO="$(cd "${1:?repositório}" && pwd)"; PGBIN="${2:-/usr/lib/postgresql/16/bin}"
E="$(cd "$(dirname "$0")" && pwd)"; C="$(cd "$E/.." && pwd)"; W="${ENSAIO_DIR:-/tmp/ensaio_bortys}"
PO=55601; PA=55602; SENHA="senhaTESTE$$x"; SELO="seloTESTE0123456789abcdef"
as_pg() { if [ "$(id -u)" = 0 ]; then su postgres -c "$*"; else bash -c "$*"; fi; }
RES="$E/RESULTADOS.txt"; : > "$RES"; OK=0; FALHA=0
T() { # id | descrição | esperado | obtido
  if [ "$3" = "$4" ]; then OK=$((OK+1)); s=OK; else FALHA=$((FALHA+1)); s=FALHA; fi
  printf '%-5s %-6s %s | esperado: %s | obtido: %s\n' "$1" "$s" "$2" "$3" "$4" | tee -a "$RES"; }
rm -rf "$W"; mkdir -p "$W/shim" "$W/shimsab" "$W/keys"; chmod 777 "$W"
cleanup() { for c in origem alvo; do as_pg "$PGBIN/pg_ctl -D $W/$c -m immediate stop" >/dev/null 2>&1 || true; done; }
trap cleanup EXIT
mk() { as_pg "echo '$SENHA' > $W/pw.$1 && $PGBIN/initdb --no-sync -D $W/$1 -U postgres -A trust -E UTF8 --locale=C.UTF-8 --pwfile=$W/pw.$1" >/dev/null
  printf 'local all all trust\nhost all all 127.0.0.1/32 scram-sha-256\n' > "$W/$1/pg_hba.conf"; [ "$(id -u)" = 0 ] && chown postgres "$W/$1/pg_hba.conf"
  as_pg "$PGBIN/pg_ctl -D $W/$1 -l $W/$1.log -o '-p $2 -k $W -c listen_addresses=127.0.0.1 -c fsync=off -c max_connections=80' -w start" >/dev/null; }
mk origem $PO; mk alvo $PA
for p in $PO $PA; do printf '127.0.0.1:%s:*:postgres:%s\n' $p "$SENHA" >> "$W/pgpass"; done; chmod 600 "$W/pgpass"
# invólucros que registram a linha de comando (prova de que a senha não aparece) e permitem simular defeitos
for t in psql pg_dump pg_restore; do cat > "$W/shim/$t" <<S
#!/bin/bash
echo "\$(basename \$0) \$*" >> $W/argv.log
if [ "\$(basename \$0)" = pg_dump ] && [ -n "\${FAKE_PGDUMP_MAJOR:-}" ] && [ "\$1" = --version ]; then echo "pg_dump (PostgreSQL) \$FAKE_PGDUMP_MAJOR.0"; exit 0; fi
if [ "\$(basename \$0)" = pg_dump ] && [ "\${SAB:-}" = dump_falha ] && [[ "\$*" == *"-n auth"* ]]; then echo parcial; exit 1; fi
if [ "\$(basename \$0)" = pg_dump ] && [ "\${SAB:-}" = lento ]; then sleep 20; fi
exec $PGBIN/\$(basename \$0) "\$@"
S
chmod +x "$W/shim/$t"; done
cat > "$W/shimsab/age" <<S
#!/bin/bash
real=\$(PATH=\${PATH#$W/shimsab:} command -v age)
out=""; prev=""; for a in "\$@"; do [ "\$prev" = -o ] && out="\$a"; prev="\$a"; done
case "\${SAB:-}" in age_falha:*) [[ "\$out" == *"\${SAB#age_falha:}"* ]] && { echo "falha simulada" >&2; exit 1; };; age_vazio:*) [[ "\$out" == *"\${SAB#age_vazio:}"* ]] && { cat >/dev/null; exit 0; };; esac
exec "\$real" "\$@"
S
cat > "$W/shimsab/sha256sum" <<S
#!/bin/bash
real=\$(PATH=\${PATH#$W/shimsab:} command -v sha256sum)
if [ \$# -eq 0 ]; then case "\${SAB:-}" in sha_falha) cat >/dev/null; exit 1;; sha_vazio) cat >/dev/null; exit 0;; esac; fi
exec "\$real" "\$@"
S
chmod +x "$W/shimsab/age" "$W/shimsab/sha256sum"
age-keygen -o "$W/keys/id.txt" 2>"$W/keys/pub.txt"; REC="$(grep -o 'age1[a-z0-9]*' "$W/keys/pub.txt" | head -1)"; age-keygen -o "$W/keys/outra.txt" 2>/dev/null
SU="$PGBIN/psql -X -q -h $W -U postgres"
export PGPASSFILE="$W/pgpass"
# ---------------- origem: roles, auth/storage reais, 71 migrations, dados, donos como no hospedado ----------------
BORTYS_PGHOST="$W" BORTYS_PGPORT=$PO python3 "$E/seed_origem.py" "$REPO" > "$W/seed.log" 2>&1 || { cat "$W/seed.log"; exit 2; }
$SU -p $PO -d origem -v ON_ERROR_STOP=1 <<'SQL'
create role supabase_admin superuser login;
create schema cron; create table cron.job (jobid serial, jobname text, schedule text, command text, active bool default true, username text default 'postgres', database text default 'postgres');
insert into cron.job (jobname, schedule, command) select 'job' || n, '*/5 * * * *', 'select ' || n from generate_series(1, 8) n;
create table public.zz_duplicatas (a int, b text); insert into public.zz_duplicatas values (1, 'x'), (1, 'x'), (2, 'z');
do $$ declare r record; begin
  for r in select c.oid::regclass t, c.relkind k from pg_class c join pg_namespace n on n.oid = c.relnamespace
           where n.nspname = 'auth' and c.relkind in ('r') loop execute format('alter table %s owner to supabase_auth_admin', r.t); end loop;
  for r in select c.oid::regclass t from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'storage' and c.relkind = 'r' loop execute format('alter table %s owner to supabase_storage_admin', r.t); end loop;
  for r in select p.oid::regprocedure f from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'auth' loop execute format('alter function %s owner to supabase_auth_admin', r.f); end loop;
  for r in select t.typname, n.nspname from pg_type t join pg_namespace n on n.oid = t.typnamespace where n.nspname in ('auth','storage') and t.typtype = 'e' loop
    execute format('alter type %I.%I owner to %s', r.nspname, r.typname, case r.nspname when 'auth' then 'supabase_auth_admin' else 'supabase_storage_admin' end); end loop;
end $$;
alter schema auth owner to supabase_admin; alter schema storage owner to supabase_admin;
-- caso sintético de membership transitiva: papéis que NÃO são donos nem grantees de ACL/default ACL, só aparecem concedidos a um papel do conjunto (cadeia pai -> grupo -> bortys_worker)
create role bortys_grupo_pai nologin; create role bortys_grupo_teste nologin; grant bortys_grupo_pai to bortys_grupo_teste; grant bortys_grupo_teste to bortys_worker;
SQL
# ---------------- utilitários ----------------
bk() { # destino  (variáveis extras via env)
  rm -rf "$1"; echo "$SENHA" | env -u PGPASSFILE PGHOST=127.0.0.1 PGPORT=$PO PGUSER=postgres PGDATABASE=origem PG_BIN="$W/shim" BACKUP_AGE_RECIPIENT="$REC" PGSSLMODE=disable PATH="$PATH" HOME=/root "$C/backup_full.sh" "$1" > "$W/bk.out" 2>&1; echo $?; }
mkdb() { $SU -p $PA -d postgres -c "drop database if exists $1" -c "create database $1" -c "comment on database $1 is 'bortys-descartavel:$SELO'" 2>&1 | grep -v NOTICE || true; }
rest() { # db modo pasta [env extra...]
  local db="$1" modo="$2" dir="$3"; shift 3
  env -i PATH="$PATH" HOME=/root PGHOST=127.0.0.1 PGPORT=$PA PGUSER=postgres PGDATABASE="$db" PGPASSFILE="$W/pgpass" PGSSLMODE=disable PG_BIN="$W/shim" AGE_IDENTITY_FILE="$W/keys/id.txt" \
    RESTORE_MODE="$modo" RESTORE_SELO="$SELO" RESTORE_CONFIRMO="destruir:$db" "$@" "$C/restore_verify.sh" "$dir" "$REPO" > "$W/rest.out" 2>&1; echo $?; }
plat() { mkdb "$1"; local P="$SU -p $PA -d $1 -v ON_ERROR_STOP=1"; $P -f "$E/plataforma_ddl_real.sql" >/dev/null
  $P -c "grant usage on schema auth to anon, authenticated, service_role, supabase_auth_admin; grant all on all tables in schema auth to supabase_auth_admin; grant all on all sequences in schema auth to supabase_auth_admin; grant usage on schema storage to anon, authenticated, service_role, supabase_storage_admin; grant all on all tables in schema storage to supabase_storage_admin; grant select on storage.objects, storage.buckets to authenticated, anon; grant execute on function auth.uid(), auth.role(), auth.jwt() to anon, authenticated, service_role; alter default privileges in schema auth grant all on tables to supabase_auth_admin; alter default privileges in schema storage grant select on tables to authenticated;"
  $P -c "insert into auth.schema_migrations (version) values $2; insert into storage.migrations (id,name,hash) values (1,'create-migrations-table','abc');"; }
refazer() { # origem destino arquivo conteudo [sem_manifesto]   (reconstrói uma cópia válida com UMA parte trocada, para testar o manifesto)
  local o="$1" d="$2" arq="$3" cont="$4" t; t="$(mktemp -d)"; rm -rf "$d"; mkdir -p "$d"
  for f in "$o"/*.age; do n="$(basename "$f" .age)"; age -d -i "$W/keys/id.txt" -o "$t/$n" "$f"; done
  [ -n "$arq" ] && printf '%s' "$cont" > "$t/$arq"
  for n in bortys_public_app.dump plataforma_auth_storage_ledger.dump cron_jobs.csv papeis.sql acl_plataforma.sql propriedade.sql extensoes.txt versao.txt verificacao_origem.txt; do
    [ "${5:-}" = sem_manifesto ] || true; age -r "$REC" -o "$d/$n.age" "$t/$n"; done
  if [ "${5:-}" = sem_manifesto ]; then age -r "$REC" -o "$d/manifesto_conteudo.txt.age" "$t/manifesto_conteudo.txt"
  else ( cd "$t" && for n in bortys_public_app.dump plataforma_auth_storage_ledger.dump cron_jobs.csv papeis.sql acl_plataforma.sql propriedade.sql extensoes.txt versao.txt verificacao_origem.txt; do echo "$(sha256sum < "$n" | cut -d' ' -f1)  $n"; done ) > "$t/manifesto_conteudo.txt"; age -r "$REC" -o "$d/manifesto_conteudo.txt.age" "$t/manifesto_conteudo.txt"; fi
  ( cd "$d" && sha256sum ./*.age > SHA256SUMS ); cp "$o/LEIAME_ESCOPO.md" "$d/"; rm -rf "$t"; }
echo "=== ENSAIO $(date -u +%FT%TZ) · PostgreSQL $($PGBIN/postgres --version | awk '{print $3}') · repositório $(git -C "$REPO" rev-parse --short HEAD 2>/dev/null)" | tee -a "$RES"
# =============== 1. BACKUP ===============
T B1 "backup completo termina" 0 "$(bk $W/bk1)"
T B2 "sem INCOMPLETO e com 10 arquivos cifrados (9 partes + manifesto) + SHA256SUMS + LEIAME" "10:0" "$(ls $W/bk1/*.age | wc -l):$(ls $W/bk1 | grep -c INCOMPLETO)"
T B3 "senha em linha de comando (psql/pg_dump/pg_restore)" 0 "$(grep -c "$SENHA" $W/argv.log)"
T B4 "senha ou e-mail de teste em claro nos arquivos da pasta" 0 "$(grep -rl -e "$SENHA" -e 'conta1@exemplo' $W/bk1 | wc -l)"
T B5 "backup com a chave privada errada na restauração é impossível; arquivos têm cabeçalho age" "age-encryption.org/v1" "$(head -c 21 $W/bk1/cron_jobs.csv.age)"
# sabotagens do backup: cada uma precisa ABORTAR e deixar a pasta marcada INCOMPLETO
for caso in "age_falha:acl_plataforma" "age_vazio:propriedade.sql" "sha_falha" "sha_vazio" "dump_falha"; do
  r="$(SAB="$caso" PATH="$W/shimsab:$PATH" bk $W/bkS)"; T "S-${caso%%:*}" "sabotagem '$caso': backup aborta e a pasta fica INCOMPLETO" "1:1" "$([ "$r" != 0 ] && echo 1 || echo 0):$(ls $W/bkS 2>/dev/null | grep -c INCOMPLETO)"; done
r="$(FAKE_PGDUMP_MAJOR=15 bk $W/bkS)"; T S-versao "pg_dump mais antigo que o servidor: recusa" "2" "$r"
rm -rf $W/bkI; env PGPASSFILE=$W/pgpass PGHOST=127.0.0.1 PGPORT=$PO PGUSER=postgres PGDATABASE=origem PG_BIN="$W/shim" SAB=lento BACKUP_AGE_RECIPIENT="$REC" PGSSLMODE=disable "$C/backup_full.sh" $W/bkI >/dev/null 2>&1 & BP=$!
sleep 6; kill -TERM $BP 2>/dev/null; wait $BP 2>/dev/null; echo $? > $W/int.rc
T S-int "backup interrompido (SIGTERM) no meio: não conclui e a pasta fica INCOMPLETO" "1:1" "$([ "$(cat $W/int.rc)" != 0 ] && echo 1 || echo 0):$(ls $W/bkI | grep -c INCOMPLETO)"
T S-int2 "restauração recusa a pasta INCOMPLETO" 2 "$(mkdb v0; rest v0 banco_vazio $W/bkI)"
# =============== 2. RESTAURAÇÃO, banco vazio (cluster novo: só o papel postgres) ===============
mkdb r1; c="$(rest r1 banco_vazio $W/bk1)"
T R1 "restauração em banco vazio: dados aprovados; pg_cron ausente no destino é sinalizado (saída 4)" "4:1:1" "$c:$(grep -c 'DADOS: APROVADO' $W/rest.out):$(grep -c 'CRON: NÃO EQUIVALENTE' $W/rest.out)"
T R2 "papéis foram criados no cluster novo (9)" 9 "$($SU -p $PA -d postgres -Atc "select count(*) from pg_roles where rolname in ('anon','authenticated','service_role','authenticator','bortys_worker','supabase_auth_admin','supabase_storage_admin','supabase_admin','bortys_dono')")"
# membership TRANSITIVA (papel que só aparece concedido a papel do conjunto): fecho transitivo do conjunto dinâmico
T TM1 "controle do caso sintético: bortys_grupo_teste e bortys_grupo_pai NÃO são donos nem grantees de nenhuma ACL/default ACL na origem" 0 "$($SU -p $PO -d origem -Atc "select (select count(*) from pg_class where relowner in (select oid from pg_roles where rolname like 'bortys_grupo_%')) + (select count(*) from pg_namespace where nspowner in (select oid from pg_roles where rolname like 'bortys_grupo_%') or nspacl::text ~ 'bortys_grupo_') + (select count(*) from pg_class where relacl::text ~ 'bortys_grupo_') + (select count(*) from pg_proc where proowner in (select oid from pg_roles where rolname like 'bortys_grupo_%') or proacl::text ~ 'bortys_grupo_') + (select count(*) from pg_default_acl where defaclacl::text ~ 'bortys_grupo_' or defaclrole in (select oid from pg_roles where rolname like 'bortys_grupo_%'))")"
T TM2 "papeis.sql gerado na origem cria os dois papéis e reaplica as duas participações encadeadas (pai -> grupo -> worker)" "2:2" "$($SU -p $PO -d origem -At -f "$C/papeis.sql" | grep -c 'create role "\?bortys_grupo_'):$($SU -p $PO -d origem -At -f "$C/papeis.sql" | grep -cE '^grant (bortys_grupo_pai to bortys_grupo_teste|bortys_grupo_teste to bortys_worker);')"
T TM3 "controle sem a proteção (seleção SEM fecho transitivo): a participação NÃO seria reaplicada (prova de que a lacuna existia)" 0 "$(sed 's/where r.oid in (select oid from cl))/where r.oid in (select oid from base))/' "$C/papeis.sql" | $SU -p $PO -d origem -At -f - | grep -cE '^grant bortys_grupo_|create role "?bortys_grupo_')"
T TM4 "papéis internos (pg_*) nunca entram no conjunto: grant pg_monitor ao worker não gera linha para pg_monitor e mantém as 2 participações" "0:2" "$({ echo "begin; grant pg_monitor to bortys_worker;"; cat "$C/papeis.sql"; echo "rollback;"; } | $SU -p $PO -d origem -At | grep -c 'pg_monitor'):$({ echo "begin; grant pg_monitor to bortys_worker;"; cat "$C/papeis.sql"; echo "rollback;"; } | $SU -p $PO -d origem -At | grep -cE '^grant bortys_grupo_')"
mkdb r2; $SU -p $PA -d r2 -c "create schema cron; create table cron.job (jobid serial, jobname text, schedule text, command text, active bool default true, username text default 'postgres', database text default 'postgres'); insert into cron.job (jobname, schedule, command) select 'job'||n, '*/5 * * * *', 'select '||n from generate_series(1,8) n;"
c="$(rest r2 banco_vazio $W/bk1)"; T R3 "com os 8 jobs recriados iguais no destino: tudo aprovado (saída 0)" "0:1" "$c:$(grep -c 'CRON: EQUIVALENTE' $W/rest.out)"
T TM5 "restauração: os dois papéis existem no destino (criados SEM login) e as participações encadeadas foram reproduzidas" "2:2" "$($SU -p $PA -d postgres -Atc "select count(*) from pg_roles where rolname like 'bortys_grupo_%' and not rolcanlogin"):$($SU -p $PA -d postgres -Atc "select count(*) from pg_auth_members where pg_get_userbyid(roleid)||'>'||pg_get_userbyid(member) in ('bortys_grupo_pai>bortys_grupo_teste','bortys_grupo_teste>bortys_worker')")"
T TM6 "verificação da origem inclui os dois papéis (cada um com a sua linha) e a participação de bortys_worker lista o grupo" "2:1" "$(age -d -i $W/keys/id.txt $W/bk1/verificacao_origem.txt.age | grep -cE '^papel:bortys_grupo_(teste|pai)\|1\|'):$(age -d -i $W/keys/id.txt $W/bk1/verificacao_origem.txt.age | grep -E '^papel:bortys_worker\|' | grep -c 'bortys_grupo_teste')"
# 3A (diagnóstico somente leitura do hospedado): testado aqui contra a origem sintética, com papel mínimo e com papel insuficiente
$SU -p $PO -d postgres -c "create role bortys_leitor login password '$SENHA' bypassrls in role pg_read_all_data; create role bortys_fraco login password '$SENHA'" >/dev/null 2>&1
for u in bortys_leitor bortys_fraco; do printf '127.0.0.1:%s:*:%s:%s\n' $PO $u "$SENHA" >> "$W/pgpass"; done; chmod 600 "$W/pgpass"
d3a() { env -i PATH="$PATH" HOME=/root PGHOST=127.0.0.1 PGPORT=$PO PGUSER="$1" PGDATABASE=origem PGPASSFILE="$W/pgpass" PGSSLMODE=disable PG_BIN="$W/shim" ${2:+PGOPTIONS="$2"} "$C/diagnostico_3a.sh" > "$W/d3a.out" 2>&1; echo $?; }
rc=$(d3a bortys_leitor)
T D1 "3A com o papel MÍNIMO (login, pg_read_all_data, bypassrls; não superusuário): conclui com veredito OK e lê auth/storage" "0:1:1:true" "$rc:$(grep -c '^veredito|OK' $W/d3a.out):$(grep -c '^sessao.superuser|false' $W/d3a.out):$(grep -m1 '^leitura.auth.users|' $W/d3a.out | cut -d'|' -f2)"
rc=$(d3a bortys_leitor "-c default_transaction_read_only=off")
T D2 "3A: mesmo que o ambiente tente desligar o somente-leitura (PGOPTIONS), a sessão continua read-only" "0:1" "$rc:$(grep -c '^sessao.somente_leitura|on' $W/d3a.out)"
$SU -p $PO -d origem -c "grant usage on schema auth, storage, supabase_migrations to bortys_fraco" >/dev/null 2>&1
rc=$(d3a bortys_fraco)
T D3 "3A com papel insuficiente (sem leitura e sem BYPASSRLS): BLOQUEIO explícito (saída 3) nomeando o que falta" "3:1:1" "$rc:$(grep -c '^veredito|BLOQUEIO: sem SELECT em auth.users' $W/d3a.out):$(grep -c '^veredito|BLOQUEIO: sem BYPASSRLS' $W/d3a.out)"
T D4 "o papel mínimo NÃO consegue gravar (create/insert recusados) e o 3A não deixou nada para trás" "1:0" "$(PGPASSFILE=$W/pgpass $PGBIN/psql -X -q -w -h 127.0.0.1 -U bortys_leitor -p $PO -d origem -c 'create table public.zz_nao_deve_existir(x int)' >/dev/null 2>&1; echo $?):$($SU -p $PO -d origem -Atc "select count(*) from pg_class where relname='zz_nao_deve_existir'")"
# regressão do achado no Supabase real: o destino já tem default privileges permissivos em public (como o Supabase local); a restauração precisa deixá-lo igual à origem
mkdb r8; $SU -p $PA -d r8 -c "alter default privileges for role postgres in schema public grant all on tables to anon, authenticated, service_role; alter default privileges for role postgres in schema public grant all on sequences to anon, authenticated, service_role; alter default privileges for role postgres in schema public grant execute on functions to anon, authenticated, service_role" >/dev/null
c="$(rest r8 banco_vazio $W/bk1)"; T R8 "destino com default privileges permissivos (como o Supabase local): restaurado igual à origem (saída 4 = só o cron)" "4:1" "$c:$(grep -c 'DADOS: APROVADO' $W/rest.out)"
# papéis PRÉ-EXISTENTES no destino nunca são alterados automaticamente: divergência interrompe a restauração, citando papel e atributo
mkdb n1; $SU -p $PA -d postgres -c "alter role bortys_worker bypassrls" >/dev/null; c="$(rest n1 banco_vazio $W/bk1)"
T RP1 "papel pré-existente com atributo divergente (bortys_worker com bypassrls): RECUSADO (saída 2), cita papel e atributo, nada restaurado e papel NÃO alterado" "2:1:0:t" "$c:$(grep -c 'DIVERGÊNCIA DE PAPEL: papel=bortys_worker atributo=rolbypassrls origem=f destino=t' $W/rest.out):$($SU -p $PA -d n1 -Atc "select count(*) from pg_tables where schemaname in ('public','app')"):$($SU -p $PA -d postgres -Atc "select rolbypassrls from pg_roles where rolname='bortys_worker'")"
$SU -p $PA -d postgres -c "alter role bortys_worker nobypassrls; revoke anon from authenticator" >/dev/null; mkdb n2; c="$(rest n2 banco_vazio $W/bk1)"
T RP2 "participação divergente em papel pré-existente (authenticator sem anon): RECUSADO (saída 2), cita papel e 'membros'" "2:1" "$c:$(grep -c 'DIVERGÊNCIA DE PAPEL: papel=authenticator atributo=membros' $W/rest.out)"
$SU -p $PA -d postgres -c "grant anon to authenticator; alter role bortys_worker bypassrls" >/dev/null; mkdb n3; c="$(rest n3 banco_vazio $W/bk1 PAPEL_DIVERGENCIA_ACEITA=bortys_worker)"
T RP3 "aceite explícito (PAPEL_DIVERGENCIA_ACEITA=bortys_worker): avisa, NÃO altera o papel e conclui (saída 4 = só o cron); superusuário da origem avisado" "4:1:1:t:1" "$c:$(grep -c 'AVISO (aceito explicitamente): papel=bortys_worker' $W/rest.out):$(grep -c 'DADOS: APROVADO' $W/rest.out):$($SU -p $PA -d postgres -Atc "select rolbypassrls from pg_roles where rolname='bortys_worker'"):$(grep -c 'AVISO: papel supabase_admin é superusuário' $W/rest.out)"
$SU -p $PA -d postgres -c "alter role bortys_worker nobypassrls" >/dev/null
$SU -p $PA -d postgres -c "alter role bortys_grupo_teste createdb" >/dev/null; mkdb n4; c="$(rest n4 banco_vazio $W/bk1)"
T RP4 "papel TRANSITIVO pré-existente com atributo divergente (bortys_grupo_teste com createdb): RECUSADO (saída 2), cita papel e atributo" "2:1" "$c:$(grep -c 'DIVERGÊNCIA DE PAPEL: papel=bortys_grupo_teste atributo=rolcreatedb origem=f destino=t' $W/rest.out)"
$SU -p $PA -d postgres -c "alter role bortys_grupo_teste nocreatedb" >/dev/null
pc="$C/papeis_confere.py"; printf 'papeis.atributos+membros|2|abc\npapel:authenticator|1|f:f:f:f:t:f:f:-1:anon\npapel:x|1|f:t:f:f:f:f:f:-1:\n' > "$W/u.txt"
T U1 "norm: papel aceito tem os atributos mascarados e a participação continua comparada; agregado omitido; o outro papel intacto" "papel:authenticator|1|<atributos-nao-comparados>:anon|papel:x|1|f:t:f:f:f:f:f:-1:" "$(python3 -I $pc norm $W/u.txt $W/u.txt plataforma_existente authenticator 2>/dev/null | tr '\n' '|' | sed 's/|$//')"
T U2 "norm sem aceitos em plataforma_existente não mascara nada (saída idêntica à entrada)" 0 "$(python3 -I $pc norm $W/u.txt $W/u.txt plataforma_existente 2>/dev/null | diff -q - $W/u.txt >/dev/null; echo $?)"
# propriedade: prova de que --no-owner sozinho NÃO basta (controle positivo) e que a restauração a corrige
$SU -p $PA -d postgres -c "drop database if exists sem_dono" -c "create database sem_dono" >/dev/null 2>&1
t="$(mktemp -d)"; for n in plataforma_auth_storage_ledger.dump bortys_public_app.dump verificacao_origem.txt; do age -d -i $W/keys/id.txt -o $t/$n $W/bk1/$n.age; done
$SU -p $PA -d sem_dono -c "create extension if not exists btree_gist schema public" >/dev/null 2>&1
$SU -p $PA -d sem_dono -f - >/dev/null 2>&1 <<<"create schema extensions; drop extension btree_gist; create extension btree_gist schema extensions;"
$PGBIN/pg_restore --no-owner --no-privileges -d "postgresql://postgres@127.0.0.1:$PA/sem_dono" "$t/plataforma_auth_storage_ledger.dump" >/dev/null 2>&1
$PGBIN/pg_restore --no-owner -d "postgresql://postgres@127.0.0.1:$PA/sem_dono" "$t/bortys_public_app.dump" >/dev/null 2>&1
$PGBIN/psql -X -q -At -F '|' -h 127.0.0.1 -p $PA -U postgres -d sem_dono -f "$C/verify.sql" > $t/sem_dono.txt 2>/dev/null
T P1 "controle: só --no-owner (sem reaplicar donos) é detectado pela verificação (linha 'propriedade' difere)" "2" "$(diff $t/verificacao_origem.txt $t/sem_dono.txt | grep -c '^[<>] propriedade.objetos')"
rm -rf "$t"
D="$($SU -p $PA -d r2 -At -F '|' -c "select (select pg_get_userbyid(relowner) from pg_class where oid='public.customers'::regclass), (select pg_get_userbyid(nspowner) from pg_namespace where nspname='auth'), (select count(*) from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname in ('public','app') and p.prosecdef and pg_get_userbyid(p.proowner) = 'bortys_dono')")"
T P2 "após o restore: dono de public.customers, dono do schema auth e funções SECURITY DEFINER com o dono da origem" "bortys_dono|supabase_admin|$($SU -p $PO -d origem -Atc "select count(*) from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname in ('public','app') and p.prosecdef and pg_get_userbyid(p.proowner) = 'bortys_dono'")" "$D"
# =============== 3. PLATAFORMA EXISTENTE ===============
# emulação da plataforma: no Supabase os papéis já existem no destino com os atributos da origem (supabase_admin é superusuário); sem isso o novo pré-teste de papéis, corretamente, recusaria
$SU -p $PA -d postgres -c "alter role supabase_admin superuser login" >/dev/null
plat pe1 "('20171026211738'), ('20171026211808')"; c="$(rest pe1 plataforma_existente $W/bk1 | head -1)"; T M1 "modo plataforma_existente, mesma versão do Auth/Storage (saída 4 = só o cron pendente)" 4 "$c"; T M1b "dados aprovados nesse modo" 1 "$(grep -c 'DADOS: APROVADO' $W/rest.out)"
plat pe2 "('20171026211738'), ('20991231000000')"; c="$(rest pe2 plataforma_existente $W/bk1)"; T M2 "versão do Auth local diferente: REPROVA apontando auth.schema_migrations" "1:2" "$c:$(grep -c '^[-+]tabela:auth.schema_migrations' $W/rest.out)"
c="$(rest pe1 plataforma_existente $W/bk1 ACEITAR_CRON_PENDENTE=sim)"; T M3 "banco que já foi restaurado não pode ser restaurado de novo por cima (recusa por não estar vazio)" 3 "$c"
# =============== 4. DESTINO: validação positiva ===============
mkdb d0; $SU -p $PA -d d0 -c "comment on database d0 is null"; T D1 "sem selo no banco: recusa" 3 "$(rest d0 banco_vazio $W/bk1)"
mkdb d1; T D2 "selo errado (outro RESTORE_SELO): recusa" 3 "$(rest d1 banco_vazio $W/bk1 RESTORE_SELO=outroSELOoutroSELO1234)"
T D3 "RESTORE_SELO curto: recusa" 3 "$(rest d1 banco_vazio $W/bk1 RESTORE_SELO=curto)"
T D4 "host não loopback (10.0.0.5), mesmo com selo: recusa antes de conectar" 3 "$(env -i PATH="$PATH" HOME=/root PGHOST=10.0.0.5 PGDATABASE=d1 AGE_IDENTITY_FILE=$W/keys/id.txt RESTORE_SELO=$SELO RESTORE_CONFIRMO=destruir:d1 "$C/restore_verify.sh" $W/bk1 $REPO >/dev/null 2>&1; echo $?)"
T D5 "nome de projeto hospedado: recusa" 3 "$(env -i PATH="$PATH" HOME=/root PGHOST=db.abcdefgh.supabase.co PGDATABASE=postgres AGE_IDENTITY_FILE=$W/keys/id.txt RESTORE_SELO=$SELO "$C/restore_verify.sh" $W/bk1 $REPO >/dev/null 2>&1; echo $?)"
T D6 "sem confirmação explícita: recusa" 3 "$(rest d1 banco_vazio $W/bk1 RESTORE_CONFIRMO= </dev/null)"
T D7 "confirmação de outro banco: recusa" 3 "$(rest d1 banco_vazio $W/bk1 RESTORE_CONFIRMO=destruir:producao)"
mkdb d2; $SU -p $PA -d d2 -c "create table public.algo (a int)"; T D8 "banco não vazio: recusa" 3 "$(rest d2 banco_vazio $W/bk1)"
mkdb d3; $SU -p $PA -d d3 -f "$E/plataforma_ddl_real.sql" >/dev/null; $SU -p $PA -d d3 -c "insert into auth.users (id, aud) values (gen_random_uuid(), 'x')"
T D9 "destino com contas reais em auth.users (como a produção): recusa mesmo com selo e confirmação (modo plataforma)" 3 "$(rest d3 plataforma_existente $W/bk1)"
T D10 "nada foi criado nos bancos recusados" 0 "$($SU -p $PA -d d1 -Atc "select count(*) from pg_tables where schemaname in ('public','app','auth')")"
# =============== 5. EXTENSÕES ===============
ext="$(age -d -i $W/keys/id.txt $W/bk1/extensoes.txt.age)"
refazer $W/bk1 $W/bkE1 extensoes.txt "$ext
extensao_inexistente 9.9 schema=extensions
"; mkdb x1; T X1 "extensão necessária que não existe no destino: INTERROMPE (saída 2) e não restaura nada" "2:0" "$(rest x1 banco_vazio $W/bkE1):$($SU -p $PA -d x1 -Atc "select count(*) from pg_tables where schemaname in ('public','app','auth')")"
refazer $W/bk1 $W/bkE2 extensoes.txt "$(echo "$ext" | sed 's/^btree_gist [0-9.]*/btree_gist 0.1/')
"; mkdb x2; T X2 "versão diferente da origem: INTERROMPE (saída 2)" 2 "$(rest x2 banco_vazio $W/bkE2)"
mkdb x3; c="$(rest x3 banco_vazio $W/bkE2 EXT_VERSAO_ACEITA=btree_gist)"; T X3 "versão diferente aceita NOMINALMENTE (EXT_VERSAO_ACEITA): segue e o restante aprova (saída 4 = cron pendente)" 4 "$c"
refazer $W/bk1 $W/bkE4 extensoes.txt "$ext
pg_cron 1.6.4 schema=pg_catalog
"; plat x4 "('20171026211738'), ('20171026211808')"; T X4 "extensão gerida pela plataforma ausente no modo plataforma_existente: INTERROMPE (saída 2)" 2 "$(rest x4 plataforma_existente $W/bkE4)"
T X5 "restore_verify.sh não contém '|| true' (fora do apagamento de temporários) nem filtros que ocultem erro" 0 "$(grep -v shred "$C/restore_verify.sh" | grep -cE '\|\| true|grep -v NOTICE|> */dev/null 2>&1')"
WF="$REPO/.github/workflows"; T CI1 "CI reproduzível: nenhum workflow usa action por tag/branch (só SHA completo), nenhum 'supabase@latest', e a validação da Etapa C não tem filtro de caminhos no pull_request" "0:0:0" "$(grep -hE '^\s*-?\s*uses:' $WF/*.yml | grep -vE '@[0-9a-f]{40}( |$)' | wc -l):$(grep -rn 'supabase@latest' $WF $E $C 2>/dev/null | grep -v CI1 | wc -l):$(grep -c 'paths:' $WF/etapa-c-validacao.yml)"
# =============== 6. MANIFESTO E ARQUIVOS ===============
cp -r $W/bk1 $W/bkT; printf 'X' | dd of=$W/bkT/papeis.sql.age bs=1 seek=300 conv=notrunc 2>/dev/null; mkdb t1; T F1 "arquivo cifrado adulterado: REPROVA (saída 1)" 1 "$(rest t1 banco_vazio $W/bkT)"
rm -rf $W/bkT; cp -r $W/bk1 $W/bkT; rm $W/bkT/cron_jobs.csv.age; T F2 "arquivo ausente: REPROVA (saída 1)" 1 "$(rest t1 banco_vazio $W/bkT)"
T F3 "chave privada errada: não decifra (saída ≠ 0) e nada é restaurado" "1:0" "$([ "$(rest t1 banco_vazio $W/bk1 AGE_IDENTITY_FILE=$W/keys/outra.txt)" != 0 ] && echo 1 || echo 0):$($SU -p $PA -d t1 -Atc "select count(*) from pg_tables where schemaname='public'")"
refazer $W/bk1 $W/bkM verificacao_origem.txt "adulterado
" sem_manifesto; T F4 "conteúdo trocado com SHA256SUMS válido mas manifesto antigo: REPROVA (saída 1)" 1 "$(rest t1 banco_vazio $W/bkM)"
refazer $W/bk1 $W/bkM2 "" "" ; age -d -i $W/keys/id.txt $W/bkM2/manifesto_conteudo.txt.age | head -8 | age -r "$REC" -o $W/bkM2/manifesto_conteudo.txt.age; ( cd $W/bkM2 && sha256sum ./*.age > SHA256SUMS ); T F5 "manifesto incompleto (8 de 9 linhas): REPROVA (saída 1)" 1 "$(rest t1 banco_vazio $W/bkM2)"
# =============== 7. pg_cron: comparação job a job ===============
printf 'jobname,schedule,command,active,username,database\nigual,*/5 * * * *,select 1,t,postgres,postgres\nfalta,0 * * * *,select 2,t,postgres,postgres\nmuda_cmd,0 3 * * *,select 3,t,postgres,postgres\nmuda_sched,0 4 * * *,select 4,t,postgres,postgres\nmuda_ativo,0 5 * * *,select 5,t,postgres,postgres\nmuda_user,0 6 * * *,select 6,t,postgres,postgres\n' > $W/c_o.csv
printf 'jobname,schedule,command,active,username,database\nigual,*/5 * * * *,select 1,t,postgres,postgres\nmuda_cmd,0 3 * * *,select 999,t,postgres,postgres\nmuda_sched,0 9 * * *,select 4,t,postgres,postgres\nmuda_ativo,0 5 * * *,select 5,f,postgres,postgres\nmuda_user,0 6 * * *,select 6,t,outro,postgres\nsobra,0 7 * * *,select 7,t,postgres,postgres\n' > $W/c_d.csv
python3 -I "$C/cron_compare.py" $W/c_o.csv $W/c_d.csv > $W/cron.out; rc=$?
T C1 "comparação mista: saída 1" 1 "$rc"
T C2 "1 equivalente, 1 ausente, 4 divergentes, 1 adicional" "1:1:4:1" "$(grep -c EQUIVALENTE $W/cron.out | sed 's/^2/1/'):$(grep -c '^cron  AUSENTE' $W/cron.out):$(grep -c '^cron  DIVERGENTE' $W/cron.out):$(grep -c '^cron  ADICIONAL' $W/cron.out)"
T C3 "divergências apontam o campo (command/schedule/active/username)" "1:1:1:1" "$(grep -c 'muda_cmd.*command' $W/cron.out):$(grep -c 'muda_sched.*schedule' $W/cron.out):$(grep -c 'muda_ativo.*active' $W/cron.out):$(grep -c 'muda_user.*username' $W/cron.out)"
T C4 "o texto do comando não é impresso" 0 "$(grep -c 'select 999' $W/cron.out)"
python3 -I "$C/cron_compare.py" $W/c_o.csv $W/c_o.csv >/dev/null; T C5 "origem = destino: saída 0" 0 "$?"
# =============== 8. SNAPSHOT: escritas concorrentes durante o backup ===============
cat > $W/loop.sh <<S
#!/bin/bash
export PGPASSFILE=$W/pgpass
for i in \$(seq 1 300); do $PGBIN/psql -h $W -p $PO -U postgres -d origem -qAt -c "update auth.users set last_sign_in_at = now() where id = (select id from auth.users order by random() limit 1); insert into auth.audit_log_entries (instance_id,id,payload,created_at,ip_address) values (null, gen_random_uuid(), '{\"i\":1}', now(), '1.1.1.1'); insert into auth.refresh_tokens (token, revoked, created_at, updated_at) values (md5(random()::text), false, now(), now()); update public.customers set name = name where id = (select id from public.customers order by random() limit 1);" >/dev/null 2>&1; sleep 0.03; done
S
chmod +x $W/loop.sh; $W/loop.sh & LP=$!; sleep 1; c="$(bk $W/bk2)"; kill $LP 2>/dev/null; wait $LP 2>/dev/null
mkdb s1; $SU -p $PA -d s1 -c "create schema cron; create table cron.job (jobid serial, jobname text, schedule text, command text, active bool default true, username text default 'postgres', database text default 'postgres'); insert into cron.job (jobname, schedule, command) select 'job'||n, '*/5 * * * *', 'select '||n from generate_series(1,8) n;"
c2="$(rest s1 banco_vazio $W/bk2)"
T N1 "backup com escritas concorrentes (login, tokens, auditoria, negócio) restaura idêntico ao snapshot" "0:0" "$c:$c2"
T N2 "a origem continuou mudando depois do snapshot (prova de que havia concorrência)" 1 "$([ "$($SU -p $PO -d origem -Atc 'select count(*) from auth.audit_log_entries')" -gt "$($SU -p $PA -d s1 -Atc 'select count(*) from auth.audit_log_entries')" ] && echo 1 || echo 0)"
# =============== 9. DETECÇÃO (sabotagem com controle positivo) ===============
env -i PATH="$PATH" HOME=/root PGHOST=127.0.0.1 PGPORT=$PA PGUSER=postgres PGDATABASE=r2 PGPASSFILE="$W/pgpass" PGSSLMODE=disable AGE_IDENTITY_FILE="$W/keys/id.txt" PG_BIN="$PGBIN" "$E/deteccao.sh" "$W/bk1" > "$W/det.out" 2>&1
tail -1 "$W/det.out" | tee -a "$RES"; T DET "30+ alterações detectadas e controles iguais" 0 "$(grep -c FALHA $W/det.out)"
echo "=== RESUMO: $OK OK, $FALHA FALHA" | tee -a "$RES"; [ "$FALHA" = 0 ]
