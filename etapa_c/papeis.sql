-- Gera SQL de reaplicação dos papéis (atributos e participação, SEM senha). Somente leitura.
select '-- papéis necessários ao restore (sem senha). Criados só se não existirem.';
select format('do $r$ begin if not exists (select 1 from pg_roles where rolname = %L) then create role %I %s %s %s %s %s connection limit %s; end if; end $r$;',
  rolname, rolname, case when rolcanlogin and not rolsuper then 'login' else 'nologin' end, case when rolinherit then 'inherit' else 'noinherit' end,
  case when rolcreaterole and not rolsuper then 'createrole' else 'nocreaterole' end, case when rolcreatedb and not rolsuper then 'createdb' else 'nocreatedb' end,
  case when rolbypassrls and not rolsuper then 'bypassrls' else 'nobypassrls' end, rolconnlimit)
from pg_roles where rolname !~ '^pg_' and rolname <> 'postgres'
 and (rolname in ('anon','authenticated','service_role','authenticator','bortys_worker','supabase_auth_admin','supabase_storage_admin')
   or oid in (select (aclexplode(coalesce(nspacl, acldefault('n', nspowner)))).grantee from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))
   or oid in (select (aclexplode(c.relacl)).grantee from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and c.relacl is not null)
   or oid in (select (aclexplode(p.proacl)).grantee from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and p.proacl is not null)
   or oid in (select (aclexplode(d.defaclacl)).grantee from pg_default_acl d)
   or oid in (select nspowner from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))   -- donos de objetos (inclusive superusuários da plataforma, recriados SEM superusuário e SEM login)
   or oid in (select c.relowner from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
   or oid in (select p.proowner from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
   or oid in (select t.typowner from pg_type t join pg_namespace n on n.oid = t.typnamespace where n.nspname in ('public','app','auth','storage')))
order by rolname;
select format('grant %I to %I;', pg_get_userbyid(m.roleid), pg_get_userbyid(m.member)) from pg_auth_members m
 where pg_get_userbyid(m.member) in ('authenticator','supabase_auth_admin','supabase_storage_admin','bortys_worker','anon','authenticated','service_role')
   and pg_get_userbyid(m.roleid) !~ '^pg_' order by 1;
