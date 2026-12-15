-- Gera SQL que reaplica a PROPRIEDADE (dono) de schemas, relações, sequências, views, funções/procedimentos e tipos. Somente leitura.
-- Motivo: pg_dump --no-owner entrega tudo ao usuário que restaura. Dono importa: funções SECURITY DEFINER executam com os
-- privilégios do dono. O restore reaplica estes donos (como superusuário, em banco descartável) e a verificação os confere.
select '-- propriedade dos objetos';
select format('alter schema %I owner to %I;', nspname, pg_get_userbyid(nspowner)) from pg_namespace
 where nspname in ('public','app','auth','storage','supabase_migrations','extensions') order by 1;
select format('alter %s %I.%I owner to %I;', case c.relkind when 'S' then 'sequence' when 'v' then 'view' when 'm' then 'materialized view' when 'f' then 'foreign table' else 'table' end,
              n.nspname, c.relname, pg_get_userbyid(c.relowner))
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
 where n.nspname in ('public','app','auth','storage','supabase_migrations') and c.relkind in ('r','p','S','v','m','f')
   and not exists (select 1 from pg_depend d where d.objid = c.oid and d.deptype in ('a','i') and c.relkind = 'S') order by 1;
select format('alter %s %s owner to %I;', case p.prokind when 'p' then 'procedure' else 'function' end, p.oid::regprocedure, pg_get_userbyid(p.proowner))
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where n.nspname in ('public','app','auth','storage','supabase_migrations') and p.prokind in ('f','p')
   and not exists (select 1 from pg_depend d where d.objid = p.oid and d.deptype = 'e') order by 1;
select format('alter %s %I.%I owner to %I;', case t.typtype when 'd' then 'domain' else 'type' end, n.nspname, t.typname, pg_get_userbyid(t.typowner))
  from pg_type t join pg_namespace n on n.oid = t.typnamespace where n.nspname in ('public','app','auth','storage') and t.typtype in ('e','d') order by 1;
