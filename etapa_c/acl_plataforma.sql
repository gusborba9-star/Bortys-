-- Permissões de auth, storage, supabase_migrations e extensions, como SQL de reaplicação (public e app já vêm no dump deles). Somente leitura.
select '-- permissões da plataforma';
select format('grant %s on schema %I to %s;', a.privilege_type, n.nspname, case when a.grantee = 0 then 'public' else quote_ident(pg_get_userbyid(a.grantee)) end)
  from pg_namespace n cross join lateral aclexplode(coalesce(n.nspacl, acldefault('n', n.nspowner))) a
 where n.nspname in ('auth','storage','supabase_migrations','extensions') and a.grantee <> n.nspowner order by 1;
select format('grant %s on %s %I.%I to %s;', a.privilege_type, case when c.relkind = 'S' then 'sequence' else 'table' end, n.nspname, c.relname,
              case when a.grantee = 0 then 'public' else quote_ident(pg_get_userbyid(a.grantee)) end)
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  cross join lateral aclexplode(coalesce(c.relacl, acldefault((case when c.relkind = 'S' then 's' else 'r' end)::"char", c.relowner))) a
 where n.nspname in ('auth','storage','supabase_migrations') and c.relkind in ('r','p','S') and a.grantee <> c.relowner order by 1;
select format('grant execute on function %s to %s;', p.oid::regprocedure, case when a.grantee = 0 then 'public' else quote_ident(pg_get_userbyid(a.grantee)) end)
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace cross join lateral aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a
 where n.nspname in ('auth','storage') and a.grantee <> p.proowner order by 1;
-- Zera, no destino, os default privileges de schema de public/app (o Supabase local cria public com grants a anon/authenticated/service_role
-- por padrão; a origem do Bortys os remove). Sem isto, objetos criados pelo pg_restore nascem com grants que a origem não tem (achado no Supabase CLI real).
select $limpa$do $x$ declare r record; begin
  for r in select pg_get_userbyid(d.defaclrole) as ro, d.defaclrole as roid, n.nspname as sc, d.defaclobjtype as t, a.grantee as g
           from pg_default_acl d join pg_namespace n on n.oid = d.defaclnamespace cross join lateral aclexplode(d.defaclacl) a
           where n.nspname in ('public', 'app') and d.defaclobjtype in ('r', 'S', 'f') and a.grantee <> d.defaclrole loop
    execute format('alter default privileges for role %I in schema %I revoke all on %s from %s', r.ro, r.sc,
                   case r.t when 'r' then 'tables' when 'S' then 'sequences' else 'functions' end, case when r.g = 0 then 'public' else quote_ident(pg_get_userbyid(r.g)) end);
  end loop;
end $x$;$limpa$;
select format('do $x$ begin if exists (select 1 from pg_roles where rolname = %L) then execute %L; end if; end $x$;', pg_get_userbyid(d.defaclrole),
         format('alter default privileges for role %I in schema %I grant %s on %s to %s', pg_get_userbyid(d.defaclrole), n.nspname, a.privilege_type,
                case d.defaclobjtype when 'r' then 'tables' when 'S' then 'sequences' else 'functions' end,
                case when a.grantee = 0 then 'public' else quote_ident(pg_get_userbyid(a.grantee)) end))
  from pg_default_acl d join pg_namespace n on n.oid = d.defaclnamespace cross join lateral aclexplode(d.defaclacl) a
 where n.nspname in ('auth','storage','supabase_migrations','extensions','public','app') and a.grantee <> d.defaclrole and d.defaclobjtype in ('r','S','f') order by 1;
-- padrões globais (sem esquema): "nada executável por padrão" e o que mais tiver sido concedido
select format('do $x$ begin if exists (select 1 from pg_roles where rolname = %L) then execute %L; end if; end $x$;', pg_get_userbyid(d.defaclrole),
         format('alter default privileges for role %I revoke execute on functions from public', pg_get_userbyid(d.defaclrole)))
  from pg_default_acl d where d.defaclnamespace = 0 and d.defaclobjtype = 'f' and not exists (select 1 from aclexplode(d.defaclacl) a where a.grantee = 0) order by 1;
select format('do $x$ begin if exists (select 1 from pg_roles where rolname = %L) then execute %L; end if; end $x$;', pg_get_userbyid(d.defaclrole),
         format('alter default privileges for role %I grant %s on %s to %s', pg_get_userbyid(d.defaclrole), a.privilege_type,
                case d.defaclobjtype when 'r' then 'tables' when 'S' then 'sequences' else 'functions' end, case when a.grantee = 0 then 'public' else quote_ident(pg_get_userbyid(a.grantee)) end))
  from pg_default_acl d cross join lateral aclexplode(d.defaclacl) a
 where d.defaclnamespace = 0 and d.defaclobjtype in ('r','S','f') and a.grantee <> d.defaclrole order by 1;
