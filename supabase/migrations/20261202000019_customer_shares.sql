-- Onda 3, fatia 11: compartilhamento pontual da ficha de um cliente com alguém de fora (só leitura, com prazo).
-- O que o mercado entrega: link público que qualquer um com o endereço abre (e que costuma não vencer), ou exportar
-- PDF e mandar por e-mail, sem rastro e sem como desfazer. O que o Bortys entrega: o compartilhamento é com uma
-- pessoa (pelo e-mail da conta dela), só enxerga as seções escolhidas (nunca contato, conversas ou consentimentos),
-- vence sozinho em até 30 dias, a empresa revoga quando quiser e sabe quantas vezes e quando foi aberto.
-- Quem compartilha só entrega o que ele mesmo lê em toda a empresa: não há escalada por compartilhamento.

insert into public.permissions (code, description) values
  ('customers.share', 'Compartilhar a ficha de um cliente com alguém de fora, só para leitura');

create table public.customer_shares (
  tenant_id   uuid not null,
  id          uuid not null default gen_random_uuid(),
  customer_id uuid not null,
  email       text not null check (email = lower(email) and length(email) between 3 and 254),
  sections    text[] not null default '{}'
              check (sections <@ array['requests', 'quotes', 'bookings', 'work_orders'] and cardinality(sections) <= 4),
  created_by  uuid not null,
  created_at  timestamptz not null default now(),
  expires_at  timestamptz not null,
  revoked_at  timestamptz,
  revoked_by  uuid,
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  check (expires_at > created_at and expires_at <= created_at + interval '31 days')
);
create index customer_shares_customer_idx on public.customer_shares (tenant_id, customer_id, created_at desc);
create index customer_shares_email_idx on public.customer_shares (email, expires_at desc);
alter table public.customer_shares enable row level security;
revoke all on public.customer_shares from public, anon, authenticated, bortys_worker;

create table public.customer_share_views (
  tenant_id uuid not null,
  share_id  uuid not null,
  user_id   uuid not null,
  bucket    bigint not null,
  at        timestamptz not null default now(),
  primary key (tenant_id, share_id, user_id, bucket),
  foreign key (tenant_id, share_id) references public.customer_shares (tenant_id, id)
);
alter table public.customer_share_views enable row level security;
revoke all on public.customer_share_views from public, anon, authenticated, bortys_worker;
create trigger append_only before update or delete on public.customer_share_views
  for each row execute function app.forbid_change();

-- A pessoa lê a ficha com as mesmas regras de carteira e permissão de qualquer tela.
create function app.can_see_customer(p_tenant uuid, p_customer uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select app.has_perm(p_tenant, 'customers.read')
     and exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer)
     and (p_tenant = any (app.shared_tenants())
          or exists (select 1 from app.my_portfolio() p where p.tenant_id = p_tenant and p.customer_id = p_customer))
$$;
revoke all on function app.can_see_customer(uuid, uuid) from public, anon, authenticated;

create function public.create_customer_share(p_tenant uuid, p_customer uuid, p_email text, p_sections text[],
  p_days int default 7) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_email text := lower(btrim(coalesce(p_email, '')));
  v_sections text[];
  v_section text;
  v_id uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'customers.share');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if length(v_email) > 254
     or v_email !~ '^[^@[:space:][:cntrl:]<>(),;:"]+@[^@[:space:][:cntrl:]<>(),;:"]+\.[^@[:space:][:cntrl:]<>(),;:"]+$' then
    raise exception 'invalid email' using errcode = '22023';
  end if;
  if p_days is null or p_days < 1 or p_days > 30 then
    raise exception 'validity must be between 1 and 30 days' using errcode = '22023';
  end if;
  select coalesce(array_agg(distinct s order by s), '{}') into v_sections from unnest(coalesce(p_sections, '{}')) s;
  foreach v_section in array v_sections loop
    -- só entrega o que lê na empresa inteira
    if v_section not in ('requests', 'quotes', 'bookings', 'work_orders')
       or not app.has_perm(p_tenant, case v_section when 'requests' then 'requests.read' when 'quotes' then 'quotes.read'
                                         when 'bookings' then 'schedule.read' else 'workorders.read' end) then
      raise exception 'section not allowed' using errcode = '22023';
    end if;
  end loop;
  if (select count(*) from public.customer_shares s
      where s.tenant_id = p_tenant and s.customer_id = p_customer and s.revoked_at is null and s.expires_at > now()) >= 20 then
    raise exception 'too many active shares' using errcode = '53400';
  end if;
  insert into public.customer_shares (tenant_id, customer_id, email, sections, created_by, expires_at)
  values (p_tenant, p_customer, v_email, v_sections, app.uid(), now() + make_interval(days => p_days))
  returning id into v_id;
  perform app.audit(p_tenant, 'customer_shared', 'customer_shares', v_id::text, null,
    jsonb_build_object('customer', p_customer, 'sections', v_sections, 'days', p_days), 'compartilhamento de ficha');
  return v_id;
end $$;

create function public.revoke_customer_share(p_tenant uuid, p_share uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.customer_shares;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'customers.share');
  select * into v from public.customer_shares where tenant_id = p_tenant and id = p_share for update;
  if not found then raise exception 'unknown share' using errcode = '22023'; end if;
  if v.revoked_at is not null then return; end if;
  update public.customer_shares set revoked_at = now(), revoked_by = app.uid() where tenant_id = p_tenant and id = p_share;
  perform app.audit(p_tenant, 'customer_share_revoked', 'customer_shares', p_share::text, null,
    jsonb_build_object('customer', v.customer_id), 'compartilhamento revogado');
end $$;

-- Quem compartilha vê com quem, até quando e quantas vezes foi aberto.
create function public.customer_share_list(p_tenant uuid, p_customer uuid)
returns table (id uuid, email text, sections text[], created_at timestamptz, expires_at timestamptz,
  revoked_at timestamptz, active boolean, views bigint, last_view timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.share');
  if not app.can_see_customer(p_tenant, p_customer) then return; end if;
  return query
  select s.id, s.email, s.sections, s.created_at, s.expires_at, s.revoked_at,
         (s.revoked_at is null and s.expires_at > now()),
         (select count(*) from public.customer_share_views v where v.tenant_id = s.tenant_id and v.share_id = s.id),
         (select max(v.at) from public.customer_share_views v where v.tenant_id = s.tenant_id and v.share_id = s.id)
  from public.customer_shares s
  where s.tenant_id = p_tenant and s.customer_id = p_customer
  order by s.created_at desc, s.id
  limit 100;
end $$;

-- O que vale agora para quem está logado: pelo e-mail validado da sessão. Vencido, revogado, de outra pessoa ou de
-- empresa que não está ativa: para quem pergunta, é tudo a mesma coisa (não aparece).
create function app.usable_share(p_share uuid) returns setof public.customer_shares
language sql stable security definer set search_path = '' as
$$
  select s.* from public.customer_shares s
  join public.tenants t on t.id = s.tenant_id and t.status = 'active'
  where s.id = p_share and s.email = app.email() and s.revoked_at is null and s.expires_at > now()
$$;
revoke all on function app.usable_share(uuid) from public, anon, authenticated;

create function public.my_customer_shares()
returns table (share_id uuid, company text, customer text, sections text[], expires_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_uid();
  return query
  select s.id, t.name, c.name, s.sections, s.expires_at
  from public.customer_shares s
  join public.tenants t on t.id = s.tenant_id and t.status = 'active'
  join public.customers c on c.tenant_id = s.tenant_id and c.id = s.customer_id
  where s.email = app.email() and s.revoked_at is null and s.expires_at > now()
  order by s.expires_at, s.id
  limit 200;
end $$;

-- A ficha compartilhada: nome do cliente e só as seções escolhidas. Nunca contato, responsáveis, consentimentos
-- nem conversas. Cada abertura fica registrada (uma por pessoa e compartilhamento a cada 10 minutos).
create function public.shared_customer_timeline(p_share uuid, p_before timestamptz default null, p_limit integer default 50)
returns table (at timestamptz, kind text, ref_id uuid, detail text, status text, amount_cents bigint)
language plpgsql security definer set search_path = '' as
$$
declare
  v public.customer_shares;
  v_limit integer := least(greatest(coalesce(p_limit, 50), 1), 200);
begin
  perform app.require_uid();
  select * into v from app.usable_share(p_share);
  if not found then return; end if;
  insert into public.customer_share_views (tenant_id, share_id, user_id, bucket)
  values (v.tenant_id, v.id, app.uid(), floor(extract(epoch from now()) / 600)::bigint)
  on conflict do nothing;
  return query
  select * from (
    select c.created_at, 'customer'::text, c.id, c.name, c.status, null::bigint
      from public.customers c where c.tenant_id = v.tenant_id and c.id = v.customer_id
    union all
    select s.created_at, 'request', s.id, s.summary, s.status, null::bigint
      from public.service_requests s
      where 'requests' = any (v.sections) and s.tenant_id = v.tenant_id and s.customer_id = v.customer_id
    union all
    select q.created_at, 'quote', q.id, q.currency, q.status, q.total_cents
      from public.quotes q
      where 'quotes' = any (v.sections) and q.tenant_id = v.tenant_id and q.customer_id = v.customer_id
    union all
    select b.starts_at, 'booking', b.id, null, b.status, null::bigint
      from public.bookings b
      where 'bookings' = any (v.sections) and b.tenant_id = v.tenant_id and b.customer_id = v.customer_id
    union all
    select w.created_at, 'work_order', w.id, null, w.status, null::bigint
      from public.work_orders w
      where 'work_orders' = any (v.sections) and w.tenant_id = v.tenant_id and w.customer_id = v.customer_id
  ) t (at, kind, ref_id, detail, status, amount_cents)
  where p_before is null or t.at < p_before
  order by t.at desc, t.kind, t.ref_id
  limit v_limit;
end $$;

revoke all on function public.create_customer_share(uuid, uuid, text, text[], int), public.revoke_customer_share(uuid, uuid),
  public.customer_share_list(uuid, uuid), public.my_customer_shares(),
  public.shared_customer_timeline(uuid, timestamptz, integer) from public, anon;
grant execute on function public.create_customer_share(uuid, uuid, text, text[], int), public.revoke_customer_share(uuid, uuid),
  public.customer_share_list(uuid, uuid), public.my_customer_shares(),
  public.shared_customer_timeline(uuid, timestamptz, integer) to authenticated;
