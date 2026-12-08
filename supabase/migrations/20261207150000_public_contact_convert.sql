-- Onda 4.2, O3-11 C1b: do pedido de contato ao cliente, à solicitação e ao orçamento, sem digitar de novo.
-- O que o mercado entrega: o formulário do site vira um e-mail ou uma linha de planilha; alguém copia para o cadastro, não
-- percebe que o cliente já existia e cria o duplicado, e ninguém sabe qual pedido já foi tratado.
-- O que o Bortys entrega: um único passo, atômico e idempotente. O banco mostra os cadastros que já batem com o telefone ou o
-- e-mail (só os que quem converte pode ver); se houver algum, a equipe escolhe de propósito entre usar o existente ou criar
-- um novo. O pedido vira a solicitação do funil comum (com a origem «perfil público»), e, se a equipe quiser, o orçamento em
-- rascunho já com o serviço pedido. Converter de novo devolve o mesmo resultado e nunca cria um segundo cliente.
-- Nada vira compromisso: agendamento continua sendo escolha de horário na agenda, e orçamento nasce como rascunho.

alter table public.public_contact_requests
  add column converted_customer_id uuid,
  add column converted_request_id uuid,
  add column converted_quote_id uuid,
  add column converted_at timestamptz,
  add constraint public_contact_requests_converted_all check
    (converted_at is not null or (converted_customer_id is null and converted_request_id is null and converted_quote_id is null)),
  -- a conversão pode ser desfeita pela exclusão do cliente (eliminação por prazo); o vínculo some, o pedido não decide nada
  add constraint public_contact_requests_customer_fkey foreign key (tenant_id, converted_customer_id)
    references public.customers (tenant_id, id) on delete set null (converted_customer_id),
  add constraint public_contact_requests_request_fkey foreign key (tenant_id, converted_request_id)
    references public.service_requests (tenant_id, id) on delete set null (converted_request_id),
  add constraint public_contact_requests_quote_fkey foreign key (tenant_id, converted_quote_id)
    references public.quotes (tenant_id, id) on delete set null (converted_quote_id);
create index public_contact_requests_customer on public.public_contact_requests (tenant_id, converted_customer_id);
create index public_contact_requests_request on public.public_contact_requests (tenant_id, converted_request_id);
create index public_contact_requests_quote on public.public_contact_requests (tenant_id, converted_quote_id);

-- O vínculo da conversão só nasce uma vez e só some quando o registro ligado é apagado; nunca aponta para outro.
create or replace function app.guard_public_contact() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if (new.tenant_id, new.id, new.kind, new.name, new.phone, new.email, new.message, new.item_id, new.consent_version,
      new.consent_at, new.contact_key, new.created_at, new.expires_at)
     is distinct from (old.tenant_id, old.id, old.kind, old.name, old.phone, old.email, old.message, old.item_id,
      old.consent_version, old.consent_at, old.contact_key, old.created_at, old.expires_at) then
    raise exception 'a contact request is immutable except for its status' using errcode = '23514';
  end if;
  if old.status in ('accepted', 'dismissed') and new.status <> old.status then
    raise exception 'a handled request is final' using errcode = '22023';
  end if;
  if (old.converted_customer_id is not null and new.converted_customer_id is not null
        and new.converted_customer_id <> old.converted_customer_id)
     or (old.converted_request_id is not null and new.converted_request_id is not null
        and new.converted_request_id <> old.converted_request_id)
     or (old.converted_quote_id is not null and new.converted_quote_id is not null
        and new.converted_quote_id <> old.converted_quote_id)
     or (old.converted_at is not null and new.converted_at is distinct from old.converted_at) then
    raise exception 'a converted request keeps its conversion' using errcode = '22023';
  end if;
  return new;
end $$;

-- Quem pode ver o cadastro, como a política de leitura da carteira (empresa compartilhada ou carteira própria).
create function app.contact_customer_visible(p_tenant uuid, p_customer uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select p_tenant = any ((select app.shared_tenants())::uuid[])
      or exists (select 1 from app.my_portfolio() p where p.tenant_id = p_tenant and p.customer_id = p_customer)
$$;
revoke all on function app.contact_customer_visible(uuid, uuid) from public, anon, authenticated;

-- Os cadastros que já batem com o pedido (telefone ou e-mail), no máximo 5, só os que quem consulta pode ver.
create function public.public_contact_matches(p_tenant uuid, p_id uuid)
returns table (customer_id uuid, name text, phone text, email text, matched_by text)
language plpgsql stable security definer set search_path = '' as
$$
declare
  r public.public_contact_requests;
begin
  perform app.require_perm(p_tenant, 'customers.write');
  select * into r from public.public_contact_requests x where x.tenant_id = p_tenant and x.id = p_id;
  if not found then raise exception 'no such request' using errcode = '22023'; end if;
  return query
    select c.id, c.name, c.phone, c.email,
           case when app.phone_key(c.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone) then 'phone'
                else 'email' end
    from public.customers c
    where c.tenant_id = p_tenant and c.merged_into is null and c.erased_at is null and c.purged_at is null
      and app.contact_customer_visible(p_tenant, c.id)
      and ((app.phone_key(r.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone))
           or (app.email_key(r.email) is not null and app.email_key(c.email) = app.email_key(r.email)))
    order by (app.phone_key(c.phone) is not distinct from app.phone_key(r.phone)) desc, c.created_at
    limit 5;
end $$;

-- Converte o pedido. Idempotente: já convertido devolve o mesmo resultado, sem criar nada.
create function public.convert_public_contact(p_tenant uuid, p_id uuid, p_unit uuid, p_customer uuid default null,
  p_new boolean default false, p_quote boolean default false) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  r public.public_contact_requests;
  v_entity uuid;
  v_customer uuid := p_customer;
  v_cust_entity uuid;
  v_request uuid := gen_random_uuid();
  v_quote uuid;
  v_item public.catalog_items;
  v_summary text;
begin
  perform app.require_perm(p_tenant, 'customers.write');
  select * into r from public.public_contact_requests x where x.tenant_id = p_tenant and x.id = p_id for update;
  if not found then raise exception 'no such request' using errcode = '22023'; end if;
  if r.converted_at is not null then
    return pg_catalog.jsonb_build_object('customer_id', r.converted_customer_id, 'request_id', r.converted_request_id,
      'quote_id', r.converted_quote_id, 'repeated', true);
  end if;
  if r.status = 'quarantine' then raise exception 'release the request from quarantine first' using errcode = '22023'; end if;
  if r.status = 'dismissed' then raise exception 'a dismissed request cannot be converted' using errcode = '22023'; end if;
  if r.status = 'new' and r.expires_at < now() then raise exception 'the request expired' using errcode = '22023'; end if;
  select u.legal_entity_id into v_entity from public.units u where u.tenant_id = p_tenant and u.id = p_unit;
  if v_entity is null then raise exception 'no such unit' using errcode = '22023'; end if;
  if not app.has_perm(p_tenant, 'requests.write', p_unit) then
    raise exception 'permission requests.write required' using errcode = '42501';
  end if;
  if p_quote and not app.has_perm(p_tenant, 'quotes.write', p_unit) then
    raise exception 'permission quotes.write required' using errcode = '42501';
  end if;

  if v_customer is not null then
    select c.legal_entity_id into v_cust_entity from public.customers c
    where c.tenant_id = p_tenant and c.id = v_customer and c.merged_into is null and c.erased_at is null
      and c.purged_at is null and app.contact_customer_visible(p_tenant, c.id);
    if v_cust_entity is null then raise exception 'no such customer' using errcode = '22023'; end if;
    if v_cust_entity <> v_entity then
      raise exception 'the customer belongs to another legal entity than the unit' using errcode = '22023';
    end if;
  else
    -- ambiguidade resolvida por gente: com cadastro parecido, ou escolhe o existente, ou declara que é um novo
    if not p_new and exists (select 1 from public.public_contact_matches(p_tenant, p_id)) then
      raise exception 'matching customers exist: choose one or confirm a new one' using errcode = '22023';
    end if;
    v_customer := gen_random_uuid();
    insert into public.customers (tenant_id, id, legal_entity_id, name, phone, email, source_system, source_code)
      values (p_tenant, v_customer, v_entity, r.name, r.phone, r.email, 'perfil_publico', p_id::text);
  end if;

  if r.item_id is not null then
    select * into v_item from public.catalog_items i where i.tenant_id = p_tenant and i.id = r.item_id and i.active;
  end if;
  v_summary := '[' || r.kind || '] ' || coalesce(v_item.name || ': ', '') || r.message;
  insert into public.service_requests (tenant_id, unit_id, id, legal_entity_id, customer_id, summary, source_channel)
    values (p_tenant, p_unit, v_request, v_entity, v_customer, pg_catalog.left(v_summary, 2000), 'public_profile');

  if p_quote then
    v_quote := gen_random_uuid();
    insert into public.quotes (tenant_id, unit_id, id, legal_entity_id, customer_id, request_id)
      values (p_tenant, p_unit, v_quote, v_entity, v_customer, v_request);
    if v_item.id is not null then
      insert into public.quote_lines (tenant_id, unit_id, quote_id, catalog_item_id, description, quantity, unit_price_cents)
        values (p_tenant, p_unit, v_quote, v_item.id, v_item.name, 1, v_item.price_cents);
    end if;
    update public.service_requests set status = 'triaged' where tenant_id = p_tenant and id = v_request;
    update public.service_requests set status = 'converted' where tenant_id = p_tenant and id = v_request;
  end if;

  update public.public_contact_requests set status = 'accepted', handled_by = app.uid(),
    handled_at = coalesce(handled_at, now()), converted_customer_id = v_customer, converted_request_id = v_request,
    converted_quote_id = v_quote, converted_at = now()
  where tenant_id = p_tenant and id = p_id;
  perform app.audit(p_tenant, 'public_contact_converted', 'public_contact_requests', p_id::text, null,
    pg_catalog.jsonb_build_object('customer_id', v_customer, 'request_id', v_request, 'quote_id', v_quote,
      'new_customer', p_customer is null), 'pedido do perfil público convertido');
  return pg_catalog.jsonb_build_object('customer_id', v_customer, 'request_id', v_request, 'quote_id', v_quote,
    'repeated', false);
end $$;

-- A caixa de entrada passa a mostrar o que foi feito com o pedido aceito; só pedidos sem conversão ficam para sempre.
-- risco: troca a assinatura (ganha customer_id, quote_id e matches); só a tela da equipe a chama e muda no mesmo envio.
drop function public.public_contact_inbox(uuid, text);
create function public.public_contact_inbox(p_tenant uuid, p_status text default 'new')
returns table (id uuid, kind text, name text, phone text, email text, message text, service text, status text, reason text,
  created_at timestamptz, handled_at timestamptz, customer_id uuid, quote_id uuid, matches integer)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.write');
  if p_status is null or p_status not in ('new', 'quarantine', 'accepted', 'dismissed') then
    raise exception 'invalid status' using errcode = '22023';
  end if;
  return query
    select r.id, r.kind, r.name, r.phone, r.email, r.message, c.name, r.status, r.reason, r.created_at, r.handled_at,
           case when app.contact_customer_visible(p_tenant, r.converted_customer_id) then r.converted_customer_id end,
           r.converted_quote_id,
           case when r.status = 'new' then (select count(*)::integer from public.customers m
             where m.tenant_id = p_tenant and m.merged_into is null and m.erased_at is null and m.purged_at is null
               and ((app.phone_key(r.phone) is not null and app.phone_key(m.phone) = app.phone_key(r.phone))
                    or (app.email_key(r.email) is not null and app.email_key(m.email) = app.email_key(r.email)))
               and app.contact_customer_visible(p_tenant, m.id)) else 0 end
    from public.public_contact_requests r
    left join public.catalog_items c on c.tenant_id = r.tenant_id and c.id = r.item_id
    where r.tenant_id = p_tenant and r.status = p_status
      and (r.expires_at > now() or (r.status = 'accepted' and r.converted_at is null))
    order by r.created_at desc limit 100;
end $$;

-- A limpeza oportunista também recolhe os convertidos vencidos: os dados já vivem no cadastro e na solicitação.
create or replace function public.request_public_contact(p_slug text, p_kind text, p_name text, p_phone text, p_email text,
  p_message text, p_service integer, p_consent boolean, p_trap text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  v_name text := btrim(coalesce(p_name, ''));
  v_message text := btrim(coalesce(p_message, ''));
  v_phone text := app.digits(p_phone);
  v_email text := nullif(lower(btrim(coalesce(p_email, ''))), '');
  v_tenant uuid;
  v_item uuid;
  v_key text;
  v_status text := 'new';
  v_reason text;
begin
  perform app.public_write_guard('public_contact:all', 600);
  -- formato primeiro: um erro de formato não diz se o endereço existe
  if p_slug is null or p_slug !~ '^[a-z0-9](-?[a-z0-9])*$' or length(p_slug) > 40
     or p_kind is null or p_kind not in ('contact', 'quote', 'booking')
     or length(v_name) < 2 or length(v_name) > 80 or length(v_message) < 2 or length(v_message) > 600
     or (v_phone is null and v_email is null)
     or (v_phone is not null and v_phone !~ '^[0-9]{10,15}$')
     or (v_email is not null and (length(v_email) > 254 or v_email !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$'))
     or (p_service is not null and (p_service < 1 or p_service > 30))
     or coalesce(p_consent, false) is not true then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  -- isca: quem preencheu um campo escondido é robô; responde igual e não guarda
  if btrim(coalesce(p_trap, '')) <> '' then
    perform app.public_write_guard('public_contact:trap', 300);
    return pg_catalog.jsonb_build_object('ok', true);
  end if;
  select p.tenant_id into v_tenant
  from public.public_profiles p join public.tenants t on t.id = p.tenant_id
  where p.slug = p_slug and p.published and t.status = 'active'
    and app.feature_effective(p.tenant_id, 'crm.public_profile') and app.feature_effective(p.tenant_id, 'crm.public_contact');
  if v_tenant is null then
    perform app.public_write_guard('public_contact:unknown', 60);
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
  end if;
  perform app.public_write_guard('public_contact:' || v_tenant::text, 20);
  if (select count(*) from public.public_contact_requests r
      where r.tenant_id = v_tenant and r.created_at > now() - interval '1 hour') >= 60 then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  v_key := pg_catalog.md5(coalesce(v_phone, '') || '|' || coalesce(v_email, ''));
  if (select count(*) from public.public_contact_requests r
      where r.tenant_id = v_tenant and r.contact_key = v_key and r.created_at > now() - interval '1 day') >= 3 then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  -- o mesmo pedido de novo (duplo clique, reenvio) não vira dois
  if exists (select 1 from public.public_contact_requests r
             where r.tenant_id = v_tenant and r.contact_key = v_key and r.message = v_message
               and r.created_at > now() - interval '1 day') then
    return pg_catalog.jsonb_build_object('ok', true);
  end if;
  if p_service is not null then
    select s.item_id into v_item from public.public_profile_services s
    join public.catalog_items c on c.tenant_id = s.tenant_id and c.id = s.item_id
    where s.tenant_id = v_tenant and s.position = p_service and c.active and c.kind = 'service';
    if v_item is null then
      return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
    end if;
  end if;
  v_reason := app.contact_suspect(v_name, v_message);
  -- a mesma mensagem vinda de contatos diferentes na última hora é campanha
  if v_reason is null and exists (select 1 from public.public_contact_requests r
      where r.tenant_id = v_tenant and r.message = v_message and r.contact_key <> v_key
        and r.created_at > now() - interval '1 hour') then
    v_reason := 'repeat';
  end if;
  if v_reason is not null then v_status := 'quarantine'; end if;
  insert into public.public_contact_requests (tenant_id, kind, name, phone, email, message, item_id, status, reason,
      consent_version, contact_key)
    values (v_tenant, p_kind, v_name, v_phone, v_email, v_message, v_item, v_status, v_reason, 'contato-v1', v_key);
  -- limpeza oportunista do que venceu, por empresa e em lote pequeno
  delete from public.public_contact_requests d
  where d.tenant_id = v_tenant and d.id in (
    select x.id from public.public_contact_requests x
    where x.tenant_id = v_tenant and x.expires_at < now()
      and (x.status in ('new', 'quarantine', 'dismissed') or x.converted_at is not null)
    limit 50);
  return pg_catalog.jsonb_build_object('ok', true);
end $$;

-- A eliminação física do cliente apaga também os pedidos de contato que viraram o cadastro dele.
create or replace function app.purge_customer(p_tenant uuid, p_customer uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  c public.customers;
begin
  select * into c from public.customers where tenant_id = p_tenant and id = p_customer for update;
  if not found or c.erased_at is null or c.purged_at is not null or c.retain_until is null or c.retain_until > now() then
    return null;
  end if;
  perform pg_catalog.set_config('app.erasing', 'on', true);

  delete from public.channel_checkins    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.channel_replies     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_reports    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_share_views where tenant_id = p_tenant
    and share_id in (select id from public.customer_shares where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.customer_shares     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.messages            where tenant_id = p_tenant
    and conversation_id in (select id from public.conversations where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.conversations       where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.care_closures       where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.care_tasks          where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.care_plans          where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.quote_cancellations where tenant_id = p_tenant
    and quote_id in (select id from public.quotes where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.quote_lines         where tenant_id = p_tenant
    and quote_id in (select id from public.quotes where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.work_orders         where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.public_contact_requests where tenant_id = p_tenant and converted_customer_id = p_customer;
  delete from public.quotes              where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.service_requests    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.bookings            where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.field_visits        where tenant_id = p_tenant and customer_id = p_customer;
  -- o arquivo físico já foi apagado pelo trabalhador; o que ainda não foi continua na fila até ser
  delete from public.attachments         where tenant_id = p_tenant and customer_id = p_customer and purged_at is not null;
  delete from public.customer_assets     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.channel_requests    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.sentinel_decisions  where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_relationships where tenant_id = p_tenant and customer_id = p_customer;

  -- o que fica como prova perde os dados pessoais
  update public.customer_guardians
     set name = 'Responsável removido', cpf = null, contact = null,
         case_ref = case when case_ref is null then null else 'removido' end
   where tenant_id = p_tenant and customer_id = p_customer;
  update public.customers
     set name = 'Titular removido', birth_date = null, import_fills = null, purged_at = now()
   where tenant_id = p_tenant and id = p_customer;
  perform pg_catalog.set_config('app.erasing', 'off', true);
  perform app.audit(p_tenant, 'customer_purged', 'customers', p_customer::text, null,
    '{}'::jsonb, 'guarda vencida: conteúdo apagado');
  return '{}'::jsonb;
end $$;

grant execute on function public.public_contact_matches(uuid, uuid), public.convert_public_contact(uuid, uuid, uuid, uuid, boolean, boolean),
  public.public_contact_inbox(uuid, text) to authenticated;
