-- Onda 3, fatia 4: nome de exibição de quem trabalha na empresa.
-- O histórico (carteira, consultas, entregas) precisa continuar legível quando a pessoa sai: o vínculo guarda o
-- nome que a empresa usa, não só o e-mail do login. Cada pessoa define o próprio nome; quem administra acessos
-- também pode defini-lo (ao convidar alguém, por exemplo). Todo nome alterado fica na auditoria.

alter table public.memberships
  add column display_name text check (display_name is null or length(btrim(display_name)) between 1 and 120);

create function public.set_my_display_name(p_tenant uuid, p_name text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_name text := nullif(btrim(p_name), '');
begin
  if v_name is null or length(v_name) > 120 then
    raise exception 'invalid name' using errcode = '22023';
  end if;
  if app.my_membership(p_tenant) is null then
    raise exception 'not a member' using errcode = '42501';
  end if;
  update public.memberships set display_name = v_name
  where tenant_id = p_tenant and id = app.my_membership(p_tenant);
end $$;

create function public.set_member_display_name(p_tenant uuid, p_membership uuid, p_name text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_name text := nullif(btrim(p_name), '');
begin
  perform app.require_perm(p_tenant, 'access.manage');
  if v_name is null or length(v_name) > 120 then
    raise exception 'invalid name' using errcode = '22023';
  end if;
  update public.memberships set display_name = v_name where tenant_id = p_tenant and id = p_membership;
  if not found then raise exception 'unknown membership' using errcode = '22023'; end if;
  perform app.audit(p_tenant, 'member_renamed', 'memberships', p_membership::text, null,
    jsonb_build_object('display_name', v_name), 'nome de exibição');
end $$;

-- Nomes de quem está (ou esteve) na empresa; quem saiu continua na lista, marcado como tal.
create function public.member_names(p_tenant uuid)
returns table (membership_id uuid, display_name text, departed boolean)
language plpgsql stable security definer set search_path = '' as
$$
begin
  if app.my_membership(p_tenant) is null then
    raise exception 'not a member' using errcode = '42501';
  end if;
  return query
    select m.id, m.display_name,
           (m.status = 'revoked' or (m.valid_until is not null and m.valid_until <= now()))
    from public.memberships m
    where m.tenant_id = p_tenant and m.status <> 'invited'
    order by m.created_at
    limit 1000;
end $$;

-- Quem pode receber clientes (para as listas de escolha): ativo, com acesso a clientes. Só ids, para quem é da empresa.
create function public.customer_workers(p_tenant uuid) returns table (membership_id uuid)
language plpgsql stable security definer set search_path = '' as
$$
begin
  if app.my_membership(p_tenant) is null then
    raise exception 'not a member' using errcode = '42501';
  end if;
  return query
    select m.id from public.memberships m
    where m.tenant_id = p_tenant and m.status = 'active' and m.user_id is not null
      and (m.valid_until is null or m.valid_until > now())
      and exists (select 1 from public.role_assignments a
                  join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
                  where a.tenant_id = m.tenant_id and a.membership_id = m.id
                    and (r.is_owner or exists (select 1 from public.role_permissions rp
                         where rp.tenant_id = r.tenant_id and rp.role_id = r.id
                           and rp.permission_code = 'customers.read')))
    limit 1000;
end $$;

grant execute on function public.set_my_display_name(uuid, text), public.set_member_display_name(uuid, uuid, text),
  public.member_names(uuid), public.customer_workers(uuid) to authenticated;
