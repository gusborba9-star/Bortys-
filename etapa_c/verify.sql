-- Verificação SOMENTE LEITURA. Roda igual na origem (dentro do mesmo snapshot da cópia) e no banco restaurado; a saída precisa
-- ser idêntica. Não imprime e-mails, senhas, tokens nem conteúdo: só contagens e somas de controle (md5 do texto da linha
-- inteira, todas as colunas, de TODAS as tabelas de public, app, auth, storage e supabase_migrations; uma linha por tabela).
set datestyle = iso, mdy; set timezone = 'UTC'; set extra_float_digits = 1; set bytea_output = 'hex'; set intervalstyle = postgres;
set client_min_messages = warning;
set search_path = pg_catalog;   -- a leitura das expressões (defaults, checks, índices) não pode depender do search_path do papel que consulta (postgres e supabase_admin têm padrões diferentes no Supabase)
with fn as (
  select n.nspname || '.' || p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')' as k,
         md5(regexp_replace(regexp_replace(pg_get_functiondef(p.oid), '--[^\n]*', '', 'g'), '\s+', ' ', 'g')) as h,
         coalesce((select string_agg(coalesce(r.rolname, 'PUBLIC') || '=' || a.privilege_type, ',' order by coalesce(r.rolname, 'PUBLIC'), a.privilege_type)
           from aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) a left join pg_roles r on r.oid = a.grantee), '') as acl
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
  where n.nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations') and p.prokind in ('f', 'p')
    and not exists (select 1 from pg_depend d where d.objid = p.oid and d.deptype = 'e')
), col as (
  select table_schema || '.' || table_name || '.' || column_name as k,
         data_type || ':' || udt_name || ':' || is_nullable || ':' || coalesce(is_generated, '') || ':' || coalesce(generation_expression, '') || ':' ||
         coalesce(regexp_replace(column_default, '\s+', ' ', 'g'), '') as h
  from information_schema.columns where table_schema in ('public', 'app', 'auth', 'storage', 'supabase_migrations')
), con as (
  select n.nspname || '.' || c.relname || '.' || k.conname as k,
         md5(regexp_replace(pg_get_constraintdef(k.oid), '\s+', ' ', 'g')) as h
  from pg_constraint k join pg_class c on c.oid = k.conrelid join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations')
), idx as (
  select schemaname || '.' || indexname as k, md5(regexp_replace(indexdef, '\s+', ' ', 'g')) as h
  from pg_indexes where schemaname in ('public', 'app', 'auth', 'storage', 'supabase_migrations')
), trg as (
  select n.nspname || '.' || c.relname || '.' || t.tgname as k,
         md5(regexp_replace(pg_get_triggerdef(t.oid), '\s+', ' ', 'g')) as h
  from pg_trigger t join pg_class c on c.oid = t.tgrelid join pg_namespace n on n.oid = c.relnamespace
  where not t.tgisinternal and n.nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations')
), pol as (
  select schemaname || '.' || tablename || '.' || policyname as k,
         md5(concat_ws('|', cmd, roles::text, regexp_replace(coalesce(qual, ''), '\s+', ' ', 'g'), regexp_replace(coalesce(with_check, ''), '\s+', ' ', 'g'))) as h
  from pg_policies where schemaname in ('public', 'app', 'auth', 'storage', 'supabase_migrations')
), rls as (
  select n.nspname || '.' || c.relname as k, c.relrowsecurity::text || ':' || c.relforcerowsecurity::text as h
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations') and c.relkind in ('r', 'p')
), enm as (
  select n.nspname || '.' || t.typname as k, (select string_agg(enumlabel, ',' order by enumsortorder) from pg_enum where enumtypid = t.oid) as h
  from pg_type t join pg_namespace n on n.oid = t.typnamespace
  where t.typtype = 'e' and n.nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations')
), prop as (     -- PROPRIEDADE: quem é o dono de cada objeto (--no-owner não a preserva; a cópia a reaplica e a verificação confere)
  select 'schema.' || nspname as k, pg_get_userbyid(nspowner) as h from pg_namespace where nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations', 'extensions')
  union all select 'rel.' || n.nspname || '.' || c.relname || ':' || c.relkind::text, pg_get_userbyid(c.relowner)
    from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations') and c.relkind in ('r', 'p', 'S', 'v', 'm', 'f')
  union all select 'fn.' || n.nspname || '.' || p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')',
                   pg_get_userbyid(p.proowner) || ':secdef=' || p.prosecdef::text || ':cfg=' || coalesce(p.proconfig::text, '') || ':leakproof=' || p.proleakproof::text
    from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where n.nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations') and not exists (select 1 from pg_depend d where d.objid = p.oid and d.deptype = 'e')
  union all select 'type.' || n.nspname || '.' || t.typname, pg_get_userbyid(t.typowner)
    from pg_type t join pg_namespace n on n.oid = t.typnamespace where n.nspname in ('public', 'app', 'auth', 'storage') and t.typtype in ('e', 'd')
), acl_obj as (   -- permissões de esquemas, tabelas e sequências, por nome de papel
  select 'schema.' || nspname as k, coalesce((select string_agg(coalesce(r.rolname, 'PUBLIC') || '=' || a.privilege_type, ',' order by coalesce(r.rolname, 'PUBLIC'), a.privilege_type)
           from aclexplode(coalesce(nspacl, acldefault('n', nspowner))) a left join pg_roles r on r.oid = a.grantee), '') as h
  from pg_namespace where nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations', 'extensions')
  union all
  select case c.relkind when 'S' then 'seq.' else 'rel.' end || n.nspname || '.' || c.relname,
         coalesce((select string_agg(coalesce(r.rolname, 'PUBLIC') || '=' || a.privilege_type, ',' order by coalesce(r.rolname, 'PUBLIC'), a.privilege_type)
           from aclexplode(coalesce(c.relacl, acldefault((case c.relkind when 'S' then 's' else 'r' end)::"char", c.relowner))) a left join pg_roles r on r.oid = a.grantee), '')
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('public', 'app', 'auth', 'storage', 'supabase_migrations') and c.relkind in ('r', 'p', 'S')
), defacl as (
  select coalesce(n.nspname, '*') || '.' || d.defaclobjtype::text || '.' || pg_get_userbyid(d.defaclrole) as k,
         (select string_agg(coalesce(r.rolname, 'PUBLIC') || '=' || a.privilege_type, ',' order by coalesce(r.rolname, 'PUBLIC'), a.privilege_type)
            from aclexplode(d.defaclacl) a left join pg_roles r on r.oid = a.grantee) as h
  from pg_default_acl d left join pg_namespace n on n.oid = d.defaclnamespace
), pap as (       -- papéis relevantes: conjunto dinâmico de papeis.sql (7 fixos, donos, grantees de ACL/default ACL + fecho transitivo das participações), atributos e participação (nunca a senha)
 with recursive base as (select oid, rolname from pg_roles where rolname !~ '^pg_' and rolname <> 'postgres'
   and (rolname in ('anon', 'authenticated', 'service_role', 'authenticator', 'bortys_worker', 'supabase_auth_admin', 'supabase_storage_admin')
     or oid in (select (aclexplode(coalesce(nspacl, acldefault('n', nspowner)))).grantee from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))
     or oid in (select (aclexplode(c.relacl)).grantee from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and c.relacl is not null)
     or oid in (select (aclexplode(p.proacl)).grantee from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations') and p.proacl is not null)
     or oid in (select (aclexplode(d.defaclacl)).grantee from pg_default_acl d)
     or oid in (select nspowner from pg_namespace where nspname in ('public','app','auth','storage','supabase_migrations','extensions'))
     or oid in (select c.relowner from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
     or oid in (select p.proowner from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app','auth','storage','supabase_migrations'))
     or oid in (select t.typowner from pg_type t join pg_namespace n on n.oid = t.typnamespace where n.nspname in ('public','app','auth','storage')))),
 cl(oid) as (select oid from base union select m.roleid from pg_auth_members m join cl on cl.oid = m.member join pg_roles x on x.oid = m.roleid where x.rolname !~ '^pg_' and x.rolname <> 'postgres'),
 sel as (select r.oid, r.rolname from pg_roles r where r.oid in (select oid from base))
 select r.rolname as k, concat_ws(':', r.rolsuper, r.rolinherit, r.rolcreaterole, r.rolcreatedb, r.rolcanlogin, r.rolreplication, r.rolbypassrls, r.rolconnlimit) || ':' ||
         coalesce((select string_agg(pg_get_userbyid(m.roleid), ',' order by pg_get_userbyid(m.roleid)) from pg_auth_members m where m.member = r.oid), '') as h
 from pg_roles r join sel on sel.oid = r.oid
), ext as (       -- extensões de USUÁRIO: versão E schema (as geridas pela plataforma têm a presença tratada na restauração)
  select e.extname as k, e.extversion || '@' || n.nspname as h from pg_extension e join pg_namespace n on n.oid = e.extnamespace
  where e.extname not in ('plpgsql', 'pg_cron', 'supabase_vault', 'pg_stat_statements')
), tbl as (       -- TODAS as colunas de TODAS as linhas, em fluxo: SHA-256 de cada linha, somas por faixa (memória constante, sem ordenar)
  select schemaname || '.' || tablename as k,
         ((xpath('/row/h/text()', query_to_xml(format($q$
            select count(*)::text || ':' || encode(sha256(convert_to(count(*)::text || ',' || coalesce(sum(l0), 0)::text || ',' || coalesce(sum(l1), 0)::text || ',' ||
                   coalesce(sum(l2), 0)::text || ',' || coalesce(sum(l3), 0)::text, 'UTF8')), 'hex') as h
            from (select ('x' || encode(substring(d from 1 for 8), 'hex'))::bit(64)::bigint::numeric l0, ('x' || encode(substring(d from 9 for 8), 'hex'))::bit(64)::bigint::numeric l1,
                         ('x' || encode(substring(d from 17 for 8), 'hex'))::bit(64)::bigint::numeric l2, ('x' || encode(substring(d from 25 for 8), 'hex'))::bit(64)::bigint::numeric l3
                  from (select sha256(convert_to(t::text, 'UTF8')) d from %s t) r) z$q$,
           case when schemaname = 'storage' and tablename = 'migrations' then '(select id, name, hash from storage.migrations)'   -- sem executed_at: é a hora da instalação local
                else format('%I.%I', schemaname, tablename) end), false, true, '')))[1])::text as h
  from pg_tables where schemaname in ('public', 'app', 'auth', 'storage', 'supabase_migrations')
), seqs as (      -- sequência dona de coluna: o último valor precisa cobrir o maior valor da coluna (o valor exato muda com o uso)
  select s.schemaname || '.' || s.sequencename as k,
         case when ((xpath('/row/ok/text()', query_to_xml(format(
           'select (coalesce((select max(%I) from %I.%I), 0) <= coalesce((select last_value from %I.%I), 0)) as ok', a.attname, tn.nspname, tc.relname, s.schemaname, s.sequencename), false, true, '')))[1])::text = 'true'
         then 'cobre' else 'NAO-COBRE' end as h
  from pg_sequences s
  join pg_class sc on sc.relname = s.sequencename and sc.relnamespace = s.schemaname::regnamespace
  join pg_depend d on d.objid = sc.oid and d.deptype in ('a', 'i') and d.refobjsubid > 0
  join pg_class tc on tc.oid = d.refobjid join pg_namespace tn on tn.oid = tc.relnamespace
  join pg_attribute a on a.attrelid = tc.oid and a.attnum = d.refobjsubid
  where s.schemaname in ('public', 'app', 'auth', 'storage', 'supabase_migrations')
)
select 'estrutura.functions(+permissoes)' c, count(distinct k) n, md5(string_agg(k||'='||h||'|'||acl, ',' order by k collate "C")) m from fn
union all select 'estrutura.columns', count(distinct k), md5(string_agg(k||'='||h, ',' order by k collate "C")) from col
union all select 'estrutura.constraints', count(distinct k), md5(string_agg(k||'='||h, ',' order by k collate "C")) from con
union all select 'estrutura.indexes', count(distinct k), md5(string_agg(k||'='||h, ',' order by k collate "C")) from idx
union all select 'estrutura.triggers', count(distinct k), md5(coalesce(string_agg(k||'='||h, ',' order by k collate "C"), '')) from trg
union all select 'estrutura.policies', count(distinct k), md5(string_agg(k||'='||h, ',' order by k collate "C")) from pol
union all select 'estrutura.rls', count(distinct k), md5(string_agg(k||'='||h, ',' order by k collate "C")) from rls
union all select 'estrutura.enums', count(distinct k), md5(coalesce(string_agg(k||'='||h, ',' order by k collate "C"), '')) from enm
union all select 'propriedade.objetos(esquema,relacao,funcao+secdef,tipo)', count(distinct k), md5(string_agg(k||'='||h, ',' order by k collate "C")) from prop
union all select 'permissoes.objetos(esquema,tabela,sequencia)', count(distinct k), md5(string_agg(k||'='||h, ',' order by k collate "C")) from acl_obj
union all select 'permissoes.padrao(default acl)', count(distinct k), md5(coalesce(string_agg(k||'='||h, ',' order by k collate "C"), '')) from defacl
union all select 'papeis.atributos+membros', count(distinct k), md5(coalesce(string_agg(k||'='||h, ',' order by k collate "C"), '')) from pap
union all select 'extensoes', count(distinct k), md5(coalesce(string_agg(k||'='||h, ',' order by k collate "C"), '')) from ext
union all select 'dados.todas_as_tabelas(linha inteira)', count(distinct k), md5(string_agg(k||'='||h, ',' order by k collate "C")) from tbl
union all select 'sequencias.cobrem_a_coluna', count(*), md5(coalesce(string_agg(k||'='||h, ',' order by k collate "C"), '')) from seqs
union all select 'ledger.migrations', count(*), md5(coalesce(string_agg(version||':'||name, ',' order by version), '')) from supabase_migrations.schema_migrations
union all select 'tabela:' || k, 1, h from tbl
union all select 'papel:' || k, 1, h from pap
union all select 'extensao:' || k, 1, h from ext
order by 1;
