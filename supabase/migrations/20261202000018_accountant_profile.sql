-- Onda 3, fatia 10: perfil de contador e consultor externo.
-- O que o mercado entrega: licença por escritório contábil (Conta Azul), «perfil contador» de uma empresa por vez
-- (Aegro, QuickBooks), sempre sem prazo e sem ver as empresas lado a lado. O que o Bortys entrega: um convite de
-- contador num passo (papel só de leitura do financeiro, sem dado pessoal de cliente), acesso que vence sozinho no
-- prazo que a empresa escolher e uma visão única com todas as empresas que a pessoa atende.
-- Nada disso cria conta nova: é a mesma identidade com um vínculo por empresa.

-- risco: só acrescenta coluna opcional; sem ela o convite volta a valer sem prazo de acesso.
alter table app.invitations add column access_days integer check (access_days is null or access_days between 1 and 365);

-- Quem aceita passa a ter o prazo de acesso contado a partir do aceite (nulo = sem prazo, como era).
create or replace function public.accept_invitation_link(p_token text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_uid uuid := app.require_uid();
  v app.invitations;
  v_old public.memberships;
  v_target uuid;
  v_until timestamptz;
begin
  select * into v from app.usable_invitation(p_token);
  if found then
    perform 1 from public.tenants where id = v.tenant_id for no key update;
    select * into v from app.usable_invitation(p_token);
  end if;
  if v.tenant_id is null then
    raise exception 'invalid invitation' using errcode = '42501';
  end if;
  v_until := case when v.access_days is null then null else now() + make_interval(days => v.access_days) end;
  select * into v_old from public.memberships where tenant_id = v.tenant_id and user_id = v_uid;
  if not found then
    v_target := v.membership_id;
    update public.memberships set user_id = v_uid, status = 'active', valid_from = now(), valid_until = v_until
    where tenant_id = v.tenant_id and id = v_target;
  else
    if v_old.status not in ('invited', 'revoked') then
      raise exception 'already a member' using errcode = '23505';
    end if;
    v_target := v_old.id;
    update public.memberships set status = 'revoked' where tenant_id = v.tenant_id and id = v.membership_id;
    if v_old.status = 'revoked' then
      delete from public.role_assignments where tenant_id = v.tenant_id and membership_id = v_target;
    end if;
    insert into public.role_assignments (tenant_id, membership_id, role_id, unit_id)
    select a.tenant_id, v_target, a.role_id, a.unit_id from public.role_assignments a
    where a.tenant_id = v.tenant_id and a.membership_id = v.membership_id
    on conflict do nothing;
    delete from public.role_assignments where tenant_id = v.tenant_id and membership_id = v.membership_id;
    update public.memberships set status = 'active', valid_from = now(), valid_until = v_until
    where tenant_id = v.tenant_id and id = v_target;
  end if;
  update app.invitations set accepted_at = clock_timestamp(), accepted_membership_id = v_target
  where tenant_id = v.tenant_id and membership_id = v.membership_id;
  return v.tenant_id;
end $$;

-- Convite de contador: cria (uma vez) o papel «Contador» da empresa e convida por e-mail.
-- O papel só lê financeiro, catálogo e estoque. Não vê cliente, conversa nem auditoria.
-- Quem convida precisa ele mesmo ter esses acessos (a mesma regra de qualquer convite).
create function public.invite_accountant(p_tenant uuid, p_email text, p_days int default 7,
  p_access_days int default null)
returns table (invitation_id uuid, invitation_token text, invitation_expires_at timestamptz)
language plpgsql security definer set search_path = '' as
$$
declare
  v_role uuid;
  v_inv uuid;
  v_token text;
  v_expires timestamptz;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'access.manage');
  if p_access_days is not null and (p_access_days < 1 or p_access_days > 365) then
    raise exception 'access period must be between 1 and 365 days' using errcode = '22023';
  end if;
  select r.id into v_role from public.roles r where r.tenant_id = p_tenant and r.key = 'accountant';
  if v_role is null then
    insert into public.roles (tenant_id, key, name) values (p_tenant, 'accountant', 'Contador')
      returning id into v_role;
    insert into public.role_permissions (tenant_id, role_id, permission_code)
    select p_tenant, v_role, c from unnest(array['finance.read', 'catalog.read', 'stock.read']) c;
  end if;
  -- create_invitation confere e-mail, prazo do link, pendência repetida e se o autor cobre o papel;
  -- qualquer recusa desfaz também a criação do papel
  select i.invitation_id, i.invitation_token, i.invitation_expires_at into v_inv, v_token, v_expires
  from public.create_invitation(p_tenant, p_email, v_role, null, p_days) i;
  update app.invitations set access_days = p_access_days where tenant_id = p_tenant and membership_id = v_inv;
  perform app.audit(p_tenant, 'accountant_invited', 'memberships', v_inv::text, null,
    jsonb_build_object('access_days', p_access_days), 'convite de contador');
  return query select v_inv, v_token, v_expires;
end $$;

-- Quando o acesso de quem tem prazo vence (vazio = sem prazo). Para quem administra acessos.
create function public.access_deadlines(p_tenant uuid)
returns table (member_id uuid, access_until timestamptz)
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'access.manage');
  return query
  select m.id, m.valid_until from public.memberships m
  where m.tenant_id = p_tenant and m.valid_until is not null;
end $$;

-- Estender, encurtar ou tirar o prazo de um vínculo (nulo = sem prazo). Registrado.
create function public.set_access_deadline(p_tenant uuid, p_member uuid, p_days int) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.memberships;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'access.manage');
  if p_days is not null and (p_days < 1 or p_days > 365) then
    raise exception 'access period must be between 1 and 365 days' using errcode = '22023';
  end if;
  select * into v from public.memberships where tenant_id = p_tenant and id = p_member;
  if not found or v.status <> 'active' then
    raise exception 'unknown member' using errcode = '22023';
  end if;
  perform app.require_covers_member(p_tenant, p_member);
  if v.user_id = app.uid() then
    raise exception 'cannot change your own access period' using errcode = '42501';
  end if;
  update public.memberships
  set valid_until = case when p_days is null then null else now() + make_interval(days => p_days) end
  where tenant_id = p_tenant and id = p_member;
  perform app.require_owner_remains(p_tenant);
  perform app.audit(p_tenant, 'access_deadline_changed', 'memberships', p_member::text,
    jsonb_build_object('until', v.valid_until),
    jsonb_build_object('days', p_days), 'prazo de acesso');
end $$;

-- Visão do contador: todas as empresas em que a pessoa lê o financeiro, com o movimento dos últimos dias.
-- Roda com o papel de quem consulta: o que o financeiro não deixa ler, não soma.
create index ledger_entries_time_idx on public.ledger_entries (tenant_id, created_at desc);

create function public.advisor_companies(p_days int default 30)
returns table (tenant_id uuid, company text, access_until timestamptz, currency text,
  in_cents bigint, out_cents bigint, entries bigint, last_entry_at timestamptz)
language plpgsql stable security invoker set search_path = '' as
$$
begin
  if p_days is null or p_days < 1 or p_days > 366 then
    raise exception 'period must be between 1 and 366 days' using errcode = '22023';
  end if;
  return query
  select t.id, t.name,
         (select m.valid_until from public.memberships m
          where m.tenant_id = t.id and m.user_id = (select app.uid())),
         l.currency, coalesce(l.cin, 0)::bigint, coalesce(l.cout, 0)::bigint,
         coalesce(l.n, 0)::bigint, l.last_at
  from unnest((select app.perm_tenants('finance.read'))) x(tid)
  join public.tenants t on t.id = x.tid
  left join lateral (
    select e.currency, sum(e.amount_cents) filter (where e.direction = 'in') as cin,
           sum(e.amount_cents) filter (where e.direction = 'out') as cout,
           count(*) as n, max(e.created_at) as last_at
    from public.ledger_entries e
    where e.tenant_id = t.id and e.created_at >= now() - make_interval(days => p_days)
    group by e.currency) l on true
  order by t.name, t.id, l.currency
  limit 400;
end $$;

revoke all on function public.invite_accountant(uuid, text, int, int), public.access_deadlines(uuid),
  public.set_access_deadline(uuid, uuid, int), public.advisor_companies(int) from public, anon;
grant execute on function public.invite_accountant(uuid, text, int, int), public.access_deadlines(uuid),
  public.set_access_deadline(uuid, uuid, int), public.advisor_companies(int) to authenticated;
