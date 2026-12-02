-- Onda 3, fatia 5: importação de clientes por planilha.
-- O que o mercado entrega: modelo fixo, limite baixo de linhas, só cadastra ou só atualiza, erro depois de importar.
-- O que o Bortys entrega: aceita a planilha como ela vem, confere TODAS as linhas antes de gravar, não repete cadastro
-- (e-mail igual, ou telefone igual com o mesmo nome), avisa quando só o telefone coincide, e desfaz a importação inteira.
-- Tudo roda com o papel de quem importa (security invoker): a empresa por profissional continua isolada, e quem
-- importa vira o responsável pelos clientes que cadastrou, como no cadastro um a um.

insert into public.permissions (code, description) values
  ('customers.import', 'Importar clientes de uma planilha e desfazer a importação');

alter table public.customers add column import_id uuid;
create index customers_import_idx on public.customers (tenant_id, import_id) where import_id is not null;

create table public.customer_imports (
  tenant_id    uuid not null references public.tenants (id),
  id           uuid not null default gen_random_uuid(),
  user_id      uuid not null,
  source_name  text not null check (length(btrim(source_name)) between 1 and 200),
  rows_total   integer not null check (rows_total between 1 and 100000),
  rows_skipped integer not null default 0 check (rows_skipped >= 0),
  at           timestamptz not null default now(),
  finished_at  timestamptz,
  undone_at    timestamptz,
  primary key (tenant_id, id)
);
create index customer_imports_user_idx on public.customer_imports (tenant_id, user_id, at desc);

alter table public.customer_imports enable row level security;
revoke all on public.customer_imports from public, anon, authenticated, bortys_worker;
grant select on public.customer_imports to authenticated;

create policy read on public.customer_imports for select to authenticated
  using (tenant_id = any ((select app.perm_tenants('customers.import'))::uuid[])
         and (user_id = (select app.uid()) or tenant_id = any ((select app.perm_tenants('customers.audit'))::uuid[])));

create trigger zz_audit after insert or update on public.customer_imports
  for each row execute function app.audit_row('keys');
create trigger no_truncate before truncate on public.customer_imports
  for each statement execute function app.forbid_change();

-- Chaves de comparação: e-mail em minúsculas; telefone pelos últimos 11 dígitos (tira país, DDD formatado, traços).
create function app.email_key(p text) returns text language sql immutable set search_path = '' as
$$ select nullif(lower(btrim(p)), '') $$;
create function app.phone_key(p text) returns text language sql immutable set search_path = '' as
$$ select case when length(regexp_replace(coalesce(p, ''), '\D', '', 'g')) >= 8
               then right(regexp_replace(p, '\D', '', 'g'), 11) end $$;
create function app.name_key(p text) returns text language sql immutable set search_path = '' as
$$ select regexp_replace(lower(btrim(coalesce(p, ''))), '\s+', ' ', 'g') $$;
grant execute on function app.email_key(text), app.phone_key(text), app.name_key(text) to authenticated;

create index customers_email_key_idx on public.customers (tenant_id, (app.email_key(email))) where email is not null;
create index customers_phone_key_idx on public.customers (tenant_id, (app.phone_key(phone))) where phone is not null;

-- Para cada linha da planilha, o cliente que o importador já enxerga e que coincide:
--   email  = mesmo e-mail (é o mesmo cliente);  phone_same_name = mesmo telefone e mesmo nome (é o mesmo cliente);
--   name_only = a linha só tem nome e já existe cliente com o mesmo nome e sem contato (a mesma planilha de novo);
--   phone  = só o telefone coincide (pode ser família ou número compartilhado: avisa, não bloqueia).
-- Só enxerga o que a RLS deixa: o profissional nunca descobre cliente da carteira de outro.
create function public.customer_match(p_tenant uuid, p_rows jsonb)
returns table (ord integer, customer_id uuid, customer_name text, matched_by text)
language plpgsql stable security invoker set search_path = '' as
$$
begin
  if not app.has_perm(p_tenant, 'customers.import') then
    raise exception 'permission customers.import required' using errcode = '42501';
  end if;
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 1000 then
    raise exception 'at most 1000 rows per call' using errcode = '22023';
  end if;
  return query
    with r as (
      select o::integer as ord, x ->> 'name' as name, x ->> 'phone' as phone, x ->> 'email' as email
      from jsonb_array_elements(p_rows) with ordinality as e(x, o)
    ), hits as (
      select r.ord, c.id, c.name,
             case when app.email_key(r.email) is not null and app.email_key(c.email) = app.email_key(r.email) then 'email'
                  when app.phone_key(r.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone)
                       and app.name_key(c.name) = app.name_key(r.name) then 'phone_same_name'
                  when app.email_key(r.email) is null and app.phone_key(r.phone) is null then 'name_only'
                  else 'phone' end as by
      from r join public.customers c
        on c.tenant_id = p_tenant
       and ((app.email_key(r.email) is not null and app.email_key(c.email) = app.email_key(r.email))
         or (app.phone_key(r.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone))
         or (app.email_key(r.email) is null and app.phone_key(r.phone) is null
             and app.name_key(c.name) = app.name_key(r.name)
             and app.email_key(c.email) is null and app.phone_key(c.phone) is null))
    )
    select distinct on (h.ord) h.ord, h.id, h.name, h.by
    from hits h
    order by h.ord, case h.by when 'email' then 1 when 'phone_same_name' then 2 when 'name_only' then 3 else 4 end, h.name;
end $$;

create function public.start_customer_import(p_tenant uuid, p_source text, p_total integer) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid := gen_random_uuid();
begin
  perform app.require_perm(p_tenant, 'customers.import');
  if p_total is null or p_total < 1 or p_total > 100000 or nullif(btrim(p_source), '') is null then
    raise exception 'invalid import' using errcode = '22023';
  end if;
  insert into public.customer_imports (tenant_id, id, user_id, source_name, rows_total)
  values (p_tenant, v_id, app.uid(), btrim(p_source), p_total);
  return v_id;
end $$;

-- Cadastra uma parte da planilha (até 500 linhas). Linhas repetidas não são cadastradas de novo.
-- Devolve quantos foram cadastrados e quantos ficaram de fora por já existirem (a planilha repetida conta também).
create function public.import_customers(p_tenant uuid, p_import uuid, p_entity uuid, p_rows jsonb)
returns table (created integer, skipped integer)
language plpgsql security invoker set search_path = '' as
$$
declare
  v_row jsonb; v_ord integer := 0; v_created integer := 0; v_skipped integer := 0;
  v_map jsonb; v_by text; v_name text; v_phone text; v_email text;
  v_seen_email text[] := '{}'; v_seen_phone text[] := '{}'; v_seen_name text[] := '{}';
begin
  if not app.has_perm(p_tenant, 'customers.import') then
    raise exception 'permission customers.import required' using errcode = '42501';
  end if;
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 500 then
    raise exception 'at most 500 rows per call' using errcode = '22023';
  end if;
  if not exists (select 1 from public.customer_imports i
                 where i.tenant_id = p_tenant and i.id = p_import and i.user_id = app.uid()
                   and i.undone_at is null and i.finished_at is null) then
    raise exception 'unknown or finished import' using errcode = '22023';
  end if;
  select coalesce(jsonb_object_agg(cm.ord::text, cm.matched_by), '{}'::jsonb) into v_map
  from public.customer_match(p_tenant, p_rows) cm;
  for v_row in select x from jsonb_array_elements(p_rows) x loop
    v_ord := v_ord + 1;
    v_name := nullif(btrim(v_row ->> 'name'), '');
    v_phone := nullif(btrim(v_row ->> 'phone'), '');
    v_email := nullif(btrim(v_row ->> 'email'), '');
    if v_name is null then
      raise exception 'row % has no name', v_ord using errcode = '22023';
    end if;
    v_by := v_map ->> v_ord::text;
    if v_by in ('email', 'phone_same_name', 'name_only')
       or (app.email_key(v_email) is not null and app.email_key(v_email) = any (v_seen_email))
       or (app.phone_key(v_phone) is not null and (app.phone_key(v_phone) || '|' || app.name_key(v_name)) = any (v_seen_phone))
       or (app.email_key(v_email) is null and app.phone_key(v_phone) is null and app.name_key(v_name) = any (v_seen_name)) then
      v_skipped := v_skipped + 1;
      continue;
    end if;
    -- sem RETURNING: nas empresas por profissional o cliente só aparece depois do gatilho que cria o vínculo
    insert into public.customers (tenant_id, id, legal_entity_id, name, phone, email, import_id)
    values (p_tenant, gen_random_uuid(), p_entity, v_name, v_phone, v_email, p_import);
    v_created := v_created + 1;
    if app.email_key(v_email) is not null then v_seen_email := v_seen_email || app.email_key(v_email); end if;
    if app.email_key(v_email) is null and app.phone_key(v_phone) is null then v_seen_name := v_seen_name || app.name_key(v_name); end if;
    if app.phone_key(v_phone) is not null then v_seen_phone := v_seen_phone || (app.phone_key(v_phone) || '|' || app.name_key(v_name)); end if;
  end loop;
  return query select v_created, v_skipped;
end $$;

-- Fecha a importação com o total de linhas que ficaram de fora (repetidas ou recusadas na conferência).
create function public.finish_customer_import(p_tenant uuid, p_import uuid, p_skipped integer) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.import');
  update public.customer_imports set rows_skipped = greatest(p_skipped, 0), finished_at = now()
  where tenant_id = p_tenant and id = p_import and user_id = app.uid() and finished_at is null and undone_at is null;
  if not found then raise exception 'unknown or finished import' using errcode = '22023'; end if;
end $$;

-- Desfaz a importação: apaga os clientes cadastrados por ela que ninguém tocou. Quem já tem item, consentimento,
-- conversa, orçamento ou consulta registrada fica (e é contado), para a importação desfeita nunca apagar trabalho.
create function public.undo_customer_import(p_tenant uuid, p_import uuid)
returns table (removed integer, kept integer)
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid; v_removed integer := 0; v_kept integer := 0;
begin
  perform app.require_perm(p_tenant, 'customers.import');
  if not exists (select 1 from public.customer_imports i
                 where i.tenant_id = p_tenant and i.id = p_import and i.undone_at is null
                   and (i.user_id = app.uid() or app.has_perm(p_tenant, 'customers.audit'))) then
    raise exception 'unknown or already undone import' using errcode = '22023';
  end if;
  for v_id in select c.id from public.customers c where c.tenant_id = p_tenant and c.import_id = p_import loop
    begin
      delete from public.customer_relationships where tenant_id = p_tenant and customer_id = v_id;
      delete from public.customers where tenant_id = p_tenant and id = v_id;
      v_removed := v_removed + 1;
    exception when foreign_key_violation then
      v_kept := v_kept + 1;  -- o bloco desfaz o que apagou desse cliente
    end;
  end loop;
  update public.customer_imports set undone_at = now() where tenant_id = p_tenant and id = p_import;
  perform app.audit(p_tenant, 'customer_import_undone', 'customer_imports', p_import::text, null,
    jsonb_build_object('removed', v_removed, 'kept', v_kept), 'importação desfeita');
  return query select v_removed, v_kept;
end $$;

grant execute on function public.customer_match(uuid, jsonb), public.start_customer_import(uuid, text, integer),
  public.import_customers(uuid, uuid, uuid, jsonb), public.finish_customer_import(uuid, uuid, integer),
  public.undo_customer_import(uuid, uuid) to authenticated;
