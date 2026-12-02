-- Onda 3, fatia 8: o gerente enxerga a carteira da sua equipe.
-- O que o mercado entrega: Salesforce e HubSpot deixam o chefe ver o que o time possui (hierarquia de papéis ou equipes),
-- mas é tudo-ou-nada por papel e sem rastro de quem olhou. Aqui a supervisão é uma permissão própria
-- (`customers.supervise`), vale só para a(s) unidade(s) em que foi atribuída (ou para a empresa toda se atribuída assim),
-- e cada consulta de quem não é responsável fica no registro de leitura (fatia 3).
-- Decisão: a proprietária NÃO vê tudo por ser proprietária. Em clínica, o prontuário de um profissional não é do dono da
-- empresa; supervisão só vale quando um papel a concede de forma explícita. Quem quer ver tudo usa a empresa «compartilhada».
-- Supervisionar é só enxergar: editar continua dependendo das permissões de escrita do papel.

insert into public.permissions (code, description) values
  ('customers.supervise', 'Ver os clientes da equipe da própria unidade (ou da empresa, se atribuído à empresa), sem ser responsável');

-- Onde a pessoa tem a permissão concedida de forma explícita por um papel (o atalho do proprietário não conta).
create function app.explicit_perm_scopes(p_code text) returns table (tenant_id uuid, unit_id uuid)
language sql stable security definer set search_path = '' as
$$
  select m.tenant_id, a.unit_id from public.memberships m
  join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
  join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
  join public.role_permissions rp on rp.tenant_id = r.tenant_id and rp.role_id = r.id and rp.permission_code = p_code
  where m.user_id = app.uid() and app.member_active(m.tenant_id)
$$;

-- risco: reescreve uma função já em uso com o mesmo nome e os mesmos argumentos; só soma o conjunto da supervisão
-- (inclusive sem atalho do proprietário), as duas partes anteriores ficam iguais.
create or replace function app.my_portfolio() returns table (tenant_id uuid, customer_id uuid)
language sql stable security definer set search_path = '' as
$$
  select r.tenant_id, r.customer_id from public.customer_relationships r
  join public.tenants t on t.id = r.tenant_id and t.customer_visibility = 'by_professional'
  where r.membership_id = app.my_membership(r.tenant_id)
  union
  select o.tenant_id, o.customer_id from app.orphan_customers o
  join public.tenants t on t.id = o.tenant_id and t.customer_visibility = 'by_professional'
  where app.has_perm(o.tenant_id, 'customers.custody')
  union
  -- supervisão da empresa toda
  select r.tenant_id, r.customer_id from public.customer_relationships r
  join public.tenants t on t.id = r.tenant_id and t.customer_visibility = 'by_professional'
  join app.explicit_perm_scopes('customers.supervise') s on s.tenant_id = r.tenant_id and s.unit_id is null
  union
  -- supervisão de unidade: clientes de quem atende naquela unidade
  select r.tenant_id, r.customer_id from public.customer_relationships r
  join public.tenants t on t.id = r.tenant_id and t.customer_visibility = 'by_professional'
  join public.role_assignments ra on ra.tenant_id = r.tenant_id and ra.membership_id = r.membership_id and ra.unit_id is not null
  join app.explicit_perm_scopes('customers.supervise') s on s.tenant_id = ra.tenant_id and s.unit_id = ra.unit_id
$$;
