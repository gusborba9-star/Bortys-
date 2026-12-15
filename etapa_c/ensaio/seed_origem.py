"""Monta a ORIGEM do ensaio: roles tipo Supabase, auth/storage reais (sem dados), as 71 migrations do repositório,
dados sintéticos de negócio (reuso do seed dos testes) e contas/MFA/sessões/tokens sintéticos. Só banco descartável."""
import os, pathlib, sys
REPO = pathlib.Path(sys.argv[1]); sys.path.insert(0, str(REPO / "tests"))
import conftest as C  # noqa
from conftest import Db, install, seed, OWNER_ROLE, SUPABASE_ROLES, SUPABASE_DEFAULTS

DDL = pathlib.Path(__file__).with_name("plataforma_ddl_real.sql").read_text(encoding="utf-8")
root = Db("postgres"); root.admin(SUPABASE_ROLES)
root.admin(f"create database origem owner {OWNER_ROLE}")
db = Db("origem")
for r, opt in [("authenticator", "login noinherit"), ("supabase_auth_admin", "login"), ("supabase_storage_admin", "login")]:
    root.admin(f"do $$ begin if not exists (select 1 from pg_roles where rolname='{r}') then create role {r} {opt}; end if; end $$")
root.admin("grant anon, authenticated, service_role to authenticator")
db.admin("create schema if not exists extensions; create extension if not exists btree_gist schema extensions")
db.admin(DDL)
db.admin("""
grant usage on schema auth to anon, authenticated, service_role, supabase_auth_admin;
grant all on all tables in schema auth to supabase_auth_admin; grant all on all sequences in schema auth to supabase_auth_admin;
grant usage on schema storage to anon, authenticated, service_role, supabase_storage_admin;
grant all on all tables in schema storage to supabase_storage_admin;
grant select on storage.objects, storage.buckets to authenticated, anon;
grant execute on function auth.uid(), auth.role(), auth.jwt() to anon, authenticated, service_role;
alter default privileges in schema auth grant all on tables to supabase_auth_admin;
alter default privileges in schema storage grant select on tables to authenticated;
""")
with db.owner() as conn:
    conn.execute(SUPABASE_DEFAULTS)
install(db); world = seed(db)
a = world["A"]["tenant"]
db.admin("insert into public.customers (tenant_id, name) select %s, 'Cliente de volume ' || n from generate_series(1, 1500) n", [a])
db.admin("""
insert into auth.users (instance_id, id, aud, role, email, encrypted_password, email_confirmed_at, created_at, updated_at, raw_app_meta_data, raw_user_meta_data, last_sign_in_at, confirmation_token, recovery_token, email_change_token_new, email_change)
select '00000000-0000-0000-0000-000000000000', ('00000000-0000-4000-8000-0000000000' || lpad(n::text, 2, '0'))::uuid, 'authenticated', 'authenticated',
       'conta' || n || '@exemplo.invalid', '$2a$10$' || md5('s' || n) || md5('t' || n), now() - n * interval '1 day', now() - n * interval '9 day', now(),
       '{"provider":"email","providers":["email"]}', jsonb_build_object('nome', 'Conta ' || n), now() - n * interval '1 hour', '', '', '', ''
from generate_series(1, 8) n;
insert into auth.identities (provider_id, user_id, identity_data, provider, last_sign_in_at, created_at, updated_at)
select id::text, id, jsonb_build_object('sub', id::text, 'email', email, 'email_verified', true), 'email', now(), now(), now() from auth.users;
insert into auth.sessions (id, user_id, created_at, updated_at, aal, user_agent, ip)
select gen_random_uuid(), id, now(), now(), 'aal1', 'agente-' || left(id::text, 4), '10.0.0.1' from auth.users limit 3;
insert into auth.refresh_tokens (instance_id, token, user_id, revoked, created_at, updated_at, session_id)
select '00000000-0000-0000-0000-000000000000', md5(s.id::text), s.user_id::text, false, now(), now(), s.id from auth.sessions s;
insert into auth.mfa_amr_claims (session_id, created_at, updated_at, authentication_method, id) select id, now(), now(), 'password', gen_random_uuid() from auth.sessions;
insert into auth.mfa_factors (id, user_id, friendly_name, factor_type, status, created_at, updated_at, secret)
select gen_random_uuid(), id, 'celular', 'totp', 'verified', now(), now(), 'SEGREDO' || md5(id::text) from auth.users limit 1;
insert into auth.mfa_challenges (id, factor_id, created_at, ip_address) select gen_random_uuid(), id, now(), '10.0.0.1' from auth.mfa_factors;
insert into auth.audit_log_entries (instance_id, id, payload, created_at, ip_address) select '00000000-0000-0000-0000-000000000000', gen_random_uuid(), '{"action":"login"}', now(), '10.0.0.1' from generate_series(1, 20);
insert into auth.schema_migrations (version) values ('20171026211738'), ('20171026211808');
insert into storage.buckets (id, name) values ('docs', 'docs');
insert into storage.objects (bucket_id, name, metadata) values ('docs', 'a/b.txt', '{"size": 3}');
insert into storage.migrations (id, name, hash) values (1, 'create-migrations-table', 'abc');
""")
ledger = sorted(p.name for p in (REPO / "supabase" / "migrations").glob("*.sql"))
for n in ledger:
    db.admin("insert into supabase_migrations.schema_migrations (version, name) values (%s, %s)", [n.split("_", 1)[0], n[len(n.split("_", 1)[0]) + 1:-4]])
print("origem pronta:", db.admin("select count(*) from public.customers")[0][0], "clientes;", len(ledger), "migrations no ledger")
