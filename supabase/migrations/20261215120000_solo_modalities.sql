-- Solo: modalidades comerciais (Individual, Essencial, Operacional) sobre o motor de direitos que já existe, e o motor de
-- medição de uso (Blueprint §29.4): franquia por ciclo, pacotes, créditos promocionais, excedente autorizado e ledger imutável.
--
-- Regras de arquitetura:
--  * nada novo substitui o que existe: o direito continua sendo `tenant_entitlements` (módulo + vigência), a ativação
--    continua sendo `tenant_modules`, os limites de usuários/unidades/empresas continuam sendo `tenant_limits` e são
--    alterados só por `platform_set_limits`, que já recusa redução que não cabe na ocupação;
--  * trocar de modalidade nunca apaga dado: o direito de um módulo que sai só ganha fim de vigência (o que já existe
--    volta a aparecer quando o módulo volta); o histórico de trocas é imutável;
--  * valores comerciais (limites, franquias, tamanhos de pacote) NÃO são presumidos: o catálogo nasce sem franquia e sem
--    limite, e quem define é a proprietária da plataforma, com motivo e auditoria;
--  * sem cobrança excedente automática: só existe excedente se a plataforma o autorizar por empresa e medidor, com teto;
--  * os medidores são consumidos só por funções internas (`app.reserve_usage` e companhia), nunca por chamada direta de
--    quem usa o produto.
--
-- risco: tabelas e funções novas, nenhuma tabela existente é alterada; nada muda para quem não tem modalidade atribuída.
-- Para desfazer: remover as funções `public.platform_*modality*`, `public.platform_*addon*`, `public.platform_grant_credits`,
-- `public.platform_set_meter_terms`, `public.platform_set_allowance`, `public.my_usage`, `public.platform_tenant_usage`,
-- as funções `app.*usage*` e `app.modality_*`, e as tabelas criadas aqui (ver supabase/rollbacks).

-- ───────────────────────── catálogo ─────────────────────────

create table public.modalities (
  key         text primary key check (key ~ '^[a-z][a-z_]{1,30}$'),
  line        text not null check (line ~ '^[a-z][a-z_]{1,30}$'),
  name        text not null check (length(btrim(name)) between 1 and 80),
  description text not null check (length(btrim(description)) between 1 and 400),
  sort_order  int not null,
  active      boolean not null default true,
  -- limites contratados da modalidade; nulo = a modalidade não mexe naquele limite
  max_units          int check (max_units between 1 and 100000),
  max_members        int check (max_members between 1 and 1000000),
  max_legal_entities int check (max_legal_entities between 1 and 100000),
  changed_at  timestamptz not null default now(),
  changed_by  uuid
);

create table public.modality_modules (
  modality_key text not null references public.modalities (key),
  module_key   text not null references public.modules (key),
  primary key (modality_key, module_key)
);

create table public.usage_meters (
  key         text primary key check (key ~ '^[a-z][a-z_]{1,40}$'),
  name        text not null check (length(btrim(name)) between 1 and 80),
  unit        text not null check (length(btrim(unit)) between 1 and 40),
  alert_pct   int not null default 80 check (alert_pct between 1 and 100)
);

-- franquia mensal incluída por modalidade e medidor (nenhum valor presumido)
create table public.modality_allowances (
  modality_key text not null references public.modalities (key),
  meter_key    text not null references public.usage_meters (key),
  included     int not null check (included between 0 and 100000000),
  changed_at   timestamptz not null default now(),
  changed_by   uuid,
  primary key (modality_key, meter_key)
);

create table public.addons (
  key         text primary key check (key ~ '^[a-z][a-z0-9_.]{1,40}$'),
  kind        text not null check (kind in ('module', 'pack')),
  name        text not null check (length(btrim(name)) between 1 and 80),
  module_key  text references public.modules (key),
  meter_key   text references public.usage_meters (key),
  quantity    int check (quantity between 1 and 100000000),
  active      boolean not null default true,
  check ((kind = 'module' and module_key is not null and meter_key is null and quantity is null)
      or (kind = 'pack' and module_key is null and meter_key is not null and quantity is not null))
);

-- ───────────────────────── a empresa ─────────────────────────

create table public.tenant_modality (
  tenant_id    uuid primary key references public.tenants (id),
  modality_key text not null references public.modalities (key),
  since        timestamptz not null default now(),
  changed_by   uuid
);

create table public.tenant_modality_history (
  id            uuid primary key default gen_random_uuid(),
  tenant_id     uuid not null references public.tenants (id),
  from_modality text references public.modalities (key),
  to_modality   text not null references public.modalities (key),
  reason        text not null check (length(btrim(reason)) between 5 and 2000),
  report        jsonb not null,
  changed_at    timestamptz not null default now(),
  changed_by    uuid
);
create index tenant_modality_history_tenant_idx on public.tenant_modality_history (tenant_id, changed_at);

create table public.tenant_addons (
  id          uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null references public.tenants (id),
  addon_key   text not null references public.addons (key),
  valid_from  timestamptz not null default now(),
  valid_until timestamptz,
  reason      text not null check (length(btrim(reason)) between 5 and 2000),
  revoked_at  timestamptz,
  created_by  uuid,
  check (valid_until is null or valid_until > valid_from)
);
create index tenant_addons_tenant_idx on public.tenant_addons (tenant_id, addon_key);

-- condições por empresa e medidor: excedente só com autorização explícita e teto; franquia própria opcional
create table public.tenant_meter_terms (
  tenant_id          uuid not null references public.tenants (id),
  meter_key          text not null references public.usage_meters (key),
  franchise_override int check (franchise_override between 0 and 100000000),
  overage_cap        int not null default 0 check (overage_cap between 0 and 100000000),
  reason             text not null check (length(btrim(reason)) between 5 and 2000),
  changed_at         timestamptz not null default now(),
  changed_by         uuid,
  primary key (tenant_id, meter_key)
);

-- ───────────────────────── ledger e reservas ─────────────────────────

create table public.usage_reservations (
  id              uuid primary key default gen_random_uuid(),
  tenant_id       uuid not null references public.tenants (id),
  meter_key       text not null references public.usage_meters (key),
  quantity        int not null check (quantity between 1 and 1000000),
  state           text not null default 'reserved' check (state in ('reserved', 'settled', 'released')),
  idempotency_key text not null check (length(idempotency_key) between 1 and 200),
  ref             text check (length(ref) <= 200),
  created_at      timestamptz not null default now(),
  resolved_at     timestamptz,
  unique (tenant_id, meter_key, idempotency_key),
  unique (id, tenant_id)
);

create table public.usage_ledger (
  id             uuid primary key default gen_random_uuid(),
  tenant_id      uuid not null references public.tenants (id),
  meter_key      text not null references public.usage_meters (key),
  kind           text not null check (kind in ('grant', 'adjust', 'reserve', 'release')),
  bucket         text not null check (bucket in ('franchise', 'promo', 'pack', 'overage')),
  grant_id       uuid not null,
  delta          int not null,
  cycle_start    date,
  expires_at     timestamptz,
  reservation_id uuid,
  ref            text check (length(ref) <= 200),
  reason         text check (length(reason) <= 2000),
  created_at     timestamptz not null default now(),
  created_by     uuid,
  foreign key (reservation_id, tenant_id) references public.usage_reservations (id, tenant_id),
  check ((kind = 'grant' and delta > 0 and grant_id = id)
      or (kind <> 'grant' and grant_id <> id)),
  check (kind not in ('reserve', 'release') or reservation_id is not null),
  check (kind <> 'reserve' or delta < 0),
  check (kind <> 'release' or delta > 0)
);
create index usage_ledger_balance_idx on public.usage_ledger (tenant_id, meter_key, grant_id);
-- um ciclo tem uma só concessão de franquia e uma só de excedente por empresa e medidor
create unique index usage_ledger_cycle_grant_uk on public.usage_ledger (tenant_id, meter_key, bucket, cycle_start)
  where kind = 'grant' and bucket in ('franchise', 'overage');
-- concessão avulsa (pacote, promoção) é idempotente pela referência informada
create unique index usage_ledger_ref_grant_uk on public.usage_ledger (tenant_id, meter_key, bucket, ref)
  where kind = 'grant' and bucket in ('pack', 'promo') and ref is not null;

-- toda chave estrangeira tem índice que a cobre
create index modality_modules_module_idx on public.modality_modules (module_key);
create index modality_allowances_meter_idx on public.modality_allowances (meter_key);
create index addons_module_idx on public.addons (module_key);
create index addons_meter_idx on public.addons (meter_key);
create index tenant_modality_modality_idx on public.tenant_modality (modality_key);
create index tenant_modality_history_from_idx on public.tenant_modality_history (from_modality);
create index tenant_modality_history_to_idx on public.tenant_modality_history (to_modality);
create index tenant_addons_addon_idx on public.tenant_addons (addon_key);
create index tenant_meter_terms_meter_idx on public.tenant_meter_terms (meter_key);
create index usage_reservations_meter_idx on public.usage_reservations (meter_key);
create index usage_ledger_meter_idx on public.usage_ledger (meter_key);
create index usage_ledger_reservation_idx on public.usage_ledger (reservation_id, tenant_id);

alter table public.modalities enable row level security;
alter table public.modality_modules enable row level security;
alter table public.usage_meters enable row level security;
alter table public.modality_allowances enable row level security;
alter table public.addons enable row level security;
alter table public.tenant_modality enable row level security;
alter table public.tenant_modality_history enable row level security;
alter table public.tenant_addons enable row level security;
alter table public.tenant_meter_terms enable row level security;
alter table public.usage_reservations enable row level security;
alter table public.usage_ledger enable row level security;
revoke all on public.modalities, public.modality_modules, public.usage_meters, public.modality_allowances,
  public.addons, public.tenant_modality, public.tenant_modality_history, public.tenant_addons,
  public.tenant_meter_terms, public.usage_reservations, public.usage_ledger
  from public, anon, authenticated, bortys_worker;

-- o ledger e o histórico de trocas não se reescrevem; a reserva só sai de `reserved` uma vez
create function app.guard_usage_history() returns trigger
language plpgsql set search_path = '' as
$$
begin
  raise exception '% cannot be rewritten', tg_table_name using errcode = '42501';
end $$;
create trigger a_immutable before update or delete on public.usage_ledger
  for each row execute function app.guard_usage_history();
create trigger a_immutable before update or delete on public.tenant_modality_history
  for each row execute function app.guard_usage_history();
create trigger usage_ledger_no_truncate before truncate on public.usage_ledger
  for each statement execute function app.forbid_change();
create trigger tenant_modality_history_no_truncate before truncate on public.tenant_modality_history
  for each statement execute function app.forbid_change();

create function app.guard_usage_reservation() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'DELETE' or old.state <> 'reserved' or new.state not in ('settled', 'released')
     or (to_jsonb(new) - array['state', 'resolved_at']) is distinct from (to_jsonb(old) - array['state', 'resolved_at']) then
    raise exception 'usage reservation cannot be rewritten' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger a_guard before update or delete on public.usage_reservations
  for each row execute function app.guard_usage_reservation();
create trigger usage_reservations_no_truncate before truncate on public.usage_reservations
  for each statement execute function app.forbid_change();

-- ───────────────────────── semente: só estrutura, nenhum valor comercial ─────────────────────────

insert into public.modalities (key, line, name, description, sort_order) values
  ('individual',  'solo', 'Individual',  'Operação individual: clientes, proposta, ordem de serviço e cobrança', 10),
  ('essencial',   'solo', 'Essencial',   'Amplia a gestão: agenda, estoque e compras, canal do cliente', 20),
  ('operacional', 'solo', 'Operacional', 'Amplia equipe e execução operacional, com conexões externas', 30);

insert into public.modality_modules (modality_key, module_key) values
  ('individual', 'crm'), ('individual', 'sales'), ('individual', 'service'), ('individual', 'finance'),
  ('essencial', 'crm'), ('essencial', 'sales'), ('essencial', 'service'), ('essencial', 'finance'),
  ('essencial', 'scheduling'), ('essencial', 'inventory'), ('essencial', 'channel'),
  ('operacional', 'crm'), ('operacional', 'sales'), ('operacional', 'service'), ('operacional', 'finance'),
  ('operacional', 'scheduling'), ('operacional', 'inventory'), ('operacional', 'channel'), ('operacional', 'connect');

insert into public.usage_meters (key, name, unit) values
  ('ai_credit', 'Crédito de atendimento da assistente', 'crédito');

-- ───────────────────────── regras internas ─────────────────────────

-- Os módulos de uma modalidade precisam trazer tudo de que dependem.
create function app.modality_closed(p_modality text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select not exists (
    select 1 from public.modality_modules mm
    join public.module_dependencies md on md.module_key = mm.module_key
    where mm.modality_key = p_modality
      and not exists (select 1 from public.modality_modules x
                      where x.modality_key = p_modality and x.module_key = md.depends_on))
$$;
revoke all on function app.modality_closed(text) from public, anon, authenticated;

-- Quem decide, em cada medidor: concessão, ajuste e reserva somam por concessão; só vale o que não venceu.
create function app.usage_cycle(p_at timestamptz default now()) returns date
language sql immutable set search_path = '' as
$$ select (date_trunc('month', p_at at time zone 'UTC'))::date $$;
revoke all on function app.usage_cycle(timestamptz) from public, anon, authenticated;

-- Garante as concessões do ciclo (franquia e teto de excedente) e as acompanha se o contrato mudou no meio do ciclo.
-- Quem chama já bloqueou (tenant, medidor).
create function app.usage_sync_cycle(p_tenant uuid, p_meter text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_cycle  date := app.usage_cycle();
  v_end    timestamptz := ((v_cycle + interval '1 month') at time zone 'UTC');
  v_want   int;
  v_bucket text;
  v_grant  uuid;
  v_have   int;
  v_left   int;
begin
  foreach v_bucket in array array['franchise', 'overage'] loop
    if v_bucket = 'franchise' then
      select coalesce(t.franchise_override, a.included, 0) into v_want
      from (select 1) one
      left join public.tenant_modality tm on tm.tenant_id = p_tenant
      left join public.modality_allowances a on a.modality_key = tm.modality_key and a.meter_key = p_meter
      left join public.tenant_meter_terms t on t.tenant_id = p_tenant and t.meter_key = p_meter;
      v_want := coalesce(v_want, 0);
    else
      select coalesce(max(t.overage_cap), 0) into v_want
      from public.tenant_meter_terms t where t.tenant_id = p_tenant and t.meter_key = p_meter;
    end if;
    select id into v_grant from public.usage_ledger
    where tenant_id = p_tenant and meter_key = p_meter and kind = 'grant' and bucket = v_bucket and cycle_start = v_cycle;
    if v_grant is null then
      if v_want > 0 then
        v_grant := gen_random_uuid();
        insert into public.usage_ledger (id, tenant_id, meter_key, kind, bucket, grant_id, delta, cycle_start, expires_at, ref)
        values (v_grant, p_tenant, p_meter, 'grant', v_bucket, v_grant, v_want, v_cycle, v_end, 'cycle ' || v_cycle);
      end if;
    else
      select coalesce(sum(delta), 0) into v_left from public.usage_ledger where grant_id = v_grant;
      select coalesce(sum(delta), 0) into v_have from public.usage_ledger
      where grant_id = v_grant and kind in ('grant', 'adjust');
      -- o ajuste nunca leva o saldo da concessão abaixo de zero
      if v_want <> v_have and greatest(v_want - v_have, -v_left) <> 0 then
        insert into public.usage_ledger (tenant_id, meter_key, kind, bucket, grant_id, delta, cycle_start, expires_at, ref, reason)
        values (p_tenant, p_meter, 'adjust', v_bucket, v_grant, greatest(v_want - v_have, -v_left), v_cycle, v_end,
                'cycle ' || v_cycle, 'contract changed within the cycle');
      end if;
    end if;
  end loop;
end $$;
revoke all on function app.usage_sync_cycle(uuid, text) from public, anon, authenticated;

-- Saldo por concessão válida, na ordem de consumo: franquia, promoção (vence antes), pacote, excedente.
create function app.usage_buckets(p_tenant uuid, p_meter text)
returns table (grant_id uuid, bucket text, remaining int, expires_at timestamptz)
language sql stable security definer set search_path = '' as
$$
  select g.id, g.bucket, sum(l.delta)::int, g.expires_at
  from public.usage_ledger g
  join public.usage_ledger l on l.grant_id = g.id
  where g.kind = 'grant' and g.tenant_id = p_tenant and g.meter_key = p_meter
    and (g.expires_at is null or g.expires_at > now())
  group by g.id, g.bucket, g.expires_at
  having sum(l.delta) > 0
  order by case g.bucket when 'franchise' then 1 when 'promo' then 2 when 'pack' then 3 else 4 end,
           g.expires_at nulls last, g.id
$$;
revoke all on function app.usage_buckets(uuid, text) from public, anon, authenticated;

-- Reserva atômica e idempotente. Repetir a mesma chave devolve a mesma reserva, sem debitar duas vezes.
create function app.reserve_usage(p_tenant uuid, p_meter text, p_qty int, p_idem text, p_ref text default null)
returns uuid language plpgsql security definer set search_path = '' as
$$
declare
  v_res   public.usage_reservations;
  v_need  int := p_qty;
  v_take  int;
  b       record;
begin
  if p_qty is null or p_qty < 1 or p_idem is null or length(p_idem) not between 1 and 200 then
    raise exception 'invalid usage request' using errcode = '22023';
  end if;
  if not exists (select 1 from public.tenants where id = p_tenant)
     or not exists (select 1 from public.usage_meters where key = p_meter) then
    raise exception 'unknown tenant or meter' using errcode = '22023';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(p_tenant::text || ':' || p_meter, 0));
  select * into v_res from public.usage_reservations
  where tenant_id = p_tenant and meter_key = p_meter and idempotency_key = p_idem;
  if found then
    if v_res.quantity <> p_qty then
      raise exception 'idempotency key reused with another quantity' using errcode = '22023';
    end if;
    return v_res.id;
  end if;
  perform app.usage_sync_cycle(p_tenant, p_meter);
  if coalesce((select sum(remaining) from app.usage_buckets(p_tenant, p_meter)), 0) < p_qty then
    raise exception 'usage balance exhausted: %', p_meter using errcode = '53400';
  end if;
  insert into public.usage_reservations (tenant_id, meter_key, quantity, idempotency_key, ref)
  values (p_tenant, p_meter, p_qty, p_idem, p_ref) returning * into v_res;
  for b in select * from app.usage_buckets(p_tenant, p_meter) loop
    exit when v_need = 0;
    v_take := least(v_need, b.remaining);
    insert into public.usage_ledger (tenant_id, meter_key, kind, bucket, grant_id, delta, reservation_id, ref, created_by)
    values (p_tenant, p_meter, 'reserve', b.bucket, b.grant_id, -v_take, v_res.id, p_ref, app.uid());
    v_need := v_need - v_take;
  end loop;
  return v_res.id;
end $$;
revoke all on function app.reserve_usage(uuid, text, int, text, text) from public, anon, authenticated;

-- Liquidar confirma o débito (a resposta foi entregue); soltar devolve às mesmas concessões (falha técnica).
create function app.settle_usage(p_reservation uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.usage_reservations;
begin
  select * into v from public.usage_reservations where id = p_reservation for update;
  if not found then raise exception 'unknown reservation' using errcode = '22023'; end if;
  if v.state = 'settled' then return; end if;
  if v.state = 'released' then raise exception 'reservation already released' using errcode = '55000'; end if;
  update public.usage_reservations set state = 'settled', resolved_at = now() where id = p_reservation;
end $$;
revoke all on function app.settle_usage(uuid) from public, anon, authenticated;

create function app.release_usage(p_reservation uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.usage_reservations;
begin
  select * into v from public.usage_reservations where id = p_reservation for update;
  if not found then raise exception 'unknown reservation' using errcode = '22023'; end if;
  if v.state = 'released' then return; end if;
  if v.state = 'settled' then raise exception 'reservation already settled' using errcode = '55000'; end if;
  perform pg_advisory_xact_lock(hashtextextended(v.tenant_id::text || ':' || v.meter_key, 0));
  insert into public.usage_ledger (tenant_id, meter_key, kind, bucket, grant_id, delta, reservation_id, ref, created_by)
  select l.tenant_id, l.meter_key, 'release', l.bucket, l.grant_id, -l.delta, v.id, v.ref, app.uid()
  from public.usage_ledger l where l.reservation_id = v.id and l.kind = 'reserve';
  update public.usage_reservations set state = 'released', resolved_at = now() where id = p_reservation;
end $$;
revoke all on function app.release_usage(uuid) from public, anon, authenticated;

-- Situação de um medidor, no ciclo vigente.
create function app.usage_report(p_tenant uuid, p_meter text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  v_cycle date := app.usage_cycle();
  v_incl  int; v_pack int; v_promo int; v_over_cap int; v_over_left int; v_fr_left int;
  v_used  int; v_alert int;
begin
  perform pg_advisory_xact_lock(hashtextextended(p_tenant::text || ':' || p_meter, 0));
  perform app.usage_sync_cycle(p_tenant, p_meter);
  select coalesce(sum(remaining) filter (where bucket = 'franchise'), 0),
         coalesce(sum(remaining) filter (where bucket = 'promo'), 0),
         coalesce(sum(remaining) filter (where bucket = 'pack'), 0),
         coalesce(sum(remaining) filter (where bucket = 'overage'), 0)
    into v_fr_left, v_promo, v_pack, v_over_left from app.usage_buckets(p_tenant, p_meter);
  select coalesce(sum(delta), 0) into v_incl from public.usage_ledger
  where tenant_id = p_tenant and meter_key = p_meter and bucket = 'franchise' and cycle_start = v_cycle
    and kind in ('grant', 'adjust');
  select coalesce(sum(delta), 0) into v_over_cap from public.usage_ledger
  where tenant_id = p_tenant and meter_key = p_meter and bucket = 'overage' and cycle_start = v_cycle
    and kind in ('grant', 'adjust');
  -- uso do ciclo = reservas liquidadas ou em curso, menos o que foi solto
  select coalesce(-sum(l.delta), 0)::int into v_used
  from public.usage_ledger l
  join public.usage_reservations r on r.id = l.reservation_id and r.created_at >= (v_cycle::timestamp at time zone 'UTC')
  where l.tenant_id = p_tenant and l.meter_key = p_meter and l.kind in ('reserve', 'release');
  select alert_pct into v_alert from public.usage_meters where key = p_meter;
  return jsonb_build_object('meter', p_meter, 'cycle_start', v_cycle,
    'franchise_included', v_incl, 'franchise_left', v_fr_left, 'promo_left', v_promo, 'pack_left', v_pack,
    'overage_cap', v_over_cap, 'overage_left', v_over_left, 'overage_used', greatest(v_over_cap - v_over_left, 0),
    'used', v_used,
    'alert', (v_incl > 0 and v_used * 100 >= v_incl * v_alert),
    'exhausted', (v_fr_left + v_promo + v_pack + v_over_left) = 0);
end $$;
revoke all on function app.usage_report(uuid, text) from public, anon, authenticated;

-- ───────────────────────── modalidade da empresa ─────────────────────────

-- O que mudaria, sem mudar nada. Serve ao painel e à própria troca.
create function app.modality_plan(p_tenant uuid, p_modality text) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare
  v_old    text; v_new public.modalities; v_cur public.tenant_limits;
  v_grant  text[]; v_expire text[]; v_over text[]; v_units int; v_members int; v_entities int;
begin
  select * into v_new from public.modalities where key = p_modality and active;
  if not found then raise exception 'unknown modality' using errcode = '22023'; end if;
  if not app.modality_closed(p_modality) then
    raise exception 'modality modules miss a dependency' using errcode = '22023';
  end if;
  select * into v_cur from public.tenant_limits where tenant_id = p_tenant;
  if not found then raise exception 'unknown tenant' using errcode = '22023'; end if;
  select modality_key into v_old from public.tenant_modality where tenant_id = p_tenant;
  select coalesce(array_agg(module_key order by module_key), '{}') into v_grant
  from public.modality_modules where modality_key = p_modality;
  -- só expira o que a modalidade anterior concedeu e a nova não traz (nem um complemento vigente)
  select coalesce(array_agg(mm.module_key order by mm.module_key), '{}') into v_expire
  from public.modality_modules mm
  where mm.modality_key = v_old
    and not exists (select 1 from public.modality_modules n where n.modality_key = p_modality and n.module_key = mm.module_key)
    and not exists (select 1 from public.tenant_addons ta join public.addons a on a.key = ta.addon_key
                    where ta.tenant_id = p_tenant and a.kind = 'module' and a.module_key = mm.module_key
                      and ta.revoked_at is null and ta.valid_from <= now()
                      and (ta.valid_until is null or ta.valid_until > now()));
  v_units := coalesce(v_new.max_units, v_cur.max_units);
  v_members := coalesce(v_new.max_members, v_cur.max_members);
  v_entities := coalesce(v_new.max_legal_entities, v_cur.max_legal_entities);
  v_over := app.over_limits(p_tenant,
    case when v_units < v_cur.max_units then v_units else 2147483647 end,
    case when v_members < v_cur.max_members then v_members else 2147483647 end,
    case when v_entities < v_cur.max_legal_entities then v_entities else 2147483647 end);
  return jsonb_build_object('from', v_old, 'to', p_modality, 'modules_granted', to_jsonb(v_grant),
    'modules_expired', to_jsonb(v_expire),
    'limits', jsonb_build_object('max_units', v_units, 'max_members', v_members, 'max_legal_entities', v_entities),
    'limits_exceeded_by_occupation', to_jsonb(v_over), 'fits', cardinality(v_over) = 0);
end $$;
revoke all on function app.modality_plan(uuid, text) from public, anon, authenticated;

create function public.platform_modality_preview(p_tenant uuid, p_modality text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  return app.modality_plan(p_tenant, p_modality);
end $$;

-- Atribui ou troca a modalidade. Troca para cima ou para baixo, nos dois sentidos, sem apagar nada:
-- módulos que saem ganham fim de vigência; quem excede o limite novo impede a troca.
create function public.platform_set_modality(p_tenant uuid, p_modality text, p_reason text,
                                             p_enable boolean default false) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  v_plan jsonb; v_new public.modalities; v_cur public.tenant_limits; v_old text; m text;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  v_plan := app.modality_plan(p_tenant, p_modality);
  v_old := v_plan ->> 'from';
  if v_old = p_modality then return v_plan || jsonb_build_object('changed', false); end if;
  if not (v_plan ->> 'fits')::boolean then
    raise exception 'occupation exceeds the modality limit: %',
      array_to_string(array(select jsonb_array_elements_text(v_plan -> 'limits_exceeded_by_occupation')), ', ')
      using errcode = '55000';
  end if;
  select * into v_new from public.modalities where key = p_modality;
  select * into v_cur from public.tenant_limits where tenant_id = p_tenant;
  -- limites: só chama o que já existe se algum valor muda
  if (v_plan -> 'limits' ->> 'max_units')::int <> v_cur.max_units
     or (v_plan -> 'limits' ->> 'max_members')::int <> v_cur.max_members
     or (v_plan -> 'limits' ->> 'max_legal_entities')::int <> v_cur.max_legal_entities then
    perform public.platform_set_limits(p_tenant, (v_plan -> 'limits' ->> 'max_units')::int,
      (v_plan -> 'limits' ->> 'max_members')::int, (v_plan -> 'limits' ->> 'max_legal_entities')::int,
      'modality ' || p_modality || ': ' || p_reason);
  end if;
  for m in select jsonb_array_elements_text(v_plan -> 'modules_granted') loop
    insert into public.tenant_entitlements (tenant_id, module_key, valid_from, valid_until)
    values (p_tenant, m, now(), null)
    on conflict (tenant_id, module_key) do update set valid_until = null,
      valid_from = least(public.tenant_entitlements.valid_from, now());
    if p_enable then perform app.write_tenant_module(p_tenant, m, true); end if;
  end loop;
  for m in select jsonb_array_elements_text(v_plan -> 'modules_expired') loop
    update public.tenant_entitlements set valid_until = least(coalesce(valid_until, now()), now())
    where tenant_id = p_tenant and module_key = m;
  end loop;
  insert into public.tenant_modality (tenant_id, modality_key, changed_by)
  values (p_tenant, p_modality, app.uid())
  on conflict (tenant_id) do update set modality_key = excluded.modality_key, since = now(), changed_by = excluded.changed_by;
  insert into public.tenant_modality_history (tenant_id, from_modality, to_modality, reason, report, changed_by)
  values (p_tenant, v_old, p_modality, btrim(p_reason), v_plan, app.uid());
  perform app.audit(p_tenant, 'modality', 'tenant_modality', p_tenant::text, jsonb_build_object('modality', v_old),
    jsonb_build_object('modality', p_modality), p_reason);
  return v_plan || jsonb_build_object('changed', true);
end $$;

create function public.platform_tenant_modality(p_tenant uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  return jsonb_build_object('current', (select to_jsonb(t) from public.tenant_modality t where t.tenant_id = p_tenant),
    'history', coalesce((select jsonb_agg(to_jsonb(h) order by h.changed_at) from public.tenant_modality_history h
                         where h.tenant_id = p_tenant), '[]'::jsonb));
end $$;

-- ───────────────────────── catálogo comercial (só a proprietária) ─────────────────────────

create function public.platform_set_modality_limits(p_modality text, p_max_units int, p_max_members int,
                                                    p_max_legal_entities int, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  update public.modalities set max_units = p_max_units, max_members = p_max_members,
    max_legal_entities = p_max_legal_entities, changed_at = now(), changed_by = app.uid() where key = p_modality;
  if not found then raise exception 'unknown modality' using errcode = '22023'; end if;
  perform app.audit(null, 'modality_limits', 'modalities', p_modality, null,
    jsonb_build_object('max_units', p_max_units, 'max_members', p_max_members, 'max_legal_entities', p_max_legal_entities), p_reason);
end $$;

create function public.platform_set_allowance(p_modality text, p_meter text, p_included int, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  if not exists (select 1 from public.modalities where key = p_modality)
     or not exists (select 1 from public.usage_meters where key = p_meter) then
    raise exception 'unknown modality or meter' using errcode = '22023';
  end if;
  insert into public.modality_allowances (modality_key, meter_key, included, changed_by)
  values (p_modality, p_meter, p_included, app.uid())
  on conflict (modality_key, meter_key) do update set included = excluded.included, changed_at = now(), changed_by = excluded.changed_by;
  perform app.audit(null, 'modality_allowance', 'modality_allowances', p_modality || ':' || p_meter, null,
    jsonb_build_object('included', p_included), p_reason);
end $$;

create function public.platform_upsert_addon(p_key text, p_kind text, p_name text, p_module text, p_meter text,
                                             p_quantity int, p_active boolean, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  insert into public.addons (key, kind, name, module_key, meter_key, quantity, active)
  values (p_key, p_kind, p_name, p_module, p_meter, p_quantity, p_active)
  on conflict (key) do update set name = excluded.name, active = excluded.active
    where public.addons.kind = excluded.kind and public.addons.module_key is not distinct from excluded.module_key
      and public.addons.meter_key is not distinct from excluded.meter_key
      and public.addons.quantity is not distinct from excluded.quantity;
  if not found then raise exception 'addon definition cannot change kind, module, meter or quantity' using errcode = '22023'; end if;
  perform app.audit(null, 'addon', 'addons', p_key, null,
    jsonb_build_object('kind', p_kind, 'active', p_active), p_reason);
end $$;

-- ───────────────────────── por empresa: complementos, créditos, condições ─────────────────────────

create function public.platform_grant_addon(p_tenant uuid, p_addon text, p_valid_until timestamptz, p_reason text)
returns uuid language plpgsql security definer set search_path = '' as
$$
declare v_a public.addons; v_id uuid; v_g uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  select * into v_a from public.addons where key = p_addon and active;
  if not found or not exists (select 1 from public.tenants where id = p_tenant) then
    raise exception 'unknown tenant or addon' using errcode = '22023';
  end if;
  if p_valid_until is not null and (p_valid_until <= now() or p_valid_until > now() + interval '5 years') then
    raise exception 'validity must be in the future, within 5 years' using errcode = '22023';
  end if;
  insert into public.tenant_addons (tenant_id, addon_key, valid_until, reason, created_by)
  values (p_tenant, p_addon, p_valid_until, btrim(p_reason), app.uid()) returning id into v_id;
  if v_a.kind = 'module' then
    insert into public.tenant_entitlements (tenant_id, module_key, valid_from, valid_until)
    values (p_tenant, v_a.module_key, now(), p_valid_until)
    on conflict (tenant_id, module_key) do update
      set valid_until = case when public.tenant_entitlements.valid_until is null
                                  or public.tenant_entitlements.valid_until <= now() then excluded.valid_until
                             when excluded.valid_until is null then null
                             else greatest(public.tenant_entitlements.valid_until, excluded.valid_until) end;
  else
    perform pg_advisory_xact_lock(hashtextextended(p_tenant::text || ':' || v_a.meter_key, 0));
    v_g := gen_random_uuid();
    insert into public.usage_ledger (id, tenant_id, meter_key, kind, bucket, grant_id, delta, expires_at, ref, reason, created_by)
    values (v_g, p_tenant, v_a.meter_key, 'grant', 'pack', v_g, v_a.quantity, p_valid_until, 'addon ' || v_id, p_reason, app.uid());
  end if;
  perform app.audit(p_tenant, 'addon_grant', 'tenant_addons', v_id::text, null,
    jsonb_build_object('addon', p_addon, 'valid_until', p_valid_until), p_reason);
  return v_id;
end $$;

create function public.platform_revoke_addon(p_addon_grant uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.tenant_addons; v_a public.addons; v_left int; v_g uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  select * into v from public.tenant_addons where id = p_addon_grant for update;
  if not found or v.revoked_at is not null then raise exception 'unknown or already revoked' using errcode = '22023'; end if;
  perform app.lock_tenant(v.tenant_id);
  select * into v_a from public.addons where key = v.addon_key;
  update public.tenant_addons set revoked_at = now() where id = v.id;
  if v_a.kind = 'module' then
    -- o direito só acaba se nenhuma modalidade nem outro complemento vigente o concede
    if not exists (select 1 from public.tenant_modality tm join public.modality_modules mm on mm.modality_key = tm.modality_key
                   where tm.tenant_id = v.tenant_id and mm.module_key = v_a.module_key)
       and not exists (select 1 from public.tenant_addons ta join public.addons a on a.key = ta.addon_key
                       where ta.tenant_id = v.tenant_id and ta.id <> v.id and a.module_key = v_a.module_key
                         and ta.revoked_at is null and (ta.valid_until is null or ta.valid_until > now())) then
      update public.tenant_entitlements set valid_until = least(coalesce(valid_until, now()), now())
      where tenant_id = v.tenant_id and module_key = v_a.module_key;
    end if;
  else
    perform pg_advisory_xact_lock(hashtextextended(v.tenant_id::text || ':' || v_a.meter_key, 0));
    select id into v_g from public.usage_ledger where tenant_id = v.tenant_id and kind = 'grant' and ref = 'addon ' || v.id;
    select coalesce(sum(delta), 0) into v_left from public.usage_ledger where grant_id = v_g;
    if v_left > 0 then
      insert into public.usage_ledger (tenant_id, meter_key, kind, bucket, grant_id, delta, reason, created_by)
      values (v.tenant_id, v_a.meter_key, 'adjust', 'pack', v_g, -v_left, 'addon revoked: ' || p_reason, app.uid());
    end if;
  end if;
  perform app.audit(v.tenant_id, 'addon_revoke', 'tenant_addons', v.id::text, null, null, p_reason);
end $$;

-- Pacote ou crédito promocional avulso. A referência torna a concessão idempotente.
create function public.platform_grant_credits(p_tenant uuid, p_meter text, p_bucket text, p_amount int,
                                              p_expires_at timestamptz, p_ref text, p_reason text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  if p_bucket not in ('pack', 'promo') or p_amount is null or p_amount < 1 or p_ref is null or length(p_ref) not between 1 and 200 then
    raise exception 'invalid credit grant' using errcode = '22023';
  end if;
  if p_bucket = 'promo' and p_expires_at is null then
    raise exception 'promotional credit needs an expiry' using errcode = '22023';
  end if;
  if p_expires_at is not null and (p_expires_at <= now() or p_expires_at > now() + interval '5 years') then
    raise exception 'validity must be in the future, within 5 years' using errcode = '22023';
  end if;
  if not exists (select 1 from public.tenants where id = p_tenant) or not exists (select 1 from public.usage_meters where key = p_meter) then
    raise exception 'unknown tenant or meter' using errcode = '22023';
  end if;
  perform pg_advisory_xact_lock(hashtextextended(p_tenant::text || ':' || p_meter, 0));
  select id into v_id from public.usage_ledger
  where tenant_id = p_tenant and meter_key = p_meter and kind = 'grant' and bucket = p_bucket and ref = p_ref;
  if found then return v_id; end if;
  v_id := gen_random_uuid();
  insert into public.usage_ledger (id, tenant_id, meter_key, kind, bucket, grant_id, delta, expires_at, ref, reason, created_by)
  values (v_id, p_tenant, p_meter, 'grant', p_bucket, v_id, p_amount, p_expires_at, p_ref, p_reason, app.uid());
  perform app.audit(p_tenant, 'credit_grant', 'usage_ledger', v_id::text, null,
    jsonb_build_object('meter', p_meter, 'bucket', p_bucket, 'amount', p_amount), p_reason);
  return v_id;
end $$;

-- Excedente só existe se autorizado, com teto por ciclo; franquia própria é exceção com motivo.
create function public.platform_set_meter_terms(p_tenant uuid, p_meter text, p_franchise_override int,
                                                p_overage_cap int, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  if not exists (select 1 from public.tenants where id = p_tenant) or not exists (select 1 from public.usage_meters where key = p_meter) then
    raise exception 'unknown tenant or meter' using errcode = '22023';
  end if;
  insert into public.tenant_meter_terms (tenant_id, meter_key, franchise_override, overage_cap, reason, changed_by)
  values (p_tenant, p_meter, p_franchise_override, coalesce(p_overage_cap, 0), btrim(p_reason), app.uid())
  on conflict (tenant_id, meter_key) do update set franchise_override = excluded.franchise_override,
    overage_cap = excluded.overage_cap, reason = excluded.reason, changed_at = now(), changed_by = excluded.changed_by;
  perform app.audit(p_tenant, 'meter_terms', 'tenant_meter_terms', p_meter, null,
    jsonb_build_object('franchise_override', p_franchise_override, 'overage_cap', coalesce(p_overage_cap, 0)), p_reason);
end $$;

-- ───────────────────────── leitura ─────────────────────────

create function public.my_usage(p_tenant uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_out jsonb := '[]'::jsonb; m text;
begin
  if not app.member_active(p_tenant) or not app.has_perm(p_tenant, 'modules.manage') then
    raise exception 'permission modules.manage required' using errcode = '42501';
  end if;
  for m in select key from public.usage_meters order by key loop
    v_out := v_out || jsonb_build_array(app.usage_report(p_tenant, m));
  end loop;
  return jsonb_build_object('modality', (select modality_key from public.tenant_modality where tenant_id = p_tenant),
    'meters', v_out);
end $$;

create function public.platform_tenant_usage(p_tenant uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_out jsonb := '[]'::jsonb; m text;
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  if not exists (select 1 from public.tenants where id = p_tenant) then
    raise exception 'unknown tenant' using errcode = '22023';
  end if;
  for m in select key from public.usage_meters order by key loop
    v_out := v_out || jsonb_build_array(app.usage_report(p_tenant, m));
  end loop;
  return jsonb_build_object('modality', (select modality_key from public.tenant_modality where tenant_id = p_tenant),
    'meters', v_out);
end $$;

revoke all on function
  public.platform_modality_preview(uuid, text), public.platform_set_modality(uuid, text, text, boolean),
  public.platform_tenant_modality(uuid), public.platform_set_modality_limits(text, int, int, int, text),
  public.platform_set_allowance(text, text, int, text), public.platform_upsert_addon(text, text, text, text, text, int, boolean, text),
  public.platform_grant_addon(uuid, text, timestamptz, text), public.platform_revoke_addon(uuid, text),
  public.platform_grant_credits(uuid, text, text, int, timestamptz, text, text),
  public.platform_set_meter_terms(uuid, text, int, int, text), public.my_usage(uuid), public.platform_tenant_usage(uuid)
  from public, anon;
grant execute on function
  public.platform_modality_preview(uuid, text), public.platform_set_modality(uuid, text, text, boolean),
  public.platform_tenant_modality(uuid), public.platform_set_modality_limits(text, int, int, int, text),
  public.platform_set_allowance(text, text, int, text), public.platform_upsert_addon(text, text, text, text, text, int, boolean, text),
  public.platform_grant_addon(uuid, text, timestamptz, text), public.platform_revoke_addon(uuid, text),
  public.platform_grant_credits(uuid, text, text, int, timestamptz, text, text),
  public.platform_set_meter_terms(uuid, text, int, int, text), public.my_usage(uuid), public.platform_tenant_usage(uuid)
  to authenticated;
