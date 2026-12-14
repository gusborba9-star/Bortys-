-- Gera SQL de reaplicação dos papéis (atributos e participação, SEM senha). Somente leitura.
-- Conjunto = os 7 papéis fixos + donos + grantees de ACL/default ACL (base) + FECHO TRANSITIVO das participações: todo papel concedido (direta ou
-- indiretamente) a um papel do conjunto, exceto pg_* e postgres. É o mesmo conjunto que o verify.sql compara.
-- Limite documentado: papéis que são apenas MEMBROS de um papel do conjunto (sentido inverso) não entram; papéis internos pg_* e postgres nunca entram.
-- Papéis que JÁ existem no destino NÃO são alterados aqui (o restore_verify.sh confere e interrompe se divergirem).
-- Participação: só entre papéis do conjunto (uma participação para papel fora do conjunto apareceria como divergência no verify.sql).
select '-- papéis necessários ao restore (sem senha). Criados só se não existirem.';
with recursive base as (select oid, rolname from pg_roles where rolname !~ '^pg_' and rolname <> 'postgres'
 and (rolname in ('anon','authenticated','service_role','authenticator','bortys_worker','supabase_auth_admin','supabase_storage_admin')
   or oid in (select (aclexplode(coalesce(nspacl, acldefault('n', nspowner)))).grantee from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))
   or oid in (select (aclexplode(c.relacl)).grantee from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and c.relacl is not null)
   or oid in (select (aclexplode(p.proacl)).grantee from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and p.proacl is not null)
   or oid in (select (aclexplode(d.defaclacl)).grantee from pg_default_acl d)
   or oid in (select nspowner from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))   -- donos de objetos (inclusive superusuários da plataforma, recriados SEM superusuário e SEM login)
   or oid in (select c.relowner from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
   or oid in (select p.proowner from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
   or oid in (select t.typowner from pg_type t join pg_namespace n on n.oid = t.typnamespace where n.nspname in ('public','app','auth','storage')))),
 cl(oid) as (select oid from base union select m.roleid from pg_auth_members m join cl on cl.oid = m.member join pg_roles x on x.oid = m.roleid where x.rolname !~ '^pg_' and x.rolname <> 'postgres'),
 sel as (select r.oid, r.rolname from pg_roles r where r.oid in (select oid from base))
select format('do $r$ begin if not exists (select 1 from pg_roles where rolname = %L) then create role %I %s %s %s %s %s connection limit %s; end if; end $r$;',
  r.rolname, r.rolname, case when r.rolcanlogin and not r.rolsuper then 'login' else 'nologin' end, case when r.rolinherit then 'inherit' else 'noinherit' end,
  case when r.rolcreaterole and not r.rolsuper then 'createrole' else 'nocreaterole' end, case when r.rolcreatedb and not r.rolsuper then 'createdb' else 'nocreatedb' end,
  case when r.rolbypassrls and not r.rolsuper then 'bypassrls' else 'nobypassrls' end, r.rolconnlimit)
from pg_roles r join sel s on s.oid = r.oid order by r.rolname;
with recursive base as (select oid, rolname from pg_roles where rolname !~ '^pg_' and rolname <> 'postgres'
 and (rolname in ('anon','authenticated','service_role','authenticator','bortys_worker','supabase_auth_admin','supabase_storage_admin')
   or oid in (select (aclexplode(coalesce(nspacl, acldefault('n', nspowner)))).grantee from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))
   or oid in (select (aclexplode(c.relacl)).grantee from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and c.relacl is not null)
   or oid in (select (aclexplode(p.proacl)).grantee from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and p.proacl is not null)
   or oid in (select (aclexplode(d.defaclacl)).grantee from pg_default_acl d)
   or oid in (select nspowner from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))   -- donos de objetos (inclusive superusuários da plataforma, recriados SEM superusuário e SEM login)
   or oid in (select c.relowner from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
   or oid in (select p.proowner from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
   or oid in (select t.typowner from pg_type t join pg_namespace n on n.oid = t.typnamespace where n.nspname in ('public','app','auth','storage')))),
 cl(oid) as (select oid from base union select m.roleid from pg_auth_members m join cl on cl.oid = m.member join pg_roles x on x.oid = m.roleid where x.rolname !~ '^pg_' and x.rolname <> 'postgres'),
 sel as (select r.oid, r.rolname from pg_roles r where r.oid in (select oid from base))
select format('grant %I to %I;', pg_get_userbyid(m.roleid), pg_get_userbyid(m.member)) from pg_auth_members m
 where m.member in (select oid from sel) and m.roleid in (select oid from sel) order by 1;
