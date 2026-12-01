-- Bortys: CNPJ compartilhado entre contas.
--
-- A posse de um CNPJ não é provada por cadastro. Um bloqueio não pode, sozinho e sem saída, impedir o
-- titular verdadeiro só porque outra conta usou o mesmo número:
-- - havendo outra conta com a mesma raiz, o proprietário da Bortys diz, também no bloqueio só da
--   unidade, se ele a alcança;
-- - quem chega depois é recusado com mensagem neutra, e o proprietário da Bortys pode poupar aquela
--   conta e aquela raiz (`platform_set_block_exception`), sem liberar o bloqueado.

-- chave estrangeira sem índice apontada pelo verificador do Supabase
create index state_transitions_permission_fk_idx on app.state_transitions (permission);

-- Decisões da Bortys sobre quem um bloqueio não alcança. Somente inclusão: vale a mais recente, e só
-- se for posterior ao bloqueio. Um bloqueio novo pede decisão nova.
create table public.block_exceptions (
  tenant_id       uuid not null references public.tenants (id),   -- conta bloqueada
  id              uuid not null default gen_random_uuid(),
  other_tenant_id uuid not null references public.tenants (id),   -- conta sobre a qual se decidiu
  tax_root        text not null check (tax_root ~ '^[0-9A-Z]{8}$'),
  exempt          boolean not null,                               -- verdadeiro: não é alcançada
  reason          text not null check (length(reason) <= 2000),
  decided_by      uuid not null,
  decided_at      timestamptz not null default clock_timestamp(),
  primary key (tenant_id, id),
  check (tenant_id <> other_tenant_id)
);
create index block_exceptions_lookup_idx
  on public.block_exceptions (tenant_id, other_tenant_id, tax_root, decided_at);
create index block_exceptions_other_tenant_fk_idx on public.block_exceptions (other_tenant_id);
create trigger append_only before update or delete on public.block_exceptions
  for each row execute function app.forbid_change();
create trigger no_truncate before truncate on public.block_exceptions
  for each statement execute function app.forbid_change();
-- sem política nem concessão: só as funções abaixo leem e gravam
alter table public.block_exceptions enable row level security;
revoke all on public.block_exceptions from public, anon, authenticated, bortys_worker;

-- Titularidade conhecida e disjunta: sem proprietário, ou com proprietário em comum, nada se poupa.
create function app.distinct_ownership(p_tenant uuid, p_other uuid, p_owners uuid[]) returns boolean
language sql stable security definer set search_path = '' as
$$
  select cardinality(app.account_owners(p_other)) > 0
     and not (app.account_owners(p_other) && (p_owners || app.account_owners(p_tenant)))
$$;

-- A conta `p_other` foi poupada do bloqueio de `p_tenant` decidido em `p_since`? A titularidade é
-- conferida de novo a cada uso: ganhar um proprietário em comum desfaz o efeito.
create function app.block_exempt(p_tenant uuid, p_other uuid, p_root text, p_since timestamptz,
                                 p_owners uuid[]) returns boolean
language sql stable security definer set search_path = '' as
$$
  select coalesce((select e.exempt from public.block_exceptions e
                   where e.tenant_id = p_tenant and e.other_tenant_id = p_other and e.tax_root = p_root
                     and e.decided_at > p_since
                   order by e.decided_at desc limit 1), false)
     and app.distinct_ownership(p_tenant, p_other, p_owners)
$$;

-- Recusa por bloqueio. Quem só coincide no CNPJ não é informado de que existe um bloqueio.
create function app.refuse_registration(p_related boolean) returns void
language plpgsql set search_path = '' as
$$
begin
  if p_related then
    raise exception 'blocked by Bortys: release required' using errcode = '55000';
  end if;
  raise exception 'tax id requires verification by Bortys' using errcode = '55000';
end $$;

-- Decisão tomada no próprio encerramento: poupa as contas que já têm a raiz e titulares distintos.
create function app.spare_shared_accounts(p_tenant uuid, p_unit uuid, p_root text, p_reason text)
returns void
language sql security definer set search_path = '' as
$$
  insert into public.block_exceptions (tenant_id, other_tenant_id, tax_root, exempt, reason, decided_by)
  select distinct p_tenant, g.tenant_id, p_root, true, p_reason, app.uid()
  from public.legal_entities g
  cross join app.last_unit_block(p_tenant, p_unit) d
  where g.tax_root = p_root and g.tenant_id <> p_tenant
    and app.distinct_ownership(p_tenant, g.tenant_id, d.owner_ids)
$$;

-- Adjudicação individual, depois do bloqueio: o titular verdadeiro é verificado fora do sistema e
-- poupado; o bloqueado continua bloqueado. `p_exempt` falso desfaz.
create function public.platform_set_block_exception(p_tenant uuid, p_other_tenant uuid, p_tax_root text,
  p_exempt boolean, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_owners uuid[]; v_found boolean; v_id uuid;
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  perform app.lock_blocks(true);
  if p_exempt is null or p_tenant is not distinct from p_other_tenant
     or not exists (select 1 from public.tenants where id = p_other_tenant) then
    raise exception 'invalid block exception' using errcode = '22023';
  end if;
  -- proprietários congelados em tudo o que, nesta conta, bloqueia esta raiz
  select count(*) > 0, coalesce(array_agg(o) filter (where o is not null), '{}') into v_found, v_owners
  from (
    select d.owner_ids from public.units u
    cross join lateral app.last_unit_block(u.tenant_id, u.id) d
    where u.tenant_id = p_tenant and u.operation_release is not null and left(u.tax_id, 8) = p_tax_root
    union all
    select b.owner_ids from public.operation_blocks b
    where b.tenant_id = p_tenant and p_tax_root = any (app.blocked_roots(b))
  ) x
  left join lateral unnest(x.owner_ids) o on true;
  if not v_found then
    raise exception 'no block of this account concerns this tax root' using errcode = '22023';
  end if;
  if p_exempt and not app.distinct_ownership(p_tenant, p_other_tenant, v_owners) then
    raise exception 'accounts share an owner or ownership is unknown' using errcode = '22023';
  end if;
  insert into public.block_exceptions (tenant_id, other_tenant_id, tax_root, exempt, reason, decided_by)
  values (p_tenant, p_other_tenant, p_tax_root, p_exempt, p_reason, app.uid())
  returning id into v_id;
  -- registro só da plataforma: nenhuma das duas contas fica sabendo da outra
  perform app.audit(null, 'set_block_exception', 'block_exceptions', v_id::text, null,
    jsonb_build_object('tenant_id', p_tenant, 'other_tenant_id', p_other_tenant, 'exempt', p_exempt),
    p_reason);
end $$;

create or replace function app.covering_blocks(p_tenant uuid, p_entity uuid, p_root text, p_new_owner uuid)
returns setof public.operation_blocks
language sql stable security definer set search_path = '' as
$$
  select b.* from public.operation_blocks b
  where (b.tenant_id = p_tenant and (b.scope = 'account' or b.legal_entity_id = p_entity))
     or (p_root is not null and p_root = any (app.blocked_roots(b))
         -- poupadas: só as contas que já tinham a raiz; um cadastro novo noutro lugar é alcançado
         and not exists (select 1 from unnest(b.excluded_tenants, b.excluded_roots) x(tenant, root)
                         where x.tenant = p_tenant and x.root = p_root)
         -- poupada depois, por decisão registrada da Bortys sobre esta conta e esta raiz
         and not app.block_exempt(b.tenant_id, p_tenant, p_root, b.created_at, b.owner_ids))
     or (p_new_owner is not null
         and (p_new_owner = any (b.owner_ids) or p_new_owner = any (app.account_owners(b.tenant_id)))
         and (b.scope = 'account' or p_root is null or cardinality(app.blocked_roots(b)) = 0))
$$;

create or replace function app.enforce_blocks(p_tenant uuid, p_entity uuid, p_root text, p_new_owner uuid,
                                   p_skip_own boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_related boolean;
begin
  perform app.lock_blocks(false);
  -- nulo: nada recusa. Verdadeiro: o bloqueio é da própria conta ou pessoa. Falso: só o CNPJ coincide.
  select bool_or((p_tenant is not null and b.tenant_id = p_tenant)
                 or b.owner_ids && app.account_owners(p_tenant)
                 or coalesce(p_new_owner = any (b.owner_ids || app.account_owners(b.tenant_id)), false))
  into v_related
  from app.covering_blocks(p_tenant, p_entity, p_root, p_new_owner) b
  where (b.released_at is null
         or not ((p_tenant is not null and b.tenant_id = p_tenant)
                 or (b.owner_ids && coalesce(app.account_owners(p_tenant), '{}'))
                 or (p_new_owner is not null and p_new_owner = any(b.owner_ids))))
    and not (p_skip_own and b.tenant_id = p_tenant);
  if v_related is not null then perform app.refuse_registration(v_related); end if;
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

create or replace function app.guard_unit_blocks() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_enters boolean; v_root text; v_released boolean := false; v_correction boolean;
  v_since timestamptz; v_related boolean;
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
  if not v_released then
    -- da própria pessoa: tem proprietário atual ou congelado em comum (a própria conta sempre tem)
    select bool_or(app.account_owners(new.tenant_id)
                   && (app.account_owners(u.tenant_id) || coalesce(d.owner_ids, '{}')))
    into v_related
    from public.units u
    left join lateral app.last_unit_block(u.tenant_id, u.id) d on true
    where u.tax_id = new.tax_id and u.operation_release is not null
      and (u.tenant_id, u.id) <> (new.tenant_id, new.id)
      and (v_since is null or d.decided_at > v_since)
      and not app.block_exempt(u.tenant_id, new.tenant_id, left(new.tax_id, 8), d.decided_at, d.owner_ids);
    if v_related is not null then perform app.refuse_registration(v_related); end if;
  end if;
  return new;
end $$;

create or replace function public.platform_close_unit(p_tenant uuid, p_unit uuid, p_reason text,
  p_scope text default 'unit', p_include_shared_roots boolean default null) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_state text; v_release text; v_root text; v_shared boolean;
begin
  perform app.require_platform(array['owner', 'operator']);
  if p_scope is null or p_scope not in ('unit', 'legal_entity', 'account') then
    raise exception 'unknown block scope' using errcode = '22023';
  end if;
  if p_scope <> 'unit' then perform app.require_platform(array['owner']); end if;
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  -- primeiro a conta (espera as gravações em curso), depois a fila geral dos bloqueios
  perform app.lock_account_writes(p_tenant, true);
  perform app.lock_blocks(true);
  select state, operation_release, left(tax_id, 8) into v_state, v_release, v_root
  from public.units where tenant_id = p_tenant and id = p_unit for update;
  if v_state is null then
    raise exception 'unknown unit' using errcode = '22023';
  end if;
  -- CNPJ usado também por outra conta, mesmo no bloqueio só da unidade: a posse não está provada,
  -- então o proprietário da Bortys diz se o bloqueio alcança as outras
  v_shared := exists (select 1 from public.legal_entities
                      where tax_root = v_root and tenant_id <> p_tenant);
  if v_shared then
    perform app.require_platform(array['owner']);
    if p_include_shared_roots is null then
      raise exception 'tax root is registered in another account: state whether the block reaches it'
        using errcode = '55000';
    end if;
  end if;

  if v_state = 'closed' then
    -- Bloqueio posterior não é um novo encerramento: não reabre, não cria ciclo,
    -- não altera retenção, ocupação ou pendências. A decisão exige o proprietário da plataforma.
    perform app.require_platform(array['owner']);
    if v_release = 'required' and p_scope = 'unit' then
      raise exception 'unit is already blocked' using errcode = '22023';
    end if;
    -- registra a decisão antes de mudar a unidade: só um bloqueio ainda pendente transmite os donos
    insert into public.closed_unit_blocks (tenant_id, unit_id, owner_ids, decided_by, reason)
    values (p_tenant, p_unit, app.account_owners(p_tenant) || coalesce(
              (select d.owner_ids from app.last_unit_block(p_tenant, p_unit) d where v_release is not null), '{}'),
            app.uid(), p_reason);
    if v_release is distinct from 'required' then
      perform app.grant_write('units', p_unit, 'operation_release');
      update public.units set operation_release = 'required'
      where tenant_id = p_tenant and id = p_unit;
      perform app.require_grant_used('units', p_unit, 'operation_release');
    end if;
    if p_scope <> 'unit' then
      if exists (select 1 from public.operation_blocks
                 where tenant_id = p_tenant and unit_id = p_unit
                   and scope = p_scope and released_at is null) then
        raise exception 'an active block with this scope already exists' using errcode = '22023';
      end if;
      perform app.block_operations(p_tenant, p_unit, p_scope, p_include_shared_roots, p_reason);
    end if;
    if v_shared and not p_include_shared_roots then
      perform app.spare_shared_accounts(p_tenant, p_unit, v_root, p_reason);
    end if;
    perform app.audit(p_tenant, 'block_closed_unit', 'units', p_unit::text,
      jsonb_build_object('state', 'closed', 'operation_release', v_release),
      jsonb_build_object('state', 'closed', 'operation_release', 'required', 'block_scope', p_scope),
      p_reason);
    return;
  end if;

  perform app.close_now(p_tenant, p_unit, p_scope, app.unit_pending_items(p_tenant, p_unit), p_reason);
  if p_scope <> 'unit' then
    perform app.block_operations(p_tenant, p_unit, p_scope, p_include_shared_roots, p_reason);
  end if;
  if v_shared and not p_include_shared_roots then
    perform app.spare_shared_accounts(p_tenant, p_unit, v_root, p_reason);
  end if;
  perform app.audit(p_tenant, 'force_close', 'units', p_unit::text, jsonb_build_object('state', v_state),
    jsonb_build_object('state', 'closed', 'block_scope', p_scope), p_reason);
end $$;

revoke execute on function app.distinct_ownership(uuid, uuid, uuid[]),
  app.block_exempt(uuid, uuid, text, timestamptz, uuid[]), app.refuse_registration(boolean),
  app.spare_shared_accounts(uuid, uuid, text, text),
  public.platform_set_block_exception(uuid, uuid, text, boolean, text)
  from public, anon, authenticated;
grant execute on function public.platform_set_block_exception(uuid, uuid, text, boolean, text)
  to authenticated;
