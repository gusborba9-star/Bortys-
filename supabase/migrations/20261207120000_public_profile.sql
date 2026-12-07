-- O3-11: perfil público da empresa (Business Web mínimo). Contato, horários, política e serviços que a empresa ESCOLHE
-- publicar, numa página sem login.
--
-- Arquitetura de segurança (primeira superfície anônima do produto):
--  * até aqui `anon` não tinha privilégio nenhum. A única exceção é a função `public_profile(slug)`: leitura, projeção
--    fixa, sem listagem, sem escrita anônima. Qualquer pessoa com a chave pública do projeto pode chamá-la direto; por
--    isso ela só devolve o que a própria empresa publicou e nunca um identificador interno;
--  * perfil inexistente, não publicado, de empresa suspensa ou sem o direito responde igual (nulo): sem enumeração;
--  * publicar exige permissão de administração e o direito avulso `crm.public_profile` (desligado por padrão: a Bortys
--    libera por empresa). Retirar o direito esconde a página na hora e preserva o cadastro;
--  * o endereço não muda enquanto a página está publicada (evita trocar o dono de um link já divulgado);
--  * serviços publicados são uma escolha por item do catálogo (nenhum entra sozinho); preço só aparece se a empresa pedir;
--  * a página só pede ser indexada por buscadores se a empresa marcar; o padrão é não indexar.
-- Pedido anônimo (formulário público) fica de fora: exigiria proteção contra abuso (captcha), que depende de configuração
-- externa. A conversão usa os canais que a empresa publicou.
--
-- risco: duas tabelas e funções novas; uma função executável por anon (a leitura); app.export_sections() recriada.
-- Para desfazer: remover as funções, as duas tabelas e o recurso do catálogo.

insert into public.features (key, module_key, name, description, default_on) values
  ('crm.public_profile', 'crm', 'Perfil público da empresa', 'Página pública com contato, horários e os serviços que a empresa escolher mostrar', false);

create table public.public_profiles (
  tenant_id    uuid primary key references public.tenants (id),
  slug         text not null unique check (slug ~ '^[a-z0-9](-?[a-z0-9])*$' and length(slug) >= 3 and length(slug) <= 40),
  display_name text not null check (length(btrim(display_name)) >= 2 and length(display_name) <= 80),
  tagline      text check (tagline is null or (btrim(tagline) <> '' and length(tagline) <= 120)),
  about        text check (about is null or (btrim(about) <> '' and length(about) <= 1000)),
  phone        text check (phone is null or phone ~ '^[0-9]{10,15}$'),
  whatsapp     text check (whatsapp is null or whatsapp ~ '^[0-9]{10,15}$'),
  email        text check (email is null or (length(email) <= 254 and email ~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$')),
  city         text check (city is null or (btrim(city) <> '' and length(city) <= 80)),
  state        text check (state is null or state ~ '^[A-Z]{2}$'),
  address_line text check (address_line is null or (btrim(address_line) <> '' and length(address_line) <= 160)),
  hours        text check (hours is null or (btrim(hours) <> '' and length(hours) <= 400)),
  policy       text check (policy is null or (btrim(policy) <> '' and length(policy) <= 500)),
  show_prices  boolean not null default false,
  searchable   boolean not null default false,
  published    boolean not null default false,
  published_at timestamptz,
  updated_at   timestamptz not null default now(),
  updated_by   uuid not null,
  check (not published or phone is not null or whatsapp is not null or email is not null),
  check (published = (published_at is not null))
);
alter table public.public_profiles enable row level security;
revoke all on public.public_profiles from public, anon, authenticated, bortys_worker;

create table public.public_profile_services (
  tenant_id uuid not null references public.public_profiles (tenant_id),
  item_id   uuid not null,
  position  integer not null check (position >= 1 and position <= 30),
  primary key (tenant_id, item_id),
  foreign key (tenant_id, item_id) references public.catalog_items (tenant_id, id)
);
alter table public.public_profile_services enable row level security;
revoke all on public.public_profile_services from public, anon, authenticated, bortys_worker;

-- Só as funções mudam o perfil; a empresa e o endereço de uma página publicada não mudam por outro caminho.
create function app.guard_public_profile() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if new.tenant_id <> old.tenant_id then
    raise exception 'public profile company is immutable' using errcode = '23514';
  end if;
  if old.published and new.published and new.slug <> old.slug then
    raise exception 'unpublish before changing the address' using errcode = '22023';
  end if;
  return new;
end $$;
create trigger a_guard before update on public.public_profiles
  for each row execute function app.guard_public_profile();
create trigger no_truncate before truncate on public.public_profiles
  for each statement execute function app.forbid_change();
create trigger no_truncate before truncate on public.public_profile_services
  for each statement execute function app.forbid_change();

-- Direito (T-10): publicar (ou salvar rascunho) exige o recurso; despublicar nunca fica atrás de degrau.
create function app.gate_public_profile() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'INSERT' or new.published then
    perform app.require_feature(new.tenant_id, 'crm.public_profile');
  end if;
  return new;
end $$;
create trigger a_feature_gate before insert or update on public.public_profiles
  for each row execute function app.gate_public_profile();

-- Endereços que são rotas do próprio produto ou que confundem com ele não podem ser de empresa.
create function app.public_slug_ok(p_slug text) returns boolean
language sql immutable set search_path = '' as
$$
  select p_slug ~ '^[a-z0-9](-?[a-z0-9])*$' and length(p_slug) >= 3 and length(p_slug) <= 40
     and p_slug <> all (array['admin', 'api', 'app', 'login', 'canal', 'convite', 'empresas', 'plataforma', 'suporte',
       'minhas-empresas', 'preferencias', 'seguranca', 'compartilhados', 'bortys', 'www', 'ajuda', 'termos',
       'privacidade', 'status', 'blog', 'static', 'assets', 'public', 'null', 'undefined'])
$$;
revoke all on function app.public_slug_ok(text) from public, anon, authenticated;

create function app.digits(p_value text) returns text
language sql immutable set search_path = '' as
$$ select nullif(pg_catalog.regexp_replace(coalesce(p_value, ''), '[^0-9]', '', 'g'), '') $$;
revoke all on function app.digits(text) from public, anon, authenticated;

-- Salva o rascunho (não publica). Texto vazio vira ausente.
create function public.save_public_profile(p_tenant uuid, p_slug text, p_display_name text, p_tagline text, p_about text,
  p_phone text, p_whatsapp text, p_email text, p_city text, p_state text, p_address text, p_hours text, p_policy text,
  p_show_prices boolean, p_searchable boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_slug text := lower(btrim(coalesce(p_slug, '')));
begin
  perform app.require_perm(p_tenant, 'access.manage');
  perform app.require_feature(p_tenant, 'crm.public_profile');
  if not app.public_slug_ok(v_slug) then
    raise exception 'invalid public address' using errcode = '22023';
  end if;
  insert into public.public_profiles as p (tenant_id, slug, display_name, tagline, about, phone, whatsapp, email, city, state,
      address_line, hours, policy, show_prices, searchable, updated_by)
    values (p_tenant, v_slug, btrim(coalesce(p_display_name, '')), nullif(btrim(p_tagline), ''), nullif(btrim(p_about), ''),
      app.digits(p_phone), app.digits(p_whatsapp), nullif(lower(btrim(p_email)), ''), nullif(btrim(p_city), ''),
      nullif(upper(btrim(p_state)), ''), nullif(btrim(p_address), ''), nullif(btrim(p_hours), ''), nullif(btrim(p_policy), ''),
      coalesce(p_show_prices, false), coalesce(p_searchable, false), app.uid())
  on conflict (tenant_id) do update set slug = excluded.slug, display_name = excluded.display_name,
      tagline = excluded.tagline, about = excluded.about, phone = excluded.phone, whatsapp = excluded.whatsapp,
      email = excluded.email, city = excluded.city, state = excluded.state, address_line = excluded.address_line,
      hours = excluded.hours, policy = excluded.policy, show_prices = excluded.show_prices,
      searchable = excluded.searchable, updated_at = now(), updated_by = app.uid();
  perform app.audit(p_tenant, 'public_profile_saved', 'public_profiles', p_tenant::text, null,
    pg_catalog.jsonb_build_object('slug', v_slug), 'perfil público salvo');
end $$;

create function public.publish_public_profile(p_tenant uuid, p_published boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  p public.public_profiles;
begin
  perform app.require_perm(p_tenant, 'access.manage');
  perform app.lock_tenant(p_tenant);
  select * into p from public.public_profiles where tenant_id = p_tenant for update;
  if not found then raise exception 'no public profile' using errcode = '22023'; end if;
  if p_published is null then raise exception 'invalid state' using errcode = '22023'; end if;
  if p_published then
    if not exists (select 1 from public.tenants t where t.id = p_tenant and t.status = 'active') then
      raise exception 'company is not active' using errcode = '22023';
    end if;
    update public.public_profiles set published = true, published_at = coalesce(published_at, now()),
      updated_at = now(), updated_by = app.uid() where tenant_id = p_tenant;
  else
    update public.public_profiles set published = false, published_at = null,
      updated_at = now(), updated_by = app.uid() where tenant_id = p_tenant;
  end if;
  perform app.audit(p_tenant, case when p_published then 'public_profile_published' else 'public_profile_unpublished' end,
    'public_profiles', p_tenant::text, null, pg_catalog.jsonb_build_object('slug', p.slug),
    case when p_published then 'perfil público publicado' else 'perfil público retirado do ar' end);
end $$;

-- Troca a lista de serviços mostrados: só serviços ativos do catálogo da própria empresa, no máximo 30.
create function public.set_public_services(p_tenant uuid, p_items uuid[]) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_items uuid[] := coalesce(p_items, '{}');
begin
  perform app.require_perm(p_tenant, 'access.manage');
  perform app.require_feature(p_tenant, 'crm.public_profile');
  perform app.lock_tenant(p_tenant);
  if not exists (select 1 from public.public_profiles where tenant_id = p_tenant) then
    raise exception 'no public profile' using errcode = '22023';
  end if;
  if cardinality(v_items) > 30 or cardinality(v_items) <> (select count(distinct x) from unnest(v_items) x)
     or exists (select 1 from unnest(v_items) x where x is null) then
    raise exception 'invalid service list' using errcode = '22023';
  end if;
  if (select count(*) from public.catalog_items c
      where c.tenant_id = p_tenant and c.id = any (v_items) and c.kind = 'service' and c.active) <> cardinality(v_items) then
    raise exception 'unknown or inactive service' using errcode = '22023';
  end if;
  delete from public.public_profile_services where tenant_id = p_tenant;
  insert into public.public_profile_services (tenant_id, item_id, position)
    select p_tenant, x.item, x.ord from unnest(v_items) with ordinality as x(item, ord);
  perform app.audit(p_tenant, 'public_profile_services', 'public_profiles', p_tenant::text, null,
    pg_catalog.jsonb_build_object('count', cardinality(v_items)), 'serviços do perfil público atualizados');
end $$;

-- O que a equipe vê para editar: o cadastro e os serviços escolhidos (nulo se ainda não existe).
create function public.my_public_profile(p_tenant uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare
  v jsonb;
begin
  perform app.require_perm(p_tenant, 'access.manage');
  select pg_catalog.to_jsonb(p) - 'tenant_id' - 'updated_by' into v from public.public_profiles p where p.tenant_id = p_tenant;
  if v is null then return null; end if;
  return v || pg_catalog.jsonb_build_object('services', coalesce((
    select pg_catalog.jsonb_agg(s.item_id order by s.position) from public.public_profile_services s
    where s.tenant_id = p_tenant), '[]'::jsonb));
end $$;

-- A única leitura sem login. Projeção fixa; nulo para tudo que não está no ar.
create function public.public_profile(p_slug text) returns jsonb
language sql stable security definer set search_path = '' as
$$
  select pg_catalog.jsonb_build_object(
    'slug', p.slug, 'display_name', p.display_name, 'tagline', p.tagline, 'about', p.about,
    'phone', p.phone, 'whatsapp', p.whatsapp, 'email', p.email, 'city', p.city, 'state', p.state,
    'address_line', p.address_line, 'hours', p.hours, 'policy', p.policy, 'searchable', p.searchable,
    'services', coalesce((
      select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object(
        'name', c.name, 'duration_min', c.duration_min,
        'price_cents', case when p.show_prices then c.price_cents end) order by s.position)
      from public.public_profile_services s
      join public.catalog_items c on c.tenant_id = s.tenant_id and c.id = s.item_id
      where s.tenant_id = p.tenant_id and c.active and c.kind = 'service'), '[]'::jsonb))
  from public.public_profiles p
  join public.tenants t on t.id = p.tenant_id
  where p.slug = p_slug and p.published and t.status = 'active'
    and app.feature_effective(p.tenant_id, 'crm.public_profile')
$$;

revoke all on function public.save_public_profile(uuid, text, text, text, text, text, text, text, text, text, text, text, text, boolean, boolean),
  public.publish_public_profile(uuid, boolean), public.set_public_services(uuid, uuid[]), public.my_public_profile(uuid),
  public.public_profile(text) from public, anon;
grant execute on function public.save_public_profile(uuid, text, text, text, text, text, text, text, text, text, text, text, text, boolean, boolean),
  public.publish_public_profile(uuid, boolean), public.set_public_services(uuid, uuid[]), public.my_public_profile(uuid) to authenticated;
-- exceção única e declarada: ver contracts/schema-registry.json (anonymousFunctions)
grant execute on function public.public_profile(text) to anon;

-- Cópia da empresa: o perfil e a lista de serviços entram nas seções.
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
