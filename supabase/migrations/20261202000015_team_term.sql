-- Onda 3, fatia 7: a empresa chama a sua equipe do jeito do negócio dela.
-- O que o mercado entrega: um vocabulário só («usuário», «proprietário do registro») ou campos que a empresa renomeia
-- um a um. O que o Bortys entrega: a proprietária escolhe como a equipe é chamada (profissional, vendedor, cuidador,
-- técnico, atendente) e as telas de carteira e guarda passam a falar assim. É só rótulo: não muda permissão nem regra.

alter table public.tenants
  add column team_term text not null default 'professional'
  check (team_term in ('professional', 'seller', 'caregiver', 'technician', 'attendant'));

create function public.set_team_term(p_tenant uuid, p_term text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_old text;
begin
  if not app.is_owner(p_tenant) then
    raise exception 'only the owner chooses how the team is called' using errcode = '42501';
  end if;
  select t.team_term into v_old from public.tenants t where t.id = p_tenant;
  if v_old is null then raise exception 'unknown account' using errcode = '22023'; end if;
  if p_term is null or p_term not in ('professional', 'seller', 'caregiver', 'technician', 'attendant') then
    raise exception 'invalid term' using errcode = '22023';
  end if;
  if v_old = p_term then return; end if;
  update public.tenants set team_term = p_term where id = p_tenant;
  perform app.audit(p_tenant, 'team_term_changed', 'tenants', p_tenant::text, jsonb_build_object('term', v_old),
    jsonb_build_object('term', p_term), 'rótulo da equipe');
end $$;

revoke all on function public.set_team_term(uuid, text) from public, anon;
grant execute on function public.set_team_term(uuid, text) to authenticated;
