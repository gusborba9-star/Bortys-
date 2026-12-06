-- Onda 4.1 (TCC), T-8: origem do dado na importação.
-- O que o mercado entrega: importar uma planilha e perder de onde o cliente veio; reimportar a mesma exportação cria duplicados
-- ou exige combinar por nome/telefone.
-- O que o Bortys entrega: cada importação declara o sistema de origem; o código que o cliente tinha lá fica guardado no cadastro,
-- a reimportação reconhece pelo código (mesmo se telefone ou nome mudaram), a ficha mostra a origem e a exportação da empresa a leva junto.

alter table public.customer_imports
  add column source_system text,
  add constraint customer_imports_source_system_len check (source_system is null or (btrim(source_system) <> '' and length(source_system) <= 80));

alter table public.customers
  add column source_system text,
  add column source_code text,
  add constraint customers_source_system_len check (source_system is null or (btrim(source_system) <> '' and length(source_system) <= 80)),
  add constraint customers_source_code_len check (source_code is null or (btrim(source_code) <> '' and length(source_code) <= 120)),
  add constraint customers_source_code_needs_system check (source_code is null or source_system is not null);

create index customers_source_idx on public.customers (tenant_id, lower(btrim(source_system)), lower(btrim(source_code)))
  where source_code is not null and merged_into is null;

-- risco: troca a assinatura (ganha p_source_system); só o app chama e muda no mesmo envio.
drop function public.start_customer_import(uuid, text, integer);
create function public.start_customer_import(p_tenant uuid, p_source text, p_total integer, p_source_system text default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid := gen_random_uuid(); v_system text := nullif(btrim(p_source_system), '');
begin
  perform app.require_perm(p_tenant, 'customers.import');
  if p_total is null or p_total < 1 or p_total > 100000 or nullif(btrim(p_source), '') is null
     or (v_system is not null and length(v_system) > 80) then
    raise exception 'invalid import' using errcode = '22023';
  end if;
  insert into public.customer_imports (tenant_id, id, user_id, source_name, rows_total, source_system)
  values (p_tenant, v_id, app.uid(), btrim(p_source), p_total, v_system);
  return v_id;
end $$;
grant execute on function public.start_customer_import(uuid, text, integer, text) to authenticated;

-- 'code' = mesmo sistema de origem e mesmo código (é o mesmo cliente, mesmo que nome, telefone e e-mail tenham mudado).
-- p_source só vale com linhas que tragam 'code'. Quem já foi unido a outro cadastro não é alvo.
drop function public.customer_match(uuid, jsonb);
create function public.customer_match(p_tenant uuid, p_rows jsonb, p_source text default null)
returns table (ord integer, customer_id uuid, customer_name text, matched_by text)
language plpgsql stable security invoker set search_path = '' as
$$
declare v_system text := lower(nullif(btrim(p_source), ''));
begin
  if not app.has_perm(p_tenant, 'customers.import') then
    raise exception 'permission customers.import required' using errcode = '42501';
  end if;
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 1000 then
    raise exception 'at most 1000 rows per call' using errcode = '22023';
  end if;
  return query
    with r as (
      select o::integer as ord, x ->> 'name' as name, x ->> 'phone' as phone, x ->> 'email' as email,
             lower(nullif(btrim(x ->> 'code'), '')) as code
      from jsonb_array_elements(p_rows) with ordinality as e(x, o)
    ), hits as (
      select r.ord, c.id, c.name,
             case when v_system is not null and r.code is not null and lower(btrim(c.source_system)) = v_system
                       and lower(btrim(c.source_code)) = r.code then 'code'
                  when app.email_key(r.email) is not null and app.email_key(c.email) = app.email_key(r.email) then 'email'
                  when app.phone_key(r.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone)
                       and app.name_key(c.name) = app.name_key(r.name) then 'phone_same_name'
                  when app.email_key(r.email) is null and app.phone_key(r.phone) is null then 'name_only'
                  else 'phone' end as by
      from r join public.customers c
        on c.tenant_id = p_tenant and c.merged_into is null
       and ((v_system is not null and r.code is not null
             and lower(btrim(c.source_system)) = v_system and lower(btrim(c.source_code)) = r.code)
         or (app.email_key(r.email) is not null and app.email_key(c.email) = app.email_key(r.email))
         or (app.phone_key(r.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone))
         or (app.email_key(r.email) is null and app.phone_key(r.phone) is null
             and app.name_key(c.name) = app.name_key(r.name)
             and app.email_key(c.email) is null and app.phone_key(c.phone) is null))
    )
    select distinct on (h.ord) h.ord, h.id, h.name, h.by
    from hits h
    order by h.ord, case h.by when 'code' then 0 when 'email' then 1 when 'phone_same_name' then 2 when 'name_only' then 3 else 4 end, h.name;
end $$;
grant execute on function public.customer_match(uuid, jsonb, text) to authenticated;

-- A importação passa a ler o sistema de origem da própria importação (declarado em start_customer_import) e o código de cada linha.
-- Linha com código exige sistema de origem. Código repetido na planilha: vale a primeira. Cliente reconhecido pelo código
-- só é completado (campos vazios) com «completar»; nunca é recriado.
create or replace function public.import_customers(p_tenant uuid, p_import uuid, p_entity uuid, p_rows jsonb, p_fill boolean default false)
returns table (created integer, skipped integer, filled integer)
language plpgsql security invoker set search_path = '' as
$$
declare
  v_row jsonb; v_ord integer := 0; v_created integer := 0; v_skipped integer := 0; v_filled integer := 0;
  v_map jsonb; v_ids jsonb; v_by text; v_name text; v_phone text; v_email text; v_cid uuid; v_n integer;
  v_system text; v_code text;
  v_seen_email text[] := '{}'; v_seen_phone text[] := '{}'; v_seen_name text[] := '{}'; v_seen_code text[] := '{}';
begin
  if not app.has_perm(p_tenant, 'customers.import') then
    raise exception 'permission customers.import required' using errcode = '42501';
  end if;
  if coalesce(p_fill, false) and not app.has_perm(p_tenant, 'customers.write') then
    raise exception 'permission customers.write required' using errcode = '42501';
  end if;
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 500 then
    raise exception 'at most 500 rows per call' using errcode = '22023';
  end if;
  select i.source_system into v_system from public.customer_imports i
   where i.tenant_id = p_tenant and i.id = p_import and i.user_id = app.uid()
     and i.undone_at is null and i.finished_at is null;
  if not found then
    raise exception 'unknown or finished import' using errcode = '22023';
  end if;
  select coalesce(jsonb_object_agg(cm.ord::text, cm.matched_by), '{}'::jsonb),
         coalesce(jsonb_object_agg(cm.ord::text, cm.customer_id), '{}'::jsonb) into v_map, v_ids
  from public.customer_match(p_tenant, p_rows, v_system) cm;
  for v_row in select x from jsonb_array_elements(p_rows) x loop
    v_ord := v_ord + 1;
    v_name := nullif(btrim(v_row ->> 'name'), '');
    v_phone := nullif(btrim(v_row ->> 'phone'), '');
    v_email := nullif(btrim(v_row ->> 'email'), '');
    v_code := nullif(btrim(v_row ->> 'code'), '');
    if v_name is null then
      raise exception 'row % has no name', v_ord using errcode = '22023';
    end if;
    if v_code is not null and v_system is null then
      raise exception 'row % has a code but the import has no source system', v_ord using errcode = '22023';
    end if;
    if v_code is not null and length(v_code) > 120 then
      raise exception 'row % code too long', v_ord using errcode = '22023';
    end if;
    v_by := v_map ->> v_ord::text;
    if v_by in ('code', 'email', 'phone_same_name') and coalesce(p_fill, false) then
      v_cid := (v_ids ->> v_ord::text)::uuid;
      update public.customers c set
        phone = case when c.phone is null and app.phone_key(v_phone) is not null then v_phone else c.phone end,
        email = case when c.email is null and app.email_key(v_email) is not null then v_email else c.email end,
        import_fills = coalesce(c.import_fills, '{}'::jsonb)
          || case when c.phone is null and app.phone_key(v_phone) is not null
                  then jsonb_build_object('phone', jsonb_build_object('import', p_import, 'value', v_phone)) else '{}'::jsonb end
          || case when c.email is null and app.email_key(v_email) is not null
                  then jsonb_build_object('email', jsonb_build_object('import', p_import, 'value', v_email)) else '{}'::jsonb end
      where c.tenant_id = p_tenant and c.id = v_cid
        and ((c.phone is null and app.phone_key(v_phone) is not null)
          or (c.email is null and app.email_key(v_email) is not null));
      get diagnostics v_n = row_count;
      if v_n > 0 then
        v_filled := v_filled + 1;
        continue;
      end if;
    end if;
    if v_by in ('code', 'email', 'phone_same_name', 'name_only')
       or (v_code is not null and lower(v_code) = any (v_seen_code))
       or (app.email_key(v_email) is not null and app.email_key(v_email) = any (v_seen_email))
       or (app.phone_key(v_phone) is not null and (app.phone_key(v_phone) || '|' || app.name_key(v_name)) = any (v_seen_phone))
       or (app.email_key(v_email) is null and app.phone_key(v_phone) is null and app.name_key(v_name) = any (v_seen_name)) then
      v_skipped := v_skipped + 1;
      continue;
    end if;
    insert into public.customers (tenant_id, id, legal_entity_id, name, phone, email, import_id, source_system, source_code)
    values (p_tenant, gen_random_uuid(), p_entity, v_name, v_phone, v_email, p_import,
            v_system, v_code);
    v_created := v_created + 1;
    if v_code is not null then v_seen_code := v_seen_code || lower(v_code); end if;
    if app.email_key(v_email) is not null then v_seen_email := v_seen_email || app.email_key(v_email); end if;
    if app.email_key(v_email) is null and app.phone_key(v_phone) is null then v_seen_name := v_seen_name || app.name_key(v_name); end if;
    if app.phone_key(v_phone) is not null then v_seen_phone := v_seen_phone || (app.phone_key(v_phone) || '|' || app.name_key(v_name)); end if;
  end loop;
  return query select v_created, v_skipped, v_filled;
end $$;

-- A origem é prova de onde o cadastro veio: depois de gravada, ninguém a troca nem a apaga pela tela ou pela API.
create function app.guard_customer_origin() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if new.source_system is distinct from old.source_system or new.source_code is distinct from old.source_code then
    raise exception 'customer origin is immutable' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger a_origin before update on public.customers for each row execute function app.guard_customer_origin();
