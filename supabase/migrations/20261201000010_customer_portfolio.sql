-- Onda 3, fatia 1: quem enxerga cada cliente dentro da empresa (Blueprint §21: contratar não dá acesso irrestrito).
--
-- Cada empresa tem um modo de visibilidade, escolhido pela equipe da Bortys:
--   shared           a loja: quem tem permissão enxerga os clientes da empresa (o comportamento até aqui);
--   by_professional  a clínica: cada cliente tem profissionais responsáveis e só eles o enxergam. Nem a
--                    proprietária, nem o gestor veem a pessoa; veem só indicadores (quantos clientes cada um tem).
-- A relação cliente–profissional é entre eles: só um responsável inclui ou retira outro responsável.
-- O que depende do cliente (itens, consentimentos, pedidos, orçamentos, agenda, ordens, conversas)
-- segue a mesma regra. O financeiro da empresa não depende de cliente e fica como estava.
--
-- Continuidade: o profissional pode sair e o cliente continuar na empresa. Cliente sem nenhum responsável
-- vigente (todos desligados) fica sob a guarda de quem tem `customers.custody` (a proprietária, por padrão),
-- que o vê por inteiro e o entrega a um novo responsável, com motivo registrado. O histórico nunca se perde.

alter table public.tenants
  add column customer_visibility text not null default 'shared'
  check (customer_visibility in ('shared', 'by_professional'));

insert into public.permissions (code, description) values
  ('customers.overview', 'Ver quantos clientes cada profissional tem, sem identificar ninguém'),
  ('customers.custody', 'Assumir clientes que ficaram sem profissional responsável e entregá-los a outro');

create table public.customer_relationships (
  tenant_id     uuid not null,
  customer_id   uuid not null,
  membership_id uuid not null,
  created_at    timestamptz not null default now(),
  created_by    uuid,
  primary key (tenant_id, customer_id, membership_id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, membership_id) references public.memberships (tenant_id, id)
);
create index customer_relationships_member_idx on public.customer_relationships (tenant_id, membership_id, customer_id);

alter table public.customer_relationships enable row level security;
revoke all on public.customer_relationships from public, anon, authenticated, bortys_worker;

-- Os conjuntos abaixo são calculados uma vez por consulta (como nas demais políticas): o custo não cresce com as linhas.
create function app.my_membership(p_tenant uuid) returns uuid
language sql stable security definer set search_path = '' as
$$
  select m.id from public.memberships m
  where m.tenant_id = p_tenant and m.user_id = app.uid() and m.status = 'active'
    and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now())
$$;

-- Responsável vigente: a relação existe e a pessoa ainda não foi desligada.
create function app.is_responsible(p_tenant uuid, p_customer uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select exists (
    select 1 from public.customer_relationships r
    where r.tenant_id = p_tenant and r.customer_id = p_customer and r.membership_id = app.my_membership(p_tenant))
$$;

-- Empresas, entre as da pessoa, em que os clientes são de todos.
create function app.shared_tenants() returns uuid[]
language sql stable security definer set search_path = '' as
$$
  select coalesce(array_agg(t.id), '{}') from public.tenants t
  where t.customer_visibility = 'shared' and t.id = any (app.my_tenants())
$$;

-- Clientes sem nenhum responsável vigente.
create view app.orphan_customers as
  select c.tenant_id, c.id as customer_id from public.customers c
  where not exists (
    select 1 from public.customer_relationships r
    join public.memberships m on m.tenant_id = r.tenant_id and m.id = r.membership_id
    where r.tenant_id = c.tenant_id and r.customer_id = c.id
      and m.status <> 'revoked' and (m.valid_until is null or m.valid_until > now()));
revoke all on app.orphan_customers from public, anon, authenticated;

-- Clientes que a pessoa enxerga em empresas de carteira: os seus e, se ela tem a guarda, os sem responsável.
create function app.my_portfolio() returns table (tenant_id uuid, customer_id uuid)
language sql stable security definer set search_path = '' as
$$
  select r.tenant_id, r.customer_id from public.customer_relationships r
  join public.tenants t on t.id = r.tenant_id and t.customer_visibility = 'by_professional'
  where r.membership_id = app.my_membership(r.tenant_id)
  union
  select o.tenant_id, o.customer_id from app.orphan_customers o
  join public.tenants t on t.id = o.tenant_id and t.customer_visibility = 'by_professional'
  where app.has_perm(o.tenant_id, 'customers.custody')
$$;

create function app.my_conversations() returns table (tenant_id uuid, id uuid)
language sql stable security definer set search_path = '' as
$$
  select c.tenant_id, c.id from public.conversations c
  join app.my_portfolio() p on p.tenant_id = c.tenant_id and p.customer_id = c.customer_id
$$;

create function app.my_quotes() returns table (tenant_id uuid, id uuid)
language sql stable security definer set search_path = '' as
$$
  select q.tenant_id, q.id from public.quotes q
  join app.my_portfolio() p on p.tenant_id = q.tenant_id and p.customer_id = q.customer_id
$$;

-- Cada pessoa vê só as relações dos clientes que ela mesma enxerga.
create policy read on public.customer_relationships for select to authenticated
  using (tenant_id = any ((select app.shared_tenants())::uuid[])
         or (tenant_id, customer_id) in (select p.tenant_id, p.customer_id from app.my_portfolio() p));
grant select on public.customer_relationships to authenticated;

-- A mesma regra, somada às já existentes (restritiva: só reduz o que a permissão já dava).
create policy portfolio_read on public.customers as restrictive for select to authenticated
  using (tenant_id = any ((select app.shared_tenants())::uuid[])
         or (tenant_id, id) in (select p.tenant_id, p.customer_id from app.my_portfolio() p));
create policy portfolio_upd on public.customers as restrictive for update to authenticated
  using (tenant_id = any ((select app.shared_tenants())::uuid[])
         or (tenant_id, id) in (select p.tenant_id, p.customer_id from app.my_portfolio() p))
  with check (tenant_id = any ((select app.shared_tenants())::uuid[])
         or (tenant_id, id) in (select p.tenant_id, p.customer_id from app.my_portfolio() p));

do $$
declare t text;
begin
  foreach t in array array['customer_assets', 'consent_records', 'service_requests', 'quotes', 'bookings',
                           'work_orders', 'conversations'] loop
    execute format('create policy portfolio on public.%1$I as restrictive for all to authenticated
      using (tenant_id = any ((select app.shared_tenants())::uuid[])
             or (tenant_id, customer_id) in (select p.tenant_id, p.customer_id from app.my_portfolio() p))
      with check (tenant_id = any ((select app.shared_tenants())::uuid[])
             or (tenant_id, customer_id) in (select p.tenant_id, p.customer_id from app.my_portfolio() p))', t);
  end loop;
end $$;

create policy portfolio on public.messages as restrictive for all to authenticated
  using (tenant_id = any ((select app.shared_tenants())::uuid[])
         or (tenant_id, conversation_id) in (select c.tenant_id, c.id from app.my_conversations() c))
  with check (tenant_id = any ((select app.shared_tenants())::uuid[])
         or (tenant_id, conversation_id) in (select c.tenant_id, c.id from app.my_conversations() c));
create policy portfolio on public.quote_lines as restrictive for all to authenticated
  using (tenant_id = any ((select app.shared_tenants())::uuid[])
         or (tenant_id, quote_id) in (select q.tenant_id, q.id from app.my_quotes() q))
  with check (tenant_id = any ((select app.shared_tenants())::uuid[])
         or (tenant_id, quote_id) in (select q.tenant_id, q.id from app.my_quotes() q));

-- Quem cadastra o cliente passa a ser responsável por ele; sem isso ele nasceria sem dono.
-- Gatilho "depois": só age sobre a linha que de fato entrou (um "antes" age mesmo quando a linha é descartada,
-- e deixaria quem repete um identificador alheio com `on conflict do nothing` responsável pelo cliente de outro).
-- Consequência: em empresa de carteira, quem cadastra informa o identificador e não pede a linha de volta
-- (a leitura de retorno vem antes do gatilho e a política ainda não o enxerga).
create function app.assign_creator() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_member uuid;
begin
  if app.uid() is not null
     and (select t.customer_visibility from public.tenants t where t.id = new.tenant_id) = 'by_professional' then
    v_member := app.my_membership(new.tenant_id);
    if v_member is null then raise exception 'only a member registers customers' using errcode = '42501'; end if;
    insert into public.customer_relationships (tenant_id, customer_id, membership_id, created_by)
    values (new.tenant_id, new.id, v_member, app.uid());
  end if;
  return new;
end $$;
create trigger a1_assign_creator after insert on public.customers
  for each row execute function app.assign_creator();
create trigger zz_audit after insert or update or delete on public.customer_relationships
  for each row execute function app.audit_row('keys');

-- Inclui outro responsável. Só quem já é responsável faz isso; a empresa não decide a relação.
create function public.add_customer_professional(p_tenant uuid, p_customer uuid, p_membership uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  if (select t.customer_visibility from public.tenants t where t.id = p_tenant) <> 'by_professional' then
    raise exception 'this company shares its customers' using errcode = '22023';
  end if;
  if not app.is_responsible(p_tenant, p_customer) then
    raise exception 'only a responsible professional adds another' using errcode = '42501';
  end if;
  if not app.has_perm(p_tenant, 'customers.read') then
    raise exception 'permission customers.read required' using errcode = '42501';
  end if;
  if not exists (select 1 from public.memberships m
                 where m.tenant_id = p_tenant and m.id = p_membership and m.status = 'active'
                   and m.user_id is not null) then
    raise exception 'unknown or inactive membership' using errcode = '22023';
  end if;
  if not exists (select 1 from public.role_assignments a
                 join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
                 where a.tenant_id = p_tenant and a.membership_id = p_membership
                   and (r.is_owner or exists (select 1 from public.role_permissions rp
                        where rp.tenant_id = r.tenant_id and rp.role_id = r.id
                          and rp.permission_code = 'customers.read'))) then
    raise exception 'that person cannot work with customers' using errcode = '22023';
  end if;
  insert into public.customer_relationships (tenant_id, customer_id, membership_id, created_by)
  values (p_tenant, p_customer, p_membership, app.uid()) on conflict do nothing;
end $$;

-- Retira um responsável (ou a si mesmo); o cliente nunca fica sem responsável.
create function public.remove_customer_professional(p_tenant uuid, p_customer uuid, p_membership uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  if (select t.customer_visibility from public.tenants t where t.id = p_tenant) <> 'by_professional' then
    raise exception 'this company shares its customers' using errcode = '22023';
  end if;
  if not app.is_responsible(p_tenant, p_customer) then
    raise exception 'only a responsible professional removes another' using errcode = '42501';
  end if;
  delete from public.customer_relationships
  where tenant_id = p_tenant and customer_id = p_customer and membership_id = p_membership;
  if not found then raise exception 'unknown relationship' using errcode = '22023'; end if;
  if not exists (select 1 from public.customer_relationships
                 where tenant_id = p_tenant and customer_id = p_customer) then
    raise exception 'a customer keeps at least one professional' using errcode = '23514';
  end if;
end $$;

-- Entrega um cliente sem responsável a um novo profissional. Quem tem a guarda, com motivo registrado.
create function public.assign_orphan_customer(p_tenant uuid, p_customer uuid, p_membership uuid, p_reason text)
returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'customers.custody');
  perform app.require_reason(p_reason);
  if (select t.customer_visibility from public.tenants t where t.id = p_tenant) <> 'by_professional' then
    raise exception 'this company shares its customers' using errcode = '22023';
  end if;
  if not exists (select 1 from app.orphan_customers o where o.tenant_id = p_tenant and o.customer_id = p_customer) then
    raise exception 'the customer already has a responsible professional' using errcode = '22023';
  end if;
  if not exists (select 1 from public.memberships m
                 where m.tenant_id = p_tenant and m.id = p_membership and m.status = 'active'
                   and m.user_id is not null and (m.valid_until is null or m.valid_until > now())) then
    raise exception 'unknown or inactive membership' using errcode = '22023';
  end if;
  if not exists (select 1 from public.role_assignments a
                 join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
                 where a.tenant_id = p_tenant and a.membership_id = p_membership
                   and (r.is_owner or exists (select 1 from public.role_permissions rp
                        where rp.tenant_id = r.tenant_id and rp.role_id = r.id
                          and rp.permission_code = 'customers.read'))) then
    raise exception 'that person cannot work with customers' using errcode = '22023';
  end if;
  insert into public.customer_relationships (tenant_id, customer_id, membership_id, created_by)
  values (p_tenant, p_customer, p_membership, app.uid()) on conflict do nothing;
  perform app.audit(p_tenant, 'custody_handover', 'customers', p_customer::text, null,
    jsonb_build_object('membership', p_membership), p_reason);
end $$;

-- Indicadores para quem administra: quantos clientes cada profissional tem, sem identificar ninguém.
create function public.carteira_overview(p_tenant uuid) returns table (membership_id uuid, customers bigint)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.overview');
  return query
    select r.membership_id, count(*)::bigint from public.customer_relationships r
    where r.tenant_id = p_tenant group by r.membership_id order by 2 desc, 1;
end $$;

-- A equipe da Bortys escolhe o modo. Só enquanto a empresa não tem cliente: trocar com dados exige migração assistida.
create function public.platform_set_customer_visibility(p_tenant uuid, p_mode text, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_from text;
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  if p_mode not in ('shared', 'by_professional') then raise exception 'invalid mode' using errcode = '22023'; end if;
  perform app.lock_tenant(p_tenant);
  select customer_visibility into v_from from public.tenants where id = p_tenant;
  if not found then raise exception 'unknown tenant' using errcode = '22023'; end if;
  if exists (select 1 from public.customers where tenant_id = p_tenant) then
    raise exception 'the company already has customers' using errcode = '55000';
  end if;
  update public.tenants set customer_visibility = p_mode where id = p_tenant;
  perform app.audit(p_tenant, 'customer_visibility', 'tenants', p_tenant::text,
    jsonb_build_object('mode', v_from), jsonb_build_object('mode', p_mode), p_reason);
end $$;

grant execute on function public.add_customer_professional(uuid, uuid, uuid),
  public.remove_customer_professional(uuid, uuid, uuid), public.assign_orphan_customer(uuid, uuid, uuid, text),
  public.carteira_overview(uuid),
  public.platform_set_customer_visibility(uuid, text, text) to authenticated;

-- usadas pelas políticas, executadas com o papel do cliente; cada uma só responde sobre a própria pessoa
grant execute on function app.my_membership(uuid), app.is_responsible(uuid, uuid), app.shared_tenants(),
  app.my_portfolio(), app.my_conversations(), app.my_quotes() to authenticated;
