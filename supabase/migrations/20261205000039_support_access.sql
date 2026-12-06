-- Onda 4.1: acesso do suporte da Bortys com consentimento. A equipe de suporte não vê nada de uma empresa por conta própria:
-- a proprietária libera por prazo (1 a 72 horas), pode revogar quando quiser, e cada consulta fica registrada e visível a ela.
-- O alcance liberado é só o diagnóstico (módulos, contagens, fila de e-mail com falha): nunca nome, contato ou conteúdo de cliente.
-- risco: só tabelas e funções novas; fechadas ao aplicativo, acessadas por funções.

create table public.support_access (
  id           uuid primary key default gen_random_uuid(),
  tenant_id    uuid not null references public.tenants (id),
  status       text not null default 'requested' check (status in ('requested', 'granted', 'denied', 'revoked')),
  scope        text not null default 'diagnostic' check (scope = 'diagnostic'),
  reason       text not null check (length(btrim(reason)) >= 10 and length(reason) <= 2000),
  requested_by uuid,
  requested_at timestamptz,
  decided_by   uuid,
  decided_at   timestamptz,
  hours        int check (hours between 1 and 72),
  expires_at   timestamptz,
  created_at   timestamptz not null default now(),
  constraint support_access_shape check (
    (status = 'requested' and decided_at is null and expires_at is null and requested_by is not null)
    or (status = 'denied' and decided_at is not null and expires_at is null)
    or (status = 'granted' and decided_at is not null and hours is not null and expires_at = decided_at + make_interval(hours => hours))
    or (status = 'revoked' and decided_at is not null and hours is not null and expires_at >= decided_at
        and expires_at <= decided_at + make_interval(hours => hours)))
);
create unique index support_access_one_request_idx on public.support_access (tenant_id) where status = 'requested';
alter table public.support_access add constraint support_access_tenant_id_key unique (tenant_id, id);
create index support_access_tenant_idx on public.support_access (tenant_id, created_at desc);
alter table public.support_access enable row level security;
revoke all on public.support_access from public, anon, authenticated, bortys_worker;

create table public.support_access_log (
  id         bigint generated always as identity primary key,
  tenant_id  uuid not null references public.tenants (id),
  access_id  uuid not null,
  user_id    uuid not null,
  action     text not null check (action in ('diagnostic')),
  at         timestamptz not null default clock_timestamp(),
  foreign key (tenant_id, access_id) references public.support_access (tenant_id, id)
);
create index support_access_log_tenant_idx on public.support_access_log (tenant_id, at desc);
create index support_access_log_access_idx on public.support_access_log (tenant_id, access_id);
alter table public.support_access_log enable row level security;
revoke all on public.support_access_log from public, anon, authenticated, bortys_worker;
create trigger support_log_append_only before update or delete on public.support_access_log
  for each row execute function app.forbid_change();

-- Concessão vigente: concedida, não revogada e dentro do prazo.
create function app.support_grant(p_tenant uuid) returns uuid
language sql stable security definer set search_path = '' as
$$
  select a.id from public.support_access a
  where a.tenant_id = p_tenant and a.status = 'granted' and a.expires_at > now()
  order by a.expires_at desc limit 1
$$;
revoke all on function app.support_grant(uuid) from public, anon, authenticated;

-- ───────────── a Bortys ─────────────
create function public.platform_request_support_access(p_tenant uuid, p_reason text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid;
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  if not exists (select 1 from public.tenants t where t.id = p_tenant) then
    raise exception 'unknown tenant' using errcode = '22023';
  end if;
  if app.support_grant(p_tenant) is not null then
    raise exception 'already granted' using errcode = '22023';
  end if;
  insert into public.support_access (tenant_id, requested_by, requested_at, reason)
  values (p_tenant, app.uid(), now(), btrim(p_reason))
  returning id into v_id;   -- um pedido aberto por empresa (índice único)
  perform app.audit(p_tenant, 'support_access_requested', 'support_access', v_id::text, null, null, 'pedido de acesso do suporte');
  return v_id;
end $$;

-- Diagnóstico sem dado de cliente: só com concessão vigente, e cada consulta é registrada.
create function public.platform_support_diagnostic(p_tenant uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  v_grant uuid;
  v jsonb;
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  v_grant := app.support_grant(p_tenant);
  if v_grant is null then
    raise exception 'no consent' using errcode = '42501';
  end if;
  insert into public.support_access_log (tenant_id, access_id, user_id, action) values (p_tenant, v_grant, app.uid(), 'diagnostic');
  select jsonb_build_object(
    'modules', coalesce((select jsonb_agg(jsonb_build_object('key', m.module_key, 'enabled', m.enabled) order by m.module_key)
                         from public.tenant_modules m where m.tenant_id = p_tenant), '[]'::jsonb),
    'members', (select count(*) from public.memberships m where m.tenant_id = p_tenant),
    'units', (select count(*) from public.units u where u.tenant_id = p_tenant),
    'customers', (select count(*) from public.customers c where c.tenant_id = p_tenant),
    'emails_failed', (select count(*) from public.email_queue q where q.tenant_id = p_tenant and q.status = 'failed'),
    'emails_pending', (select count(*) from public.email_queue q where q.tenant_id = p_tenant and q.status = 'pending'))
  into v;
  return v;
end $$;

-- ───────────── a empresa ─────────────
create function public.grant_support_access(p_tenant uuid, p_hours int, p_reason text default null,
                                            p_request uuid default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_id uuid;
  v_reason text;
begin
  if not app.is_owner(p_tenant) then
    raise exception 'owner only' using errcode = '42501';
  end if;
  if p_hours is null or p_hours < 1 or p_hours > 72 then
    raise exception 'invalid period' using errcode = '22023';
  end if;
  perform 1 from public.tenants t where t.id = p_tenant for update;   -- serializa decisões da mesma empresa
  if app.support_grant(p_tenant) is not null then
    raise exception 'already granted' using errcode = '22023';
  end if;
  if p_request is not null then
    update public.support_access a
       set status = 'granted', decided_by = app.uid(), decided_at = now(), hours = p_hours,
           expires_at = now() + make_interval(hours => p_hours)
     where a.id = p_request and a.tenant_id = p_tenant and a.status = 'requested'
    returning a.id into v_id;
    if v_id is null then
      raise exception 'unknown request' using errcode = '22023';
    end if;
  else
    v_reason := btrim(coalesce(p_reason, ''));
    if length(v_reason) < 10 or length(v_reason) > 500 then
      raise exception 'reason required' using errcode = '22023';
    end if;
    insert into public.support_access (tenant_id, status, reason, decided_by, decided_at, hours, expires_at)
    values (p_tenant, 'granted', v_reason, app.uid(), now(), p_hours, now() + make_interval(hours => p_hours))
    returning id into v_id;
  end if;
  perform app.audit(p_tenant, 'support_access_granted', 'support_access', v_id::text, null,
    jsonb_build_object('hours', p_hours), 'acesso do suporte liberado pela proprietária');
  return v_id;
end $$;

create function public.deny_support_request(p_tenant uuid, p_request uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if not app.is_owner(p_tenant) then
    raise exception 'owner only' using errcode = '42501';
  end if;
  update public.support_access set status = 'denied', decided_by = app.uid(), decided_at = now()
   where id = p_request and tenant_id = p_tenant and status = 'requested';
  if not found then
    raise exception 'unknown request' using errcode = '22023';
  end if;
  perform app.audit(p_tenant, 'support_access_denied', 'support_access', p_request::text, null, null, 'pedido do suporte recusado');
end $$;

-- Revogar vale na hora: o prazo passa a terminar agora.
create function public.revoke_support_access(p_tenant uuid, p_access uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if not app.is_owner(p_tenant) then
    raise exception 'owner only' using errcode = '42501';
  end if;
  update public.support_access
     set status = 'revoked', expires_at = now()
   where id = p_access and tenant_id = p_tenant and status = 'granted' and expires_at > now();
  if not found then
    raise exception 'unknown access' using errcode = '22023';
  end if;
  perform app.audit(p_tenant, 'support_access_revoked', 'support_access', p_access::text, null, null, 'acesso do suporte revogado');
end $$;

create function public.my_support_access(p_tenant uuid)
returns table (id uuid, status text, reason text, requested_at timestamptz, decided_at timestamptz, expires_at timestamptz,
               active boolean, uses bigint, last_use timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  if not app.is_owner(p_tenant) then
    raise exception 'owner only' using errcode = '42501';
  end if;
  return query
    select a.id, a.status, a.reason, a.requested_at, a.decided_at, a.expires_at,
           (a.status = 'granted' and a.expires_at > now()),
           (select count(*) from public.support_access_log l where l.access_id = a.id),
           (select max(l.at) from public.support_access_log l where l.access_id = a.id)
    from public.support_access a
    where a.tenant_id = p_tenant
    order by a.created_at desc
    limit 50;
end $$;

revoke all on function public.platform_request_support_access(uuid, text), public.platform_support_diagnostic(uuid),
  public.grant_support_access(uuid, int, text, uuid), public.deny_support_request(uuid, uuid),
  public.revoke_support_access(uuid, uuid), public.my_support_access(uuid) from public, anon;
grant execute on function public.platform_request_support_access(uuid, text), public.platform_support_diagnostic(uuid),
  public.grant_support_access(uuid, int, text, uuid), public.deny_support_request(uuid, uuid),
  public.revoke_support_access(uuid, uuid), public.my_support_access(uuid) to authenticated;
