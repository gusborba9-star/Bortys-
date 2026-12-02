-- Onda 3, fatia 6: a importação completa o cadastro de quem já existe, sem sobrescrever nada.
-- O que o mercado entrega: ou só cadastra (e recusa quem já existe), ou atualiza por cima do que a equipe digitou.
-- O que o Bortys entrega: opcionalmente preenche só os campos VAZIOS (telefone, e-mail) de quem já existe, nunca troca
-- um valor preenchido, e a importação desfeita devolve esses campos ao vazio (se ninguém os mexeu depois).

alter table public.customers add column import_fills jsonb;
alter table public.customers add constraint customers_import_fills_object check (import_fills is null or (jsonb_typeof(import_fills) = 'object' and pg_column_size(import_fills) <= 2048));

-- risco: troca a assinatura de import_customers (ganha p_fill e devolve a contagem de completados); a função tem um dia, só o app a chama e o app muda no mesmo envio.
drop function public.import_customers(uuid, uuid, uuid, jsonb);

-- p_fill: completa telefone/e-mail vazios de cliente que já existe (exige customers.write; só o que o importador enxerga).
-- Devolve cadastrados, ignorados (já existiam e nada havia a completar, ou repetidos na planilha) e completados.
create function public.import_customers(p_tenant uuid, p_import uuid, p_entity uuid, p_rows jsonb, p_fill boolean default false)
returns table (created integer, skipped integer, filled integer)
language plpgsql security invoker set search_path = '' as
$$
declare
  v_row jsonb; v_ord integer := 0; v_created integer := 0; v_skipped integer := 0; v_filled integer := 0;
  v_map jsonb; v_ids jsonb; v_by text; v_name text; v_phone text; v_email text; v_cid uuid; v_n integer;
  v_seen_email text[] := '{}'; v_seen_phone text[] := '{}'; v_seen_name text[] := '{}';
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
  if not exists (select 1 from public.customer_imports i
                 where i.tenant_id = p_tenant and i.id = p_import and i.user_id = app.uid()
                   and i.undone_at is null and i.finished_at is null) then
    raise exception 'unknown or finished import' using errcode = '22023';
  end if;
  select coalesce(jsonb_object_agg(cm.ord::text, cm.matched_by), '{}'::jsonb),
         coalesce(jsonb_object_agg(cm.ord::text, cm.customer_id), '{}'::jsonb) into v_map, v_ids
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
    if v_by in ('email', 'phone_same_name') and coalesce(p_fill, false) then
      v_cid := (v_ids ->> v_ord::text)::uuid;
      -- só campo vazio; a marca guarda a importação e o valor, para desfazer sem tocar no que a equipe mexer depois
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
  return query select v_created, v_skipped, v_filled;
end $$;

grant execute on function public.import_customers(uuid, uuid, uuid, jsonb, boolean) to authenticated;

-- Desfazer também devolve ao vazio o que a importação completou, se o valor continua o mesmo.
create or replace function public.undo_customer_import(p_tenant uuid, p_import uuid)
returns table (removed integer, kept integer)
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid; v_removed integer := 0; v_kept integer := 0; v_restored integer := 0; v_n integer;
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
  select count(*) filter (where c.import_fills -> 'phone' ->> 'import' = p_import::text and c.phone = c.import_fills -> 'phone' ->> 'value')
       + count(*) filter (where c.import_fills -> 'email' ->> 'import' = p_import::text and c.email = c.import_fills -> 'email' ->> 'value')
    into v_restored from public.customers c where c.tenant_id = p_tenant and c.import_fills is not null;
  update public.customers c set
    phone = case when c.import_fills -> 'phone' ->> 'import' = p_import::text and c.phone = c.import_fills -> 'phone' ->> 'value' then null else c.phone end,
    email = case when c.import_fills -> 'email' ->> 'import' = p_import::text and c.email = c.import_fills -> 'email' ->> 'value' then null else c.email end,
    import_fills = nullif((case when c.import_fills -> 'phone' ->> 'import' = p_import::text then c.import_fills - 'phone' else c.import_fills end)
      - case when c.import_fills -> 'email' ->> 'import' = p_import::text then 'email' else '' end, '{}'::jsonb)
  where c.tenant_id = p_tenant
    and (c.import_fills -> 'phone' ->> 'import' = p_import::text or c.import_fills -> 'email' ->> 'import' = p_import::text);
  update public.customer_imports set undone_at = now() where tenant_id = p_tenant and id = p_import;
  perform app.audit(p_tenant, 'customer_import_undone', 'customer_imports', p_import::text, null,
    jsonb_build_object('removed', v_removed, 'kept', v_kept, 'restored', v_restored), 'importação desfeita');
  return query select v_removed, v_kept;
end $$;
