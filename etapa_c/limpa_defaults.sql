-- Zera os default privileges de SCHEMA de public/app no destino, imediatamente antes do pg_restore criar os objetos.
-- No Supabase local, quem restaura (supabase_admin) e o dono original (postgres) têm defaults que dão grants a anon/authenticated/service_role;
-- a origem do Bortys não os tem. Sem isto, os objetos nascem com grants que a origem não possui (achado no Supabase CLI real, execuções de CI).
-- Os defaults da origem são reaplicados no fim pelo acl_plataforma.sql. Nunca toca objetos já existentes.
do $x$ declare r record; begin
  for r in select pg_get_userbyid(d.defaclrole) as ro, n.nspname as sc, d.defaclobjtype as t, a.grantee as g
           from pg_default_acl d join pg_namespace n on n.oid = d.defaclnamespace cross join lateral aclexplode(d.defaclacl) a
           where n.nspname in ('public', 'app') and d.defaclobjtype in ('r', 'S', 'f') and a.grantee <> d.defaclrole loop
    execute format('alter default privileges for role %I in schema %I revoke all on %s from %s', r.ro, r.sc,
                   case r.t when 'r' then 'tables' when 'S' then 'sequences' else 'functions' end, case when r.g = 0 then 'public' else quote_ident(pg_get_userbyid(r.g)) end);
  end loop;
end $x$;
