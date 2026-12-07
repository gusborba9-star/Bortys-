-- O3-11 / C1: captação protegida no perfil público. Um visitante sem login pede contato, orçamento ou horário e o pedido
-- cai numa caixa de entrada da equipe, no mesmo núcleo do CRM.
--
-- Arquitetura de segurança (a primeira ESCRITA anônima do produto; a leitura pública já existe):
--  * a única função nova liberada a `anon` é `request_public_contact`; nenhuma tabela é aberta e nada interno é devolvido
--    (a resposta é só `ok` e, se recusado, um motivo genérico: `invalid` ou `unavailable`);
--  * direito avulso `crm.public_contact`, desligado por padrão e que exige também o perfil público no ar: retirar qualquer
--    um dos dois fecha o formulário na hora e preserva o que já chegou;
--  * proteção em camadas dentro do banco, sem depender de IP nem de cabeçalho: validação de formato antes de qualquer
--    consulta (nada vaza se o endereço existe); teto global; teto por empresa por minuto e por hora; teto por contato por
--    dia; campo-isca (aceita em silêncio e descarta); consentimento explícito e versionado; repetição idêntica descartada;
--    quarentena para o que parece lixo (links, mensagem repetida por outros contatos);
--  * a caixa só mostra o que ficou fora da quarentena; quem pode ver e tratar é quem edita clientes;
--  * o pedido guarda só o necessário (nome, telefone ou e-mail, mensagem curta, serviço pela posição na página) e expira
--    em 90 dias se ninguém tratar; o que a empresa aceitar segue o fluxo normal de cliente/orçamento (C1b).
-- Fora desta entrega e dependente de conta externa: confirmação do contato por e-mail/WhatsApp e Turnstile no envio.
--
-- risco: uma tabela e quatro funções novas; `public_profile` ganha `contact_form` e a posição de cada serviço;
-- app.export_sections() recriada. Para desfazer: remover as funções, a tabela e o recurso do catálogo.

insert into public.features (key, module_key, name, description, default_on) values
  ('crm.public_contact', 'crm', 'Pedidos de contato pelo perfil público', 'Formulário protegido no perfil público: contato, orçamento ou horário', false);

create table public.public_contact_requests (
  tenant_id       uuid not null references public.tenants (id),
  id              uuid not null default gen_random_uuid(),
  kind            text not null check (kind in ('contact', 'quote', 'booking')),
  name            text not null check (length(btrim(name)) >= 2 and length(name) <= 80),
  phone           text check (phone is null or phone ~ '^[0-9]{10,15}$'),
  email           text check (email is null or (length(email) <= 254 and email ~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$')),
  message         text not null check (length(btrim(message)) >= 2 and length(message) <= 600),
  item_id         uuid,
  status          text not null default 'new' check (status in ('new', 'quarantine', 'accepted', 'dismissed')),
  reason          text check (reason is null or reason in ('link', 'repeat')),
  consent_version text not null check (length(consent_version) between 3 and 40),
  consent_at      timestamptz not null default now(),
  contact_key     text not null,
  created_at      timestamptz not null default now(),
  expires_at      timestamptz not null default now() + interval '90 days',
  handled_by      uuid,
  handled_at      timestamptz,
  primary key (tenant_id, id),
  foreign key (tenant_id, item_id) references public.catalog_items (tenant_id, id),
  check (phone is not null or email is not null),
  check (status <> 'quarantine' or reason is not null),
  check ((status in ('accepted', 'dismissed')) = (handled_at is not null))
);
create index public_contact_requests_inbox on public.public_contact_requests (tenant_id, status, created_at desc);
create index public_contact_requests_contact on public.public_contact_requests (tenant_id, contact_key, created_at desc);
create index public_contact_requests_item on public.public_contact_requests (tenant_id, item_id);
alter table public.public_contact_requests enable row level security;
revoke all on public.public_contact_requests from public, anon, authenticated, bortys_worker;

create function app.guard_public_contact() returns trigger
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
  return new;
end $$;
create trigger a_guard before update on public.public_contact_requests
  for each row execute function app.guard_public_contact();
create trigger no_truncate before truncate on public.public_contact_requests
  for each statement execute function app.forbid_change();

-- Segunda trava do direito: nem uma função futura grava pedido sem o recurso.
create function app.gate_public_contact() returns trigger
language plpgsql set search_path = '' as
$$
begin
  perform app.require_feature(new.tenant_id, 'crm.public_contact');
  return new;
end $$;
create trigger a_feature_gate before insert on public.public_contact_requests
  for each row execute function app.gate_public_contact();

-- Conta uma chamada anônima de escrita num balde; recusa o excesso.
create function app.public_write_guard(p_bucket text, p_limit integer) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.public_read_guard(p_bucket, p_limit);
end $$;
revoke all on function app.public_write_guard(text, integer) from public, anon, authenticated;

-- Parece lixo? Devolve o motivo, ou nulo.
create function app.contact_suspect(p_name text, p_message text) returns text
language sql immutable set search_path = '' as
$$
  select case when coalesce(p_name, '') || ' ' || coalesce(p_message, '') ~* '(https?:|www[.]|[a-z0-9-]+[.](com|net|org|xyz|top|ru|info|biz|shop|site|online)([^a-z0-9]|$))'
              then 'link' end
$$;
revoke all on function app.contact_suspect(text, text) from public, anon, authenticated;

-- A única escrita sem login. Valida o formato antes de olhar qualquer cadastro. Recusa por formato ou por endereço indisponível
-- volta como resultado (não como erro), para que o contador da chamada seja gravado; só o excesso de pedidos é erro (53400).
create function public.request_public_contact(p_slug text, p_kind text, p_name text, p_phone text, p_email text,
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
    where x.tenant_id = v_tenant and x.expires_at < now() and x.status in ('new', 'quarantine', 'dismissed')
    limit 50);
  return pg_catalog.jsonb_build_object('ok', true);
end $$;

-- Caixa de entrada: quem edita clientes vê os pedidos da própria empresa. A quarentena é uma aba à parte.
create function public.public_contact_inbox(p_tenant uuid, p_status text default 'new')
returns table (id uuid, kind text, name text, phone text, email text, message text, service text, status text, reason text,
  created_at timestamptz, handled_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.write');
  if p_status is null or p_status not in ('new', 'quarantine', 'accepted', 'dismissed') then
    raise exception 'invalid status' using errcode = '22023';
  end if;
  return query
    select r.id, r.kind, r.name, r.phone, r.email, r.message, c.name, r.status, r.reason, r.created_at, r.handled_at
    from public.public_contact_requests r
    left join public.catalog_items c on c.tenant_id = r.tenant_id and c.id = r.item_id
    where r.tenant_id = p_tenant and r.status = p_status and (r.expires_at > now() or r.status = 'accepted')
    order by r.created_at desc limit 100;
end $$;

-- accept: marca como aceito (o cliente e o orçamento saem do pedido no fluxo normal); dismiss: descarta; release: tira da quarentena.
create function public.handle_public_contact(p_tenant uuid, p_id uuid, p_action text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  r public.public_contact_requests;
begin
  perform app.require_perm(p_tenant, 'customers.write');
  select * into r from public.public_contact_requests where tenant_id = p_tenant and id = p_id for update;
  if not found then raise exception 'no such request' using errcode = '22023'; end if;
  if p_action is null or p_action not in ('accept', 'dismiss', 'release') then
    raise exception 'invalid action' using errcode = '22023';
  end if;
  if r.status in ('accepted', 'dismissed') then
    raise exception 'a handled request is final' using errcode = '22023';
  end if;
  if p_action = 'accept' and r.status = 'quarantine' then
    raise exception 'release the request from quarantine first' using errcode = '22023';
  end if;
  if p_action = 'release' and r.status <> 'quarantine' then
    raise exception 'only a quarantined request can be released' using errcode = '22023';
  end if;
  update public.public_contact_requests set
    status = case p_action when 'accept' then 'accepted' when 'dismiss' then 'dismissed' else 'new' end,
    reason = case when p_action = 'release' then null else reason end,
    handled_by = case when p_action = 'release' then null else app.uid() end,
    handled_at = case when p_action = 'release' then null else now() end
  where tenant_id = p_tenant and id = p_id;
  perform app.audit(p_tenant, 'public_contact_' || p_action, 'public_contact_requests', p_id::text, null,
    pg_catalog.jsonb_build_object('kind', r.kind), 'pedido do perfil público tratado');
end $$;

-- Quantos pedidos esperam resposta (para o aviso no menu); sem identificar ninguém.
create function public.public_contact_pending(p_tenant uuid) returns integer
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.write');
  return (select count(*)::integer from public.public_contact_requests r
          where r.tenant_id = p_tenant and r.status = 'new' and r.expires_at > now());
end $$;

-- A leitura pública passa a dizer se o formulário está aberto e a identificar cada serviço pela posição na página
-- (nunca pelo identificador interno do catálogo).
drop function public.public_profile(text);
create function public.public_profile(p_slug text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  v_known boolean;
  v_result jsonb;
begin
  perform app.public_read_guard('public_profile:all', 3000);
  select exists (select 1 from public.public_profiles x where x.slug = p_slug) into v_known;
  perform app.public_read_guard(case when v_known then 'public_profile:' || p_slug else 'public_profile:unknown' end, 300);
  select pg_catalog.jsonb_build_object(
    'slug', p.slug, 'display_name', p.display_name, 'tagline', p.tagline, 'about', p.about,
    'phone', p.phone, 'whatsapp', p.whatsapp, 'email', p.email, 'city', p.city, 'state', p.state,
    'address_line', p.address_line, 'hours', p.hours, 'policy', p.policy, 'searchable', p.searchable, 'accent', p.accent,
    'contact_form', app.feature_effective(p.tenant_id, 'crm.public_contact'),
    'services', coalesce((
      select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object(
        'position', s.position, 'name', c.name, 'duration_min', c.duration_min,
        'price_cents', case when p.show_prices then c.price_cents end) order by s.position)
      from public.public_profile_services s
      join public.catalog_items c on c.tenant_id = s.tenant_id and c.id = s.item_id
      where s.tenant_id = p.tenant_id and c.active and c.kind = 'service'), '[]'::jsonb))
  into v_result
  from public.public_profiles p
  join public.tenants t on t.id = p.tenant_id
  where p.slug = p_slug and p.published and t.status = 'active'
    and app.feature_effective(p.tenant_id, 'crm.public_profile');
  return v_result;
end $$;

revoke all on function public.public_profile(text), public.request_public_contact(text, text, text, text, text, text, integer, boolean, text),
  public.public_contact_inbox(uuid, text), public.handle_public_contact(uuid, uuid, text), public.public_contact_pending(uuid)
  from public, anon;
grant execute on function public.public_contact_inbox(uuid, text), public.handle_public_contact(uuid, uuid, text),
  public.public_contact_pending(uuid) to authenticated;
-- exceções declaradas: ver contracts/schema-registry.json (anonymousFunctions)
grant execute on function public.public_profile(text), public.request_public_contact(text, text, text, text, text, text, integer, boolean, text) to anon;

-- Cópia da empresa: os pedidos de contato entram nas seções.
create or replace function app.export_sections() returns table (section text, kind text, omit text[])
language sql immutable set search_path = '' as
$$
  select * from (values
    ('attachments', 'uuid', '{storage_key}'),
    ('audit_events', 'bigint', '{}'::text[]),
    ('bookings', 'uuid', '{}'),
    ('care_closures', 'uuid', '{}'),
    ('care_plans', 'uuid', '{}'),
    ('care_tasks', 'uuid', '{}'),
    ('care_template_steps', 'row', '{}'),
    ('care_templates', 'uuid', '{}'),
    ('catalog_items', 'uuid', '{}'),
    ('channel_checkins', 'uuid', '{}'),
    ('channel_events', 'uuid', '{}'),
    ('channel_holds', 'row', '{}'),
    ('channel_mutes', 'row', '{}'),
    ('channel_policies', 'row', '{}'),
    ('channel_replies', 'uuid', '{}'),
    ('channel_requests', 'uuid', '{}'),
    ('consent_records', 'uuid', '{}'),
    ('conversations', 'uuid', '{}'),
    ('customer_accesses', 'uuid', '{}'),
    ('customer_assets', 'uuid', '{}'),
    ('customer_guardians', 'uuid', '{cpf,declared_ip}'),
    ('customer_imports', 'uuid', '{}'),
    ('customer_links', 'uuid', '{token_hash}'),
    ('customer_relationships', 'row', '{}'),
    ('customer_reports', 'uuid', '{}'),
    ('customer_share_views', 'row', '{}'),
    ('customer_shares', 'uuid', '{}'),
    ('customer_transfers', 'uuid', '{}'),
    ('customers', 'uuid', '{}'),
    ('data_requests', 'uuid', '{}'),
    ('external_links', 'uuid', '{}'),
    ('field_visits', 'uuid', '{}'),
    ('incident_notices', 'uuid', '{}'),
    ('ledger_entries', 'uuid', '{}'),
    ('legal_entities', 'uuid', '{}'),
    ('memberships', 'uuid', '{}'),
    ('messages', 'uuid', '{}'),
    ('payment_references', 'uuid', '{}'),
    ('public_contact_requests', 'uuid', '{contact_key}'),
    ('public_profile_services', 'row', '{}'),
    ('public_profiles', 'row', '{}'),
    ('quote_cancellations', 'uuid', '{}'),
    ('quote_lines', 'uuid', '{}'),
    ('quotes', 'uuid', '{}'),
    ('resources', 'uuid', '{}'),
    ('role_assignments', 'uuid', '{}'),
    ('role_permissions', 'row', '{}'),
    ('roles', 'uuid', '{}'),
    ('sentinel_decisions', 'row', '{}'),
    ('service_requests', 'uuid', '{}'),
    ('stock_items', 'uuid', '{}'),
    ('stock_movements', 'uuid', '{}'),
    ('support_access', 'uuid', '{}'),
    ('support_access_log', 'bigint', '{}'),
    ('tenant_entitlements', 'row', '{}'),
    ('tenant_features', 'row', '{}'),
    ('tenant_limits', 'row', '{}'),
    ('tenant_modules', 'row', '{}'),
    ('unit_closures', 'uuid', '{}'),
    ('units', 'uuid', '{}'),
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;
