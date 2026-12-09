-- A3: porta do simulador de provedor para a interface de teste.
-- risco: função nova e somente de leitura (confere autoridade e devolve o nome do provedor); não altera dados nem concede privilégio de tabela.
-- O simulador injeta eventos de mentira no mesmo caminho do aviso do provedor. Quem pode fazê-lo é quem pode escrever no
-- financeiro da unidade, e só numa conta ativa em modo simulador: conta de sandbox ou real nunca passa por aqui.
create function public.payments_simulator_gate(p_tenant uuid, p_unit uuid, p_account uuid) returns text
language plpgsql stable security definer set search_path = '' as
$$
declare a public.provider_accounts;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  select * into a from public.provider_accounts x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_account;
  if not found or a.status <> 'active' or a.mode <> 'simulator' then
    raise exception 'not an active simulator account' using errcode = '22023';
  end if;
  return a.provider;
end $$;
revoke all on function public.payments_simulator_gate(uuid, uuid, uuid) from public, anon, authenticated;
grant execute on function public.payments_simulator_gate(uuid, uuid, uuid) to authenticated;
