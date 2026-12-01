-- Bortys · fundação: empresas, unidades, vínculos, permissões, módulos e operação base.
-- Migração aplicada pelo Supabase a partir da branch principal. Depois de integrada, não muda:
-- toda correção entra como arquivo novo, com versão maior.
-- Modelo de ameaça: o cliente usa o papel `authenticated` por uma API que define
-- `request.jwt.claims`; ninguém de fora recebe conexão SQL direta nem `service_role`.

create schema if not exists extensions;
create extension if not exists btree_gist schema extensions;

do $$
declare r text;
begin
  foreach r in array array['anon', 'authenticated', 'service_role', 'bortys_worker'] loop
    if not exists (select 1 from pg_roles where rolname = r) then
      execute format('create role %I nologin', r);
    end if;
  end loop;
end $$;

-- Funções novas não ficam executáveis por qualquer papel.
alter default privileges revoke execute on functions from public;
-- O Supabase concede tudo a anon, authenticated e service_role no que se cria em public. Aqui nada
-- nasce concedido: cada acesso é dado por nome. service_role ignora RLS e não recebe nenhum.
alter default privileges in schema public revoke all on tables from anon, authenticated, service_role;
alter default privileges in schema public revoke all on sequences from anon, authenticated, service_role;
alter default privileges in schema public revoke all on functions from anon, authenticated, service_role;

create schema app;  -- auxiliares internos; nunca exposto pela API
revoke all on schema app from public;
grant usage on schema app to authenticated, bortys_worker;
grant usage on schema public to anon, authenticated, bortys_worker;

-- ───────────────────────── identidade e organização ─────────────────────────

create table public.tenants (
  id         uuid primary key default gen_random_uuid(),
  name       text not null check (length(btrim(name)) between 1 and 200),
  slug       text not null unique check (slug ~ '^[a-z0-9](-?[a-z0-9])*$' and length(slug) <= 63),
  status     text not null default 'active' check (status in ('provisioning', 'active', 'suspended', 'closed')),
  locale     text not null default 'pt-BR',
  timezone   text not null default 'America/Sao_Paulo',
  currency   text not null default 'BRL' check (currency ~ '^[A-Z]{3}$'),
  created_at timestamptz not null default now()
);

-- Dígito verificador do CNPJ, numérico ou alfanumérico: módulo 11, valor do caractere = ASCII − 48,
-- pesos de 2 a 9 a partir da direita.
create function app.cnpj_check_digit(p text) returns int
language sql immutable strict set search_path = '' as
$$
  select (case when x.s % 11 < 2 then 0 else 11 - x.s % 11 end)::int
  from (select sum((ascii(substr(p, i, 1)) - 48) * ((length(p) - i) % 8 + 2)) as s
        from generate_series(1, length(p)) i) x
$$;

create function app.cnpj_valid(p text) returns boolean
language sql immutable strict set search_path = '' as
$$
  select case when p ~ '^[0-9A-Z]{12}[0-9]{2}$' and p <> repeat('0', 14)
              then substr(p, 13, 1) = app.cnpj_check_digit(left(p, 12))::text
               and substr(p, 14, 1) = app.cnpj_check_digit(left(p, 13))::text
              else false end
$$;

-- Empresa legal (pessoa jurídica) dentro da conta (Blueprint §31.8). Matriz e filiais têm a mesma
-- raiz de CNPJ e são a mesma empresa legal. Clientes não passam de uma empresa legal para outra.
create table public.legal_entities (
  tenant_id  uuid not null references public.tenants (id),
  id         uuid not null default gen_random_uuid(),
  name       text not null check (length(btrim(name)) between 1 and 200),
  -- pessoa jurídica ou autônomo sem CNPJ (conta de uma só unidade)
  kind       text not null default 'company' check (kind in ('company', 'self_employed')),
  -- raiz do CNPJ: 8 posições, numéricas ou alfanuméricas
  tax_root   text check (tax_root ~ '^[0-9A-Z]{8}$'),
  active     boolean not null default true,
  created_at timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, tax_root),
  check (kind = 'company' or tax_root is null)
);

create table public.units (
  tenant_id       uuid not null references public.tenants (id),
  id              uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  name            text not null check (length(btrim(name)) between 1 and 200),
  -- CNPJ do estabelecimento: obrigatório em pessoa jurídica, começa pela raiz dela. Nunca CPF.
  tax_id          text check (app.cnpj_valid(tax_id)),
  state           text not null default 'active' check (state in ('active', 'closing', 'closed')),
  closing_started_at timestamptz,
  closing_deadline   timestamptz,
  closed_at          timestamptz,
  retain_until       timestamptz,  -- vaga contratada retida após o encerramento efetivo
  -- reaberta de "encerrada" só para resolver pendências: nem orçamento aprovado ganha ordem nova
  resolution_only    boolean not null default false,
  -- encerramento forçado: 'required' impede voltar a operar; 'granted' é a liberação expressa
  -- da Bortys, consumida na reativação. Nulo: sem bloqueio.
  operation_release  text check (operation_release in ('required', 'granted')),
  -- a conta está sob bloqueio de escopo "conta": só se resolve o que já existe
  account_blocked    boolean not null default false,
  -- CNPJ e momento em que a unidade voltou por liberação da Bortys: outra do mesmo número bloqueada
  -- antes disso não a prende de novo; bloqueio posterior prende. Só o ciclo de vida os grava.
  released_tax_id    text,
  released_at        timestamptz,
  created_at      timestamptz not null default now(),
  check (state <> 'closing' or (closing_started_at is not null and closing_deadline is not null)),
  check ((state = 'closed') = (closed_at is not null)),
  check ((state = 'closed') = (retain_until is not null)),
  check (not resolution_only or state = 'closing'),
  check (operation_release is null or state <> 'active'),
  primary key (tenant_id, id),
  unique (tenant_id, legal_entity_id, id),
  unique (tenant_id, tax_id),
  foreign key (tenant_id, legal_entity_id) references public.legal_entities (tenant_id, id)
);

-- Quantidades contratadas. Só a plataforma altera. Sem linha, nada novo é criado.
create table public.tenant_limits (
  tenant_id          uuid primary key references public.tenants (id),
  max_legal_entities int not null check (max_legal_entities between 1 and 100000),
  max_units          int not null check (max_units between 1 and 100000),
  max_members        int not null check (max_members between 1 and 1000000),
  updated_at         timestamptz not null default now()
);

-- Redução de contrato agendada: só efetiva quando a ocupação couber no novo limite.
create table public.limit_changes (
  tenant_id          uuid not null references public.tenants (id),
  id                 uuid not null default gen_random_uuid(),
  status             text not null default 'pending' check (status in ('pending', 'applied', 'cancelled')),
  max_legal_entities int not null check (max_legal_entities between 1 and 100000),
  max_units          int not null check (max_units between 1 and 100000),
  max_members        int not null check (max_members between 1 and 1000000),
  effective_at       timestamptz not null check (isfinite(effective_at)),
  reason             text not null check (length(reason) <= 2000),
  requested_by       uuid not null,
  requested_at       timestamptz not null default clock_timestamp(),
  resolved_by        uuid,
  resolved_at        timestamptz,
  resolution         text check (length(resolution) <= 2000),
  primary key (tenant_id, id),
  unique (id),
  check ((status = 'pending') = (resolved_at is null))
);
create unique index limit_changes_one_pending on public.limit_changes (tenant_id) where status = 'pending';

-- a conferência de CNPJ bloqueado roda a cada cadastro
create index units_blocked_tax_idx on public.units (tax_id) where operation_release is not null;

-- Cada encerramento efetivo é um ciclo: datas, janela de retenção e o que ficou pendente.
create table public.unit_closures (
  tenant_id uuid not null,
  id        uuid not null default gen_random_uuid(),
  unit_id   uuid not null,
  closing_started_at timestamptz,   -- nulo no encerramento forçado direto
  closing_deadline   timestamptz,
  closed_at    timestamptz not null,
  retain_until timestamptz not null, -- janela deste ciclo, como nasceu
  resolution_only boolean not null,  -- encerrou uma reabertura só para pendências
  forced    boolean not null,
  block_scope text check (block_scope in ('unit', 'legal_entity', 'account')), -- só no forçado
  -- proprietários no momento do forçado: trocar o proprietário depois não desfaz o bloqueio
  owner_ids uuid[] not null default '{}',
  pendings  jsonb not null,
  closed_by uuid not null,
  reason    text check (length(reason) <= 2000),
  primary key (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  check (not forced or reason is not null),
  check (forced = (block_scope is not null))
);

-- Bloqueio ampliado, decidido pela Bortys num encerramento forçado. O bloqueio só da unidade fica
-- nela mesma (`operation_release`). Aqui ficam os de empresa legal e de conta, com a identificação
-- capturada para que outro cadastro não sirva de atalho. Situação: sem `released_at`, ativo; com
-- `released_at` e sem `used_at`, liberado e ainda revogável; com `used_at`, liberação já usada.
create table public.operation_blocks (
  tenant_id       uuid not null,
  id              uuid not null default gen_random_uuid(),
  unit_id         uuid not null,             -- unidade cujo encerramento originou o bloqueio
  scope           text not null check (scope in ('legal_entity', 'account')),
  legal_entity_id uuid,                      -- só no escopo de empresa legal
  tax_roots       text[] not null,           -- raízes de CNPJ no momento do bloqueio
  -- pares (conta, raiz) poupados por decisão da Bortys: mesma posição nas duas listas
  excluded_roots  text[] not null,
  excluded_tenants uuid[] not null,
  owner_ids       uuid[] not null,           -- proprietários da conta no momento do bloqueio
  reason          text not null check (length(reason) <= 2000),
  created_by      uuid not null,
  created_at      timestamptz not null default clock_timestamp(),
  released_by     uuid,
  released_at     timestamptz,
  release_reason  text check (length(release_reason) <= 2000),
  used_at         timestamptz,
  primary key (tenant_id, id),
  unique (id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, legal_entity_id) references public.legal_entities (tenant_id, id),
  check ((scope = 'legal_entity') = (legal_entity_id is not null)),
  check ((released_at is null) = (released_by is null) and (released_at is null) = (release_reason is null)),
  check (used_at is null or released_at is not null),
  check (cardinality(excluded_roots) = cardinality(excluded_tenants))
);

-- Bloqueio decidido sobre unidade já encerrada: não é um novo encerramento, então não abre ciclo em
-- `unit_closures`, mas precisa da mesma memória de quando foi decidido e de quem era proprietário.
create table public.closed_unit_blocks (
  tenant_id  uuid not null,
  id         uuid not null default gen_random_uuid(),
  unit_id    uuid not null,
  owner_ids  uuid[] not null,
  decided_at timestamptz not null default clock_timestamp(),
  decided_by uuid not null,
  reason     text not null check (length(reason) <= 2000),
  primary key (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);
create index closed_unit_blocks_unit_idx on public.closed_unit_blocks (tenant_id, unit_id, decided_at);

-- Última decisão de bloqueio da unidade, venha de um encerramento forçado ou de um bloqueio posterior.
create function app.last_unit_block(p_tenant uuid, p_unit uuid)
returns table (owner_ids uuid[], decided_at timestamptz)
language sql stable security definer set search_path = '' as
$$
  select d.owner_ids, d.decided_at from (
    select c.owner_ids, c.closed_at as decided_at from public.unit_closures c
    where c.tenant_id = p_tenant and c.unit_id = p_unit and c.forced
    union all
    select b.owner_ids, b.decided_at from public.closed_unit_blocks b
    where b.tenant_id = p_tenant and b.unit_id = p_unit
  ) d
  order by d.decided_at desc limit 1
$$;

-- Linha única: quem cria ou libera um bloqueio, ou corrige identificação, a atualiza; quem registra
-- ou reativa a trava para leitura. Nenhum cadastro passa no meio de uma decisão, nem com retrato
-- antigo (outro isolamento). A ordem de chegada é garantida em `app.lock_blocks`.
create table app.block_registry (
  only_row boolean primary key default true check (only_row),
  revision bigint not null default 0
);
insert into app.block_registry default values;

-- Histórico de ocupação: mostra pico e rodízio, que a contagem do momento esconde.
create table public.quota_events (
  id          bigint generated always as identity primary key,
  tenant_id   uuid not null references public.tenants (id),
  kind        text not null check (kind in ('legal_entity', 'unit', 'member')),
  subject_id  uuid not null,
  occupied    boolean not null,
  occurred_at timestamptz not null default clock_timestamp()
);
create index quota_events_idx on public.quota_events (tenant_id, kind, id);

-- Autorização de uso único para uma gravação excepcional. Só funções do banco escrevem aqui,
-- e o gatilho que protege a linha consome a autorização na mesma transação.
create table app.write_grants (
  xid        xid8 not null,
  table_name text not null,
  row_id     uuid not null,
  operation  text not null,
  primary key (xid, table_name, row_id, operation)
);

create function app.grant_write(p_table text, p_row uuid, p_operation text) returns void
language sql security definer set search_path = '' as
$$
  insert into app.write_grants (xid, table_name, row_id, operation)
  values (pg_current_xact_id(), p_table, p_row, p_operation)
$$;

create function app.consume_grant(p_table text, p_row uuid, p_operation text) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  delete from app.write_grants where xid = pg_current_xact_id() and table_name = p_table
    and row_id = p_row and operation = p_operation;
  return found;
end $$;

-- Falha se a gravação autorizada não passou pela proteção que deveria consumi-la.
create function app.require_grant_used(p_table text, p_row uuid, p_operation text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if exists (select 1 from app.write_grants where xid = pg_current_xact_id() and table_name = p_table
             and row_id = p_row and operation = p_operation) then
    raise exception 'authorized write was not applied' using errcode = '55000';
  end if;
end $$;

-- Prazos do ciclo de vida da unidade.
create function app.unit_retention() returns interval
language sql immutable set search_path = '' as $$ select interval '30 days' $$;
create function app.unit_closing_period() returns interval
language sql immutable set search_path = '' as $$ select interval '30 days' $$;

-- Serializa a contagem por empresa; a atualização também derruba transações com leitura antiga.
create table app.quota_locks (
  tenant_id uuid primary key,
  revision  bigint not null default 0
);

create table public.memberships (
  tenant_id   uuid not null references public.tenants (id),
  id          uuid not null default gen_random_uuid(),
  user_id     uuid not null,
  status      text not null check (status in ('invited', 'active', 'suspended', 'revoked')),
  valid_from  timestamptz not null default now(),
  valid_until timestamptz,
  created_at  timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, user_id),
  check (valid_until is null or valid_until > valid_from)
);
create index memberships_user_idx on public.memberships (user_id);

create table public.permissions (
  code        text primary key check (code ~ '^[a-z]+(\.[a-z_]+)+$'),
  description text not null
);

insert into public.permissions (code, description) values
  ('access.manage', 'Gerir convites, papéis e acessos'),
  ('units.manage', 'Gerir unidades'),
  ('modules.manage', 'Ativar e desativar módulos contratados'),
  ('audit.read', 'Consultar a auditoria'),
  ('customers.read', 'Ver clientes e itens atendidos'),
  ('customers.write', 'Editar clientes e itens atendidos'),
  ('catalog.read', 'Ver catálogo'),
  ('catalog.write', 'Editar catálogo'),
  ('requests.read', 'Ver solicitações'),
  ('requests.write', 'Editar solicitações'),
  ('quotes.read', 'Ver orçamentos'),
  ('quotes.write', 'Editar e enviar orçamentos'),
  ('quotes.approve', 'Registrar aprovação ou recusa do cliente'),
  ('schedule.read', 'Ver agenda'),
  ('schedule.write', 'Editar agenda'),
  ('workorders.read', 'Ver ordens de serviço'),
  ('workorders.write', 'Executar ordens de serviço'),
  ('stock.read', 'Ver estoque'),
  ('stock.write', 'Movimentar estoque'),
  ('finance.read', 'Ver financeiro'),
  ('finance.write', 'Lançar no financeiro'),
  ('finance.reverse', 'Estornar lançamentos'),
  ('finance.post_closure', 'Acertar valores de unidade em encerramento ou encerrada'),
  ('conversations.read', 'Ver conversas'),
  ('conversations.write', 'Responder conversas'),
  ('integrations.read', 'Ver vínculos externos'),
  ('integrations.write', 'Gerir vínculos externos');

create table public.roles (
  tenant_id uuid not null references public.tenants (id),
  id        uuid not null default gen_random_uuid(),
  key       text not null check (key ~ '^[a-z][a-z0-9_]{0,62}$'),
  name      text not null check (length(btrim(name)) between 1 and 120),
  is_owner  boolean not null default false,
  primary key (tenant_id, id),
  unique (tenant_id, key)
);
create unique index roles_single_owner on public.roles (tenant_id) where is_owner;

create table public.role_permissions (
  tenant_id       uuid not null,
  role_id         uuid not null,
  permission_code text not null references public.permissions (code),
  primary key (tenant_id, role_id, permission_code),
  foreign key (tenant_id, role_id) references public.roles (tenant_id, id) on delete cascade
);

create table public.role_assignments (
  tenant_id     uuid not null,
  id            uuid not null default gen_random_uuid(),
  membership_id uuid not null,
  role_id       uuid not null,
  unit_id       uuid,  -- nulo = vale para toda a empresa
  primary key (tenant_id, id),
  unique nulls not distinct (tenant_id, membership_id, role_id, unit_id),
  foreign key (tenant_id, membership_id) references public.memberships (tenant_id, id),
  foreign key (tenant_id, role_id) references public.roles (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);

-- Equipe interna da Bortys. Nenhum papel de cliente lê ou escreve aqui.
create table public.platform_staff (
  user_id uuid primary key,
  role    text not null check (role in ('owner', 'operator', 'support')),
  active  boolean not null default true
);

-- ───────────────────────── contexto da requisição ─────────────────────────

create function app.claims() returns jsonb
language sql stable set search_path = '' as
$$ select coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb $$;

create function app.uid() returns uuid
language sql stable set search_path = '' as
$$
  -- sessão anônima do Supabase usa o papel `authenticated`: aqui ela não é ninguém
  select case when app.claims() ->> 'is_anonymous' = 'true' then null
              else nullif(app.claims() ->> 'sub', '')::uuid end
$$;

-- Lista de permitidos para o que dispensa identidade: só quem administra o banco, isto é, o dono do
-- schema `app` (quem instala o modelo), os membros dele e o superusuário. Vale o papel assumido
-- (`set role`) ou, sem ele, o papel da conexão. Papel criado depois nasce sem a dispensa.
create function app.is_db_admin() returns boolean
language sql stable set search_path = '' as
$$
  select pg_catalog.pg_has_role(
    coalesce(nullif(nullif(pg_catalog.current_setting('role', true), 'none'), ''), session_user::text)::name,
    (select n.nspowner from pg_catalog.pg_namespace n where n.nspname = 'app'), 'MEMBER')
$$;

create function app.require_uid() returns uuid
language plpgsql stable set search_path = '' as
$$
begin
  if app.uid() is null then
    raise exception 'authentication required' using errcode = '42501';
  end if;
  return app.uid();
end $$;

-- ───────────────────────── avaliação de permissão ─────────────────────────

create function app.member_active(p_tenant uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select exists (
    select 1 from public.memberships m
    join public.tenants t on t.id = m.tenant_id
    where m.tenant_id = p_tenant and m.user_id = app.uid() and m.status = 'active'
      and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now())
      and t.status = 'active')
$$;

-- p_unit nulo exige atribuição válida para toda a empresa.
create function app.has_perm(p_tenant uuid, p_code text, p_unit uuid default null) returns boolean
language sql stable security definer set search_path = '' as
$$
  select app.member_active(p_tenant) and exists (
    select 1
    from public.memberships m
    join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
    join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
    where m.tenant_id = p_tenant and m.user_id = app.uid()
      and (a.unit_id is null or a.unit_id = p_unit)
      and (r.is_owner or exists (
        select 1 from public.role_permissions rp
        where rp.tenant_id = r.tenant_id and rp.role_id = r.id and rp.permission_code = p_code)))
$$;

-- Permissão em qualquer unidade ativa: só para cadastros comuns à conta (catálogo).
-- Atribuição a unidade em encerramento vale apenas para consulta.
create function app.has_perm_any(p_tenant uuid, p_code text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select app.member_active(p_tenant) and exists (
    select 1
    from public.memberships m
    join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
    join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
    left join public.units u on u.tenant_id = a.tenant_id and u.id = a.unit_id
    where m.tenant_id = p_tenant and m.user_id = app.uid()
      and (a.unit_id is null or u.state = 'active' or (u.state = 'closing' and p_code like '%.read'))
      and (r.is_owner or exists (
        select 1 from public.role_permissions rp
        where rp.tenant_id = r.tenant_id and rp.role_id = r.id and rp.permission_code = p_code)))
$$;

-- Cadastros de uma empresa legal (clientes): atribuição na conta inteira ou em unidade ativa dela.
create function app.has_perm_entity(p_tenant uuid, p_code text, p_entity uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select app.member_active(p_tenant) and exists (
    select 1
    from public.memberships m
    join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
    join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
    left join public.units u on u.tenant_id = a.tenant_id and u.id = a.unit_id
    where m.tenant_id = p_tenant and m.user_id = app.uid()
      and (a.unit_id is null or (u.legal_entity_id = p_entity
           and (u.state = 'active' or (u.state = 'closing' and p_code like '%.read'))))
      and (r.is_owner or exists (
        select 1 from public.role_permissions rp
        where rp.tenant_id = r.tenant_id and rp.role_id = r.id and rp.permission_code = p_code)))
$$;

create function app.is_owner(p_tenant uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select app.member_active(p_tenant) and exists (
    select 1
    from public.memberships m
    join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
    join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
    where m.tenant_id = p_tenant and m.user_id = app.uid() and a.unit_id is null and r.is_owner)
$$;

create function app.is_platform(p_roles text[]) returns boolean
language sql stable security definer set search_path = '' as
$$
  select exists (select 1 from public.platform_staff s
                 where s.user_id = app.uid() and s.active and s.role = any (p_roles))
$$;

-- Operações da plataforma exigem MFA (claim `aal2`).
create function app.require_platform(p_roles text[]) returns void
language plpgsql stable set search_path = '' as
$$
begin
  if not app.is_platform(p_roles) or coalesce(app.claims() ->> 'aal', '') <> 'aal2' then
    raise exception 'platform authorization with MFA required' using errcode = '42501';
  end if;
end $$;

-- ───────────────────────── auditoria ─────────────────────────

create table public.audit_events (
  id             bigint generated always as identity primary key,
  occurred_at    timestamptz not null default clock_timestamp(),
  tenant_id      uuid,
  actor_user_id  uuid,
  actor_type     text not null check (actor_type in ('user', 'system')),
  action         text not null,
  entity_type    text not null,
  entity_id      text,
  reason         text check (length(reason) <= 2000),
  correlation_id text,
  request_id     text,
  source         text not null default 'database',
  before         jsonb,
  after          jsonb
);
create index audit_tenant_idx on public.audit_events (tenant_id, occurred_at desc);

create function app.forbid_change() returns trigger
language plpgsql set search_path = '' as
$$
begin
  raise exception '% is append-only', tg_table_name using errcode = '42501';
end $$;

create trigger audit_append_only before update or delete on public.audit_events
  for each row execute function app.forbid_change();
create trigger audit_no_truncate before truncate on public.audit_events
  for each statement execute function app.forbid_change();

create function app.audit(p_tenant uuid, p_action text, p_entity text, p_entity_id text,
                          p_before jsonb default null, p_after jsonb default null,
                          p_reason text default null) returns void
language sql security definer set search_path = '' as
$$
  insert into public.audit_events (tenant_id, actor_user_id, actor_type, action, entity_type,
    entity_id, reason, correlation_id, request_id, before, after)
  values (p_tenant, app.uid(), case when app.uid() is null then 'system' else 'user' end,
    p_action, p_entity, p_entity_id, p_reason,
    left(nullif(current_setting('app.correlation_id', true), ''), 200),
    left(nullif(current_setting('app.request_id', true), ''), 200),
    p_before, p_after)
$$;

-- Argumento 'values': grava antes/depois (somente tabelas sem dado pessoal).
-- Argumento 'keys': grava apenas os nomes das colunas alteradas.
create function app.audit_row() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare
  v_old jsonb := case when tg_op <> 'INSERT' then to_jsonb(old) end;
  v_new jsonb := case when tg_op <> 'DELETE' then to_jsonb(new) end;
  v_row jsonb := coalesce(v_new, v_old);
  v_keys jsonb;
begin
  if tg_argv[0] = 'keys' then
    select jsonb_build_object('changed', coalesce(jsonb_agg(k order by k), '[]'::jsonb)) into v_keys
    from jsonb_object_keys(v_row) k
    where (v_old -> k) is distinct from (v_new -> k);
    v_old := null;
    v_new := v_keys;
  end if;
  perform app.audit(
    coalesce(v_row ->> 'tenant_id', case when tg_table_name = 'tenants' then v_row ->> 'id' end)::uuid,
    lower(tg_op), tg_table_name,
    coalesce(v_row ->> 'id', v_row ->> 'module_key', v_row ->> 'key', v_row ->> 'role_id', v_row ->> 'user_id'),
    v_old, v_new);
  return null;
end $$;

-- ───────────────────────── limites contratados ─────────────────────────

-- Ocupam vaga: empresa legal ativa; todo vínculo não revogado (inclusive convite pendente e acesso
-- suspenso); unidade ativa ou em encerramento. Unidade encerrada retém a vaga até `retain_until`:
-- a retenção impede substituição (entra na conta de quem quer ocupar), não impede redução.
create function app.units_occupied(p_tenant uuid) returns bigint
language sql security definer set search_path = '' as
$$ select count(*) from public.units where tenant_id = p_tenant and state <> 'closed' $$;

create function app.units_retained(p_tenant uuid) returns bigint
language sql security definer set search_path = '' as
$$
  select count(*) from public.units
  where tenant_id = p_tenant and state = 'closed' and retain_until > clock_timestamp()
$$;

create function app.is_self_employed(p_tenant uuid) returns boolean
language sql stable security definer set search_path = '' as
$$ select exists (select 1 from public.legal_entities where tenant_id = p_tenant and kind = 'self_employed') $$;

-- Autônomo sem CNPJ: uma empresa legal e uma unidade, seja qual for o contratado.
create function app.effective_limit(p_tenant uuid, p_kind text) returns int
language sql stable security definer set search_path = '' as
$$
  select case when p_kind <> 'member' and app.is_self_employed(p_tenant) then least(v, 1) else v end
  from (select case p_kind when 'member' then max_members when 'unit' then max_units
                           else max_legal_entities end as v
        from public.tenant_limits where tenant_id = p_tenant) x
$$;

create function app.lock_quota(p_tenant uuid) returns void
language sql security definer set search_path = '' as
$$
  insert into app.quota_locks as q (tenant_id) values (p_tenant)
    on conflict (tenant_id) do update set revision = q.revision + 1
$$;

create function app.enforce_quota() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare
  v_kind    text := tg_argv[0];
  v_old     jsonb := case when tg_op <> 'INSERT' then to_jsonb(old) end;
  v_new     jsonb := case when tg_op <> 'DELETE' then to_jsonb(new) end;
  v_row     jsonb := coalesce(v_new, v_old);
  v_tenant  uuid := (v_row ->> 'tenant_id')::uuid;
  v_was     boolean;
  v_is      boolean;
  v_limit   int;
  v_used    bigint;
begin
  if v_kind = 'member' then
    v_was := coalesce(v_old ->> 'status' <> 'revoked', false);
    v_is := coalesce(v_new ->> 'status' <> 'revoked', false);
  elsif v_kind = 'unit' then
    v_was := coalesce(v_old ->> 'state' <> 'closed', false);
    v_is := coalesce(v_new ->> 'state' <> 'closed', false);
  else
    v_was := coalesce((v_old ->> 'active')::boolean, false);
    v_is := coalesce((v_new ->> 'active')::boolean, false);
  end if;
  if v_was = v_is then return null; end if;
  perform app.lock_quota(v_tenant);
  if v_is then
    v_limit := app.effective_limit(v_tenant, v_kind);
    if v_kind = 'member' then
      select count(*) into v_used from public.memberships where tenant_id = v_tenant and status <> 'revoked';
    elsif v_kind = 'unit' then
      v_used := app.units_occupied(v_tenant) + app.units_retained(v_tenant);
    else
      select count(*) into v_used from public.legal_entities where tenant_id = v_tenant
        and (active or app.is_self_employed(v_tenant));
    end if;
    if v_limit is null or v_used > v_limit then
      raise exception 'contracted limit reached: %', v_kind using errcode = '53400';
    end if;
  end if;
  insert into public.quota_events (tenant_id, kind, subject_id, occupied)
  values (v_tenant, v_kind, (v_row ->> 'id')::uuid, v_is);
  return null;
end $$;

create trigger q_quota after insert or update or delete on public.memberships
  for each row execute function app.enforce_quota('member');
create trigger q_quota after insert or update or delete on public.units
  for each row execute function app.enforce_quota('unit');
create trigger q_quota after insert or update or delete on public.legal_entities
  for each row execute function app.enforce_quota('legal_entity');

create trigger quota_append_only before update or delete on public.quota_events
  for each row execute function app.forbid_change();
create trigger quota_no_truncate before truncate on public.quota_events
  for each statement execute function app.forbid_change();

-- Posse e empresa legal de uma unidade não mudam. CNPJ preenchido e tipo da empresa legal só mudam
-- com autorização de uso único (correção auditada ou regularização).
create function app.guard_organization() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare k text; v_changes boolean := false;
begin
  foreach k in array array['tenant_id', 'id', 'legal_entity_id', 'created_at'] loop
    if (to_jsonb(old) -> k) is distinct from (to_jsonb(new) -> k) then
      raise exception 'column % is immutable', k using errcode = '23514';
    end if;
  end loop;
  foreach k in array array['tax_root', 'tax_id'] loop
    if to_jsonb(old) ->> k is not null and (to_jsonb(old) -> k) is distinct from (to_jsonb(new) -> k) then
      v_changes := true;
    end if;
  end loop;
  if (to_jsonb(old) -> 'kind') is distinct from (to_jsonb(new) -> 'kind') then v_changes := true; end if;
  if v_changes and not app.consume_grant(tg_table_name, old.id, 'identity') then
    raise exception 'registration data cannot be changed' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger a_organization before update on public.units
  for each row execute function app.guard_organization();
create trigger a_organization before update on public.legal_entities
  for each row execute function app.guard_organization();

-- Datas do ciclo de vida são sempre do banco.
create function app.unit_lifecycle() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'INSERT' then
    if new.state <> 'active' then
      raise exception 'unit must start active' using errcode = '23514';
    end if;
    new.closing_started_at := null; new.closing_deadline := null;
    new.closed_at := null; new.retain_until := null; new.operation_release := null;
    new.account_blocked := false; new.released_tax_id := null; new.released_at := null;
    -- autônomo tem uma só operação: outra unidade seria voltar a operar sem a liberação
    if app.is_self_employed(new.tenant_id) and exists (select 1 from public.units
         where tenant_id = new.tenant_id and operation_release is not null) then
      raise exception 'self employed account requires Bortys release' using errcode = '55000';
    end if;
    return new;
  end if;
  -- o bloqueio só muda com a autorização de uso único deixada pela função que decide
  new.released_tax_id := old.released_tax_id; new.released_at := old.released_at;
  if not app.consume_grant('units', new.id, 'operation_release') then
    new.operation_release := old.operation_release;
  end if;
  if not app.consume_grant('units', new.id, 'account_block') then
    new.account_blocked := old.account_blocked;
  end if;
  if new.state = old.state then
    new.resolution_only := old.resolution_only;
    return new;
  end if;
  if new.state = 'active' then
    -- autônomo tem uma só operação: outra unidade antiga também não serve de atalho
    if new.operation_release = 'required' or (new.operation_release is null
        and app.is_self_employed(new.tenant_id) and exists (select 1 from public.units
          where tenant_id = new.tenant_id and id <> new.id and operation_release is not null)) then
      raise exception 'return to operation requires Bortys release' using errcode = '55000';
    end if;
    if new.operation_release = 'granted' then
      new.released_tax_id := new.tax_id; new.released_at := clock_timestamp();
    end if;
    new.operation_release := null;
  end if;
  new.resolution_only := old.state = 'closed' and new.state = 'closing';
  if new.resolution_only then
    -- o prazo não recomeça; quem nunca esteve em encerramento reabre com o prazo já vencido
    new.closing_started_at := coalesce(old.closing_started_at, old.closed_at);
    new.closing_deadline := coalesce(old.closing_deadline, old.closed_at);
    -- depois de um encerramento forçado, o cliente nunca recebe prazo em aberto
    if new.operation_release is not null then
      new.closing_deadline := least(new.closing_deadline, old.closed_at);
    end if;
    new.closed_at := null; new.retain_until := null;
  elsif new.state = 'closing' then
    new.closing_started_at := clock_timestamp();
    new.closing_deadline := new.closing_started_at + app.unit_closing_period();
    new.closed_at := null; new.retain_until := null;
  elsif new.state = 'closed' then
    new.closed_at := clock_timestamp();
    new.retain_until := new.closed_at + app.unit_retention();
  else
    new.closing_started_at := null; new.closing_deadline := null;
    new.closed_at := null; new.retain_until := null;
  end if;
  return new;
end $$;
create trigger b_lifecycle before insert or update on public.units
  for each row execute function app.unit_lifecycle();

-- CNPJ da unidade começa pela raiz da empresa legal; pessoa jurídica não opera unidade sem CNPJ.
create function app.check_unit_tax_id() returns trigger
language plpgsql set search_path = '' as
$$
declare v_kind text; v_root text;
begin
  select kind, tax_root into v_kind, v_root from public.legal_entities
  where tenant_id = new.tenant_id and id = new.legal_entity_id;
  if new.tax_id is not null and v_root is distinct from left(new.tax_id, 8) then
    raise exception 'unit tax id does not match the legal entity tax root' using errcode = '23514';
  end if;
  if v_kind = 'company' and new.tax_id is null and new.state <> 'closed' then
    raise exception 'unit tax id is required for a company' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger c_tax_id before insert or update on public.units
  for each row execute function app.check_unit_tax_id();

-- Abrir, reativar ou registrar CNPJ passa pelos bloqueios, por qualquer caminho.
create function app.guard_unit_blocks() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_enters boolean; v_root text; v_released boolean := false; v_correction boolean;
  v_since timestamptz;
begin
  -- só uma correção da Bortys, autorizada pela própria função, atravessa o bloqueio da conta
  v_correction := app.consume_grant('units', new.id, 'platform_correction');
  if tg_op = 'INSERT' then
    v_enters := true;
  else
    -- unidade sob bloqueio: gravar um CNPJ nela o estenderia a quem usa o mesmo número, e isso é
    -- decisão da Bortys, inclusive enquanto a liberação não foi usada
    if old.operation_release is not null and new.tax_id is distinct from old.tax_id and not v_correction then
      raise exception 'blocked by Bortys: release required' using errcode = '55000';
    end if;
    v_enters := new.state = 'active' and old.state <> 'active';
    v_released := v_enters and coalesce(old.operation_release = 'granted', false);
    if old.released_tax_id = new.tax_id then v_since := old.released_at; end if;
    if not v_enters and (new.tax_id is null or new.tax_id is not distinct from old.tax_id) then
      return new;
    end if;
  end if;
  select coalesce(left(new.tax_id, 8), g.tax_root) into v_root from public.legal_entities g
  where g.tenant_id = new.tenant_id and g.id = new.legal_entity_id;
  perform app.enforce_blocks(new.tenant_id, new.legal_entity_id, v_root, null,
    v_correction and not v_enters);
  -- o CNPJ de uma unidade bloqueada não volta em outro cadastro; a unidade que o proprietário da
  -- Bortys liberou pode voltar, mesmo que outra com o mesmo CNPJ siga bloqueada, e nos ciclos
  -- seguintes só é alcançada por bloqueio decidido depois do retorno
  if not v_released and exists (select 1 from public.units u where u.tax_id = new.tax_id
             and u.operation_release is not null and (u.tenant_id, u.id) <> (new.tenant_id, new.id)
             and (v_since is null or exists (select 1 from app.last_unit_block(u.tenant_id, u.id) d
                  where d.decided_at > v_since))) then
    raise exception 'blocked by Bortys: release required' using errcode = '55000';
  end if;
  return new;
end $$;
create trigger e_blocks before insert or update on public.units
  for each row execute function app.guard_unit_blocks();

create function app.guard_entity_blocks() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_correction boolean := app.consume_grant('legal_entities', new.id, 'platform_correction');
begin
  if tg_op = 'UPDATE' then
    if new.tax_root is not distinct from old.tax_root then return new; end if;
    perform app.enforce_blocks(new.tenant_id, new.id, new.tax_root, null, v_correction);
  else
    perform app.enforce_blocks(new.tenant_id, new.id, new.tax_root, null, false);
  end if;
  return new;
end $$;
create trigger e_blocks before insert or update on public.legal_entities
  for each row execute function app.guard_entity_blocks();

-- Do bloqueio só mudam a liberação e a marca de uso; usada, não muda mais.
create function app.guard_operation_block() returns trigger
language plpgsql set search_path = '' as
$$
declare k text[] := array['released_by', 'released_at', 'release_reason', 'used_at'];
begin
  if tg_op = 'DELETE' or (to_jsonb(new) - k) is distinct from (to_jsonb(old) - k)
     or old.used_at is not null
     or (new.used_at is not null
         and (old.released_at is null or new.released_at is distinct from old.released_at)) then
    raise exception 'operation block history cannot be rewritten' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger a_history before update or delete on public.operation_blocks
  for each row execute function app.guard_operation_block();
create trigger operation_blocks_no_truncate before truncate on public.operation_blocks
  for each statement execute function app.forbid_change();

create trigger closures_append_only before update or delete on public.unit_closures
  for each row execute function app.forbid_change();
create trigger closures_no_truncate before truncate on public.unit_closures
  for each statement execute function app.forbid_change();
create trigger closed_blocks_append_only before update or delete on public.closed_unit_blocks
  for each row execute function app.forbid_change();
create trigger closed_blocks_no_truncate before truncate on public.closed_unit_blocks
  for each statement execute function app.forbid_change();

-- Redução agendada só muda uma vez: de pendente para efetivada ou cancelada.
create function app.guard_limit_change() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'DELETE' or old.status <> 'pending'
     or (to_jsonb(new) - array['status', 'resolved_by', 'resolved_at', 'resolution'])
        is distinct from (to_jsonb(old) - array['status', 'resolved_by', 'resolved_at', 'resolution']) then
    raise exception 'limit change history cannot be rewritten' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger a_history before update or delete on public.limit_changes
  for each row execute function app.guard_limit_change();
create trigger limit_changes_no_truncate before truncate on public.limit_changes
  for each statement execute function app.forbid_change();

-- ───────────────────────── eventos: outbox e inbox ─────────────────────────

create table public.outbox_events (
  id              uuid primary key default gen_random_uuid(),
  tenant_id       uuid not null references public.tenants (id),
  event_type      text not null check (event_type ~ '^[a-z_]+(\.[a-z_]+)+$'),
  version         int not null check (version > 0),
  occurred_at     timestamptz not null default clock_timestamp(),
  actor_id        uuid,
  source          text not null,
  correlation_id  text,
  aggregate_type  text not null,
  aggregate_id    uuid not null,
  aggregate_seq   bigint not null,
  payload         jsonb not null,
  status          text not null default 'pending' check (status in ('pending', 'processing', 'done', 'dead')),
  attempts        int not null default 0,
  next_attempt_at timestamptz not null default now(),
  locked_until    timestamptz,
  lease_token     uuid,
  last_error      text,
  unique (tenant_id, aggregate_type, aggregate_id, aggregate_seq)
);
create index outbox_due_idx on public.outbox_events (next_attempt_at) where status in ('pending', 'processing');

create table public.inbox_events (
  consumer     text not null,
  event_id     uuid not null references public.outbox_events (id),
  processed_at timestamptz not null default now(),
  primary key (consumer, event_id)
);

-- Chamar somente dentro da transação que já bloqueou a linha do agregado.
create function app.emit_event(p_tenant uuid, p_type text, p_aggregate_type text,
                               p_aggregate_id uuid, p_payload jsonb) returns void
language sql security definer set search_path = '' as
$$
  insert into public.outbox_events (tenant_id, event_type, version, actor_id, source, correlation_id,
    aggregate_type, aggregate_id, aggregate_seq, payload)
  select p_tenant, p_type, 1, app.uid(), 'bortys.database',
    left(nullif(current_setting('app.correlation_id', true), ''), 200),
    p_aggregate_type, p_aggregate_id,
    coalesce(max(e.aggregate_seq), 0) + 1, p_payload
  from public.outbox_events e
  where e.tenant_id = p_tenant and e.aggregate_type = p_aggregate_type and e.aggregate_id = p_aggregate_id
$$;

create function public.worker_claim_events(p_limit int, p_lease_seconds int default 30)
returns setof public.outbox_events
language sql security definer set search_path = '' as
$$
  -- Um consumidor que caiu na última tentativa não deixa o evento preso.
  update public.outbox_events set status = 'dead', last_error = coalesce(last_error, 'lease expired'),
         lease_token = null, locked_until = null
  where status = 'processing' and locked_until < now() and attempts >= 8;

  update public.outbox_events o
  set status = 'processing', attempts = o.attempts + 1, lease_token = gen_random_uuid(),
      locked_until = now() + make_interval(secs => least(greatest(p_lease_seconds, 1), 3600))
  where o.id in (
    select c.id from public.outbox_events c
    where ((c.status = 'pending' and c.next_attempt_at <= now())
        or (c.status = 'processing' and c.locked_until < now()))
      -- preserva a ordem por agregado: nada passa à frente de um evento anterior não concluído
      and not exists (select 1 from public.outbox_events p
                      where p.tenant_id = c.tenant_id and p.aggregate_type = c.aggregate_type
                        and p.aggregate_id = c.aggregate_id and p.aggregate_seq < c.aggregate_seq
                        and p.status <> 'done')
    order by c.occurred_at, c.id
    limit least(greatest(p_limit, 0), 500)
    for update skip locked)
  returning o.*
$$;

-- Retorna falso se o consumidor já processou o evento.
create function public.worker_consume_once(p_consumer text, p_event uuid) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  insert into public.inbox_events (consumer, event_id) values (p_consumer, p_event)
  on conflict do nothing;
  return found;
end $$;

create function public.worker_complete_event(p_event uuid, p_lease uuid) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  update public.outbox_events set status = 'done', lease_token = null, locked_until = null
  where id = p_event and status = 'processing' and lease_token = p_lease;
  return found;
end $$;

create function public.worker_fail_event(p_event uuid, p_lease uuid, p_error text) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  update public.outbox_events
  set status = case when attempts >= 8 then 'dead' else 'pending' end,
      next_attempt_at = now() + make_interval(secs => least(power(2, attempts)::int, 3600)),
      lease_token = null, locked_until = null, last_error = left(p_error, 500)
  where id = p_event and status = 'processing' and lease_token = p_lease;
  return found;
end $$;

-- Reprocessamento controlado e auditado de um evento morto.
create function public.platform_replay_event(p_event uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_tenant uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  update public.outbox_events set status = 'pending', attempts = 0, next_attempt_at = now(), last_error = null
  where id = p_event and status = 'dead' returning tenant_id into v_tenant;
  if not found then
    raise exception 'only dead events can be replayed' using errcode = '22023';
  end if;
  perform app.audit(v_tenant, 'replay', 'outbox_events', p_event::text, null, null, p_reason);
end $$;

-- ───────────────────────── idempotência ─────────────────────────

create table public.idempotency_keys (
  tenant_id    uuid not null references public.tenants (id),
  actor_id     uuid not null,
  scope        text not null,
  key          text not null check (length(key) between 8 and 200),
  request_hash text not null,
  response     jsonb,
  created_at   timestamptz not null default now(),
  primary key (tenant_id, actor_id, scope, key)
);

-- Usar na mesma transação do efeito. Retorna {"replay":false} para quem deve executar.
create function app.idem_begin(p_tenant uuid, p_scope text, p_key text, p_hash text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_row public.idempotency_keys; v_uid uuid := app.require_uid();
begin
  if not app.member_active(p_tenant) then
    raise exception 'not a member' using errcode = '42501';
  end if;
  insert into public.idempotency_keys (tenant_id, actor_id, scope, key, request_hash)
  values (p_tenant, v_uid, p_scope, p_key, p_hash) on conflict do nothing;
  if found then
    return jsonb_build_object('replay', false);
  end if;
  select * into v_row from public.idempotency_keys
  where tenant_id = p_tenant and actor_id = v_uid and scope = p_scope and key = p_key;
  if v_row.request_hash <> p_hash then
    raise exception 'idempotency key reused with a different request' using errcode = '22023';
  end if;
  return jsonb_build_object('replay', true, 'response', v_row.response);
end $$;

create function app.idem_finish(p_tenant uuid, p_scope text, p_key text, p_response jsonb) returns void
language sql security definer set search_path = '' as
$$
  update public.idempotency_keys set response = p_response
  where tenant_id = p_tenant and actor_id = app.uid() and scope = p_scope and key = p_key and response is null
$$;

-- ───────────────────────── administração de acessos ─────────────────────────

-- Serializa mudanças de acesso e de módulos por empresa.
create function app.lock_tenant(p_tenant uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  -- quem não é da empresa não segura a trava; a verificação de permissão o recusa em seguida
  perform 1 from public.tenants where id = p_tenant
    and (exists (select 1 from public.memberships m
                 where m.tenant_id = p_tenant and m.user_id = app.uid() and m.status in ('invited', 'active'))
         or app.is_platform(array['owner', 'operator']))
  for no key update;
end $$;

create function app.require_perm(p_tenant uuid, p_code text) returns void
language plpgsql stable set search_path = '' as
$$
begin
  if not app.has_perm(p_tenant, p_code) then
    raise exception 'permission % required', p_code using errcode = '42501';
  end if;
end $$;

-- Quem administra só alcança papéis e pessoas com poder menor ou igual ao seu.
create function app.require_covers_role(p_tenant uuid, p_role uuid) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  if app.is_owner(p_tenant) then return; end if;
  if exists (select 1 from public.roles r where r.tenant_id = p_tenant and r.id = p_role and r.is_owner)
     or exists (select 1 from public.role_permissions rp
                where rp.tenant_id = p_tenant and rp.role_id = p_role
                  and not app.has_perm(p_tenant, rp.permission_code)) then
    raise exception 'role exceeds your own access' using errcode = '42501';
  end if;
end $$;

create function app.require_covers_member(p_tenant uuid, p_membership uuid) returns void
language plpgsql stable security definer set search_path = '' as
$$
declare v_role uuid;
begin
  for v_role in select role_id from public.role_assignments
                where tenant_id = p_tenant and membership_id = p_membership loop
    perform app.require_covers_role(p_tenant, v_role);
  end loop;
end $$;

create function app.require_owner_remains(p_tenant uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if not exists (
    select 1 from public.memberships m
    join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
    join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
    where m.tenant_id = p_tenant and r.is_owner and a.unit_id is null
      and m.status = 'active' and m.valid_from <= now() and m.valid_until is null) then
    raise exception 'tenant must keep an active owner' using errcode = '23514';
  end if;
end $$;

create function app.require_reason(p_reason text) returns void
language plpgsql immutable set search_path = '' as
$$
begin
  if length(btrim(coalesce(p_reason, ''))) < 5 then
    raise exception 'reason required' using errcode = '22023';
  end if;
  if length(p_reason) > 2000 then
    raise exception 'reason is too long' using errcode = '22023';
  end if;
end $$;

-- ───────── bloqueios ampliados ─────────

create function app.account_owners(p_tenant uuid) returns uuid[]
language sql stable security definer set search_path = '' as
$$
  select coalesce(array_agg(distinct m.user_id), '{}')
  from public.memberships m
  join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
  join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
  -- suspenso continua proprietário; convite não aceito ainda não é
  where m.tenant_id = p_tenant and m.status in ('active', 'suspended') and r.is_owner
$$;

-- Raízes de CNPJ que o bloqueio alcança: as capturadas e as atuais da parte bloqueada.
create function app.blocked_roots(b public.operation_blocks) returns text[]
language sql stable security definer set search_path = '' as
$$
  select coalesce(array_agg(x.root), '{}') from (
    select unnest(b.tax_roots) as root
    union
    select g.tax_root from public.legal_entities g where g.tenant_id = b.tenant_id
      and g.tax_root is not null and (b.scope = 'account' or g.id = b.legal_entity_id)
  ) x
$$;

-- Bloqueios (em qualquer situação) que alcançam um cadastro: a própria conta ou empresa legal, a
-- mesma raiz de CNPJ em outro cadastro, ou uma conta nova de quem é proprietário do que está
-- bloqueado. Numa empresa legal com CNPJ, conta nova com outro CNPJ é outra empresa e não é alcançada.
create function app.covering_blocks(p_tenant uuid, p_entity uuid, p_root text, p_new_owner uuid)
returns setof public.operation_blocks
language sql stable security definer set search_path = '' as
$$
  select b.* from public.operation_blocks b
  where (b.tenant_id = p_tenant and (b.scope = 'account' or b.legal_entity_id = p_entity))
     or (p_root is not null and p_root = any (app.blocked_roots(b))
         -- poupadas: só as contas que já tinham a raiz; um cadastro novo noutro lugar é alcançado
         and not exists (select 1 from unnest(b.excluded_tenants, b.excluded_roots) x(tenant, root)
                         where x.tenant = p_tenant and x.root = p_root))
     or (p_new_owner is not null
         and (p_new_owner = any (b.owner_ids) or p_new_owner = any (app.account_owners(b.tenant_id)))
         and (b.scope = 'account' or p_root is null or cardinality(app.blocked_roots(b)) = 0))
$$;

-- A trava de transação põe os pedidos em fila: cadastros que chegam um atrás do outro não adiam a
-- decisão da Bortys para sempre. A linha derruba quem decide com retrato antigo.
create function app.lock_blocks(p_decides boolean) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if p_decides then
    perform pg_advisory_xact_lock(hashtextextended('bortys.operation_blocks', 0));
    update app.block_registry set revision = revision + 1;
  else
    perform pg_advisory_xact_lock_shared(hashtextextended('bortys.operation_blocks', 0));
    perform 1 from app.block_registry for share;
  end if;
end $$;

-- Fila por conta: quem grava operação entra compartilhado antes de travar a unidade; quem decide sobre
-- unidades (e pode tocar várias delas ou um bloqueio) entra sozinho, sempre já com a trava da empresa.
-- Assim uma gravação em lote não empata com a decisão.
create function app.lock_account_writes(p_tenant uuid, p_decides boolean) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if p_decides then
    perform pg_advisory_xact_lock(hashtextextended('bortys.account:' || p_tenant::text, 0));
  else
    perform pg_advisory_xact_lock_shared(hashtextextended('bortys.account:' || p_tenant::text, 0));
  end if;
end $$;

-- Correção cadastral que mexe em algo sob bloqueio é decisão do proprietário da Bortys: o operador
-- não libera nem estende, por correção, o que não pode liberar ou aplicar diretamente.
create function app.require_correction_authority(p_tenant uuid, p_entity uuid, p_units uuid[], p_roots text[],
                                                 p_tax_ids text[])
returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if exists (select 1 from public.operation_blocks where tenant_id = p_tenant and used_at is null)
     or exists (select 1 from public.units where tenant_id = p_tenant and id = any (p_units)
                and operation_release is not null)
     or exists (select 1 from unnest(p_roots) r
                cross join lateral app.covering_blocks(p_tenant, p_entity, r, null) b where b.used_at is null)
     or exists (select 1 from public.units where operation_release is not null and tax_id = any (p_tax_ids)) then
    perform app.require_platform(array['owner']);
  end if;
end $$;

-- Recusa o que um bloqueio ativo alcança; o que passa por uma liberação a marca como usada.
-- `p_skip_own`: correção cadastral da própria Bortys dentro da conta bloqueada.
create function app.enforce_blocks(p_tenant uuid, p_entity uuid, p_root text, p_new_owner uuid,
                                   p_skip_own boolean) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_blocks(false);
  if exists (select 1 from app.covering_blocks(p_tenant, p_entity, p_root, p_new_owner) b
             where (b.released_at is null
                    or not ((p_tenant is not null and b.tenant_id = p_tenant)
                            or (b.owner_ids && coalesce(app.account_owners(p_tenant), '{}'))
                            or (p_new_owner is not null and p_new_owner = any(b.owner_ids))))
               and not (p_skip_own and b.tenant_id = p_tenant)) then
    raise exception 'blocked by Bortys: release required' using errcode = '55000';
  end if;
  -- A liberação só vale para a conta bloqueada ou para titulares congelados no bloqueio.
  -- Terceiros com CNPJ coincidente permanecem bloqueados e não podem consumir a liberação.
  update public.operation_blocks ob set used_at = clock_timestamp()
  where ob.used_at is null and ob.released_at is not null
    and ((p_tenant is not null and ob.tenant_id = p_tenant)
         or (ob.owner_ids && coalesce(app.account_owners(p_tenant), '{}'))
         or (p_new_owner is not null and p_new_owner = any(ob.owner_ids)))
    and ob.id in (select b.id from app.covering_blocks(p_tenant, p_entity, p_root, p_new_owner) b
                  where not (p_skip_own and b.tenant_id = p_tenant));
end $$;

-- Reflete nas unidades o bloqueio de conta: a gravação operacional já trava a linha da unidade.
create function app.mark_account_blocked(p_tenant uuid, p_blocked boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_unit uuid;
begin
  for v_unit in select id from public.units where tenant_id = p_tenant order by id for no key update loop
    perform app.grant_write('units', v_unit, 'account_block');
    update public.units set account_blocked = p_blocked where tenant_id = p_tenant and id = v_unit;
    perform app.require_grant_used('units', v_unit, 'account_block');
  end loop;
end $$;

create function app.block_operations(p_tenant uuid, p_unit uuid, p_scope text, p_include_shared boolean,
                                     p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_entity uuid; v_roots text[]; v_shared text[]; v_excluded uuid[]; v_spared text[]; v_id uuid;
begin
  select legal_entity_id into v_entity from public.units where tenant_id = p_tenant and id = p_unit;
  select coalesce(array_agg(tax_root order by tax_root), '{}') into v_roots from public.legal_entities
  where tenant_id = p_tenant and tax_root is not null and (p_scope = 'account' or id = v_entity);
  select coalesce(array_agg(r order by r), '{}') into v_shared from unnest(v_roots) r
  where exists (select 1 from public.legal_entities where tax_root = r and tenant_id <> p_tenant);
  -- CNPJ usado também por outra conta pode ser de terceiro: a Bortys decide, nunca em silêncio
  if cardinality(v_shared) > 0 and p_include_shared is null then
    raise exception 'tax root is registered in another account: state whether the block reaches it'
      using errcode = '55000';
  end if;
  if p_include_shared is not false then v_shared := '{}'; end if;
  select coalesce(array_agg(x.tenant_id order by x.tenant_id, x.tax_root), '{}'),
         coalesce(array_agg(x.tax_root order by x.tenant_id, x.tax_root), '{}') into v_excluded, v_spared
  from (select distinct le.tenant_id, le.tax_root from public.legal_entities le
        where le.tax_root = any (v_shared) and le.tenant_id <> p_tenant
          -- Só se poupa automaticamente titularidade conhecida e disjunta.
          -- Dono compartilhado ou ausência de titulares mantém a conta sob revisão/bloqueio.
          and cardinality(app.account_owners(p_tenant)) > 0
          and cardinality(app.account_owners(le.tenant_id)) > 0
          and not (app.account_owners(p_tenant) && app.account_owners(le.tenant_id))) x;
  insert into public.operation_blocks (tenant_id, unit_id, scope, legal_entity_id, tax_roots,
    excluded_roots, excluded_tenants, owner_ids, reason, created_by)
  values (p_tenant, p_unit, p_scope, case when p_scope = 'legal_entity' then v_entity end, v_roots,
    v_spared, v_excluded,
    -- Congela titulares alcançados: preserva os do último forçado e inclui os proprietários atuais.
    coalesce((select d.owner_ids from app.last_unit_block(p_tenant, p_unit) d), '{}')
      || app.account_owners(p_tenant),
    p_reason, app.uid())
  returning id into v_id;
  if p_scope = 'account' then perform app.mark_account_blocked(p_tenant, true); end if;
  perform app.audit(p_tenant, 'block_operations', 'operation_blocks', v_id::text, null,
    jsonb_build_object('scope', p_scope, 'unit_id', p_unit, 'include_shared_roots', p_include_shared), p_reason);
end $$;

-- Liberar e revogar são só do proprietário da Bortys. A liberação vale para o escopo do próprio
-- bloqueio: não libera a unidade encerrada, que tem o bloqueio dela, nem outro bloqueio.
create function app.set_block_release(p_tenant uuid, p_block uuid, p_release boolean, p_reason text)
returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.operation_blocks;
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  perform app.lock_account_writes(p_tenant, true);
  perform app.lock_blocks(true);
  -- unidades antes do bloqueio: a gravação operacional trava nesta ordem
  perform 1 from public.units where tenant_id = p_tenant order by id for no key update;
  select * into v from public.operation_blocks where tenant_id = p_tenant and id = p_block for update;
  if not found or (v.released_at is null) is distinct from p_release or v.used_at is not null then
    raise exception 'block is not in the expected situation' using errcode = '22023';
  end if;
  update public.operation_blocks set
    released_by = case when p_release then app.uid() end,
    released_at = case when p_release then clock_timestamp() end,
    release_reason = case when p_release then p_reason end
  where tenant_id = p_tenant and id = p_block;
  if v.scope = 'account' then
    perform app.mark_account_blocked(p_tenant, exists (select 1 from public.operation_blocks
      where tenant_id = p_tenant and scope = 'account' and released_at is null));
  end if;
  perform app.audit(p_tenant,
    case when p_release then 'release_operation_block' else 'revoke_operation_block_release' end,
    'operation_blocks', p_block::text, null, jsonb_build_object('scope', v.scope), p_reason);
end $$;

create function public.platform_release_operation_block(p_tenant uuid, p_block uuid, p_reason text)
returns void
language sql security definer set search_path = '' as
$$ select app.set_block_release(p_tenant, p_block, true, p_reason) $$;

create function public.platform_revoke_operation_block_release(p_tenant uuid, p_block uuid, p_reason text)
returns void
language sql security definer set search_path = '' as
$$ select app.set_block_release(p_tenant, p_block, false, p_reason) $$;

create function public.platform_operation_blocks(p_tenant uuid default null)
returns table (id uuid, tenant_id uuid, scope text, legal_entity_id uuid, unit_id uuid, situation text,
               tax_roots text[], excluded_roots text[], excluded_tenants uuid[], reason text,
               created_at timestamptz, released_at timestamptz, used_at timestamptz)
language plpgsql security definer set search_path = '' as
$$
#variable_conflict use_column
begin
  perform app.require_platform(array['owner', 'operator']);
  return query
  select b.id, b.tenant_id, b.scope, b.legal_entity_id, b.unit_id,
    case when b.released_at is null then 'active' when b.used_at is null then 'released' else 'used' end,
    b.tax_roots, b.excluded_roots, b.excluded_tenants, b.reason, b.created_at, b.released_at, b.used_at
  from public.operation_blocks b
  where p_tenant is null or b.tenant_id = p_tenant
  order by b.created_at, b.id;
end $$;

-- As quantidades vêm do contrato: não há valor presumido para unidades nem acessos.
create function public.platform_provision_tenant(p_name text, p_slug text, p_owner uuid,
  p_max_units int, p_max_members int, p_max_legal_entities int default 1,
  p_kind text default 'company', p_tax_root text default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_tenant uuid; v_member uuid; v_role uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  if p_owner is null then raise exception 'owner required' using errcode = '22023'; end if;
  if p_max_units is null or p_max_members is null or p_max_legal_entities is null then
    raise exception 'contracted limits required' using errcode = '22023';
  end if;
  -- conta nova não serve de atalho para o que está bloqueado
  perform app.enforce_blocks(null, null, p_tax_root, p_owner, false);
  if exists (select 1 from public.units u where u.operation_release is not null
             and app.is_self_employed(u.tenant_id)
             and (p_owner = any (app.account_owners(u.tenant_id))
                  or exists (select 1 from app.last_unit_block(u.tenant_id, u.id) d
                             where p_owner = any (d.owner_ids)))) then
    raise exception 'blocked by Bortys: release required' using errcode = '55000';
  end if;
  insert into public.tenants (name, slug) values (p_name, p_slug) returning id into v_tenant;
  insert into public.tenant_limits (tenant_id, max_legal_entities, max_units, max_members)
  values (v_tenant, p_max_legal_entities, p_max_units, p_max_members);
  insert into public.legal_entities (tenant_id, name, kind, tax_root)
  values (v_tenant, p_name, p_kind, p_tax_root);
  insert into public.memberships (tenant_id, user_id, status) values (v_tenant, p_owner, 'active')
    returning id into v_member;
  insert into public.roles (tenant_id, key, name, is_owner) values (v_tenant, 'owner', 'Proprietário', true)
    returning id into v_role;
  insert into public.role_assignments (tenant_id, membership_id, role_id) values (v_tenant, v_member, v_role);
  return v_tenant;
end $$;

create function public.platform_set_tenant_status(p_tenant uuid, p_status text, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  update public.tenants set status = p_status where id = p_tenant;
  if not found then raise exception 'unknown tenant' using errcode = '22023'; end if;
  perform app.audit(p_tenant, 'status', 'tenants', p_tenant::text, null,
                    jsonb_build_object('status', p_status), p_reason);
end $$;

-- Dimensões em que a ocupação contratual não cabe. Vagas retidas não entram.
create function app.over_limits(p_tenant uuid, p_units int, p_members int, p_entities int) returns text[]
language sql security definer set search_path = '' as
$$
  select array_remove(array[
    case when app.units_occupied(p_tenant) > p_units then 'unit' end,
    case when (select count(*) from public.memberships
               where tenant_id = p_tenant and status <> 'revoked') > p_members then 'member' end,
    case when (select count(*) from public.legal_entities
               where tenant_id = p_tenant and active) > p_entities then 'legal_entity' end], null)
$$;

-- Mudança imediata. Aumento sempre vale; redução só quando a ocupação cabe. Nada é apagado.
create function public.platform_set_limits(p_tenant uuid, p_max_units int, p_max_members int,
  p_max_legal_entities int, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v public.tenant_limits; v_over text[]; v_cancelled public.limit_changes;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  perform app.lock_quota(p_tenant);
  select * into v from public.tenant_limits where tenant_id = p_tenant;
  if not found then raise exception 'unknown tenant' using errcode = '22023'; end if;
  -- só as dimensões reduzidas precisam caber
  v_over := app.over_limits(p_tenant,
    case when p_max_units < v.max_units then p_max_units else 2147483647 end,
    case when p_max_members < v.max_members then p_max_members else 2147483647 end,
    case when p_max_legal_entities < v.max_legal_entities then p_max_legal_entities else 2147483647 end);
  if cardinality(v_over) > 0 then
    raise exception 'occupation exceeds the new limit: %', array_to_string(v_over, ', ') using errcode = '55000';
  end if;
  update public.tenant_limits set max_units = p_max_units, max_members = p_max_members,
    max_legal_entities = p_max_legal_entities, updated_at = now() where tenant_id = p_tenant;
  -- um aumento cancela a redução agendada; uma redução imediata só a cancela quando ela deixa de
  -- ser uma redução em relação ao novo contrato
  update public.limit_changes c set status = 'cancelled', resolved_by = app.uid(),
    resolved_at = clock_timestamp(),
    resolution = case when p_max_units > v.max_units or p_max_members > v.max_members
                        or p_max_legal_entities > v.max_legal_entities
                      then 'cancelled by a limit increase' else 'superseded by an immediate reduction' end
  where c.tenant_id = p_tenant and c.status = 'pending'
    and (p_max_units > v.max_units or p_max_members > v.max_members
         or p_max_legal_entities > v.max_legal_entities
         or c.max_units > p_max_units or c.max_members > p_max_members
         or c.max_legal_entities > p_max_legal_entities
         or (c.max_units, c.max_members, c.max_legal_entities)
            = (p_max_units, p_max_members, p_max_legal_entities))
  returning * into v_cancelled;
  perform app.audit(p_tenant, 'limits', 'tenant_limits', p_tenant::text, to_jsonb(v),
    jsonb_build_object('max_units', p_max_units, 'max_members', p_max_members,
                       'max_legal_entities', p_max_legal_entities,
                       'cancelled_reduction', case when v_cancelled.id is not null
                                                   then to_jsonb(v_cancelled) end), p_reason);
end $$;

create function public.platform_schedule_reduction(p_tenant uuid, p_max_units int, p_max_members int,
  p_max_legal_entities int, p_effective_at timestamptz, p_reason text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v public.tenant_limits; p public.limit_changes; v_id uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  select * into v from public.tenant_limits where tenant_id = p_tenant;
  if not found then raise exception 'unknown tenant' using errcode = '22023'; end if;
  if p_max_units is null or p_max_members is null or p_max_legal_entities is null or p_effective_at is null
     or p_max_units > v.max_units or p_max_members > v.max_members
     or p_max_legal_entities > v.max_legal_entities
     or (p_max_units, p_max_members, p_max_legal_entities)
        = (v.max_units, v.max_members, v.max_legal_entities) then
    raise exception 'a reduction lowers at least one limit and raises none' using errcode = '22023';
  end if;
  select * into p from public.limit_changes where tenant_id = p_tenant and status = 'pending';
  if found then
    if (p.max_units, p.max_members, p.max_legal_entities, p.effective_at)
       = (p_max_units, p_max_members, p_max_legal_entities, p_effective_at) then
      return p.id;
    end if;
    raise exception 'there is already a pending reduction' using errcode = '55000';
  end if;
  if p_effective_at <= clock_timestamp() then
    raise exception 'effective date must be in the future' using errcode = '22023';
  end if;
  insert into public.limit_changes (tenant_id, max_legal_entities, max_units, max_members,
    effective_at, reason, requested_by)
  values (p_tenant, p_max_legal_entities, p_max_units, p_max_members, p_effective_at, p_reason, app.uid())
  returning id into v_id;
  return v_id;
end $$;

-- Efetiva uma redução vencida. Devolve 'applied', 'blocked' (ocupação ainda não cabe; segue
-- pendente) ou 'cancelled'. Repetir não muda nada.
create function public.platform_apply_reduction(p_change uuid) returns text
language plpgsql security definer set search_path = '' as
$$
declare p public.limit_changes; v public.tenant_limits; v_over text[]; v_tenant uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  select tenant_id into v_tenant from public.limit_changes where id = p_change;
  if v_tenant is null then raise exception 'unknown change' using errcode = '22023'; end if;
  perform app.lock_tenant(v_tenant);
  perform app.lock_quota(v_tenant);
  select * into p from public.limit_changes where id = p_change for update;
  if p.status <> 'pending' then return p.status; end if;
  if p.effective_at > clock_timestamp() then
    raise exception 'reduction is not effective yet' using errcode = '55000';
  end if;
  v_over := app.over_limits(v_tenant, p.max_units, p.max_members, p.max_legal_entities);
  if cardinality(v_over) > 0 then
    perform app.audit(v_tenant, 'reduction_blocked', 'limit_changes', p_change::text, null,
      jsonb_build_object('over', v_over), p.reason);
    return 'blocked';
  end if;
  select * into v from public.tenant_limits where tenant_id = v_tenant;
  update public.tenant_limits set max_units = p.max_units, max_members = p.max_members,
    max_legal_entities = p.max_legal_entities, updated_at = now() where tenant_id = v_tenant;
  update public.limit_changes set status = 'applied', resolved_by = app.uid(),
    resolved_at = clock_timestamp(), resolution = 'applied' where id = p_change;
  perform app.audit(v_tenant, 'limits', 'tenant_limits', v_tenant::text, to_jsonb(v),
    jsonb_build_object('max_units', p.max_units, 'max_members', p.max_members,
                       'max_legal_entities', p.max_legal_entities), p.reason);
  return 'applied';
end $$;

create function public.platform_cancel_reduction(p_change uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_tenant uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  select tenant_id into v_tenant from public.limit_changes where id = p_change;
  perform app.lock_tenant(v_tenant);
  update public.limit_changes set status = 'cancelled', resolved_by = app.uid(),
    resolved_at = clock_timestamp(), resolution = p_reason where id = p_change and status = 'pending';
  if not found then raise exception 'no pending change' using errcode = '22023'; end if;
end $$;

-- Contratado, em uso, retido e disponível.
create function public.account_capacity(p_tenant uuid)
returns table (kind text, contracted int, in_use bigint, retained bigint, available bigint)
language plpgsql security definer set search_path = '' as
$$
#variable_conflict use_column
begin
  if not (app.is_owner(p_tenant) or app.has_perm(p_tenant, 'units.manage')
          or app.has_perm(p_tenant, 'access.manage')
          or (app.is_platform(array['owner', 'operator', 'support'])
              and coalesce(app.claims() ->> 'aal', '') = 'aal2')) then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  return query
  select k.kind,
    case k.kind when 'member' then l.max_members when 'unit' then l.max_units else l.max_legal_entities end,
    u.in_use, u.retained,
    greatest(app.effective_limit(p_tenant, k.kind) - u.in_use - u.retained, 0)
  from public.tenant_limits l
  cross join (values ('legal_entity'), ('unit'), ('member')) k(kind)
  cross join lateral (select
    case k.kind
      when 'member' then (select count(*) from public.memberships m
                          where m.tenant_id = p_tenant and m.status <> 'revoked')
      when 'unit' then app.units_occupied(p_tenant)
      else (select count(*) from public.legal_entities g where g.tenant_id = p_tenant and g.active) end
      as in_use,
    case k.kind when 'unit' then app.units_retained(p_tenant) else 0 end as retained) u
  where l.tenant_id = p_tenant;
end $$;

-- Uso atual, quantos ocuparam vaga no período e o maior número simultâneo.
create function public.platform_usage(p_tenant uuid, p_from timestamptz, p_to timestamptz)
returns table (kind text, contracted int, in_use bigint, distinct_in_period bigint, peak_in_period bigint)
language plpgsql security definer set search_path = '' as
$$
#variable_conflict use_column
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  if p_from is null or p_to is null or p_to <= p_from then
    raise exception 'invalid period' using errcode = '22023';
  end if;
  return query
  with k(kind) as (values ('legal_entity'), ('unit'), ('member')),
  e as (
    select q.kind, q.subject_id, q.occupied, q.occurred_at, q.id,
           sum(case when q.occupied then 1 else -1 end) over (partition by q.kind order by q.id) as running
    from public.quota_events q where q.tenant_id = p_tenant and q.occurred_at < p_to
  ),
  at_start as (  -- último estado de cada ocupante antes do período
    select distinct on (e.kind, e.subject_id) e.kind, e.subject_id, e.occupied
    from e where e.occurred_at < p_from order by e.kind, e.subject_id, e.id desc
  )
  select k.kind,
    (select case k.kind when 'member' then l.max_members when 'unit' then l.max_units else l.max_legal_entities end
     from public.tenant_limits l where l.tenant_id = p_tenant),
    case k.kind
      when 'member' then (select count(*) from public.memberships m where m.tenant_id = p_tenant and m.status <> 'revoked')
      when 'unit' then app.units_occupied(p_tenant)
      else (select count(*) from public.legal_entities g where g.tenant_id = p_tenant and g.active) end,
    (select count(*) from (
       select s.subject_id from at_start s where s.kind = k.kind and s.occupied
       union
       select e.subject_id from e where e.kind = k.kind and e.occupied and e.occurred_at >= p_from) x),
    greatest(
      (select count(*) from at_start s where s.kind = k.kind and s.occupied),
      coalesce((select max(e.running) from e where e.kind = k.kind and e.occurred_at >= p_from), 0))
  from k;
end $$;

-- Mesma raiz de CNPJ em mais de uma conta: sinal para a Bortys conferir, não bloqueio
-- (bloquear revelaria a um cliente que outra conta existe).
create function public.platform_shared_tax_roots()
returns table (tax_root text, tenant_ids uuid[])
language plpgsql security definer set search_path = '' as
$$
#variable_conflict use_column
begin
  perform app.require_platform(array['owner', 'operator']);
  return query
  select g.tax_root, array_agg(g.tenant_id order by g.tenant_id)
  from public.legal_entities g where g.tax_root is not null
  group by g.tax_root having count(*) > 1;
end $$;

create function public.create_legal_entity(p_tenant uuid, p_name text, p_tax_root text default null)
returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid;
begin
  perform app.lock_tenant(p_tenant);
  if not app.is_owner(p_tenant) then raise exception 'owner required' using errcode = '42501'; end if;
  insert into public.legal_entities (tenant_id, name, tax_root) values (p_tenant, p_name, p_tax_root)
    returning id into v_id;
  return v_id;
end $$;

create function public.update_legal_entity(p_tenant uuid, p_entity uuid, p_name text, p_tax_root text,
                                           p_active boolean) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  if not app.is_owner(p_tenant) then raise exception 'owner required' using errcode = '42501'; end if;
  if p_active is false and exists (select 1 from public.units
       where tenant_id = p_tenant and legal_entity_id = p_entity and state <> 'closed') then
    raise exception 'legal entity still has units that are not closed' using errcode = '55000';
  end if;
  update public.legal_entities set name = p_name, tax_root = coalesce(p_tax_root, tax_root), active = p_active
  where tenant_id = p_tenant and id = p_entity;
  if not found then raise exception 'unknown legal entity' using errcode = '22023'; end if;
end $$;

create function app.require_active_entity(p_tenant uuid, p_entity uuid) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  if not exists (select 1 from public.legal_entities
                 where tenant_id = p_tenant and id = p_entity and active) then
    raise exception 'unknown or inactive legal entity' using errcode = '22023';
  end if;
end $$;

-- Sem informar a empresa legal, só vale quando há exatamente uma ativa.
create function public.create_unit(p_tenant uuid, p_name text, p_entity uuid default null,
                                   p_tax_id text default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid; v_entity uuid := p_entity;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'units.manage');
  if v_entity is null then
    if (select count(*) from public.legal_entities where tenant_id = p_tenant and active) <> 1 then
      raise exception 'legal entity required' using errcode = '22023';
    end if;
    select id into v_entity from public.legal_entities where tenant_id = p_tenant and active;
  end if;
  perform app.require_active_entity(p_tenant, v_entity);
  insert into public.units (tenant_id, legal_entity_id, name, tax_id)
    values (p_tenant, v_entity, p_name, p_tax_id) returning id into v_id;
  return v_id;
end $$;

-- Preenche uma única vez o CNPJ de uma unidade que ainda não o tem.
create function public.set_unit_tax_id(p_tenant uuid, p_unit uuid, p_tax_id text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'units.manage');
  perform app.lock_account_writes(p_tenant, true);
  update public.units set tax_id = p_tax_id
  where tenant_id = p_tenant and id = p_unit and p_tax_id is not null;
  if not found then raise exception 'unknown unit or empty tax id' using errcode = '22023'; end if;
end $$;

create function app.require_unit_manager(p_tenant uuid, p_unit uuid) returns public.units
language plpgsql security definer set search_path = '' as
$$
declare v public.units;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'units.manage');
  perform app.lock_account_writes(p_tenant, true);
  select * into v from public.units where tenant_id = p_tenant and id = p_unit for update;
  if not found then raise exception 'unknown unit' using errcode = '22023'; end if;
  return v;
end $$;

-- Em encerramento: não inicia nada novo, resolve o que existe e segue ocupando a vaga.
create function public.start_unit_closing(p_tenant uuid, p_unit uuid) returns timestamptz
language plpgsql security definer set search_path = '' as
$$
declare v public.units := app.require_unit_manager(p_tenant, p_unit); v_deadline timestamptz;
begin
  if v.state <> 'active' then raise exception 'unit is not active' using errcode = '55000'; end if;
  update public.units set state = 'closing' where tenant_id = p_tenant and id = p_unit
    returning closing_deadline into v_deadline;
  return v_deadline;
end $$;

-- Volta a operar. Encerrada com vaga retida usa a própria vaga; sem vaga livre, é recusada.
create function public.reopen_unit(p_tenant uuid, p_unit uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.units := app.require_unit_manager(p_tenant, p_unit);
begin
  if v.state = 'active' then raise exception 'unit is already active' using errcode = '55000'; end if;
  perform app.require_active_entity(p_tenant, v.legal_entity_id);
  update public.units set state = 'active' where tenant_id = p_tenant and id = p_unit;
end $$;

-- Encerrada volta para "em encerramento": resolve pendências sem voltar a vender. Mantém o prazo
-- anterior (vencido, só a Bortys prorroga) e ocupa vaga como qualquer unidade não encerrada.
create function public.reopen_unit_for_closing(p_tenant uuid, p_unit uuid) returns timestamptz
language plpgsql security definer set search_path = '' as
$$
declare v public.units := app.require_unit_manager(p_tenant, p_unit); v_deadline timestamptz;
begin
  if v.state <> 'closed' then raise exception 'unit is not closed' using errcode = '55000'; end if;
  perform app.require_active_entity(p_tenant, v.legal_entity_id);
  update public.units set state = 'closing' where tenant_id = p_tenant and id = p_unit
    returning closing_deadline into v_deadline;
  return v_deadline;
end $$;

create function public.platform_extend_unit_closing(p_tenant uuid, p_unit uuid, p_deadline timestamptz,
                                                    p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  if p_deadline is null or p_deadline <= clock_timestamp()
     or p_deadline > clock_timestamp() + interval '365 days' then
    raise exception 'invalid deadline' using errcode = '22023';
  end if;
  perform app.lock_tenant(p_tenant);
  update public.units set closing_deadline = p_deadline
  where tenant_id = p_tenant and id = p_unit and state = 'closing';
  if not found then raise exception 'unit is not closing' using errcode = '22023'; end if;
  perform app.audit(p_tenant, 'extend_closing', 'units', p_unit::text, null,
    jsonb_build_object('closing_deadline', p_deadline), p_reason);
end $$;

-- Erro de cadastro: libera a vaga retida de uma unidade encerrada.
-- Retorno à operação comercial depois de um encerramento forçado. É uma decisão própria, só do
-- proprietário da plataforma: não se confunde com a reabertura para pendências nem com a prorrogação
-- do prazo. Não reativa a unidade; quem reativa é o cliente, dentro das regras de sempre.
create function app.set_operation_release(p_tenant uuid, p_unit uuid, p_from text, p_to text,
                                          p_action text, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_current text;
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  select operation_release into v_current from public.units
  where tenant_id = p_tenant and id = p_unit for update;
  if v_current is distinct from p_from then
    raise exception 'unit release is not in the expected situation' using errcode = '22023';
  end if;
  perform app.grant_write('units', p_unit, 'operation_release');
  update public.units set operation_release = p_to where tenant_id = p_tenant and id = p_unit;
  perform app.require_grant_used('units', p_unit, 'operation_release');
  perform app.audit(p_tenant, p_action, 'units', p_unit::text,
    jsonb_build_object('operation_release', p_from), jsonb_build_object('operation_release', p_to), p_reason);
end $$;

create function public.platform_release_unit_operation(p_tenant uuid, p_unit uuid, p_reason text)
returns void
language sql security definer set search_path = '' as
$$ select app.set_operation_release(p_tenant, p_unit, 'required', 'granted', 'release_operation', p_reason) $$;

-- Desfaz uma liberação ainda não usada.
create function public.platform_revoke_unit_operation_release(p_tenant uuid, p_unit uuid, p_reason text)
returns void
language sql security definer set search_path = '' as
$$ select app.set_operation_release(p_tenant, p_unit, 'granted', 'required', 'revoke_operation_release',
                                    p_reason) $$;

create function public.platform_release_unit_slot(p_tenant uuid, p_unit uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_before timestamptz;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  perform app.lock_quota(p_tenant);
  select retain_until into v_before from public.units
  where tenant_id = p_tenant and id = p_unit and state = 'closed' and retain_until > clock_timestamp()
  for update;
  if not found then raise exception 'no retained slot for this unit' using errcode = '22023'; end if;
  update public.units set retain_until = clock_timestamp() where tenant_id = p_tenant and id = p_unit;
  perform app.audit(p_tenant, 'release_slot', 'units', p_unit::text,
    jsonb_build_object('retain_until', v_before), null, p_reason);
end $$;

-- ───────── regularização e correção cadastral ─────────

create function app.require_tax_id(p_tax_id text) returns void
language plpgsql immutable set search_path = '' as
$$
begin
  if p_tax_id is null or not app.cnpj_valid(p_tax_id) then
    raise exception 'invalid tax id' using errcode = '23514';
  end if;
end $$;

-- Autônomo que passa a ter CNPJ: a empresa legal vira pessoa jurídica e a unidade em operação
-- recebe o CNPJ informado.
create function app.make_company(p_tenant uuid, p_entity uuid, p_tax_id text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_unit uuid;
begin
  perform app.require_tax_id(p_tax_id);
  perform app.lock_quota(p_tenant);
  perform app.grant_write('legal_entities', p_entity, 'identity');
  update public.legal_entities set kind = 'company', tax_root = left(p_tax_id, 8)
  where tenant_id = p_tenant and id = p_entity and kind = 'self_employed';
  if not found then raise exception 'legal entity is not self employed' using errcode = '22023'; end if;
  select id into v_unit from public.units
  where tenant_id = p_tenant and legal_entity_id = p_entity and state <> 'closed';
  if v_unit is not null then
    update public.units set tax_id = p_tax_id where tenant_id = p_tenant and id = v_unit;
  end if;
end $$;

-- Um CNPJ que já aparece em outra conta exige confirmação explícita de quem corrige.
create function app.require_root_confirmed(p_tenant uuid, p_root text, p_confirm boolean) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if p_confirm is not true and exists (select 1 from public.legal_entities
       where tax_root = p_root and tenant_id <> p_tenant) then
    raise exception 'tax root is registered in another account' using errcode = '55000';
  end if;
end $$;

create function public.regularize_self_employed(p_tenant uuid, p_entity uuid, p_tax_id text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  if not app.is_owner(p_tenant) then raise exception 'owner required' using errcode = '42501'; end if;
  -- virar empresa abriria caminho para outra unidade enquanto o bloqueio existe
  if app.is_self_employed(p_tenant) and exists (select 1 from public.units
       where tenant_id = p_tenant and operation_release is not null) then
    raise exception 'self employed account requires Bortys release' using errcode = '55000';
  end if;
  perform app.make_company(p_tenant, p_entity, p_tax_id);
end $$;

create function public.platform_set_entity_kind(p_tenant uuid, p_entity uuid, p_kind text, p_tax_id text,
  p_reason text, p_confirm_shared boolean default false) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_before public.legal_entities; v_unit record; v_units jsonb;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  perform app.lock_account_writes(p_tenant, true);
  perform app.lock_blocks(true);
  perform app.lock_quota(p_tenant);
  select * into v_before from public.legal_entities where tenant_id = p_tenant and id = p_entity for update;
  if not found or p_kind is null or p_kind not in ('company', 'self_employed') or p_kind = v_before.kind then
    raise exception 'nothing to change' using errcode = '22023';
  end if;
  select jsonb_object_agg(id, tax_id) into v_units from public.units
  where tenant_id = p_tenant and legal_entity_id = p_entity;
  -- toda unidade da conta entra: mudar o tipo abriria espaço para outra enquanto há bloqueio
  perform app.require_correction_authority(p_tenant, p_entity,
    array(select id from public.units where tenant_id = p_tenant),
    array[v_before.tax_root, left(p_tax_id, 8)],
    array(select tax_id from public.units where tenant_id = p_tenant and legal_entity_id = p_entity)
      || p_tax_id);
  perform app.grant_write('legal_entities', p_entity, 'platform_correction');
  perform app.grant_write('units', id, 'platform_correction') from public.units
  where tenant_id = p_tenant and legal_entity_id = p_entity
    and ((p_kind = 'self_employed' and tax_id is not null) or (p_kind = 'company' and state <> 'closed'));
  if p_kind = 'company' then
    perform app.require_tax_id(p_tax_id);
    perform app.require_root_confirmed(p_tenant, left(p_tax_id, 8), p_confirm_shared);
    perform app.make_company(p_tenant, p_entity, p_tax_id);
  else
    if (select count(*) from public.legal_entities where tenant_id = p_tenant) <> 1
       or app.units_occupied(p_tenant) + app.units_retained(p_tenant) > 1 then
      raise exception 'self employed account has a single legal entity and a single unit' using errcode = '55000';
    end if;
    perform app.grant_write('legal_entities', p_entity, 'identity');
    update public.legal_entities set kind = 'self_employed', tax_root = null
    where tenant_id = p_tenant and id = p_entity;
    for v_unit in select id from public.units
        where tenant_id = p_tenant and legal_entity_id = p_entity and tax_id is not null loop
      perform app.grant_write('units', v_unit.id, 'identity');
      update public.units set tax_id = null where tenant_id = p_tenant and id = v_unit.id;
    end loop;
  end if;
  perform app.audit(p_tenant, 'correct_kind', 'legal_entities', p_entity::text,
    jsonb_build_object('kind', v_before.kind, 'tax_root', v_before.tax_root, 'units', v_units),
    jsonb_build_object('kind', p_kind, 'tax_id', p_tax_id), p_reason);
end $$;

-- Corrige o CNPJ de uma unidade, ou libera uma associação errada (novo valor nulo).
create function public.platform_correct_unit_tax_id(p_tenant uuid, p_unit uuid, p_tax_id text, p_reason text,
                                                    p_confirm_shared boolean default false) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_before text; v_entity uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  perform app.lock_account_writes(p_tenant, true);
  perform app.lock_blocks(true);
  select tax_id, legal_entity_id into v_before, v_entity from public.units
  where tenant_id = p_tenant and id = p_unit for update;
  if not found or p_tax_id is not distinct from v_before then
    raise exception 'nothing to change' using errcode = '22023';
  end if;
  if p_tax_id is not null then
    perform app.require_tax_id(p_tax_id);
    perform app.require_root_confirmed(p_tenant, left(p_tax_id, 8), p_confirm_shared);
  end if;
  perform app.require_correction_authority(p_tenant, v_entity, array[p_unit],
    array[left(v_before, 8), left(p_tax_id, 8)], array[v_before, p_tax_id]);
  if v_before is not null then perform app.grant_write('units', p_unit, 'identity'); end if;
  perform app.grant_write('units', p_unit, 'platform_correction');
  update public.units set tax_id = p_tax_id where tenant_id = p_tenant and id = p_unit;
  perform app.audit(p_tenant, 'correct_tax_id', 'units', p_unit::text,
    jsonb_build_object('tax_id', v_before), jsonb_build_object('tax_id', p_tax_id), p_reason);
end $$;

-- Corrige a raiz da empresa legal junto com o CNPJ de cada unidade que já tinha um
-- (`p_units`: {"<unidade>": "<cnpj>"}; nulo libera, só em unidade encerrada).
create function public.platform_correct_tax_root(p_tenant uuid, p_entity uuid, p_tax_root text, p_units jsonb,
  p_reason text, p_confirm_shared boolean default false) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_before public.legal_entities; v_unit record; v_old jsonb; v_map jsonb := coalesce(p_units, '{}');
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  perform app.lock_account_writes(p_tenant, true);
  perform app.lock_blocks(true);
  select * into v_before from public.legal_entities where tenant_id = p_tenant and id = p_entity for update;
  if not found or v_before.kind <> 'company' or p_tax_root is null
     or p_tax_root is not distinct from v_before.tax_root then
    raise exception 'nothing to change' using errcode = '22023';
  end if;
  perform app.require_root_confirmed(p_tenant, p_tax_root, p_confirm_shared);
  select coalesce(jsonb_object_agg(id, tax_id), '{}') into v_old from public.units
  where tenant_id = p_tenant and legal_entity_id = p_entity and tax_id is not null;
  if exists (select 1 from jsonb_object_keys(v_old) k where not v_map ? k)
     or exists (select 1 from jsonb_object_keys(v_map) k where not exists (
          select 1 from public.units u where u.tenant_id = p_tenant and u.legal_entity_id = p_entity
            and u.id::text = k)) then
    raise exception 'inform the new tax id of every unit of this legal entity' using errcode = '22023';
  end if;
  perform app.require_correction_authority(p_tenant, p_entity,
    array(select id from public.units where tenant_id = p_tenant and legal_entity_id = p_entity),
    array[v_before.tax_root, p_tax_root],
    array(select value from jsonb_each_text(v_old)) || array(select value from jsonb_each_text(v_map)));
  if v_before.tax_root is not null then perform app.grant_write('legal_entities', p_entity, 'identity'); end if;
  perform app.grant_write('legal_entities', p_entity, 'platform_correction');
  update public.legal_entities set tax_root = p_tax_root where tenant_id = p_tenant and id = p_entity;
  for v_unit in select u.id, u.tax_id, v_map ->> u.id::text as new_tax_id from public.units u
      where u.tenant_id = p_tenant and u.legal_entity_id = p_entity and v_map ? u.id::text loop
    if v_unit.new_tax_id is not null then perform app.require_tax_id(v_unit.new_tax_id); end if;
    if v_unit.tax_id is not null and v_unit.tax_id is distinct from v_unit.new_tax_id then
      perform app.grant_write('units', v_unit.id, 'identity');
    end if;
    perform app.grant_write('units', v_unit.id, 'platform_correction');
    update public.units set tax_id = v_unit.new_tax_id where tenant_id = p_tenant and id = v_unit.id;
  end loop;
  perform app.audit(p_tenant, 'correct_tax_root', 'legal_entities', p_entity::text,
    jsonb_build_object('tax_root', v_before.tax_root, 'units', v_old),
    jsonb_build_object('tax_root', p_tax_root, 'units', v_map), p_reason);
end $$;

create function public.invite_member(p_tenant uuid, p_user uuid) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v public.memberships;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'access.manage');
  select * into v from public.memberships where tenant_id = p_tenant and user_id = p_user;
  if not found then
    insert into public.memberships (tenant_id, user_id, status) values (p_tenant, p_user, 'invited')
      returning * into v;
  elsif v.status = 'revoked' then
    update public.memberships set status = 'invited', valid_from = now(), valid_until = null
    where tenant_id = p_tenant and id = v.id;
  elsif v.status <> 'invited' then
    raise exception 'user is already a member' using errcode = '23505';
  end if;
  return v.id;
end $$;

create function public.accept_invitation(p_tenant uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_uid();
  perform app.lock_tenant(p_tenant);
  update public.memberships m set status = 'active'
  where m.tenant_id = p_tenant and m.user_id = app.uid() and m.status = 'invited'
    and (m.valid_until is null or m.valid_until > now())
    and exists (select 1 from public.tenants t where t.id = p_tenant and t.status = 'active');
  if not found then raise exception 'no pending invitation' using errcode = '42501'; end if;
end $$;

create function public.set_membership_status(p_tenant uuid, p_membership uuid, p_status text) returns void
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

create function public.save_role(p_tenant uuid, p_key text, p_name text, p_permissions text[]) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid; v_code text;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'access.manage');
  select id into v_id from public.roles where tenant_id = p_tenant and key = p_key;
  if found then
    perform app.require_covers_role(p_tenant, v_id);
    if exists (select 1 from public.roles where tenant_id = p_tenant and id = v_id and is_owner) then
      raise exception 'owner role is immutable' using errcode = '42501';
    end if;
    -- mudar o papel muda o acesso de quem o tem: exige alcançar cada uma dessas pessoas
    perform app.require_covers_member(p_tenant, a.membership_id)
    from public.role_assignments a where a.tenant_id = p_tenant and a.role_id = v_id;
    update public.roles set name = p_name where tenant_id = p_tenant and id = v_id;
  else
    insert into public.roles (tenant_id, key, name) values (p_tenant, p_key, p_name) returning id into v_id;
  end if;
  foreach v_code in array coalesce(p_permissions, '{}') loop
    if not app.has_perm(p_tenant, v_code) then
      raise exception 'cannot grant % without holding it', v_code using errcode = '42501';
    end if;
  end loop;
  delete from public.role_permissions
  where tenant_id = p_tenant and role_id = v_id and not (permission_code = any (coalesce(p_permissions, '{}')));
  insert into public.role_permissions (tenant_id, role_id, permission_code)
  select p_tenant, v_id, c from unnest(coalesce(p_permissions, '{}')) c on conflict do nothing;
  return v_id;
end $$;

create function public.assign_role(p_tenant uuid, p_membership uuid, p_role uuid, p_unit uuid default null)
returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'access.manage');
  if not exists (select 1 from public.memberships
                 where tenant_id = p_tenant and id = p_membership and status <> 'revoked') then
    raise exception 'unknown or revoked membership' using errcode = '22023';
  end if;
  perform app.require_covers_role(p_tenant, p_role);
  perform app.require_covers_member(p_tenant, p_membership);
  if p_unit is not null and exists (select 1 from public.roles
                                    where tenant_id = p_tenant and id = p_role and is_owner) then
    raise exception 'owner role is tenant-wide' using errcode = '22023';
  end if;
  insert into public.role_assignments (tenant_id, membership_id, role_id, unit_id)
  values (p_tenant, p_membership, p_role, p_unit) returning id into v_id;
  return v_id;
end $$;

create function public.unassign_role(p_tenant uuid, p_assignment uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.role_assignments;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'access.manage');
  select * into v from public.role_assignments where tenant_id = p_tenant and id = p_assignment;
  if not found then raise exception 'unknown assignment' using errcode = '22023'; end if;
  perform app.require_covers_member(p_tenant, v.membership_id);
  delete from public.role_assignments where tenant_id = p_tenant and id = p_assignment;
  perform app.require_owner_remains(p_tenant);
end $$;

-- ───────────────────────── módulos: ciclo de vida e ativação ─────────────────────────

create table public.modules (
  key       text primary key check (key ~ '^[a-z][a-z0-9_]*$'),
  name      text not null,
  lifecycle text not null default 'designed' check (lifecycle in
    ('designed', 'implemented', 'tested', 'security_reviewed', 'homologated', 'released')),
  rollout   text not null default 'none' check (rollout in ('none', 'allowlist', 'general')),
  suspended boolean not null default false,
  check (rollout = 'none' or lifecycle = 'released')
);

create table public.module_dependencies (
  module_key text not null references public.modules (key),
  depends_on text not null references public.modules (key),
  primary key (module_key, depends_on),
  check (module_key <> depends_on)
);

create table public.module_allowlist (
  module_key text not null references public.modules (key),
  tenant_id  uuid not null references public.tenants (id),
  primary key (module_key, tenant_id)
);

create table public.tenant_entitlements (
  tenant_id   uuid not null references public.tenants (id),
  module_key  text not null references public.modules (key),
  valid_from  timestamptz not null default now(),
  valid_until timestamptz,
  primary key (tenant_id, module_key)
);

create table public.tenant_modules (
  tenant_id  uuid not null references public.tenants (id),
  module_key text not null references public.modules (key),
  enabled    boolean not null,
  changed_at timestamptz not null default now(),
  changed_by uuid,
  primary key (tenant_id, module_key)
);

create function app.forbid_cycle() returns trigger
language plpgsql set search_path = '' as
$$
begin
  perform pg_advisory_xact_lock(hashtext('bortys.module_dependencies'));
  if exists (
    with recursive d(k) as (
      select new.depends_on
      union
      select md.depends_on from public.module_dependencies md join d on md.module_key = d.k)
    select 1 from d where k = new.module_key) then
    raise exception 'circular module dependency' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger module_dependency_acyclic before insert or update on public.module_dependencies
  for each row execute function app.forbid_cycle();

-- Verdadeiro somente se o módulo e toda a cadeia de dependências estão liberados,
-- contratados, ativados e sem suspensão.
create function app.module_enabled(p_tenant uuid, p_module text) returns boolean
language sql stable security definer set search_path = '' as
$$
  with recursive need(k) as (
    select p_module
    union
    select md.depends_on from public.module_dependencies md join need on md.module_key = need.k)
  -- o estado de módulos de uma empresa só é informado a quem pertence a ela ou à plataforma
  select (app.member_active(p_tenant) or app.is_platform(array['owner', 'operator']) or app.is_db_admin())
    and not exists (
    select 1 from need
    where not exists (
      select 1 from public.modules m
      join public.tenant_modules tm on tm.module_key = m.key and tm.tenant_id = p_tenant and tm.enabled
      join public.tenant_entitlements e on e.module_key = m.key and e.tenant_id = p_tenant
        and e.valid_from <= now() and (e.valid_until is null or e.valid_until > now())
      where m.key = need.k and m.lifecycle = 'released' and not m.suspended
        and (m.rollout = 'general' or (m.rollout = 'allowlist' and exists (
              select 1 from public.module_allowlist al where al.module_key = m.key and al.tenant_id = p_tenant)))))
$$;

create function public.platform_set_module_lifecycle(p_module text, p_to text, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_order text[] := array['designed', 'implemented', 'tested', 'security_reviewed', 'homologated', 'released'];
  v_from text;
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  select lifecycle into v_from from public.modules where key = p_module for update;
  if not found or array_position(v_order, p_to) is null then
    raise exception 'unknown module or state' using errcode = '22023';
  end if;
  -- avança um passo por vez; regredir é sempre permitido
  if array_position(v_order, p_to) > array_position(v_order, v_from) + 1 then
    raise exception 'lifecycle steps cannot be skipped' using errcode = '23514';
  end if;
  update public.modules set lifecycle = p_to,
    rollout = case when p_to = 'released' then rollout else 'none' end where key = p_module;
  perform app.audit(null, 'lifecycle', 'modules', p_module,
    jsonb_build_object('lifecycle', v_from), jsonb_build_object('lifecycle', p_to), p_reason);
end $$;

create function public.platform_set_module_rollout(p_module text, p_rollout text, p_suspended boolean,
                                                   p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  update public.modules set rollout = p_rollout, suspended = p_suspended where key = p_module;
  if not found then raise exception 'unknown module' using errcode = '22023'; end if;
  perform app.audit(null, 'rollout', 'modules', p_module, null,
    jsonb_build_object('rollout', p_rollout, 'suspended', p_suspended), p_reason);
end $$;

create function public.platform_allow_module(p_tenant uuid, p_module text, p_allowed boolean) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  if p_allowed then
    insert into public.module_allowlist (module_key, tenant_id) values (p_module, p_tenant) on conflict do nothing;
  else
    delete from public.module_allowlist where module_key = p_module and tenant_id = p_tenant;
  end if;
end $$;

create function public.platform_set_entitlement(p_tenant uuid, p_module text, p_valid_until timestamptz)
returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  -- p_valid_until no passado encerra o direito; nulo = sem término definido
  insert into public.tenant_entitlements as e (tenant_id, module_key, valid_from, valid_until)
  values (p_tenant, p_module, least(now(), coalesce(p_valid_until, now())), p_valid_until)
  on conflict (tenant_id, module_key) do update set valid_until = excluded.valid_until;
end $$;

create function public.set_tenant_module(p_tenant uuid, p_module text, p_enabled boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_dep text;
begin
  perform app.lock_tenant(p_tenant);
  if not app.has_perm(p_tenant, 'modules.manage') then
    perform app.require_platform(array['owner', 'operator']);
  end if;
  perform 1 from public.modules where key = p_module for share;
  if not found then raise exception 'unknown module' using errcode = '22023'; end if;
  if p_enabled then
    select md.depends_on into v_dep from public.module_dependencies md
    where md.module_key = p_module and not app.module_enabled(p_tenant, md.depends_on) limit 1;
    if v_dep is not null then
      raise exception 'dependency % is not enabled', v_dep using errcode = '23514';
    end if;
  else
    select md.module_key into v_dep from public.module_dependencies md
    join public.tenant_modules tm on tm.module_key = md.module_key and tm.tenant_id = p_tenant and tm.enabled
    where md.depends_on = p_module limit 1;
    if v_dep is not null then
      raise exception 'module % depends on this one', v_dep using errcode = '23514';
    end if;
  end if;
  insert into public.tenant_modules (tenant_id, module_key, enabled, changed_by)
  values (p_tenant, p_module, p_enabled, app.uid())
  on conflict (tenant_id, module_key) do update
    set enabled = excluded.enabled, changed_at = now(), changed_by = excluded.changed_by;
  if p_enabled and not app.module_enabled(p_tenant, p_module) then
    raise exception 'module is not released and entitled for this tenant' using errcode = '23514';
  end if;
end $$;

-- ───────────────────────── trilha de auditoria das tabelas de controle ─────────────────────────

do $$
declare t text;
begin
  foreach t in array array['tenants', 'legal_entities', 'units', 'tenant_limits', 'limit_changes',
                           'memberships', 'roles',
                           'role_permissions', 'role_assignments', 'platform_staff', 'modules', 'module_dependencies', 'module_allowlist',
                           'tenant_entitlements', 'tenant_modules'] loop
    execute format('create trigger zz_audit after insert or update or delete on public.%I
                    for each row execute function app.audit_row(''values'')', t);
  end loop;
end $$;

-- o retrato das pendências tem valores e referências: a auditoria não o duplica
create trigger zz_audit after insert on public.unit_closures
  for each row execute function app.audit_row('keys');
-- identificadores de pessoas e CNPJ: a auditoria guarda quais colunas mudaram
create trigger zz_audit after insert or update or delete on public.operation_blocks
  for each row execute function app.audit_row('keys');
create trigger zz_audit after insert on public.closed_unit_blocks
  for each row execute function app.audit_row('keys');

-- ───────────────────────── RLS e privilégios ─────────────────────────

do $$
declare t text;
begin
  foreach t in array array['tenants', 'legal_entities', 'units', 'tenant_limits', 'limit_changes',
    'unit_closures', 'operation_blocks', 'closed_unit_blocks', 'quota_events', 'memberships',
    'permissions', 'roles', 'role_permissions',
    'role_assignments', 'platform_staff', 'audit_events', 'outbox_events', 'inbox_events', 'idempotency_keys',
    'modules', 'module_dependencies', 'module_allowlist', 'tenant_entitlements', 'tenant_modules'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated, bortys_worker', t);
  end loop;
end $$;

-- Conjuntos calculados uma única vez por consulta. As políticas comparam com eles, em vez de chamar
-- uma função por linha: sem isso, qualquer pessoa logada faria o banco avaliar as linhas de todas as
-- empresas. Cada conjunto é derivado das próprias funções de autorização, para não divergir delas.
create function app.my_tenants() returns uuid[]
language sql stable security definer set search_path = '' as
$$
  select coalesce(array_agg(m.tenant_id), '{}') from public.memberships m
  where m.user_id = app.uid() and app.member_active(m.tenant_id)
$$;

-- empresas em que a permissão vale na conta inteira
create function app.perm_tenants(p_code text) returns uuid[]
language sql stable security definer set search_path = '' as
$$ select coalesce(array_agg(t), '{}') from unnest(app.my_tenants()) t where app.has_perm(t, p_code) $$;

-- empresas em que a permissão vale em qualquer unidade
create function app.perm_any_tenants(p_code text) returns uuid[]
language sql stable security definer set search_path = '' as
$$ select coalesce(array_agg(t), '{}') from unnest(app.my_tenants()) t where app.has_perm_any(t, p_code) $$;

-- unidades em que a permissão vale por atribuição na própria unidade
create function app.perm_units(p_code text) returns table (tenant_id uuid, unit_id uuid)
language sql stable security definer set search_path = '' as
$$
  select distinct m.tenant_id, a.unit_id from public.memberships m
  join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
  where m.user_id = app.uid() and a.unit_id is not null and app.has_perm(m.tenant_id, p_code, a.unit_id)
$$;

-- empresas legais alcançadas por atribuição em alguma de suas unidades
create function app.perm_entities(p_code text) returns table (tenant_id uuid, legal_entity_id uuid)
language sql stable security definer set search_path = '' as
$$
  select distinct m.tenant_id, u.legal_entity_id from public.memberships m
  join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
  join public.units u on u.tenant_id = a.tenant_id and u.id = a.unit_id
  where m.user_id = app.uid() and app.has_perm_entity(m.tenant_id, p_code, u.legal_entity_id)
$$;

create function app.owner_tenants() returns uuid[]
language sql stable security definer set search_path = '' as
$$ select coalesce(array_agg(t), '{}') from unnest(app.my_tenants()) t where app.is_owner(t) $$;

create function app.module_tenants(p_module text) returns uuid[]
language sql stable security definer set search_path = '' as
$$ select coalesce(array_agg(t), '{}') from unnest(app.my_tenants()) t where app.module_enabled(t, p_module) $$;

create function app.module_visible(p_module text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select app.is_platform(array['owner', 'operator', 'support']) or app.uid() is not null and exists (
    select 1 from public.modules m where m.key = p_module and m.lifecycle = 'released' and (
      m.rollout = 'general' or (m.rollout = 'allowlist' and exists (
        select 1 from public.module_allowlist al
        where al.module_key = m.key and al.tenant_id = any (app.my_tenants())))))
$$;

-- Quem está suspenso na empresa deixa de enxergá-la; empresa suspensa continua visível ao membro.
create policy tenants_read on public.tenants for select to authenticated using (id = any ((select app.my_tenants())::uuid[]));
create policy units_read on public.units for select to authenticated using (tenant_id = any ((select app.my_tenants())::uuid[]));
create policy legal_entities_read on public.legal_entities for select to authenticated
  using (tenant_id = any ((select app.my_tenants())::uuid[]));
-- quem administra unidades ou acessos enxerga o contratado
create policy tenant_limits_read on public.tenant_limits for select to authenticated
  using (tenant_id = any ((select app.perm_tenants('units.manage'))::uuid[])
    or tenant_id = any ((select app.perm_tenants('access.manage'))::uuid[]));
create policy quota_events_read on public.quota_events for select to authenticated
  using (tenant_id = any ((select app.owner_tenants())::uuid[]));
create policy limit_changes_read on public.limit_changes for select to authenticated
  using (tenant_id = any ((select app.perm_tenants('units.manage'))::uuid[])
    or tenant_id = any ((select app.perm_tenants('access.manage'))::uuid[]));
-- o registro traz valores: exige também ver o financeiro
create policy unit_closures_read on public.unit_closures for select to authenticated
  using ((tenant_id = any ((select app.my_tenants())::uuid[]) and (tenant_id = any ((select app.perm_tenants('units.manage'))::uuid[])
    or (tenant_id, unit_id) in (select p.tenant_id, p.unit_id from app.perm_units('units.manage') p)))
    and (tenant_id = any ((select app.my_tenants())::uuid[]) and (tenant_id = any ((select app.perm_tenants('finance.read'))::uuid[])
    or (tenant_id, unit_id) in (select p.tenant_id, p.unit_id from app.perm_units('finance.read') p))));
create policy memberships_read on public.memberships for select to authenticated
  using (user_id = (select app.uid()) or tenant_id = any ((select app.perm_tenants('access.manage'))::uuid[]));
create policy permissions_read on public.permissions for select to authenticated
  using ((select app.uid()) is not null);
create policy roles_read on public.roles for select to authenticated using (tenant_id = any ((select app.my_tenants())::uuid[]));
create policy role_permissions_read on public.role_permissions for select to authenticated
  using (tenant_id = any ((select app.my_tenants())::uuid[]));
create policy role_assignments_read on public.role_assignments for select to authenticated
  using (tenant_id = any ((select app.perm_tenants('access.manage'))::uuid[]) or (tenant_id = any ((select app.my_tenants())::uuid[])
    and (tenant_id, membership_id) in (select m.tenant_id, m.id from public.memberships m
                                       where m.user_id = (select app.uid()))));
create policy audit_read on public.audit_events for select to authenticated
  using (tenant_id = any ((select app.perm_tenants('audit.read'))::uuid[]));
create policy modules_read on public.modules for select to authenticated using (app.module_visible(key));
create policy module_dependencies_read on public.module_dependencies for select to authenticated
  using (app.module_visible(module_key) and app.module_visible(depends_on));
create policy tenant_entitlements_read on public.tenant_entitlements for select to authenticated
  using (tenant_id = any ((select app.my_tenants())::uuid[]));
create policy tenant_modules_read on public.tenant_modules for select to authenticated
  using (tenant_id = any ((select app.my_tenants())::uuid[]));

grant select on public.tenants, public.legal_entities, public.tenant_limits, public.limit_changes,
  public.unit_closures, public.quota_events, public.units, public.memberships, public.permissions, public.roles,
  public.role_permissions, public.role_assignments, public.audit_events, public.modules,
  public.module_dependencies, public.tenant_entitlements, public.tenant_modules to authenticated;

revoke execute on all functions in schema app from public;
revoke execute on all functions in schema public from public, anon, authenticated;

-- usadas por políticas e gatilhos executados com o papel do cliente
grant execute on function app.claims(), app.uid(), app.member_active(uuid), app.has_perm(uuid, text, uuid),
  app.has_perm_any(uuid, text), app.has_perm_entity(uuid, text, uuid),
  app.is_owner(uuid), app.module_visible(text), app.module_enabled(uuid, text),
  app.my_tenants(), app.perm_tenants(text), app.perm_any_tenants(text), app.perm_units(text),
  app.perm_entities(text), app.owner_tenants(), app.module_tenants(text)
  to authenticated;

grant execute on function
  public.platform_provision_tenant(text, text, uuid, int, int, int, text, text),
  public.platform_schedule_reduction(uuid, int, int, int, timestamptz, text),
  public.platform_apply_reduction(uuid), public.platform_cancel_reduction(uuid, text),
  public.account_capacity(uuid), public.start_unit_closing(uuid, uuid), public.reopen_unit(uuid, uuid), public.reopen_unit_for_closing(uuid, uuid),
  public.platform_extend_unit_closing(uuid, uuid, timestamptz, text),
  public.platform_release_unit_slot(uuid, uuid, text), public.regularize_self_employed(uuid, uuid, text),
  public.platform_release_unit_operation(uuid, uuid, text),
  public.platform_revoke_unit_operation_release(uuid, uuid, text),
  public.platform_release_operation_block(uuid, uuid, text),
  public.platform_revoke_operation_block_release(uuid, uuid, text),
  public.platform_operation_blocks(uuid),
  public.platform_set_entity_kind(uuid, uuid, text, text, text, boolean),
  public.platform_correct_unit_tax_id(uuid, uuid, text, text, boolean),
  public.platform_correct_tax_root(uuid, uuid, text, jsonb, text, boolean),
  public.platform_set_limits(uuid, int, int, int, text), public.platform_usage(uuid, timestamptz, timestamptz),
  public.create_legal_entity(uuid, text, text), public.update_legal_entity(uuid, uuid, text, text, boolean),
  public.set_unit_tax_id(uuid, uuid, text),
  public.platform_shared_tax_roots(), public.platform_set_tenant_status(uuid, text, text),
  public.platform_set_module_lifecycle(text, text, text), public.platform_set_module_rollout(text, text, boolean, text),
  public.platform_allow_module(uuid, text, boolean), public.platform_set_entitlement(uuid, text, timestamptz),
  public.platform_replay_event(uuid, text), public.create_unit(uuid, text, uuid, text), public.invite_member(uuid, uuid),
  public.accept_invitation(uuid), public.set_membership_status(uuid, uuid, text),
  public.save_role(uuid, text, text, text[]), public.assign_role(uuid, uuid, uuid, uuid),
  public.unassign_role(uuid, uuid), public.set_tenant_module(uuid, text, boolean)
  to authenticated;

grant execute on function public.worker_claim_events(int, int), public.worker_consume_once(text, uuid),
  public.worker_complete_event(uuid, uuid), public.worker_fail_event(uuid, uuid, text) to bortys_worker;

-- Cada chave estrangeira tem índice que começa pelas colunas dela: sem ele, apagar ou alterar a
-- linha referenciada e cruzar as duas tabelas varre a tabela inteira.
create index inbox_events_event_fk_idx on public.inbox_events (event_id);
create index module_allowlist_tenant_fk_idx on public.module_allowlist (tenant_id);
create index module_dependencies_depends_on_fk_idx on public.module_dependencies (depends_on);
create index operation_blocks_legal_entity_fk_idx on public.operation_blocks (tenant_id, legal_entity_id);
create index operation_blocks_unit_fk_idx on public.operation_blocks (tenant_id, unit_id);
create index role_assignments_role_fk_idx on public.role_assignments (tenant_id, role_id);
create index role_assignments_unit_fk_idx on public.role_assignments (tenant_id, unit_id);
create index role_permissions_permission_code_fk_idx on public.role_permissions (permission_code);
create index tenant_entitlements_module_key_fk_idx on public.tenant_entitlements (module_key);
create index tenant_modules_module_key_fk_idx on public.tenant_modules (module_key);
create index unit_closures_unit_fk_idx on public.unit_closures (tenant_id, unit_id);
