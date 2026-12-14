#!/usr/bin/env bash
# Prova que a verificação DETECTA alterações: aplica uma alteração por vez (dentro de uma transação que é desfeita) no banco
# restaurado e confere se a saída de verify.sql deixa de ser idêntica à da origem. Mais um controle sem alteração (precisa ser igual).
#   PGHOST/PGPORT/PGUSER/PGDATABASE/PGPASSFILE do banco RESTAURADO descartável; AGE_IDENTITY_FILE; $1 = pasta da cópia
set -uo pipefail
IN="${1:?pasta da cópia}"; HERE="$(cd "$(dirname "$0")/.." && pwd)"; BIN="${PG_BIN:-/usr/lib/postgresql/16/bin}"
W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
age -d -i "$AGE_IDENTITY_FILE" -o "$W/origem.txt" "$IN/verificacao_origem.txt.age"
P=("$BIN/psql" -X -w -q -At -F '|' -v ON_ERROR_STOP=1)
# a comparação usa a MESMA normalização do restore_verify.sh (modo banco_vazio: papel superusuário na origem não é comparável em PostgreSQL puro)
python3 -I "$HERE/papeis_confere.py" norm "$W/origem.txt" "$W/origem.txt" banco_vazio > "$W/origem.n" 2>/dev/null
run() { { echo "begin;"; echo "$1"; cat "$HERE/verify.sql"; echo "rollback;"; } | "${P[@]}" > "$W/saida.raw" 2> "$W/erro.txt"; python3 -I "$HERE/papeis_confere.py" norm "$W/saida.raw" "$W/origem.txt" banco_vazio > "$W/saida.txt" 2>/dev/null; }
ok=0; falha=0
check() { # rótulo, esperado(diff|igual), sql
  run "$3"; if [ -s "$W/erro.txt" ] && grep -q ERROR "$W/erro.txt"; then echo "ERRO NO ENSAIO [$1]: $(head -c 200 "$W/erro.txt")"; falha=$((falha+1)); return; fi
  if diff -q "$W/origem.n" "$W/saida.txt" >/dev/null; then r=igual; else r=diff; fi
  if [ "$r" = "$2" ]; then ok=$((ok+1)); printf '  ok   %-58s -> %s\n' "$1" "$r"; else falha=$((falha+1)); printf '  FALHA %-57s -> %s (esperado %s)\n' "$1" "$r" "$2"; fi
}
check "controle: nenhuma alteração" igual "do \$\$ begin null; end \$\$;"
check "auth.users: hash de senha de uma conta" diff "update auth.users set encrypted_password = encrypted_password || 'x' where id = (select id from auth.users order by id limit 1);"
check "auth.users: metadados do usuário" diff "update auth.users set raw_user_meta_data = raw_user_meta_data || '{\"x\":1}' where id = (select id from auth.users order by id limit 1);"
check "auth.users: e-mail confirmado muda (coluna gerada confirmed_at)" diff "update auth.users set email_confirmed_at = email_confirmed_at + interval '1 second' where id = (select id from auth.users order by id limit 1);"
check "auth.users: uma conta a menos" diff "delete from auth.users where id = (select id from auth.users order by id desc limit 1);"
check "auth.identities: dados da identidade" diff "update auth.identities set identity_data = identity_data || '{\"x\":1}' where id = (select id from auth.identities order by id limit 1);"
check "auth.mfa_factors: segredo TOTP" diff "update auth.mfa_factors set secret = secret || 'x';"
check "auth.mfa_factors: fator removido" diff "delete from auth.mfa_factors;"
check "auth.mfa_challenges: desafio alterado" diff "update auth.mfa_challenges set verified_at = now();"
check "auth.sessions: sessão alterada" diff "update auth.sessions set aal = 'aal2' where id = (select id from auth.sessions order by id limit 1);"
check "auth.refresh_tokens: token revogado" diff "update auth.refresh_tokens set revoked = true where id = (select id from auth.refresh_tokens order by id limit 1);"
check "auth.audit_log_entries: payload" diff "update auth.audit_log_entries set payload = '{\"action\":\"x\"}' where id = (select id from auth.audit_log_entries order by id limit 1);"
check "storage.buckets: bucket novo" diff "insert into storage.buckets (id, name) values ('novo', 'novo');"
check "storage.buckets: configuração (public)" diff "update storage.buckets set public = true;"
check "storage.objects: metadados do objeto" diff "update storage.objects set metadata = '{\"size\": 4}';"
check "supabase_migrations: registro do ledger removido" diff "delete from supabase_migrations.schema_migrations where version = (select max(version) from supabase_migrations.schema_migrations);"
check "public: uma célula de um cliente" diff "update public.customers set name = name || '!' where id = (select id from public.customers order by id limit 1);"
check "public: um cliente a menos" diff "delete from public.customers where id = (select id from public.customers order by id desc limit 1);"
check "estrutura auth: default de coluna" diff "alter table auth.users alter column phone set default 'x';"
check "estrutura auth: índice removido" diff "drop index auth.users_instance_id_idx;"
check "estrutura auth: restrição removida" diff "alter table auth.users drop constraint users_phone_key;"
check "estrutura public: política RLS removida" diff "do \$\$ declare p record; begin select * into p from pg_policies where schemaname='public' limit 1; execute format('drop policy %I on %I.%I', p.policyname, p.schemaname, p.tablename); end \$\$;"
check "estrutura public: RLS desligado" diff "alter table public.customers disable row level security;"
check "permissão: revoga select de auth.users" diff "revoke select on auth.users from supabase_auth_admin;"
check "permissão: concede em storage.objects" diff "grant delete on storage.objects to anon;"
check "permissão: execute de função em public" diff "do \$\$ declare f oid; begin select p.oid into f from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='public' and has_function_privilege('authenticated', p.oid, 'execute') limit 1; execute format('revoke execute on function %s from authenticated', f::regprocedure); end \$\$;"
check "papel: atributo bypassrls em authenticator" diff "alter role authenticator bypassrls;"
check "papel FORA dos sete (bortys_dono, dono dos objetos): atributo createdb" diff "alter role bortys_dono nocreatedb;"
check "papel FORA dos sete (bortys_dono): participação em anon" diff "revoke anon from bortys_dono;"
check "papel FORA dos sete (bortys_dono): atributo connection limit" diff "alter role bortys_dono connection limit 7;"
check "extensão de usuário: SCHEMA diferente (btree_gist movida)" diff "create schema ext_outro; alter extension btree_gist set schema ext_outro;"
check "extensão de usuário: VERSÃO diferente (btree_gist 9.9 no catálogo)" diff "update pg_extension set extversion = '9.9' where extname = 'btree_gist';"
check "papel TRANSITIVO (só membership): worker deixa de ser membro de bortys_grupo_teste" diff "revoke bortys_grupo_teste from bortys_worker;"
check "papel TRANSITIVO encadeado: bortys_grupo_pai deixa de ser concedido a bortys_grupo_teste" diff "revoke bortys_grupo_pai from bortys_grupo_teste;"
check "papel TRANSITIVO: atributo createdb em bortys_grupo_teste" diff "alter role bortys_grupo_teste createdb;"
check "papel TRANSITIVO: connection limit em bortys_grupo_pai" diff "alter role bortys_grupo_pai connection limit 3;"
check "papel: participação removida" diff "revoke anon from authenticator;"
check "padrão: default ACL nova" diff "alter default privileges in schema public grant select on tables to anon;"
check "extensão: uma a menos" diff "drop extension btree_gist cascade;"
check "propriedade: dono de tabela do negócio muda" diff "alter table public.customers owner to anon;"
check "propriedade: dono de schema app muda" diff "alter schema app owner to anon;"
check "propriedade: dono de tabela do Auth muda" diff "alter table auth.users owner to postgres;"
check "propriedade: dono de função SECURITY DEFINER muda" diff "do \$\$ declare f oid; begin select p.oid into f from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='public' and p.prosecdef limit 1; execute format('alter function %s owner to anon', f::regprocedure); end \$\$;"
check "função: SECURITY DEFINER vira INVOKER" diff "do \$\$ declare f oid; begin select p.oid into f from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='public' and p.prosecdef limit 1; execute format('alter function %s security invoker', f::regprocedure); end \$\$;"
check "função: search_path de função alterado" diff "do \$\$ declare f oid; begin select p.oid into f from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname='public' and p.prosecdef limit 1; execute format('alter function %s set search_path = public, pg_temp', f::regprocedure); end \$\$;"
check "dados: uma de duas linhas idênticas removida" diff "delete from public.zz_duplicatas where ctid = (select ctid from public.zz_duplicatas where a = 1 limit 1);"
check "dados: linha idêntica a mais (duplicata)" diff "insert into public.zz_duplicatas values (1, 'x');"
check "dados: troca o conteúdo de duas linhas, mesma contagem" diff "update public.zz_duplicatas set b = case when a = 1 then 'y' else b end where a = 1;"
SEQ_ANTES="$("${P[@]}" -c "select last_value from auth.refresh_tokens_id_seq")"   # setval não volta com rollback: guardar e repor
check "sequência: valor abaixo do maior id" diff "select setval('auth.refresh_tokens_id_seq', 1); update auth.refresh_tokens set id = id where false;"
"${P[@]}" -c "select setval('auth.refresh_tokens_id_seq', $SEQ_ANTES)" >/dev/null
check "controle final: nada ficou alterado pelo próprio ensaio" igual "do \$\$ begin null; end \$\$;"
echo "resultado: $ok ok, $falha falhas"; [ "$falha" = 0 ]
