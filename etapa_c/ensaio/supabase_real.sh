#!/usr/bin/env bash
# Validação com Supabase LOCAL REAL (Supabase CLI + Docker): origem e destino em projetos separados e isolados.
# Roda no CI (GitHub Actions) ou na máquina do usuário. Nada aqui toca o Supabase hospedado.
#   ./supabase_real.sh <repositório> [PG_BIN=/usr/lib/postgresql/17/bin] [pasta de resultados]
# Só dados sintéticos e senhas de teste descartáveis. Registra esperado × obtido em RESULTADOS_SUPABASE.txt.
set -uo pipefail
REPO="$(cd "${1:?repositório}" && pwd)"; PGBIN="${2:-/usr/lib/postgresql/17/bin}"; W="${VAL_DIR:-$HOME/bortys-val}"
OUT="${3:-$W/resultados}"; mkdir -p "$W/origem" "$W/destino" "$OUT"; OUT="$(cd "$OUT" && pwd)"; R="$OUT/RESULTADOS_SUPABASE.txt"; : > "$R"
E="$REPO/etapa_c"; export PG_BIN="$PGBIN" PGSSLMODE=disable PATH="$PGBIN:$PATH"
SENHA_TESTE='SenhaTeste!12345'
T() { if [ "$3" = "$4" ]; then s=OK; else s=FALHA; fi; printf '%-7s %-6s %s | esperado: %s | obtido: %s\n' "$1" "$s" "$2" "$3" "$4" | tee -a "$R"; }
INFO() { echo "INFO    $*" | tee -a "$R"; }
SB() { local d="$1"; shift; (cd "$d" && npx -y "supabase@${SB_VERSAO:-3.6.0}" "$@"); }
cfg() { # pasta project_id deslocamento-de-portas  (config mínimo; o restante vem dos padrões da CLI)
  mkdir -p "$1/supabase"; local a=$(( 54321 + $3 )) d=$(( 54322 + $3 )) s=$(( 54320 + $3 )) po=$(( 54329 + $3 ))
  cat > "$1/supabase/config.toml" <<TOML
project_id = "$2"

[api]
port = $a

[db]
port = $d
shadow_port = $s

[db.pooler]
port = $po

[auth.mfa.totp]
enroll_enabled = true
verify_enabled = true
TOML
}
totp() { python3 - "$1" <<'PY'
import base64, hashlib, hmac, struct, sys, time
s = sys.argv[1].replace(" ", "").upper(); k = base64.b32decode(s + "=" * (-len(s) % 8))
h = hmac.new(k, struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest(); o = h[-1] & 15
print("%06d" % ((struct.unpack(">I", h[o:o + 4])[0] & 0x7fffffff) % 10**6))
PY
}
carregar() { # prefixo pasta -> variáveis P_API P_DB_HOST P_DB_PORT P_PASS P_ANON P_SRV
  local p="$1" d="$2" env; env="$(SB "$d" status -o env 2>/dev/null)"
  eval "$(printf '%s\n' "$env" | sed -n 's/^\([A-Z_]*\)=\(.*\)$/'"$p"'_\1=\2/p')"
  local api db anon srv pub sec; eval "api=\${${p}_API_URL:-}; db=\${${p}_DB_URL:-}; anon=\${${p}_ANON_KEY:-}; srv=\${${p}_SERVICE_ROLE_KEY:-}; pub=\${${p}_PUBLISHABLE_KEY:-}; sec=\${${p}_SECRET_KEY:-}"
  eval "${p}_API=\$api; ${p}_ANON=\${anon:-\$pub}; ${p}_SRV=\${srv:-\$sec}"
  eval "$(python3 - "$db" "$p" <<'PY'
import sys, urllib.parse as u
x = u.urlparse(sys.argv[1]); p = sys.argv[2]
print(f"{p}_DB_HOST={x.hostname}; {p}_DB_PORT={x.port}; {p}_PASS={u.unquote(x.password or '')}")
PY
)"
}
http() { curl -s -o "$W/body" -w '%{http_code}' "$@"; }

# ---------------- 0. ferramentas e projetos ----------------
INFO "PG_BIN=$PGBIN ($("$PGBIN/psql" --version))"; INFO "supabase CLI: $(npx -y "supabase@${SB_VERSAO:-3.6.0}" --version 2>&1 | tail -1)"; INFO "docker: $(docker --version)"
cfg "$W/origem" bortys-val-origem 0; cfg "$W/destino" bortys-val-destino 100
mkdir -p "$W/origem/supabase/migrations"; cp "$REPO"/supabase/migrations/*.sql "$W/origem/supabase/migrations/"
T V0 "portas distintas entre os dois config.toml" 0 "$(grep -hE '^\s*(port|shadow_port)\s*=' "$W/origem/supabase/config.toml" "$W/destino/supabase/config.toml" | tr -d ' ' | sort | uniq -d | wc -l)"
EXC="studio,mailpit,imgproxy,edge-runtime,logflare,vector,postgres-meta,supavisor,realtime"
iniciar() { SB "$1" start -x "$EXC" > "$OUT/start_$(basename "$1").log" 2>&1 || SB "$1" start > "$OUT/start2_$(basename "$1").log" 2>&1; }
iniciar "$W/origem"; T V1 "origem iniciou (supabase start)" 0 "$(SB "$W/origem" status >/dev/null 2>&1; echo $?)"
iniciar "$W/destino"; T V2 "destino iniciou (projeto separado)" 0 "$(SB "$W/destino" status >/dev/null 2>&1; echo $?)"
carregar O "$W/origem"; carregar D "$W/destino"
INFO "origem api=$O_API db=$O_DB_HOST:$O_DB_PORT | destino api=$D_API db=$D_DB_HOST:$D_DB_PORT"
printf '%s:%s:*:postgres:%s\n%s:%s:*:supabase_admin:%s\n%s:%s:*:postgres:%s\n%s:%s:*:supabase_admin:%s\n' \
  "$O_DB_HOST" "$O_DB_PORT" "$O_PASS" "$O_DB_HOST" "$O_DB_PORT" "$O_PASS" "$D_DB_HOST" "$D_DB_PORT" "$D_PASS" "$D_DB_HOST" "$D_DB_PORT" "$D_PASS" > "$W/pgpass"; chmod 600 "$W/pgpass"; export PGPASSFILE="$W/pgpass"
q() { psql -X -w -v ON_ERROR_STOP=1 -At -h "$1" -p "$2" -U "${4:-postgres}" -d postgres -c "$3" 2>&1; }
qo() { q "$O_DB_HOST" "$O_DB_PORT" "$1" "${2:-postgres}"; }; qd() { q "$D_DB_HOST" "$D_DB_PORT" "$1" "${2:-postgres}"; }

# ---------------- 1. versões, migrations e isolamento ----------------
INFO "origem: $(qo 'select version()' | cut -c1-60)"; INFO "destino: $(qd 'select version()' | cut -c1-60)"
T V3 "mesma versão maior do servidor nos dois" "$(qo 'show server_version_num' | cut -c1-2)" "$(qd 'show server_version_num' | cut -c1-2)"
NMIG="$(ls "$REPO"/supabase/migrations/2026*.sql | wc -l)"  # inventário do repositório: toda migration versionada tem de ter sido aplicada pela CLI (o número deixou de ser fixo)
[ "$NMIG" -ge 71 ] || { echo "inventário de migrations menor que o da Etapa C (71): $NMIG" >&2; exit 2; }
T V4 "todas as migrations do Bortys do repositório ($NMIG) aplicadas na origem pela CLI" "$NMIG" "$(qo "select count(*) from supabase_migrations.schema_migrations where version like '2026%'")"
T V5 "destino sem migrations do Bortys" 0 "$(qd "select count(*) from information_schema.tables where table_schema in ('public','app')")"
docker inspect "supabase_db_bortys-val-origem" --format '{{range .Mounts}}{{.Name}} {{.Source}}{{"\n"}}{{end}}' 2>/dev/null | sort > "$W/mo.txt"
docker inspect "supabase_db_bortys-val-destino" --format '{{range .Mounts}}{{.Name}} {{.Source}}{{"\n"}}{{end}}' 2>/dev/null | sort > "$W/md.txt"
T V6 "volumes Docker do banco sem interseção (e não vazios)" "0:1" "$(comm -12 "$W/mo.txt" "$W/md.txt" | grep -c .):$([ -s "$W/mo.txt" ] && [ -s "$W/md.txt" ] && echo 1 || echo 0)"
OID="$(qo 'select system_identifier from pg_control_system()')"; DID="$(qd 'select system_identifier from pg_control_system()')"
T V7 "system_identifier dos clusters diferente" 1 "$([ -n "$OID" ] && [ "$OID" != "$DID" ] && echo 1 || echo 0)"
T V8 "destino com auth.users vazio" 0 "$(qd 'select count(*) from auth.users')"
INFO "rolsuper origem: $(qo "select string_agg(rolname||'='||rolsuper::text, ', ' order by rolname) from pg_roles where rolname in ('postgres','supabase_admin')")"
T V9 "papel postgres NÃO é superusuário" f "$(qd "select rolsuper from pg_roles where rolname='postgres'")"
T V10 "conexão TCP como supabase_admin no destino e rolsuper" t "$(qd "select rolsuper from pg_roles where rolname = current_user" supabase_admin)"
Q="select rolname, concat_ws(':', rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolcanlogin, rolreplication, rolbypassrls, rolconnlimit) || ':' || coalesce((select string_agg(pg_get_userbyid(m.roleid), ',' order by pg_get_userbyid(m.roleid)) from pg_auth_members m where m.member = r.oid), '') from pg_roles r where rolname in ('anon','authenticated','service_role','authenticator','supabase_auth_admin','supabase_storage_admin','supabase_admin','postgres') order by 1"
# bortys_worker nasce das migrations do Bortys (só na origem): a participação do postgres nele é diferença esperada, não de papel da plataforma
qo "$Q" | sed 's/bortys_worker,//' > "$W/roles_o.txt"; qd "$Q" | sed 's/bortys_worker,//' > "$W/roles_d.txt"; cp "$W/roles_o.txt" "$OUT/papeis_origem.txt"
T V11 "papéis da plataforma iguais na origem e no destino (atributos e participação)" 0 "$(diff "$W/roles_o.txt" "$W/roles_d.txt" > "$OUT/papeis_diff.txt"; echo $?)"

# ---------------- 2. dados reais na origem: GoTrue, TOTP, Storage, pg_cron ----------------
AUTH() { echo "-H" "apikey: $1"; }
signup() { http -X POST "$O_API/auth/v1/signup" -H "apikey: $O_ANON" -H 'Content-Type: application/json' -d "{\"email\":\"$1\",\"password\":\"$SENHA_TESTE\"}"; }
T G1 "signup GoTrue real, usuário 1 (HTTP)" 200 "$(signup teste1@example.com)"; TOK1="$(jq -r '.access_token // empty' "$W/body")"
T G2 "signup GoTrue real, usuário 2 (HTTP)" 200 "$(signup teste2@example.com)"
T G3 "enrolamento TOTP do usuário 1 (HTTP)" 200 "$(http -X POST "$O_API/auth/v1/factors" -H "apikey: $O_ANON" -H "Authorization: Bearer $TOK1" -H 'Content-Type: application/json' -d '{"factor_type":"totp","friendly_name":"val","issuer":"bortys"}')"
FID="$(jq -r '.id // empty' "$W/body")"; SEG="$(jq -r '.totp.secret // empty' "$W/body")"
CH="$(http -X POST "$O_API/auth/v1/factors/$FID/challenge" -H "apikey: $O_ANON" -H "Authorization: Bearer $TOK1")"; CID="$(jq -r '.id // empty' "$W/body")"
T G4 "verificação TOTP na origem (HTTP)" 200 "$(http -X POST "$O_API/auth/v1/factors/$FID/verify" -H "apikey: $O_ANON" -H "Authorization: Bearer $TOK1" -H 'Content-Type: application/json' -d "{\"challenge_id\":\"$CID\",\"code\":\"$(totp "$SEG")\"}")"
T G5 "fator TOTP verificado gravado em auth.mfa_factors" verified "$(qo "select status from auth.mfa_factors limit 1")"
T S1 "criar bucket de teste no Storage real (HTTP)" 200 "$(http -X POST "$O_API/storage/v1/bucket" -H "apikey: $O_SRV" -H "Authorization: Bearer $O_SRV" -H 'Content-Type: application/json' -d '{"id":"teste","name":"teste","public":false}')"
printf 'conteudo-de-teste-bortys\n' > "$W/arq.txt"; HASH="$(sha256sum "$W/arq.txt" | cut -d' ' -f1)"
T S2 "enviar objeto de teste (HTTP)" 200 "$(http -X POST "$O_API/storage/v1/object/teste/arq.txt" -H "apikey: $O_SRV" -H "Authorization: Bearer $O_SRV" -H 'Content-Type: text/plain' --data-binary @"$W/arq.txt")"
T S3 "metadado do objeto em storage.objects na origem" 1 "$(qo "select count(*) from storage.objects where bucket_id='teste'")"
CRON=0; [ "$(qo "select count(*) from pg_extension where extname='pg_cron'" supabase_admin | tail -1)" = 1 ] && CRON=1
NJOBS="$(qo "select count(*) from cron.job" supabase_admin 2>/dev/null | tail -1)"
T C0 "pg_cron real instalado pelas migrations, com jobs na origem (>0)" 1 "$([ "$CRON" = 1 ] && [ "${NJOBS:-0}" -gt 0 ] 2>/dev/null && echo 1 || echo 0)"
INFO "jobs de pg_cron na origem: $NJOBS"
# caso sintético de membership TRANSITIVA na origem real: papéis que não são donos nem grantees de ACL, só concedidos a um papel do conjunto
qo "create role bortys_grupo_pai nologin; create role bortys_grupo_teste nologin; grant bortys_grupo_pai to bortys_grupo_teste; grant bortys_grupo_teste to bortys_worker" supabase_admin >/dev/null

# ---------------- 3. backup da origem ----------------
age-keygen -o "$W/age.key" 2>/dev/null; REC="$(age-keygen -y "$W/age.key")"
BK="$W/backup"; rm -rf "$BK"; mkdir -p "$BK"
BACKUP_USER=postgres
( PGHOST=$O_DB_HOST PGPORT=$O_DB_PORT PGUSER=$BACKUP_USER PGDATABASE=postgres BACKUP_AGE_RECIPIENT="$REC" "$E/backup_full.sh" "$BK" ) > "$OUT/backup.log" 2>&1; BRC=$?
if [ $BRC != 0 ]; then INFO "backup como postgres falhou (saída $BRC): $(tail -3 "$OUT/backup.log" | tr '\n' ' ' | cut -c1-300)"; rm -rf "$BK"; mkdir -p "$BK"; BACKUP_USER=supabase_admin
  ( PGHOST=$O_DB_HOST PGPORT=$O_DB_PORT PGUSER=$BACKUP_USER PGDATABASE=postgres BACKUP_AGE_RECIPIENT="$REC" "$E/backup_full.sh" "$BK" ) > "$OUT/backup.log" 2>&1; BRC=$?; fi
T B1 "backup_full.sh na origem Supabase real (usuário: $BACKUP_USER)" 0 "$BRC"
T B2 "sem marcador INCOMPLETO" 0 "$(ls "$BK" | grep -c '^INCOMPLETO')"

# ---------------- 4. restauração em destino isolado (duas vezes, repetibilidade) ----------------
restaurar() { # rótulo
  local L="$1" SELO; SELO="selo-$(date +%s%N)-$RANDOM"
  qd "create extension if not exists pg_cron" supabase_admin >/dev/null 2>&1
  qd "comment on database postgres is 'bortys-descartavel:$SELO'" supabase_admin >/dev/null
  ( RESTORE_MODE=plataforma_existente RESTORE_SELO="$SELO" RESTORE_CONFIRMO=destruir:postgres PGHOST=$D_DB_HOST PGPORT=$D_DB_PORT PGUSER=supabase_admin \
    PGDATABASE=postgres AGE_IDENTITY_FILE="$W/age.key" "$E/restore_verify.sh" "$BK" "$REPO" ) > "$OUT/restore_$L.log" 2>&1; RRC=$?
  cp "$OUT/restore_$L.log" "$W/last_restore.log"; return $RRC
}
# ---------------- 4a. papéis: o destino REAL com papel pré-existente divergente interrompe a restauração, sem alterar nada ----------------
age -d -i "$W/age.key" -o "$W/verif_origem.txt" "$BK/verificacao_origem.txt.age"
T P1 "verificação da origem cobre os papéis FORA dos sete (dashboard_user e supabase_admin)" 2 "$(grep -cE '^papel:(dashboard_user|supabase_admin)\|' "$W/verif_origem.txt")"
T P2 "verificação da origem compara versão e SCHEMA das extensões de usuário (btree_gist, pgcrypto, uuid-ossp em extensions)" 3 "$(grep -cE '^extensao:(btree_gist|pgcrypto|uuid-ossp)\|1\|[0-9.]+@extensions$' "$W/verif_origem.txt")"
qd "alter role dashboard_user nocreatedb" supabase_admin >/dev/null
restaurar pdiv1; RP1=$?
T P3 "papel real pré-existente divergente (dashboard_user sem createdb): RECUSADO (saída 2) citando papel e atributo" "2:1" "$RP1:$(grep -c 'DIVERGÊNCIA DE PAPEL: papel=dashboard_user atributo=rolcreatedb origem=t destino=f' "$OUT/restore_pdiv1.log")"
T P4 "nada foi restaurado nem o papel foi alterado automaticamente" "0:f" "$(qd "select count(*) from information_schema.tables where table_schema in ('public','app')"):$(qd "select rolcreatedb from pg_roles where rolname='dashboard_user'")"
qd "alter role dashboard_user createdb; grant anon to dashboard_user" supabase_admin >/dev/null
restaurar pdiv2; RP2=$?
T P5 "participação divergente em papel real (dashboard_user membro de anon): RECUSADO (saída 2) citando 'membros'" "2:1" "$RP2:$(grep -c 'DIVERGÊNCIA DE PAPEL: papel=dashboard_user atributo=membros' "$OUT/restore_pdiv2.log")"
qd "revoke anon from dashboard_user" supabase_admin >/dev/null
T P6 "destino de volta igual à origem nos papéis da plataforma (dashboard_user, supabase_admin e os sete)" 0 "$(qo "select r.rolname||'|'||concat_ws(':', r.rolsuper, r.rolinherit, r.rolcreaterole, r.rolcreatedb, r.rolcanlogin, r.rolreplication, r.rolbypassrls, r.rolconnlimit) from pg_roles r where r.rolname in ('dashboard_user','supabase_admin','anon','authenticated','service_role','authenticator','supabase_auth_admin','supabase_storage_admin') order by 1" > "$W/pa_o.txt"; qd "select r.rolname||'|'||concat_ws(':', r.rolsuper, r.rolinherit, r.rolcreaterole, r.rolcreatedb, r.rolcanlogin, r.rolreplication, r.rolbypassrls, r.rolconnlimit) from pg_roles r where r.rolname in ('dashboard_user','supabase_admin','anon','authenticated','service_role','authenticator','supabase_auth_admin','supabase_storage_admin') order by 1" > "$W/pa_d.txt"; diff "$W/pa_o.txt" "$W/pa_d.txt" >/dev/null; echo $?)"
T P7 "verificação da origem real cobre os papéis TRANSITIVOS (bortys_grupo_teste e bortys_grupo_pai, cada um com a sua linha) e o worker lista o grupo" "2:1" "$(grep -cE '^papel:bortys_grupo_(teste|pai)\|1\|' "$W/verif_origem.txt"):$(grep -E '^papel:bortys_worker\|' "$W/verif_origem.txt" | grep -c bortys_grupo_teste)"
qd "create role bortys_grupo_teste nologin createdb" supabase_admin >/dev/null
restaurar pdiv3; RP3=$?
T P8 "papel TRANSITIVO real pré-existente divergente (bortys_grupo_teste com createdb): RECUSADO (saída 2) citando papel e atributo" "2:1" "$RP3:$(grep -c 'DIVERGÊNCIA DE PAPEL: papel=bortys_grupo_teste atributo=rolcreatedb origem=f destino=t' "$OUT/restore_pdiv3.log")"
qd "drop role bortys_grupo_teste" supabase_admin >/dev/null
restaurar r1; RC1=$?
INFO "restauração 1: saída $RC1; $(grep -E 'DADOS:|CRON:|RESULTADO FINAL|RECUSADO|ERRO' "$OUT/restore_r1.log" | tr '\n' ' ' | cut -c1-400)"
T R1 "restauração 1 em destino real: dados aprovados (0 se sem cron; 4 = só cron pendente)" "1" "$([ $RC1 = 0 ] || [ $RC1 = 4 ] && echo 1 || echo 0)"
T R2 "DADOS: APROVADO" 1 "$(grep -c 'DADOS: APROVADO' "$OUT/restore_r1.log")"
T P9 "restauração real reproduziu os dois papéis transitivos e as duas participações encadeadas" "2:2" "$(qd "select count(*) from pg_roles where rolname like 'bortys_grupo_%'"):$(qd "select count(*) from pg_auth_members where pg_get_userbyid(roleid)||'>'||pg_get_userbyid(member) in ('bortys_grupo_pai>bortys_grupo_teste','bortys_grupo_teste>bortys_worker')")"
vpap() { psql -X -w -q -At -F '|' -h "$D_DB_HOST" -p "$D_DB_PORT" -U postgres -d postgres -f "$E/verify.sql" 2>/dev/null | grep -E '^papel:' > "$1"; }
grep -E '^papel:' "$W/verif_origem.txt" > "$W/pap_o.txt"
qd "revoke bortys_grupo_teste from bortys_worker" supabase_admin >/dev/null; vpap "$W/pap_d1.txt"
T P10 "sabotagem no destino real (worker sem o grupo): verify.sql detecta a divergência do worker E a ausência dos dois papéis transitivos (saem do conjunto), sem outra diferença" "1:2:0" "$(diff "$W/pap_o.txt" "$W/pap_d1.txt" | grep -c '^< papel:bortys_worker|'):$(diff "$W/pap_o.txt" "$W/pap_d1.txt" | grep -c '^< papel:bortys_grupo_'):$(diff "$W/pap_o.txt" "$W/pap_d1.txt" | grep '^[<>] papel' | grep -vcE 'papel:bortys_(worker|grupo_)')"
qd "grant bortys_grupo_teste to bortys_worker" supabase_admin >/dev/null; vpap "$W/pap_d2.txt"
T P11 "após reaplicar a participação: papéis do destino idênticos à origem de novo" 0 "$(diff "$W/pap_o.txt" "$W/pap_d2.txt" | grep -c '^[<>]')"

# diagnóstico (só quando a verificação reprova): lista item a item o que difere entre origem e destino
if ! grep -q 'DADOS: APROVADO' "$OUT/restore_r1.log"; then
  python3 - "$E/verify.sql" > "$W/verify_debug.sql" <<'PY'
import sys
t = open(sys.argv[1], encoding="utf-8").read()
i = t.rindex("select 'estrutura.functions(+permissoes)' c")
print(t[:i] + """select 'fn|' || k || '=' || h || '|' || acl from fn union all select 'col|' || k || '=' || h from col union all select 'con|' || k || '=' || h from con
 union all select 'idx|' || k || '=' || h from idx union all select 'acl|' || k || '=' || h from acl_obj union all select 'dacl|' || k || '=' || h from defacl order by 1;""")
PY
  psql -X -w -At -h "$O_DB_HOST" -p "$O_DB_PORT" -U postgres -d postgres -f "$W/verify_debug.sql" 2>&1 | sort > "$W/vd_o.txt"
  psql -X -w -At -h "$D_DB_HOST" -p "$D_DB_PORT" -U postgres -d postgres -f "$W/verify_debug.sql" 2>&1 | sort > "$W/vd_d.txt"
  python3 - "$W/vd_o.txt" "$W/vd_d.txt" > "$OUT/verify_debug.diff" <<'PY'
import sys, collections
def ler(p):
    d = {}
    for ln in open(p, encoding="utf-8", errors="replace"):
        ln = ln.rstrip("\n")
        if "|" not in ln: continue
        cat, rest = ln.split("|", 1); d[(cat, rest.split("=", 1)[0])] = rest
    return d
o, d = ler(sys.argv[1]), ler(sys.argv[2]); ex = collections.defaultdict(list); n = collections.Counter()
for k in sorted(set(o) | set(d)):
    a, b = o.get(k), d.get(k)
    if a != b:
        n[k[0]] += 1
        if len(ex[k[0]]) < 3: ex[k[0]].append((a, b))
print("diferenças por categoria:", dict(n))
for c, l in ex.items():
    for a, b in l: print(f"[{c}] ORIGEM : {(a or 'AUSENTE')[:420]}\n[{c}] DESTINO: {(b or 'AUSENTE')[:420]}")
PY
 INFO "diagnóstico: $(head -1 "$OUT/verify_debug.diff")"
fi
if [ "$CRON" = 1 ]; then
  T R3 "pg_cron: sem jobs no destino, a comparação aponta todos como AUSENTE e nada é agendado sozinho" "$NJOBS:0" "$(grep -c '^cron  AUSENTE  ' "$OUT/restore_r1.log"):$(qd 'select count(*) from cron.job' supabase_admin | tail -1)"
  age -d -i "$W/age.key" "$BK/cron_jobs.csv.age" > "$W/cron_o.csv" 2>/dev/null
  python3 - "$W/cron_o.csv" > "$W/recriar_cron.sql" <<'PY'
import csv, sys
for r in csv.DictReader(open(sys.argv[1], newline="", encoding="utf-8")):
    q = lambda s: "$bq$" + s + "$bq$"
    print(f"select cron.schedule({q(r['jobname'])}, {q(r['schedule'])}, {q(r['command'])});")
    if r["active"].strip().lower()[:1] not in ("t", "1"): print(f"select cron.alter_job((select jobid from cron.job where jobname = {q(r['jobname'])}), active := false);")
PY
  psql -X -w -q -h "$D_DB_HOST" -p "$D_DB_PORT" -U postgres -d postgres -v ON_ERROR_STOP=1 -f "$W/recriar_cron.sql" > "$OUT/recriar_cron.log" 2>&1; INFO "recriação manual dos jobs no destino (como postgres): saída $?"
  psql -X -w -h "$D_DB_HOST" -p "$D_DB_PORT" -U supabase_admin -d postgres -q -c "\copy (select coalesce(jobname,'#'||jobid::text) as jobname, schedule, command, active, username, database from cron.job order by 1) to '$W/cron_d.csv' csv header"
  T R4 "pg_cron: comparação job a job após recriar manualmente (saída 0)" 0 "$(python3 -I "$E/cron_compare.py" "$W/cron_o.csv" "$W/cron_d.csv" > "$OUT/cron_compare.log" 2>&1; echo $?)"
fi
cp "$W/roles_o.txt" /dev/null
qd "$Q" | sed "s/bortys_worker,//" > "$W/roles_d2.txt"; INFO "papéis do destino após restauração iguais aos da origem? $(diff "$W/roles_o.txt" "$W/roles_d2.txt" >/dev/null && echo sim || echo NAO)"
T R5 "propriedade: dono de public.customers e de auth.users iguais aos da origem" "$(qo "select pg_get_userbyid(c.relowner) from pg_class c where c.oid='public.customers'::regclass" | tr -d '\n'):$(qo "select pg_get_userbyid(c.relowner) from pg_class c where c.oid='auth.users'::regclass" | tr -d '\n')" \
  "$(qd "select pg_get_userbyid(c.relowner) from pg_class c where c.oid='public.customers'::regclass" | tr -d '\n'):$(qd "select pg_get_userbyid(c.relowner) from pg_class c where c.oid='auth.users'::regclass" | tr -d '\n')"

# ---------------- 5. Auth, Storage e pg_cron depois da restauração ----------------
sleep 31
login() { http -X POST "$D_API/auth/v1/token?grant_type=password" -H "apikey: $D_ANON" -H 'Content-Type: application/json' -d "{\"email\":\"$1\",\"password\":\"$SENHA_TESTE\"}"; }
T A1 "login por senha, usuário 1, GoTrue do DESTINO (HTTP)" 200 "$(login teste1@example.com)"; TOKD="$(jq -r '.access_token // empty' "$W/body")"
T A2 "login por senha, usuário 2, GoTrue do DESTINO (HTTP)" 200 "$(login teste2@example.com)"
FIDD="$(curl -s "$D_API/auth/v1/user" -H "apikey: $D_ANON" -H "Authorization: Bearer $TOKD" | jq -r '.factors[0].id // empty')"
T A3 "fator TOTP presente no destino com o mesmo id" "$FID" "$FIDD"
http -X POST "$D_API/auth/v1/factors/$FIDD/challenge" -H "apikey: $D_ANON" -H "Authorization: Bearer $TOKD" >/dev/null; CID2="$(jq -r '.id // empty' "$W/body")"
T A4 "TOTP verificado no destino com o MESMO segredo (HTTP)" 200 "$(http -X POST "$D_API/auth/v1/factors/$FIDD/verify" -H "apikey: $D_ANON" -H "Authorization: Bearer $TOKD" -H 'Content-Type: application/json' -d "{\"challenge_id\":\"$CID2\",\"code\":\"$(totp "$SEG")\"}")"
T A5 "senha errada continua recusada no destino (HTTP)" 400 "$(http -X POST "$D_API/auth/v1/token?grant_type=password" -H "apikey: $D_ANON" -H 'Content-Type: application/json' -d '{"email":"teste1@example.com","password":"errada-errada-1"}')"
T S4 "metadado do objeto restaurado em storage.objects" 1 "$(qd "select count(*) from storage.objects where bucket_id='teste'")"
BIN1="$(http -X GET "$D_API/storage/v1/object/teste/arq.txt" -H "apikey: $D_SRV" -H "Authorization: Bearer $D_SRV")"
INFO "download ANTES do reenvio (binário não faz parte do backup): HTTP $BIN1 (esperado: erro, não 200 com o conteúdo original)"
T S5 "binário NÃO restaurado: download antes do reenvio não devolve o conteúdo" 0 "$([ "$BIN1" = 200 ] && [ "$(sha256sum < "$W/body" | cut -d' ' -f1)" = "$(sha256sum < "$W/arq.txt" | cut -d' ' -f1)" ] && echo 1 || echo 0)"
T S6 "reenvio do binário ao Storage do destino, com upsert (HTTP)" 200 "$(http -X POST "$D_API/storage/v1/object/teste/arq.txt" -H "apikey: $D_SRV" -H "Authorization: Bearer $D_SRV" -H 'x-upsert: true' -H 'Content-Type: text/plain' --data-binary @"$W/arq.txt")"
T S7 "teste de INTEGRAÇÃO após reenvio: download com conteúdo igual" "$HASH" "$(curl -s "$D_API/storage/v1/object/teste/arq.txt" -H "apikey: $D_SRV" -H "Authorization: Bearer $D_SRV" | sha256sum | cut -d' ' -f1)"

# ---------------- 6. destino novo (volumes novos) e segunda restauração ----------------
SB "$W/destino" stop --no-backup > "$OUT/stop_destino.log" 2>&1; iniciar "$W/destino"; carregar D "$W/destino"
printf '%s:%s:*:postgres:%s\n%s:%s:*:supabase_admin:%s\n%s:%s:*:postgres:%s\n%s:%s:*:supabase_admin:%s\n' \
  "$O_DB_HOST" "$O_DB_PORT" "$O_PASS" "$O_DB_HOST" "$O_DB_PORT" "$O_PASS" "$D_DB_HOST" "$D_DB_PORT" "$D_PASS" "$D_DB_HOST" "$D_DB_PORT" "$D_PASS" > "$W/pgpass"
T V12 "destino recriado sem usuários antes da 2ª restauração" 0 "$(qd 'select count(*) from auth.users')"
restaurar r2; RC2=$?
T R6 "restauração repetida em destino novo: dados aprovados (saída 0 ou 4)" 1 "$([ $RC2 = 0 ] || [ $RC2 = 4 ] && echo 1 || echo 0)"
T R7 "restaurar de novo sobre banco já restaurado é recusado (saída 3)" 3 "$(restaurar r3 >/dev/null 2>&1; echo $?)"
# a origem continua íntegra e ligada
T V13 "origem continua com os usuários de teste" 2 "$(qo "select count(*) from auth.users")"

SB "$W/origem" stop --no-backup > "$OUT/stop_origem.log" 2>&1; SB "$W/destino" stop --no-backup >> "$OUT/stop_destino.log" 2>&1
NOKS="$(grep -cE '^[A-Z][0-9]+ +OK ' "$R")"; NFAL="$(grep -cE '^[A-Z][0-9]+ +FALHA ' "$R")"
echo "=== RESUMO: $NOKS OK, $NFAL FALHA" | tee -a "$R"; [ "$NFAL" = 0 ]
