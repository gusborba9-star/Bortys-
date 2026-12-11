-- Impressão digital SOMENTE LEITURA do esquema. Rode igual no banco local (migrations aplicadas) e no hospedado
-- (via MCP/SQL Editor, apenas SELECT) e compare com `python3 tools/drift_check.py compare`.
-- Não lê dados de negócio: só catálogo do sistema. Nomes de dono e de papel do provedor não entram.
with fn as (
  select n.nspname || '.' || p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')' as k,
         md5(regexp_replace(regexp_replace(pg_get_functiondef(p.oid), '--[^\n]*', '', 'g'), '\s+', ' ', 'g')) as h,  -- comentários de linha não contam
         concat_ws(',',
           case when has_function_privilege('anon', p.oid, 'execute') then 'anon' end,
           case when has_function_privilege('authenticated', p.oid, 'execute') then 'authenticated' end,
           case when has_function_privilege('service_role', p.oid, 'execute') then 'service_role' end) as acl
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
  where n.nspname in ('public', 'app') and p.prokind in ('f', 'p')
    and not exists (select 1 from pg_depend d where d.objid = p.oid and d.deptype = 'e')
), col as (
  select table_schema || '.' || table_name || '.' || column_name as k,
         data_type || ':' || is_nullable || ':' || coalesce(regexp_replace(column_default, '\s+', ' ', 'g'), '') as h
  from information_schema.columns where table_schema in ('public', 'app')
), con as (
  select n.nspname || '.' || c.relname || '.' || k.conname as k,
         md5(regexp_replace(pg_get_constraintdef(k.oid), '\s+', ' ', 'g')) as h
  from pg_constraint k join pg_class c on c.oid = k.conrelid join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('public', 'app')
), idx as (
  select schemaname || '.' || indexname as k, md5(regexp_replace(indexdef, '\s+', ' ', 'g')) as h
  from pg_indexes where schemaname in ('public', 'app')
), trg as (
  select n.nspname || '.' || c.relname || '.' || t.tgname as k,
         md5(regexp_replace(pg_get_triggerdef(t.oid), '\s+', ' ', 'g')) as h
  from pg_trigger t join pg_class c on c.oid = t.tgrelid join pg_namespace n on n.oid = c.relnamespace
  where not t.tgisinternal and n.nspname in ('public', 'app')
), pol as (
  select schemaname || '.' || tablename || '.' || policyname as k,
         md5(concat_ws('|', cmd, roles::text, regexp_replace(coalesce(qual, ''), '\s+', ' ', 'g'), regexp_replace(coalesce(with_check, ''), '\s+', ' ', 'g'))) as h
  from pg_policies where schemaname in ('public', 'app')
), rls as (
  select n.nspname || '.' || c.relname as k, c.relrowsecurity::text || ':' || c.relforcerowsecurity::text as h
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('public', 'app') and c.relkind = 'r'
), tgrant as (
  select table_schema || '.' || table_name || '.' || grantee || '.' || privilege_type as k, 'x' as h
  from information_schema.role_table_grants
  where table_schema in ('public', 'app') and grantee in ('anon', 'authenticated', 'service_role')
)
select jsonb_build_object(
  'functions', (select coalesce(jsonb_object_agg(k, h || '|' || acl), '{}') from fn),
  'columns', (select coalesce(jsonb_object_agg(k, h), '{}') from col),
  'constraints', (select coalesce(jsonb_object_agg(k, h), '{}') from con),
  'indexes', (select coalesce(jsonb_object_agg(k, h), '{}') from idx),
  'triggers', (select coalesce(jsonb_object_agg(k, h), '{}') from trg),
  'policies', (select coalesce(jsonb_object_agg(k, h), '{}') from pol),
  'rls', (select coalesce(jsonb_object_agg(k, h), '{}') from rls),
  'table_grants', (select coalesce(jsonb_object_agg(k, h), '{}') from tgrant)
) as fingerprint;
