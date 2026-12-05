-- Casca / menu por papel: o que a pessoa pode abrir numa empresa (módulo ligado + permissão de leitura).
-- A tela só mostra atalho; quem decide o acesso continua sendo o banco, em cada leitura e escrita.
-- risco: devolve só nomes fixos de telas, nunca dado de cliente; exige vínculo ativo com a empresa
-- (quem não é da empresa recebe 42501, igual às demais funções de leitura da casca).

create function public.my_menu(p_tenant uuid) returns text[]
language plpgsql stable security definer set search_path = '' as
$$
begin
  if app.my_membership(p_tenant) is null then
    raise exception 'not a member' using errcode = '42501';
  end if;
  return coalesce((
    select array_agg(s.entry order by s.entry)
    from (values
      ('customers',  'customers.read',     null,              'crm'),
      ('catalog',    'catalog.read',       null,              'crm'),
      ('requests',   'requests.read',      null,              'sales'),
      ('quotes',     'quotes.read',        null,              'sales'),
      ('schedule',   'schedule.read',      null,              'scheduling'),
      ('orders',     'workorders.read',    null,              'service'),
      ('stock',      'stock.read',         null,              'inventory'),
      ('finance',    'finance.read',       null,              'finance'),
      ('followups',  'followups.work',     'followups.manage', 'crm'),
      ('channel',    'conversations.read', null,              'channel')
    ) as s(entry, perm, perm2, module)
    where app.module_enabled(p_tenant, s.module)
      and (app.has_perm_any(p_tenant, s.perm) or (s.perm2 is not null and app.has_perm_any(p_tenant, s.perm2)))
  ), '{}');
end $$;
revoke all on function public.my_menu(uuid) from public, anon;
grant execute on function public.my_menu(uuid) to authenticated;
