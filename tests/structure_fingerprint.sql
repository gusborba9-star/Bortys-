with ns as (select oid, nspname from pg_namespace where nspname in ('public','app')),
items(kind, item) as (
  select 'tables', format('%s.%s kind=%s rls=%s force=%s opts=%s', n.nspname, c.relname, c.relkind, c.relrowsecurity, c.relforcerowsecurity, coalesce(c.reloptions::text,''))
    from pg_class c join ns n on n.oid=c.relnamespace where c.relkind in ('r','p','v','m','S','f')
  union all select 'columns', format('%s.%s.%s %s notnull=%s default=%s gen=%s ident=%s', n.nspname, c.relname, a.attname, format_type(a.atttypid,a.atttypmod), a.attnotnull, coalesce(pg_get_expr(d.adbin,d.adrelid),''), a.attgenerated, a.attidentity)
    from pg_class c join ns n on n.oid=c.relnamespace join pg_attribute a on a.attrelid=c.oid and a.attnum>0 and not a.attisdropped
    left join pg_attrdef d on d.adrelid=c.oid and d.adnum=a.attnum where c.relkind in ('r','p','v','m')
  union all select 'constraints', format('%s.%s %s %s', n.nspname, c.relname, k.conname, pg_get_constraintdef(k.oid))
    from pg_constraint k join pg_class c on c.oid=k.conrelid join ns n on n.oid=c.relnamespace where k.contype <> 'n'
  union all select 'indexes', pg_get_indexdef(i.indexrelid)
    from pg_index i join pg_class c on c.oid=i.indrelid join ns n on n.oid=c.relnamespace
  union all select 'functions', format('%s.%s(%s) ret=%s secdef=%s vol=%s cfg=%s lang=%s src=%s', n.nspname, p.proname, pg_get_function_identity_arguments(p.oid), pg_get_function_result(p.oid), p.prosecdef, p.provolatile, coalesce(p.proconfig::text,''), l.lanname, md5(p.prosrc))
    from pg_proc p join ns n on n.oid=p.pronamespace join pg_language l on l.oid=p.prolang
    where not exists (select 1 from pg_depend x where x.objid=p.oid and x.deptype='e')
  union all select 'triggers', pg_get_triggerdef(t.oid) || ' enabled=' || t.tgenabled::text
    from pg_trigger t join pg_class c on c.oid=t.tgrelid join ns n on n.oid=c.relnamespace where not t.tgisinternal
  union all select 'policies', format('%s.%s %s %s %s %s using=%s check=%s', schemaname, tablename, policyname, permissive, roles::text, cmd, coalesce(qual,''), coalesce(with_check,'')) from pg_policies where schemaname in ('public','app')
  union all select 'table_grants', format('%s.%s %s %s %s', n.nspname, c.relname, coalesce(r.rolname,'PUBLIC'), a.privilege_type, a.is_grantable)
    from pg_class c join ns n on n.oid=c.relnamespace cross join lateral aclexplode(coalesce(c.relacl, acldefault((case when c.relkind='S' then 's' else 'r' end)::"char", c.relowner))) a
    left join pg_roles r on r.oid=a.grantee where a.grantee <> c.relowner and c.relkind in ('r','p','v','m','S')
  union all select 'column_grants', format('%s.%s.%s %s %s', n.nspname, c.relname, t.attname, coalesce(r.rolname,'PUBLIC'), a.privilege_type)
    from pg_class c join ns n on n.oid=c.relnamespace join pg_attribute t on t.attrelid=c.oid and t.attacl is not null cross join lateral aclexplode(t.attacl) a left join pg_roles r on r.oid=a.grantee where a.grantee <> c.relowner
  union all select 'function_grants', format('%s.%s(%s) %s', n.nspname, p.proname, pg_get_function_identity_arguments(p.oid), coalesce(r.rolname,'PUBLIC'))
    from pg_proc p join ns n on n.oid=p.pronamespace cross join lateral aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a left join pg_roles r on r.oid=a.grantee where a.grantee <> p.proowner
  union all select 'schema_grants', format('%s %s %s', n.nspname, coalesce(r.rolname,'PUBLIC'), a.privilege_type)
    from pg_namespace n cross join lateral aclexplode(coalesce(n.nspacl, acldefault('n', n.nspowner))) a left join pg_roles r on r.oid=a.grantee
    where n.nspname in ('public','app') and coalesce(r.rolname,'PUBLIC') in ('PUBLIC','anon','authenticated','service_role','bortys_worker')
  union all select 'reference_rows', 'modules ' || m::text from (select key, lifecycle, rollout, suspended from public.modules) m
  union all select 'reference_rows', 'permissions ' || code from public.permissions
  union all select 'reference_rows', 'deps ' || d::text from public.module_dependencies d
  union all select 'reference_rows', 'trans ' || s::text from app.state_transitions s
  union all select 'reference_rows', 'init ' || s::text from app.state_initial s
  union all select 'reference_rows', 'closing ' || s::text from app.closing_transitions s
)
select kind, count(*) as n, md5(string_agg(item, E'\n' order by item collate "C")) as md5 from items group by kind order by kind
