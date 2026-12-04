-- Onda 4, fatia C3: QR fixo da recepção, com aprovação da equipe (Blueprint §22 e §27.1).
--
-- Mercado: o paciente que chega sem convite é cadastrado à mão na recepção, ou a clínica pendura um link de formulário
-- que cai numa caixa sem dono e sem conferir quem é. Aqui a empresa imprime um QR fixo (da empresa, de uma unidade ou
-- de um profissional); o paciente lê, entra com a conta dele, informa o nome e o telefone, e o pedido cai numa lista
-- que a equipe aprova. Antes da aprovação a pessoa não enxerga nada; na aprovação a equipe vincula a um cadastro que
-- já existe (o banco sugere quem se parece, para não duplicar o paciente) ou cria um novo.
--
-- risco: troca a restrição de tipo de vínculo (customer_links_mode) para aceitar o tipo `entry`; nenhuma linha existente a viola.

alter table public.customer_links drop constraint customer_links_mode;
alter table public.customer_links add constraint customer_links_mode check (mode in ('email', 'counter', 'entry'));

create table public.channel_entries (
  tenant_id  uuid not null references public.tenants (id),
  id         uuid not null default gen_random_uuid(),
  code       text not null unique,
  label      text not null,
  unit_id    uuid,
  member_id  uuid,
  active     boolean not null default true,
  created_by uuid not null,
  created_at timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, member_id) references public.memberships (tenant_id, id),
  constraint channel_entries_code_shape check (code ~ '^[0-9a-f]{32}$'),
  constraint channel_entries_label_len check (length(btrim(label)) between 1 and 80)
);
create index channel_entries_unit_idx on public.channel_entries (tenant_id, unit_id);
create index channel_entries_member_idx on public.channel_entries (tenant_id, member_id);

create table public.channel_requests (
  tenant_id    uuid not null,
  id           uuid not null default gen_random_uuid(),
  entry_id     uuid not null,
  user_id      uuid not null,
  linked_email text not null,
  name         text not null,
  phone        text,
  status       text not null default 'pending',
  customer_id  uuid,
  link_id      uuid,
  decided_by   uuid,
  decided_at   timestamptz,
  created_at   timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, entry_id) references public.channel_entries (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id),
  constraint channel_requests_status check (status in ('pending', 'approved', 'rejected')),
  constraint channel_requests_name_len check (length(btrim(name)) between 1 and 120),
  constraint channel_requests_phone_len check (phone is null or length(phone) <= 40),
  constraint channel_requests_email_len check (length(linked_email) between 3 and 254),
  constraint channel_requests_open check ((status = 'pending') = (decided_at is null)),
  constraint channel_requests_approved_link check (status <> 'approved' or (link_id is not null and customer_id is not null))
);
create index channel_requests_entry_idx on public.channel_requests (tenant_id, entry_id);
create index channel_requests_customer_idx on public.channel_requests (tenant_id, customer_id);
create index channel_requests_link_idx on public.channel_requests (tenant_id, link_id);
create index channel_requests_user_idx on public.channel_requests (user_id, status);
create unique index channel_requests_one_pending_idx on public.channel_requests (tenant_id, user_id) where status = 'pending';

do $$
declare t text;
begin
  foreach t in array array['channel_entries', 'channel_requests'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated, bortys_worker', t);
  end loop;
end $$;

-- QR da empresa, da unidade ou do profissional ----------------------------------------------------------------
create function public.create_channel_entry(p_tenant uuid, p_label text, p_unit uuid default null, p_member uuid default null)
returns table (entry_id uuid, entry_code text)
language plpgsql security definer set search_path = '' as
$$
declare
  v_label text := btrim(coalesce(p_label, ''));
  v_code text := replace(gen_random_uuid()::text, '-', '');
  v_id uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'channel.manage');
  if length(v_label) not between 1 and 80 then
    raise exception 'invalid label' using errcode = '22023';
  end if;
  if p_unit is not null and not exists (select 1 from public.units u where u.tenant_id = p_tenant and u.id = p_unit and u.state = 'active') then
    raise exception 'unknown unit' using errcode = '22023';
  end if;
  if p_member is not null and not exists (select 1 from public.memberships m where m.tenant_id = p_tenant and m.id = p_member and m.status = 'active') then
    raise exception 'unknown member' using errcode = '22023';
  end if;
  if (select count(*) from public.channel_entries e where e.tenant_id = p_tenant and e.active) >= 20 then
    raise exception 'too many entries' using errcode = '53400';
  end if;
  insert into public.channel_entries (tenant_id, code, label, unit_id, member_id, created_by)
  values (p_tenant, v_code, v_label, p_unit, p_member, app.uid())
  returning id into v_id;
  perform app.audit(p_tenant, 'channel_entry_created', 'channel_entries', v_id::text, null,
    jsonb_build_object('unit', p_unit, 'member', p_member), 'QR fixo do canal criado');
  return query select v_id, v_code;
end $$;

create function public.channel_entries(p_tenant uuid)
returns table (entry_id uuid, entry_label text, entry_code text, entry_active boolean, entry_unit text,
               entry_professional text, entry_at timestamptz, entry_pending bigint)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'channel.manage');
  return query
  select e.id, e.label, e.code, e.active, u.name, m.display_name, e.created_at,
         (select count(*) from public.channel_requests r where r.tenant_id = e.tenant_id and r.entry_id = e.id and r.status = 'pending')
  from public.channel_entries e
  left join public.units u on u.tenant_id = e.tenant_id and u.id = e.unit_id
  left join public.memberships m on m.tenant_id = e.tenant_id and m.id = e.member_id
  where e.tenant_id = p_tenant
  order by e.active desc, e.created_at desc, e.id limit 50;
end $$;

create function public.revoke_channel_entry(p_tenant uuid, p_entry uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'channel.manage');
  update public.channel_entries set active = false where tenant_id = p_tenant and id = p_entry and active;
  if found then
    perform app.audit(p_tenant, 'channel_entry_revoked', 'channel_entries', p_entry::text, null, null, 'QR fixo do canal encerrado');
  elsif not exists (select 1 from public.channel_entries e where e.tenant_id = p_tenant and e.id = p_entry) then
    raise exception 'unknown entry' using errcode = '22023';
  end if;
end $$;

-- O que o paciente vê ao ler o QR -------------------------------------------------------------------------------
create function app.open_entry(p_code text) returns public.channel_entries
language plpgsql stable security definer set search_path = '' as
$$
declare e public.channel_entries;
begin
  perform app.require_uid();
  select * into e from public.channel_entries where code = lower(btrim(coalesce(p_code, ''))) and active;
  if not found
     or not exists (select 1 from public.tenants t where t.id = e.tenant_id and t.status = 'active')
     or not app.module_effective(e.tenant_id, 'channel')
     or (e.unit_id is not null and not exists (select 1 from public.units u
                                               where u.tenant_id = e.tenant_id and u.id = e.unit_id and u.state = 'active')) then
    raise exception 'entry not available' using errcode = '22023';
  end if;
  return e;
end $$;
revoke all on function app.open_entry(text) from public, anon, authenticated;

create function public.preview_channel_entry(p_code text)
returns table (company text, entry_label text, professional text)
language plpgsql stable security definer set search_path = '' as
$$
declare e public.channel_entries;
begin
  e := app.open_entry(p_code);
  return query
  select t.name, e.label, m.display_name
  from public.tenants t
  left join public.memberships m on m.tenant_id = e.tenant_id and m.id = e.member_id
  where t.id = e.tenant_id;
end $$;

create function public.request_channel_link(p_code text, p_name text, p_phone text default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  e public.channel_entries;
  v_name text := btrim(coalesce(p_name, ''));
  v_phone text := nullif(btrim(coalesce(p_phone, '')), '');
  v_id uuid;
begin
  e := app.open_entry(p_code);
  if app.email() is null or length(v_name) not between 1 and 120 or length(coalesce(v_phone, '')) > 40 then
    raise exception 'invalid request' using errcode = '22023';
  end if;
  perform app.lock_tenant(e.tenant_id);
  -- pedido esquecido há mais de 14 dias se encerra sozinho, para a pessoa poder pedir de novo
  update public.channel_requests set status = 'rejected', decided_at = now()
  where tenant_id = e.tenant_id and user_id = app.uid() and status = 'pending' and created_at < now() - interval '14 days';
  select r.id into v_id from public.channel_requests r
  where r.tenant_id = e.tenant_id and r.user_id = app.uid() and r.status = 'pending';
  if found then return v_id; end if;
  if (select count(*) from public.channel_requests r where r.user_id = app.uid() and r.status = 'pending') >= 10
     or (select count(*) from public.channel_requests r where r.tenant_id = e.tenant_id and r.status = 'pending') >= 200 then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  insert into public.channel_requests (tenant_id, entry_id, user_id, linked_email, name, phone)
  values (e.tenant_id, e.id, app.uid(), app.email(), v_name, v_phone)
  returning id into v_id;
  perform app.audit(e.tenant_id, 'channel_request_created', 'channel_requests', v_id::text, null,
    jsonb_build_object('entry', e.id), 'pedido de vínculo pelo QR fixo');
  return v_id;
end $$;

create function public.my_channel_requests()
returns table (request_id uuid, company text, request_status text, request_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_uid();
  return query
  select r.id, t.name, r.status, r.created_at
  from public.channel_requests r
  join public.tenants t on t.id = r.tenant_id and t.status = 'active'
  where r.user_id = app.uid() and r.status in ('pending', 'rejected') and r.created_at > now() - interval '30 days'
  order by r.created_at desc, r.id limit 20;
end $$;

create function public.cancel_channel_request(p_request uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare r public.channel_requests;
begin
  perform app.require_uid();
  select * into r from public.channel_requests where id = p_request and user_id = app.uid() and status = 'pending' for update;
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  update public.channel_requests set status = 'rejected', decided_by = app.uid(), decided_at = now()
  where tenant_id = r.tenant_id and id = r.id;
end $$;

-- A equipe decide ----------------------------------------------------------------------------------------------
create function public.channel_requests(p_tenant uuid)
returns table (request_id uuid, request_name text, request_phone text, request_email text, request_entry text, request_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'channel.manage');
  return query
  select r.id, r.name, r.phone, r.linked_email, e.label, r.created_at
  from public.channel_requests r
  join public.channel_entries e on e.tenant_id = r.tenant_id and e.id = r.entry_id
  where r.tenant_id = p_tenant and r.status = 'pending' and r.created_at > now() - interval '14 days'
  order by r.created_at, r.id limit 100;
end $$;

-- Quem já está cadastrado e se parece com quem pediu: e-mail, telefone ou nome iguais; só entre os que a pessoa enxerga.
create function public.channel_request_matches(p_tenant uuid, p_request uuid)
returns table (customer_id uuid, customer_name text, match_by text)
language plpgsql stable security definer set search_path = '' as
$$
declare r public.channel_requests;
begin
  perform app.require_perm(p_tenant, 'channel.manage');
  select * into r from public.channel_requests where tenant_id = p_tenant and id = p_request and status = 'pending';
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  return query
  select c.id, c.name,
         case when app.email_key(c.email) is not null and app.email_key(c.email) = app.email_key(r.linked_email) then 'email'
              when app.phone_key(c.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone) then 'phone'
              else 'name' end
  from public.customers c
  where c.tenant_id = p_tenant and c.merged_into is null and app.can_see_customer(p_tenant, c.id)
    and ((app.email_key(c.email) is not null and app.email_key(c.email) = app.email_key(r.linked_email))
      or (app.phone_key(c.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone))
      or app.name_key(c.name) = app.name_key(r.name))
  order by 3, c.name, c.id limit 5;
end $$;

create function public.approve_channel_request(p_tenant uuid, p_request uuid, p_customer uuid default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  r public.channel_requests;
  e public.channel_entries;
  v_customer uuid := p_customer;
  v_member uuid;
  v_link uuid;
  v_entity uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'channel.manage');
  select * into r from public.channel_requests where tenant_id = p_tenant and id = p_request and status = 'pending' for update;
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  select * into e from public.channel_entries where tenant_id = p_tenant and id = r.entry_id;
  if v_customer is null then
    -- cadastro novo fica na empresa legal da unidade do QR; sem unidade, só quando a conta tem uma empresa legal
    select u.legal_entity_id into v_entity from public.units u where u.tenant_id = p_tenant and u.id = e.unit_id;
    if v_entity is null and (select count(*) from public.legal_entities g where g.tenant_id = p_tenant and g.active) <> 1 then
      raise exception 'choose an existing customer' using errcode = '22023';
    end if;
    v_customer := gen_random_uuid();
    insert into public.customers (tenant_id, id, legal_entity_id, name, phone, email)
    values (p_tenant, v_customer, v_entity, btrim(r.name), r.phone, r.linked_email);
  elsif not app.can_see_customer(p_tenant, v_customer)
        or exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = v_customer and c.merged_into is not null) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  -- responsável pelo retorno: o profissional do QR, se ainda atua; senão, quem aprovou
  v_member := coalesce((select m.id from public.memberships m
                        where m.tenant_id = p_tenant and m.id = e.member_id and m.status = 'active'
                          and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now())),
                       app.my_membership(p_tenant));
  if v_member is null then raise exception 'unknown customer' using errcode = '22023'; end if;
  select l.id into v_link from public.customer_links l
  where l.tenant_id = p_tenant and l.customer_id = v_customer and l.user_id = r.user_id and l.status = 'active';
  if not found then
    if (select count(*) from public.customer_links l
        where l.tenant_id = p_tenant and l.customer_id = v_customer and l.status = 'active') >= 5 then
      raise exception 'too many links' using errcode = '53400';
    end if;
    insert into public.customer_links (tenant_id, customer_id, mode, email, token_hash, status, expires_at, created_by, created_member,
                                       user_id, accepted_at, linked_email)
    values (p_tenant, v_customer, 'entry', 'balcao@invalid', app.invitation_hash(gen_random_uuid()::text || gen_random_uuid()::text),
            'active', now(), app.uid(), v_member, r.user_id, now(), r.linked_email)
    returning id into v_link;
    insert into public.channel_events (tenant_id, link_id, kind, detail) values (p_tenant, v_link, 'linked', 'entry');
    -- em empresa de carteira, o profissional do QR precisa enxergar o cliente que vai atender
    if (select t.customer_visibility from public.tenants t where t.id = p_tenant) = 'by_professional'
       and not exists (select 1 from public.customer_relationships cr
                       where cr.tenant_id = p_tenant and cr.customer_id = v_customer and cr.membership_id = v_member) then
      insert into public.customer_relationships (tenant_id, customer_id, membership_id, created_by)
      values (p_tenant, v_customer, v_member, app.uid());
    end if;
  end if;
  update public.channel_requests set status = 'approved', customer_id = v_customer, link_id = v_link,
         decided_by = app.uid(), decided_at = now()
  where tenant_id = p_tenant and id = p_request;
  perform app.audit(p_tenant, 'channel_request_approved', 'channel_requests', p_request::text, null,
    jsonb_build_object('customer', v_customer, 'new', p_customer is null), 'pedido de vínculo aprovado');
  return v_link;
end $$;

create function public.reject_channel_request(p_tenant uuid, p_request uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'channel.manage');
  update public.channel_requests set status = 'rejected', decided_by = app.uid(), decided_at = now()
  where tenant_id = p_tenant and id = p_request and status = 'pending';
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  perform app.audit(p_tenant, 'channel_request_rejected', 'channel_requests', p_request::text, null, null, 'pedido de vínculo recusado');
end $$;

revoke all on function public.create_channel_entry(uuid, text, uuid, uuid), public.channel_entries(uuid),
  public.revoke_channel_entry(uuid, uuid), public.preview_channel_entry(text), public.request_channel_link(text, text, text),
  public.my_channel_requests(), public.cancel_channel_request(uuid), public.channel_requests(uuid),
  public.channel_request_matches(uuid, uuid), public.approve_channel_request(uuid, uuid, uuid),
  public.reject_channel_request(uuid, uuid) from public, anon;
grant execute on function public.create_channel_entry(uuid, text, uuid, uuid), public.channel_entries(uuid),
  public.revoke_channel_entry(uuid, uuid), public.preview_channel_entry(text), public.request_channel_link(text, text, text),
  public.my_channel_requests(), public.cancel_channel_request(uuid), public.channel_requests(uuid),
  public.channel_request_matches(uuid, uuid), public.approve_channel_request(uuid, uuid, uuid),
  public.reject_channel_request(uuid, uuid) to authenticated;
