#!/usr/bin/env bash
# Compatibilidade entre o Supabase LOCAL (CLI + Docker, 1 projeto descartável) e o fingerprint capturado do hospedado (arquivo ao lado).
# Nada aqui conecta ao hospedado. Demonstra, no local descartável, lacunas do verify.sql/papeis.sql com casos reproduzíveis.
#   compat_hospedado.sh <repositório> <PG_BIN> <pasta de resultados>
set -uo pipefail
REPO="$(cd "${1:?repo}" && pwd)"; PGBIN="${2:?pg_bin}"; OUT="${3:?saida}"; mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"; W="${VAL_DIR:-$HOME/compat}"; mkdir -p "$W/o"
E="$REPO/etapa_c"; H="$E/ensaio/compat/hospedado_fingerprint.txt"; export PGSSLMODE=disable PATH="$PGBIN:$PATH"
SB() { (cd "$W/o" && npx -y "supabase@${SB_VERSAO:-latest}" "$@"); }
mkdir -p "$W/o/supabase/migrations"; cp "$REPO"/supabase/migrations/*.sql "$W/o/supabase/migrations/"
cat > "$W/o/supabase/config.toml" <<T
project_id = "bortys-compat"
[api]
port = 55321
[db]
port = 55322
shadow_port = 55320
[db.pooler]
port = 55329
T
EXC="studio,mailpit,imgproxy,edge-runtime,logflare,vector,postgres-meta,supavisor,realtime"
SB start -x "$EXC" > "$OUT/start.log" 2>&1 || SB start > "$OUT/start2.log" 2>&1
DBURL="$(SB status -o env 2>/dev/null | sed -n 's/^DB_URL=//p' | tr -d '"')"
PASS="$(python3 -c "import sys,urllib.parse as u;print(u.unquote(u.urlparse(sys.argv[1]).password or ''))" "$DBURL")"
HOST="$(python3 -c "import sys,urllib.parse as u;print(u.urlparse(sys.argv[1]).hostname)" "$DBURL")"; PORT="$(python3 -c "import sys,urllib.parse as u;print(u.urlparse(sys.argv[1]).port)" "$DBURL")"
printf '%s:%s:*:supabase_admin:%s\n' "$HOST" "$PORT" "$PASS" > "$W/pgpass"; chmod 600 "$W/pgpass"; export PGPASSFILE="$W/pgpass"
Q() { psql -X -w -v ON_ERROR_STOP=1 -At -F '|' -h "$HOST" -p "$PORT" -U supabase_admin -d postgres "$@"; }
echo "=== LOCAL: $(Q -c 'select version()' | cut -c1-70); migrations Bortys: $(Q -c "select count(*) from supabase_migrations.schema_migrations where version like '2026%'")"
SEL="r.rolname !~ '^pg_' and r.rolname <> 'postgres' and (r.oid in (select (aclexplode(coalesce(nspacl, acldefault('n', nspowner)))).grantee from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))
 or r.oid in (select (aclexplode(c.relacl)).grantee from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and c.relacl is not null)
 or r.oid in (select (aclexplode(p.proacl)).grantee from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and p.proacl is not null)
 or r.oid in (select (aclexplode(d.defaclacl)).grantee from pg_default_acl d)
 or r.oid in (select nspowner from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))
 or r.oid in (select c.relowner from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
 or r.oid in (select p.proowner from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
 or r.oid in (select t.typowner from pg_type t join pg_namespace n on n.oid=t.typnamespace where n.nspname in ('public','app','auth','storage'))
 or r.rolname in ('anon','authenticated','service_role','authenticator','bortys_worker','supabase_auth_admin','supabase_storage_admin'))"
FP="select concat_ws(':', r.rolsuper, r.rolinherit, r.rolcreaterole, r.rolcreatedb, r.rolcanlogin, r.rolreplication, r.rolbypassrls, r.rolconnlimit) || ':' || coalesce((select string_agg(pg_get_userbyid(m.roleid), ',' order by pg_get_userbyid(m.roleid)) from pg_auth_members m where m.member = r.oid), '')"
{ Q -c "select 'ext', e.extname, e.extversion || ' @ ' || n.nspname from pg_extension e join pg_namespace n on n.oid = e.extnamespace order by 2"
  Q -c "select 'role', r.rolname, ($FP) from pg_roles r where $SEL order by 2"; } > "$OUT/local_fingerprint.txt"
grep -vE '^#' "$H" | sort > "$OUT/h.s"; sort "$OUT/local_fingerprint.txt" > "$OUT/l.s"
echo "=== FINGERPRINT LOCAL (extensões instaladas e papéis do conjunto dinâmico de papeis.sql)"; cat "$OUT/local_fingerprint.txt"
echo "=== DIFERENÇAS hospedado(<) × local(>), diff exato"; diff "$OUT/h.s" "$OUT/l.s" && echo "(nenhuma diferença)"
echo "=== EXTENSÕES DISPONÍVEIS no local (as do hospedado)"; Q -c "select name, default_version, coalesce(installed_version,'-') from pg_available_extensions where name in ('btree_gist','pgcrypto','uuid-ossp','pg_cron','supabase_vault','pg_stat_statements','plpgsql') order by 1"
echo "=== TODOS OS PAPÉIS no local (sem pg_*)"; Q -c "select rolname, rolsuper, rolcanlogin from pg_roles where rolname !~ '^pg_' order by 1" | tr '\n' ' '; echo
echo "=== papeis.sql (somente leitura) — papéis que ele cria no destino"; Q -f "$E/papeis.sql" | grep -oE "rolname = '[a-z_]+'" | sed "s/rolname = //" | tr '\n' ' '; echo
echo "=== papéis do conjunto dinâmico fora dos sete fingerprints do verify.sql"; Q -c "select r.rolname from pg_roles r where $SEL and r.rolname not in ('anon','authenticated','service_role','authenticator','bortys_worker','supabase_auth_admin','supabase_storage_admin') order by 1" | tr '\n' ' '; echo
echo "=== donos de objetos em public/app/auth/storage/supabase_migrations (papel: nº de objetos)"; Q -c "select o, count(*) from (select pg_get_userbyid(c.relowner) o from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') union all select pg_get_userbyid(p.proowner) from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations')) x group by 1 order by 1" | tr '\n' ' '; echo
echo "=== grantees em ACL/default ACL (fora de pg_*)"; Q -c "select distinct pg_get_userbyid(g) from (select (aclexplode(c.relacl)).grantee g from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and c.relacl is not null union all select (aclexplode(defaclacl)).grantee from pg_default_acl) x where g<>0 order by 1" | tr '\n' ' '; echo
# ---------- casos reproduzíveis (somente no local descartável) ----------
V() { Q -f "$E/verify.sql" | grep -v '^tabela:'; }
V > "$OUT/verify_base.txt"
echo "=== CASO 1: papel FORA dos sete (dashboard_user) alterado; o verify.sql detecta?"
Q -c "alter role dashboard_user nocreatedb noreplication" >/dev/null; V > "$OUT/verify_c1.txt"
diff "$OUT/verify_base.txt" "$OUT/verify_c1.txt" >/dev/null && echo "CASO1: verify.sql IGUAL antes e depois (NÃO detecta)" || echo "CASO1: verify.sql detectou"
Q -c "alter role dashboard_user createdb replication" >/dev/null
echo "=== CASO 2: papel DENTRO dos sete (bortys_worker) alterado; o verify.sql detecta?"
Q -c "alter role bortys_worker bypassrls" >/dev/null; V > "$OUT/verify_c2.txt"
diff "$OUT/verify_base.txt" "$OUT/verify_c2.txt" >/dev/null && echo "CASO2: verify.sql IGUAL (NÃO detecta)" || echo "CASO2: verify.sql detectou (papeis.atributos+membros mudou)"
Q -c "alter role bortys_worker nobypassrls" >/dev/null
echo "=== CASO 3: papeis.sql sobre papel já existente com atributo divergente: corrige?"
Q -f "$E/papeis.sql" > "$OUT/papeis_gerado.sql"
Q -c "alter role bortys_worker bypassrls" >/dev/null; Q -c "alter role dashboard_user nocreaterole" >/dev/null
Q -f "$OUT/papeis_gerado.sql" >/dev/null 2>&1
echo "CASO3: depois de aplicar papeis.sql -> bortys_worker rolbypassrls=$(Q -c "select rolbypassrls from pg_roles where rolname='bortys_worker'") (origem tinha f); dashboard_user rolcreaterole=$(Q -c "select rolcreaterole from pg_roles where rolname='dashboard_user'") (origem tinha t)"
Q -c "alter role bortys_worker nobypassrls; alter role dashboard_user createrole" >/dev/null
echo "=== CASO 4: schema de extensão divergente (pgcrypto movido); o verify.sql detecta?"
if Q -c "create schema if not exists outro_schema; alter extension pgcrypto set schema outro_schema" >/dev/null 2>&1; then
  V > "$OUT/verify_c4.txt"; diff "$OUT/verify_base.txt" "$OUT/verify_c4.txt" > "$OUT/c4.diff" && echo "CASO4: verify.sql IGUAL (NÃO detecta schema da extensão)" || { echo "CASO4: verify.sql detectou:"; cut -c1-160 "$OUT/c4.diff" | head -6; }
  Q -c "alter extension pgcrypto set schema extensions; drop schema outro_schema" >/dev/null
else echo "CASO4: não foi possível mover a extensão (inconclusivo)"; fi
echo "=== CASO 5: versão de extensão de usuário divergente (uuid-ossp) detectada pelo verify.sql?"
Q -c "alter extension \"uuid-ossp\" update to '1.1'" >/dev/null 2>&1; echo "CASO5: versões disponíveis no local: $(Q -c "select string_agg(version, ',') from pg_available_extension_versions where name='uuid-ossp'")"
echo "=== FIM"
