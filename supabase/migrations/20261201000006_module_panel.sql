-- Onda 2, etapa 6: painel da empresa e painel da Bortys para ativar módulos (Blueprint §44).
--
-- risco: remove e recria quatro funções da plataforma (ciclo, exposição, piloto e direito de módulo)
-- para exigirem motivo e o estado que a pessoa viu. Nenhum dado é apagado ou alterado. Para desfazer,
-- recriar as assinaturas anteriores, que estão na migração 20261201000001.

drop function public.platform_set_module_lifecycle(text, text, text);
drop function public.platform_set_module_rollout(text, text, boolean, text);
drop function public.platform_allow_module(uuid, text, boolean);
drop function public.platform_set_entitlement(uuid, text, timestamptz);

-- ───────────────────────── uma só regra de "o módulo está valendo" ─────────────────────────

-- A Bortys oferece o módulo a esta empresa (a suspensão é tratada à parte).
create function app.module_offered(p_tenant uuid, p_module text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select exists (
    select 1 from public.modules m where m.key = p_module and m.lifecycle = 'released' and (
      m.rollout = 'general' or (m.rollout = 'allowlist' and exists (
        select 1 from public.module_allowlist al where al.module_key = m.key and al.tenant_id = p_tenant))))
$$;

-- A regra em si, sem decidir quem pode perguntar: o módulo e tudo de que ele depende estão ofertados,
-- sem suspensão, com direito vigente e ligados pela empresa.
create function app.module_effective(p_tenant uuid, p_module text) returns boolean
language sql stable security definer set search_path = '' as
$$
  with recursive need(k) as (
    select p_module
    union
    select md.depends_on from public.module_dependencies md join need on md.module_key = need.k)
  select not exists (
    select 1 from need
    where not exists (
      select 1 from public.modules m
      join public.tenant_modules tm on tm.module_key = m.key and tm.tenant_id = p_tenant and tm.enabled
      join public.tenant_entitlements e on e.module_key = m.key and e.tenant_id = p_tenant
        and e.valid_from <= now() and (e.valid_until is null or e.valid_until > now())
      where m.key = need.k and not m.suspended and app.module_offered(p_tenant, m.key)))
$$;

-- o estado de módulos de uma empresa só é informado a quem pertence a ela ou à plataforma
create or replace function app.module_enabled(p_tenant uuid, p_module text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select (app.member_active(p_tenant)
          or (app.is_platform(array['owner', 'operator']) and coalesce(app.claims() ->> 'aal', '') = 'aal2')
          or app.is_db_admin())
    and app.module_effective(p_tenant, p_module)
$$;

-- a equipe da Bortys só enxerga o catálogo inteiro depois do segundo fator
create or replace function app.module_visible(p_module text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select (app.is_platform(array['owner', 'operator', 'support']) and coalesce(app.claims() ->> 'aal', '') = 'aal2')
    or app.uid() is not null and exists (
    select 1 from public.modules m where m.key = p_module and m.lifecycle = 'released' and (
      m.rollout = 'general' or (m.rollout = 'allowlist' and exists (
        select 1 from public.module_allowlist al
        where al.module_key = m.key and al.tenant_id = any (app.my_tenants())))))
$$;

-- ───────────────────────── ligar e desligar ─────────────────────────

-- Grava a escolha respeitando as dependências. Quem chama já conferiu a autoridade e travou a empresa.
create function app.write_tenant_module(p_tenant uuid, p_module text, p_enabled boolean) returns void
language plpgsql set search_path = '' as
$$
declare v_dep text;
begin
  if p_enabled is null then raise exception 'choose enabled or disabled' using errcode = '22023'; end if;
  perform 1 from public.modules where key = p_module for share;
  if p_enabled then
    select md.depends_on into v_dep from public.module_dependencies md
    where md.module_key = p_module and not app.module_effective(p_tenant, md.depends_on) limit 1;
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
  if p_enabled and not app.module_effective(p_tenant, p_module) then
    raise exception 'module is not released and entitled for this tenant' using errcode = '23514';
  end if;
end $$;

-- Painel da empresa: só quem administra os módulos dela. Um módulo que a Bortys não oferece à empresa
-- responde como um que não existe.
create or replace function public.set_tenant_module(p_tenant uuid, p_module text, p_enabled boolean) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_tenant(p_tenant);
  if not app.has_perm(p_tenant, 'modules.manage') then
    raise exception 'permission modules.manage required' using errcode = '42501';
  end if;
  if not app.module_offered(p_tenant, p_module)
     and not exists (select 1 from public.tenant_modules tm
                     where tm.tenant_id = p_tenant and tm.module_key = p_module and tm.enabled) then
    raise exception 'unknown module' using errcode = '22023';
  end if;
  perform app.write_tenant_module(p_tenant, p_module, p_enabled);
end $$;

-- Painel da Bortys: agir pela empresa exige papel, segundo fator e motivo.
create function public.platform_set_tenant_module(p_tenant uuid, p_module text, p_enabled boolean, p_reason text)
returns void language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  if not exists (select 1 from public.tenants where id = p_tenant)
     or not exists (select 1 from public.modules where key = p_module) then
    raise exception 'unknown tenant or module' using errcode = '22023';
  end if;
  perform app.write_tenant_module(p_tenant, p_module, p_enabled);
  perform app.audit(p_tenant, 'platform_module', 'tenant_modules', p_module, null,
    jsonb_build_object('enabled', p_enabled), p_reason);
end $$;

-- ───────────────────────── catálogo e liberação ─────────────────────────

-- `p_expected`: o estado que a pessoa estava vendo. Se mudou, nada é feito: um formulário antigo não
-- pode retroceder um módulo nem reabrir o que outra pessoa fechou.
create function public.platform_set_module_lifecycle(p_module text, p_to text, p_reason text,
                                                     p_expected text default null) returns void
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
  if p_expected is not null and p_expected <> v_from then
    raise exception 'the module changed: read it again' using errcode = '55000';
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

create function public.platform_set_module_rollout(p_module text, p_rollout text, p_reason text,
                                                   p_expected text default null) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_from text;
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  select rollout into v_from from public.modules where key = p_module for update;
  if not found or p_rollout is null then raise exception 'unknown module' using errcode = '22023'; end if;
  if p_expected is not null and p_expected <> v_from then
    raise exception 'the module changed: read it again' using errcode = '55000';
  end if;
  update public.modules set rollout = p_rollout where key = p_module;
  perform app.audit(null, 'rollout', 'modules', p_module,
    jsonb_build_object('rollout', v_from), jsonb_build_object('rollout', p_rollout), p_reason);
end $$;

-- Interruptor de emergência: só mexe na suspensão, para não depender do que a tela mostrava.
create function public.platform_suspend_module(p_module text, p_suspended boolean, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  update public.modules set suspended = p_suspended where key = p_module;
  if not found then raise exception 'unknown module' using errcode = '22023'; end if;
  perform app.audit(null, case when p_suspended then 'suspend' else 'resume' end, 'modules', p_module, null,
    jsonb_build_object('suspended', p_suspended), p_reason);
end $$;

create function public.platform_allow_module(p_tenant uuid, p_module text, p_allowed boolean, p_reason text)
returns void language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  if p_allowed is null then raise exception 'choose allowed or not' using errcode = '22023'; end if;
  if p_allowed then
    insert into public.module_allowlist (module_key, tenant_id) values (p_module, p_tenant) on conflict do nothing;
  else
    delete from public.module_allowlist where module_key = p_module and tenant_id = p_tenant;
  end if;
  perform app.audit(p_tenant, 'pilot', 'module_allowlist', p_module, null,
    jsonb_build_object('allowed', p_allowed), p_reason);
end $$;

-- p_valid_until no passado encerra o direito; nulo = sem término definido
create function public.platform_set_entitlement(p_tenant uuid, p_module text, p_valid_until timestamptz,
                                                p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  insert into public.tenant_entitlements as e (tenant_id, module_key, valid_from, valid_until)
  values (p_tenant, p_module, least(now(), coalesce(p_valid_until, now())), p_valid_until)
  on conflict (tenant_id, module_key) do update set valid_until = excluded.valid_until;
  perform app.audit(p_tenant, 'entitlement', 'tenant_entitlements', p_module, null,
    jsonb_build_object('valid_until', p_valid_until), p_reason);
end $$;

-- ───────────────────────── leitura para os dois painéis ─────────────────────────

-- A situação de cada módulo numa empresa, decidida aqui para as telas não refazerem a regra.
-- Ordem: não oferecido, suspenso, sem direito, desligado, parado por dependência, ativo.
-- A empresa vê o que lhe é oferecido (ou que ainda está ligado); a equipe da Bortys vê o catálogo.
-- Quem chama já conferiu a autoridade.
create function app.module_report(p_tenant uuid, p_staff boolean)
returns table (module_key text, name text, state text, enabled boolean, entitled boolean,
               entitled_until timestamptz, rollout text, allowlisted boolean,
               waiting_on text[], required_by text[])
language sql stable set search_path = '' as
$$
  with listed as (
    select m.key, m.name, m.suspended, m.rollout,
      app.module_offered(p_tenant, m.key) as offered,
      coalesce(tm.enabled, false) as enabled,
      coalesce(e.valid_from <= now() and (e.valid_until is null or e.valid_until > now()), false) as entitled,
      e.valid_until,
      app.module_effective(p_tenant, m.key) as effective
    from public.modules m
    left join public.tenant_modules tm on tm.tenant_id = p_tenant and tm.module_key = m.key
    left join public.tenant_entitlements e on e.tenant_id = p_tenant and e.module_key = m.key
    where p_staff or app.module_offered(p_tenant, m.key) or coalesce(tm.enabled, false))
  select l.key, l.name,
    case when not l.offered then 'unavailable'
         when l.suspended then 'suspended'
         when not l.entitled then 'not_entitled'
         when not l.enabled then 'disabled'
         when not l.effective then 'blocked'
         else 'active' end,
    l.enabled, l.entitled, l.valid_until,
    case when p_staff then l.rollout end,
    case when p_staff then exists (select 1 from public.module_allowlist al
                                   where al.tenant_id = p_tenant and al.module_key = l.key) end,
    -- só nomes de módulos que a própria resposta lista
    array(select d.name from public.module_dependencies md join listed d on d.key = md.depends_on
          where md.module_key = l.key and not d.effective order by d.name),
    array(select d.name from public.module_dependencies md join listed d on d.key = md.module_key
          where md.depends_on = l.key and d.enabled order by d.name)
  from listed l order by l.name, l.key
$$;

-- Painel da empresa: quem administra os módulos dela.
create function public.tenant_module_status(p_tenant uuid)
returns table (module_key text, name text, state text, enabled boolean, entitled boolean,
               entitled_until timestamptz, rollout text, allowlisted boolean,
               waiting_on text[], required_by text[])
language plpgsql stable security definer set search_path = '' as
$$
#variable_conflict use_column
begin
  if not app.has_perm(p_tenant, 'modules.manage') then
    raise exception 'permission modules.manage required' using errcode = '42501';
  end if;
  return query select * from app.module_report(p_tenant, false);
end $$;

-- Painel da Bortys: o catálogo inteiro visto de uma empresa. Domínio separado do painel da empresa.
create function public.platform_tenant_modules(p_tenant uuid)
returns table (module_key text, name text, state text, enabled boolean, entitled boolean,
               entitled_until timestamptz, rollout text, allowlisted boolean,
               waiting_on text[], required_by text[])
language plpgsql stable security definer set search_path = '' as
$$
#variable_conflict use_column
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  if not exists (select 1 from public.tenants t where t.id = p_tenant) then
    raise exception 'unknown tenant' using errcode = '22023';
  end if;
  return query select * from app.module_report(p_tenant, true);
end $$;

create function public.platform_modules()
returns table (module_key text, name text, lifecycle text, rollout text, suspended boolean,
               depends_on text[], tenants_enabled bigint)
language plpgsql stable security definer set search_path = '' as
$$
#variable_conflict use_column
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  return query
  select m.key, m.name, m.lifecycle, m.rollout, m.suspended,
    array(select d.name from public.module_dependencies md join public.modules d on d.key = md.depends_on
          where md.module_key = m.key order by d.name),
    (select count(*) from public.tenant_modules tm where tm.module_key = m.key and tm.enabled)
  from public.modules m order by m.name, m.key;
end $$;

-- Lista de contas para a equipe: só o necessário para escolher uma. Sem CNPJ e sem pessoas.
create function public.platform_tenants(p_search text default null, p_after text default null,
                                        p_limit int default 50, p_id uuid default null)
returns table (id uuid, name text, slug text, status text, members bigint, units bigint)
language plpgsql stable security definer set search_path = '' as
$$
#variable_conflict use_column
declare
  v_like text;
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  if length(p_search) > 200 or length(p_after) > 63 then
    raise exception 'search is too long' using errcode = '22023';
  end if;
  -- o texto procurado é texto: % e _ não viram curingas
  v_like := '%' || replace(replace(replace(coalesce(btrim(p_search), ''), '\', '\\'), '%', '\%'), '_', '\_') || '%';
  return query
  select t.id, t.name, t.slug, t.status,
    (select count(*) from public.memberships m where m.tenant_id = t.id and m.status <> 'revoked'),
    app.units_occupied(t.id)::bigint
  from public.tenants t
  where (t.name ilike v_like or t.slug ilike v_like) and (p_after is null or t.slug > p_after)
    and (p_id is null or t.id = p_id)
  order by t.slug
  limit least(greatest(coalesce(p_limit, 50), 1), 100);
end $$;

-- ───────────────────────── privilégios ─────────────────────────

revoke all on function app.module_offered(uuid, text), app.module_effective(uuid, text),
  app.write_tenant_module(uuid, text, boolean), app.module_report(uuid, boolean) from public;

revoke all on function
  public.platform_set_tenant_module(uuid, text, boolean, text),
  public.platform_set_module_lifecycle(text, text, text, text),
  public.platform_set_module_rollout(text, text, text, text),
  public.platform_suspend_module(text, boolean, text),
  public.platform_allow_module(uuid, text, boolean, text),
  public.platform_set_entitlement(uuid, text, timestamptz, text),
  public.tenant_module_status(uuid), public.platform_tenant_modules(uuid), public.platform_modules(),
  public.platform_tenants(text, text, int, uuid)
  from public, anon;
grant execute on function
  public.platform_set_tenant_module(uuid, text, boolean, text),
  public.platform_set_module_lifecycle(text, text, text, text),
  public.platform_set_module_rollout(text, text, text, text),
  public.platform_suspend_module(text, boolean, text),
  public.platform_allow_module(uuid, text, boolean, text),
  public.platform_set_entitlement(uuid, text, timestamptz, text),
  public.tenant_module_status(uuid), public.platform_tenant_modules(uuid), public.platform_modules(),
  public.platform_tenants(text, text, int, uuid)
  to authenticated;
