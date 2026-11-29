-- Bortys · modelo de referência da fundação (Onda 1).
-- Não é migração de produção: a Onda 2 converte este modelo em migrações do Supabase.
-- Modelo de ameaça: o cliente usa o papel `authenticated` por uma API que define
-- `request.jwt.claims`; ninguém de fora recebe conexão SQL direta nem `service_role`.

create schema if not exists extensions;
create extension if not exists btree_gist schema extensions;

do $$
declare r text;
begin
  foreach r in array array['anon', 'authenticated', 'bortys_worker'] loop
    if not exists (select 1 from pg_roles where rolname = r) then
      execute format('create role %I nologin', r);
    end if;
  end loop;
end $$;

-- Funções novas não ficam executáveis por qualquer papel.
alter default privileges revoke execute on functions from public;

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

create table public.units (
  tenant_id  uuid not null references public.tenants (id),
  id         uuid not null default gen_random_uuid(),
  name       text not null check (length(btrim(name)) between 1 and 200),
  active     boolean not null default true,
  created_at timestamptz not null default now(),
  primary key (tenant_id, id)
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
  ('conversations.read', 'Ver conversas'),
  ('conversations.write', 'Responder conversas'),
  ('integrations.read', 'Ver vínculos externos'),
  ('integrations.write', 'Gerir vínculos externos');

create table public.roles (
  tenant_id uuid not null references public.tenants (id),
  id        uuid not null default gen_random_uuid(),
  key       text not null check (key ~ '^[a-z][a-z0-9_]{0,62}$'),
  name      text not null,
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
$$ select nullif(app.claims() ->> 'sub', '')::uuid $$;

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

-- Permissão em qualquer unidade: só para cadastros compartilhados pela empresa.
create function app.has_perm_any(p_tenant uuid, p_code text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select app.member_active(p_tenant) and exists (
    select 1
    from public.memberships m
    join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id
    join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
    where m.tenant_id = p_tenant and m.user_id = app.uid()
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
  reason         text,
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
  if length(btrim(coalesce(p_reason, ''))) < 5 then
    raise exception 'reason required' using errcode = '22023';
  end if;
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
  for update;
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

create function public.platform_provision_tenant(p_name text, p_slug text, p_owner uuid) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_tenant uuid; v_member uuid; v_role uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  if p_owner is null then raise exception 'owner required' using errcode = '22023'; end if;
  insert into public.tenants (name, slug) values (p_name, p_slug) returning id into v_tenant;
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
  if length(btrim(coalesce(p_reason, ''))) < 5 then raise exception 'reason required' using errcode = '22023'; end if;
  update public.tenants set status = p_status where id = p_tenant;
  if not found then raise exception 'unknown tenant' using errcode = '22023'; end if;
  perform app.audit(p_tenant, 'status', 'tenants', p_tenant::text, null,
                    jsonb_build_object('status', p_status), p_reason);
end $$;

create function public.create_unit(p_tenant uuid, p_name text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid;
begin
  perform app.require_perm(p_tenant, 'units.manage');
  insert into public.units (tenant_id, name) values (p_tenant, p_name) returning id into v_id;
  return v_id;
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
  select (app.uid() is null or app.member_active(p_tenant) or app.is_platform(array['owner', 'operator']))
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
  if length(btrim(coalesce(p_reason, ''))) < 5 then raise exception 'reason required' using errcode = '22023'; end if;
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
  if length(btrim(coalesce(p_reason, ''))) < 5 then raise exception 'reason required' using errcode = '22023'; end if;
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
  foreach t in array array['tenants', 'units', 'memberships', 'roles', 'role_permissions', 'role_assignments',
                           'platform_staff', 'modules', 'module_dependencies', 'module_allowlist',
                           'tenant_entitlements', 'tenant_modules'] loop
    execute format('create trigger zz_audit after insert or update or delete on public.%I
                    for each row execute function app.audit_row(''values'')', t);
  end loop;
end $$;

-- ───────────────────────── RLS e privilégios ─────────────────────────

do $$
declare t text;
begin
  foreach t in array array['tenants', 'units', 'memberships', 'permissions', 'roles', 'role_permissions',
    'role_assignments', 'platform_staff', 'audit_events', 'outbox_events', 'inbox_events', 'idempotency_keys',
    'modules', 'module_dependencies', 'module_allowlist', 'tenant_entitlements', 'tenant_modules'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated, bortys_worker', t);
  end loop;
end $$;

create function app.belongs(p_tenant uuid) returns boolean
language sql stable security definer set search_path = '' as
$$ select exists (select 1 from public.memberships where tenant_id = p_tenant and user_id = app.uid() and status = 'active') $$;

create function app.module_visible(p_module text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select app.is_platform(array['owner', 'operator', 'support']) or exists (
    select 1 from public.modules m where m.key = p_module and m.lifecycle = 'released' and (
      m.rollout = 'general' or (m.rollout = 'allowlist' and exists (
        select 1 from public.module_allowlist al
        where al.module_key = m.key and app.member_active(al.tenant_id)))))
$$;

-- Quem está suspenso na empresa deixa de enxergá-la; empresa suspensa continua visível ao membro.
create policy tenants_read on public.tenants for select to authenticated using (app.belongs(id));
create policy units_read on public.units for select to authenticated using (app.member_active(tenant_id));
create policy memberships_read on public.memberships for select to authenticated
  using (user_id = app.uid() or app.has_perm(tenant_id, 'access.manage'));
create policy permissions_read on public.permissions for select to authenticated using (true);
create policy roles_read on public.roles for select to authenticated using (app.member_active(tenant_id));
create policy role_permissions_read on public.role_permissions for select to authenticated
  using (app.member_active(tenant_id));
create policy role_assignments_read on public.role_assignments for select to authenticated
  using (app.has_perm(tenant_id, 'access.manage') or (app.member_active(tenant_id) and exists (
    select 1 from public.memberships m
    where m.tenant_id = role_assignments.tenant_id and m.id = role_assignments.membership_id
      and m.user_id = app.uid())));
create policy audit_read on public.audit_events for select to authenticated
  using (tenant_id is not null and app.has_perm(tenant_id, 'audit.read'));
create policy modules_read on public.modules for select to authenticated using (app.module_visible(key));
create policy module_dependencies_read on public.module_dependencies for select to authenticated
  using (app.module_visible(module_key) and app.module_visible(depends_on));
create policy tenant_entitlements_read on public.tenant_entitlements for select to authenticated
  using (app.member_active(tenant_id));
create policy tenant_modules_read on public.tenant_modules for select to authenticated
  using (app.member_active(tenant_id));

grant select on public.tenants, public.units, public.memberships, public.permissions, public.roles,
  public.role_permissions, public.role_assignments, public.audit_events, public.modules,
  public.module_dependencies, public.tenant_entitlements, public.tenant_modules to authenticated;

revoke execute on all functions in schema app from public;
revoke execute on all functions in schema public from public, anon, authenticated;

-- usadas por políticas e gatilhos executados com o papel do cliente
grant execute on function app.claims(), app.uid(), app.member_active(uuid), app.has_perm(uuid, text, uuid),
  app.has_perm_any(uuid, text), app.belongs(uuid), app.module_visible(text), app.module_enabled(uuid, text)
  to authenticated;

grant execute on function
  public.platform_provision_tenant(text, text, uuid), public.platform_set_tenant_status(uuid, text, text),
  public.platform_set_module_lifecycle(text, text, text), public.platform_set_module_rollout(text, text, boolean, text),
  public.platform_allow_module(uuid, text, boolean), public.platform_set_entitlement(uuid, text, timestamptz),
  public.platform_replay_event(uuid, text), public.create_unit(uuid, text), public.invite_member(uuid, uuid),
  public.accept_invitation(uuid), public.set_membership_status(uuid, uuid, text),
  public.save_role(uuid, text, text, text[]), public.assign_role(uuid, uuid, uuid, uuid),
  public.unassign_role(uuid, uuid), public.set_tenant_module(uuid, text, boolean)
  to authenticated;

grant execute on function public.worker_claim_events(int, int), public.worker_consume_once(text, uuid),
  public.worker_complete_event(uuid, uuid), public.worker_fail_event(uuid, uuid, text) to bortys_worker;
