-- Onda 3, ajuste de acessos: ninguém altera o próprio acesso.
--
-- Achado na revisão com os perfis de teste (2026-12-01): um gestor conseguia suspender o próprio acesso
-- e se trancar para fora. Não abria privilégio, mas era armadilha. Agora a troca de situação do acesso
-- (suspender, reativar, revogar) só vale sobre outra pessoa; o limite de quem alcança quem continua o mesmo.
--
-- risco: reescreve uma função já em uso com o mesmo nome e os mesmos argumentos; só acrescenta uma recusa, as concessões e o resto do corpo ficam iguais.

create or replace function public.set_membership_status(p_tenant uuid, p_membership uuid, p_status text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.memberships;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'access.manage');
  if p_status not in ('active', 'suspended', 'revoked') then
    raise exception 'invalid status' using errcode = '22023';
  end if;
  select * into v from public.memberships where tenant_id = p_tenant and id = p_membership;
  if not found then raise exception 'unknown membership' using errcode = '22023'; end if;
  -- ninguém suspende nem revoga o próprio acesso: seria trancar a si mesmo para fora (quem sai é por outra pessoa)
  if v.user_id = app.uid() then
    raise exception 'you cannot change your own access' using errcode = '42501';
  end if;
  perform app.require_covers_member(p_tenant, p_membership);
  -- convite só vira acesso pela aceitação da própria pessoa
  if (p_status = 'active' and v.status <> 'suspended')
     or (p_status = 'suspended' and v.status not in ('active', 'suspended')) then
    raise exception 'invalid transition from %', v.status using errcode = '22023';
  end if;
  if v.status = 'revoked' then
    raise exception 'revoked membership needs a new invitation' using errcode = '22023';
  end if;
  update public.memberships set status = p_status where tenant_id = p_tenant and id = p_membership;
  if p_status = 'revoked' then
    -- um novo convite nunca devolve privilégios antigos
    delete from public.role_assignments where tenant_id = p_tenant and membership_id = p_membership;
  end if;
  perform app.require_owner_remains(p_tenant);
end $$;
