-- 3A: DIAGNÓSTICO SOMENTE LEITURA do banco hospedado. Nenhuma linha de dado de tabela é lida: só catálogo, contagens e privilégios.
-- Saída: chave|valor (uma por linha). Executado por diagnostico_3a.sh dentro de uma sessão read-only; este arquivo não contém DML/DDL.
set search_path = pg_catalog;
select 'servidor.versao', current_setting('server_version');
select 'servidor.versao_num', current_setting('server_version_num');
select 'servidor.em_recuperacao', pg_is_in_recovery()::text;
select 'sessao.somente_leitura', current_setting('transaction_read_only');
select 'sessao.usuario', current_user;
select 'sessao.superuser', rolsuper::text from pg_roles where rolname = current_user;
select 'sessao.bypassrls', rolbypassrls::text from pg_roles where rolname = current_user;
select 'sessao.createrole', rolcreaterole::text from pg_roles where rolname = current_user;
select 'sessao.pg_read_all_data', pg_has_role(current_user, 'pg_read_all_data', 'member')::text;
select 'sessao.papeis_membro', coalesce(string_agg(pg_get_userbyid(roleid), ',' order by pg_get_userbyid(roleid)), '') from pg_auth_members where member = (select oid from pg_roles where rolname = current_user);
-- leitura real (privilégio) nos objetos que o pg_dump precisa ler; ausente = o objeto não existe nesta versão
select 'leitura.' || t, case when not has_schema_privilege(split_part(t, '.', 1), 'usage') then 'false' else has_table_privilege(t, 'select')::text end
from unnest(array['auth.users','auth.identities','auth.sessions','auth.refresh_tokens','auth.mfa_factors','auth.mfa_challenges',
                  'storage.buckets','storage.objects','supabase_migrations.schema_migrations','cron.job','vault.secrets']) t
where exists (select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname || '.' || c.relname = t) order by 1;
-- escopo do que pode entrar no pg_dump
select 'escopo.schema.' || n.nspname,
       'dono=' || pg_get_userbyid(n.nspowner) || ' tabelas=' || (select count(*) from pg_class c where c.relnamespace = n.oid and c.relkind in ('r','p'))
       || ' funcoes=' || (select count(*) from pg_proc p where p.pronamespace = n.oid)
       || ' uso=' || has_schema_privilege(n.nspname, 'usage')::text
from pg_namespace n where n.nspname in ('public','app','auth','storage','supabase_migrations','cron','vault','extensions','realtime','graphql','graphql_public') order by n.nspname;
select 'escopo.tabelas_sem_leitura', coalesce(string_agg(n.nspname || '.' || c.relname, ',' order by 1), 'nenhuma')
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where c.relkind in ('r','p') and n.nspname in ('public','app','auth','storage','supabase_migrations') and not (case when c.relkind in ('r','p') then has_table_privilege(c.oid, 'select') end);
select 'escopo.sequencias_sem_leitura', count(*)::text
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where c.relkind = 'S' and n.nspname in ('public','app','auth','storage','supabase_migrations') and not (case when c.relkind = 'S' then has_sequence_privilege(c.oid, 'select') end);
-- migrations: lidas por diagnostico_3a.sh só se o papel tiver SELECT (não é erro de SQL se faltar)
-- segurança por linha e exposição
select 'rls.tabelas_public_app', count(*)::text from pg_class c join pg_namespace n on n.oid = c.relnamespace where c.relkind in ('r','p') and n.nspname in ('public','app');
select 'rls.sem_rls', coalesce(string_agg(n.nspname || '.' || c.relname, ',' order by 1), 'nenhuma') from pg_class c join pg_namespace n on n.oid = c.relnamespace where c.relkind in ('r','p') and n.nspname in ('public','app') and not c.relrowsecurity;
select 'rls.tabelas_com_politica', count(distinct schemaname || '.' || tablename)::text from pg_policies;
select 'api.schema_com_uso_anon_ou_authenticated.' || n.nspname,
       'anon=' || has_schema_privilege('anon', n.nspname, 'usage')::text || ' authenticated=' || has_schema_privilege('authenticated', n.nspname, 'usage')::text
from pg_namespace n where n.nspname in ('public','app','auth','storage','supabase_migrations','cron','vault','extensions','graphql_public') order by n.nspname;
select 'api.tabelas_com_grant_anon_authenticated.' || n.nspname, count(*)::text
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where c.relkind in ('r','p','v','m') and n.nspname in ('public','app') and (has_table_privilege('anon', c.oid, 'select,insert,update,delete') or has_table_privilege('authenticated', c.oid, 'select,insert,update,delete'))
group by n.nspname order by 1;
select 'api.funcoes_definer_executaveis_por_anon', count(*)::text from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app') and p.prosecdef and has_function_privilege('anon', p.oid, 'execute');
select 'api.definer_sem_search_path', count(*)::text from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname in ('public','app') and p.prosecdef and not exists (select 1 from unnest(coalesce(p.proconfig, '{}')) x where x like 'search_path=%');
-- extensões, papéis, ACL (o que o verify.sql compara depois)
select 'extensoes', coalesce(string_agg(e.extname || ' ' || e.extversion || '@' || n.nspname, ', ' order by e.extname), '') from pg_extension e join pg_namespace n on n.oid = e.extnamespace;
select 'papeis.dono_de_schema_fora_do_usuario', coalesce(string_agg(n.nspname || '=' || pg_get_userbyid(n.nspowner), ',' order by n.nspname), 'nenhum') from pg_namespace n where n.nspname in ('public','app','auth','storage','supabase_migrations') and pg_get_userbyid(n.nspowner) <> current_user;
-- objetos que o pg_dump não leva ou que não são restauráveis sem superusuário
select 'nao_exportavel.event_triggers', coalesce(string_agg(evtname || '(' || pg_get_userbyid(evtowner) || ')', ',' order by evtname), 'nenhum') from pg_event_trigger;
select 'nao_exportavel.publicacoes', coalesce(string_agg(pubname, ',' order by pubname), 'nenhuma') from pg_publication;
select 'nao_exportavel.slots_replicacao', count(*)::text from pg_replication_slots;
select 'nao_exportavel.large_objects', count(*)::text from pg_largeobject_metadata;
select 'nao_exportavel.foreign_servers', count(*)::text from pg_foreign_server;
select 'nao_exportavel.vault_segredos', case when not exists (select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'vault' and c.relname = 'secrets') then 'sem vault' else 'tabela existe (conteúdo cifrado; contagem não lida)' end;
-- tamanho e tempo
select 'tamanho.banco', pg_size_pretty(pg_database_size(current_database()));
select 'tamanho.banco_bytes', pg_database_size(current_database())::text;
select 'conexoes.max', current_setting('max_connections');
select 'conexoes.em_uso', count(*)::text from pg_stat_activity;
