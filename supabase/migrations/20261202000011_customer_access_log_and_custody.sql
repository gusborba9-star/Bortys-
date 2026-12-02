-- Onda 3, fatia 3: quem consultou cada cliente e a guarda em lote (confronto com o mercado, 2026-12-02).
--
-- 1. Registro de leitura. Sistemas de saúde registram quem abriu cada ficha, e o Conselho Federal de Medicina
--    exige o registro até do acesso por ordem judicial. A leitura de linhas não dispara gatilho, então a tela
--    registra ao abrir a ficha (`record_customer_view`). A gravação passa pelas mesmas políticas do cliente:
--    só se registra a consulta de um cliente que a pessoa enxerga, e só em nome dela. O registro nunca se altera
--    nem se apaga. Uma consulta repetida da mesma pessoa à mesma ficha vale uma por dez minutos.
-- 2. Quem tem `customers.audit` lê o registro (sem o nome do cliente: só o identificador, a pessoa e a hora).
-- 3. Guarda em lote: quando um profissional sai com muitos clientes, a guarda entrega todos os que ficaram sem
--    responsável de uma vez, com um motivo e um único registro de auditoria com a contagem.

insert into public.permissions (code, description) values
  ('customers.audit', 'Ver quem consultou as fichas de clientes');

create table public.customer_accesses (
  tenant_id   uuid not null,
  id          uuid not null default gen_random_uuid(),
  customer_id uuid not null,
  user_id     uuid not null,
  custody     boolean not null,
  at          timestamptz not null default now(),
  bucket      bigint not null,
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  unique (tenant_id, customer_id, user_id, bucket)
);
create index customer_accesses_customer_idx on public.customer_accesses (tenant_id, customer_id, at desc);
create index customer_accesses_user_idx on public.customer_accesses (tenant_id, user_id, at desc);

alter table public.customer_accesses enable row level security;
revoke all on public.customer_accesses from public, anon, authenticated, bortys_worker;
grant insert (tenant_id, customer_id) on public.customer_accesses to authenticated;
-- `on conflict` precisa ler as colunas da chave; sem política de leitura, a pessoa continua sem enxergar nenhuma linha.
grant select (tenant_id, customer_id, user_id, bucket) on public.customer_accesses to authenticated;

-- Só dá para registrar a consulta de quem se enxerga. A política reaproveita as do próprio cliente.
create policy record on public.customer_accesses for insert to authenticated
  with check (exists (select 1 from public.customers c
                      where c.tenant_id = customer_accesses.tenant_id and c.id = customer_accesses.customer_id));

-- A pessoa, a hora e a faixa de dez minutos não vêm do cliente: o banco as define.
create function app.stamp_customer_access() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  new.user_id := app.uid();
  new.at := now();
  new.bucket := floor(extract(epoch from now()) / 600)::bigint;
  new.custody := exists (select 1 from public.tenants t
                         where t.id = new.tenant_id and t.customer_visibility = 'by_professional')
                 and not app.is_responsible(new.tenant_id, new.customer_id);
  return new;
end $$;
revoke all on function app.stamp_customer_access() from public, anon, authenticated;
create trigger stamp before insert on public.customer_accesses
  for each row execute function app.stamp_customer_access();
create trigger append_only before update or delete on public.customer_accesses
  for each row execute function app.forbid_change();
create trigger no_truncate before truncate on public.customer_accesses
  for each statement execute function app.forbid_change();

create function public.record_customer_view(p_tenant uuid, p_customer uuid) returns void
language sql security invoker set search_path = '' as
$$
  insert into public.customer_accesses (tenant_id, customer_id) values (p_tenant, p_customer)
  on conflict do nothing
$$;

create function public.customer_access_log(p_tenant uuid, p_customer uuid default null, p_limit int default 100)
returns table (at timestamptz, user_id uuid, membership_id uuid, customer_id uuid, custody boolean)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.audit');
  return query
    select a.at, a.user_id, m.id, a.customer_id, a.custody
    from public.customer_accesses a
    left join public.memberships m on m.tenant_id = a.tenant_id and m.user_id = a.user_id
    where a.tenant_id = p_tenant and (p_customer is null or a.customer_id = p_customer)
    order by a.at desc limit least(greatest(coalesce(p_limit, 100), 1), 500);
end $$;

-- Clientes sem responsável vigente, com quem os atendia. Só para quem tem a guarda.
create function public.orphan_customers(p_tenant uuid)
returns table (customer_id uuid, name text, former_membership_ids uuid[])
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.custody');
  return query
    select c.id, c.name,
           coalesce((select array_agg(r.membership_id order by r.created_at)
                     from public.customer_relationships r
                     where r.tenant_id = c.tenant_id and r.customer_id = c.id), '{}')
    from public.customers c
    join app.orphan_customers o on o.tenant_id = c.tenant_id and o.customer_id = c.id
    where c.tenant_id = p_tenant
      and (select t.customer_visibility from public.tenants t where t.id = p_tenant) = 'by_professional'
    order by c.name, c.id limit 500;
end $$;

-- Entrega de uma vez os clientes sem responsável que eram de quem saiu.
create function public.reassign_departed_portfolio(p_tenant uuid, p_from uuid, p_to uuid, p_reason text)
returns integer
language plpgsql security definer set search_path = '' as
$$
declare v_count integer;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'customers.custody');
  perform app.require_reason(p_reason);
  if (select t.customer_visibility from public.tenants t where t.id = p_tenant) <> 'by_professional' then
    raise exception 'this company shares its customers' using errcode = '22023';
  end if;
  if not exists (select 1 from public.memberships m
                 where m.tenant_id = p_tenant and m.id = p_from
                   and (m.status = 'revoked' or (m.valid_until is not null and m.valid_until <= now()))) then
    raise exception 'the portfolio belongs to someone who is still working' using errcode = '22023';
  end if;
  if not exists (select 1 from public.memberships m
                 where m.tenant_id = p_tenant and m.id = p_to and m.status = 'active'
                   and m.user_id is not null and (m.valid_until is null or m.valid_until > now())) then
    raise exception 'unknown or inactive membership' using errcode = '22023';
  end if;
  if not exists (select 1 from public.role_assignments a
                 join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
                 where a.tenant_id = p_tenant and a.membership_id = p_to
                   and (r.is_owner or exists (select 1 from public.role_permissions rp
                        where rp.tenant_id = r.tenant_id and rp.role_id = r.id
                          and rp.permission_code = 'customers.read'))) then
    raise exception 'that person cannot work with customers' using errcode = '22023';
  end if;
  with moved as (
    insert into public.customer_relationships (tenant_id, customer_id, membership_id, created_by)
    select r.tenant_id, r.customer_id, p_to, app.uid()
    from public.customer_relationships r
    join app.orphan_customers o on o.tenant_id = r.tenant_id and o.customer_id = r.customer_id
    where r.tenant_id = p_tenant and r.membership_id = p_from
    on conflict do nothing
    returning 1)
  select count(*) into v_count from moved;
  perform app.audit(p_tenant, 'custody_bulk_handover', 'memberships', p_from::text, null,
    jsonb_build_object('to', p_to, 'customers', v_count), p_reason);
  return v_count;
end $$;

grant execute on function public.record_customer_view(uuid, uuid), public.customer_access_log(uuid, uuid, int),
  public.orphan_customers(uuid), public.reassign_departed_portfolio(uuid, uuid, uuid, text) to authenticated;
