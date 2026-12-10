-- Etapa 3 / A: consumo de materiais da ordem de serviço, custo real e margem.
-- Hoje a ordem não tem materiais: o estoque só mudava por movimento manual, sem vínculo com a ordem nem custo.
-- Entrega: (1) receita de serviço (quais materiais e quanto cada serviço consome), genérica para qualquer segmento;
-- (2) lançamento de materiais na ordem, por receita ou manual, com baixa de estoque, custo médio congelado e devolução;
-- (3) margem da ordem (receita × custo de materiais). Tudo por função, atômico e idempotente.
-- Decisões: ordem cancelada NÃO devolve material sozinha (o material pode ter sido gasto): devolução é ato explícito.
--   Mão de obra e outras despesas não entram ainda (registrado em MATRIZ_FECHAMENTO).
-- risco: aditiva; acrescenta snapshot de receita, custo conhecido e export_sections.
-- Para desfazer: remover trigger/função de snapshot, funções da ordem e as três tabelas (somente sem lançamentos); restaurar export_sections da migration 20261209212652.

create table public.service_recipes (
  tenant_id        uuid not null references public.tenants (id),
  id               uuid not null default gen_random_uuid(),
  service_item_id  uuid not null,
  material_item_id uuid not null,
  qty              numeric(12, 3) not null check (qty > 0),
  updated_at       timestamptz not null default now(),
  updated_by       uuid,
  primary key (tenant_id, id),
  unique (tenant_id, service_item_id, material_item_id),
  check (service_item_id <> material_item_id),
  foreign key (tenant_id, service_item_id) references public.catalog_items (tenant_id, id),
  foreign key (tenant_id, material_item_id) references public.catalog_items (tenant_id, id)
);
create index service_recipes_material_fk on public.service_recipes (tenant_id, material_item_id);

-- A receita usada pela ordem é congelada quando a ordem nasce, junto ao orçamento aprovado.
-- Ordens anteriores à migration não recebem snapshot retroativo: nelas o lançamento é manual.
create table public.work_order_recipe_snapshots (
  tenant_id uuid not null,
  work_order_id uuid not null,
  quote_id uuid,
  materials jsonb not null default '[]'::jsonb check (jsonb_typeof(materials) = 'array'),
  created_at timestamptz not null default now(),
  primary key (tenant_id, work_order_id),
  foreign key (tenant_id, work_order_id) references public.work_orders (tenant_id, id) on delete cascade
);

create function app.snapshot_work_order_recipe() returns trigger
language plpgsql security definer set search_path = '' as $snapshot$
begin
  insert into public.work_order_recipe_snapshots (tenant_id, work_order_id, quote_id, materials)
  values (
    new.tenant_id, new.id, new.quote_id,
    coalesce((
      select jsonb_agg(jsonb_build_object('material_item_id', x.material_item_id, 'qty', x.qty) order by x.material_item_id)
      from (
        select rc.material_item_id, sum(rc.qty * ql.quantity) as qty
        from public.quote_lines ql
        join public.service_recipes rc on rc.tenant_id = ql.tenant_id and rc.service_item_id = ql.catalog_item_id
        where ql.tenant_id = new.tenant_id and ql.unit_id = new.unit_id and ql.quote_id = new.quote_id
        group by rc.material_item_id
      ) x
    ), '[]'::jsonb)
  );
  return new;
end $snapshot$;
revoke all on function app.snapshot_work_order_recipe() from public, anon, authenticated;
create trigger work_order_recipe_snapshot after insert on public.work_orders
for each row execute function app.snapshot_work_order_recipe();

create table public.work_order_materials (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  work_order_id   uuid not null,
  stock_item_id   uuid not null,
  qty             numeric(14, 3) not null check (qty > 0),
  unit_cost_cents bigint not null check (unit_cost_cents >= 0),
  unit_cost_known boolean not null default true,
  origin          text not null check (origin in ('recipe', 'manual')),
  status          text not null default 'consumed' check (status in ('consumed', 'returned')),
  batch_key       text not null check (batch_key ~ '^[A-Za-z0-9_-]{22,64}$'),
  returned_at     timestamptz,
  return_reason   text check (return_reason is null or length(return_reason) between 3 and 200),
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, batch_key, stock_item_id),
  check ((status = 'returned') = (returned_at is not null)),
  foreign key (tenant_id, work_order_id) references public.work_orders (tenant_id, id),
  foreign key (tenant_id, unit_id, stock_item_id) references public.stock_items (tenant_id, unit_id, id)
);
create index work_order_materials_order on public.work_order_materials (tenant_id, work_order_id);
create index work_order_materials_stock_fk on public.work_order_materials (tenant_id, unit_id, stock_item_id);

do $$
declare t text;
begin
  foreach t in array array['service_recipes', 'work_order_recipe_snapshots', 'work_order_materials'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated', t);
    -- a receita é configuração da empresa, como o catálogo; só o lançamento na ordem segue o estado da unidade e da conta
    if t = 'work_order_materials' then
      execute format('create trigger q_unit_state after insert or update or delete on public.%I
                      for each row execute function app.guard_unit_state()', t);
      execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                      for each row execute function app.gate_account_writes()', t);
    end if;
    execute format('create trigger no_truncate before truncate on public.%I
                    for each statement execute function app.forbid_change()', t);
  end loop;
end $$;

-- ───────────────────────── Receita do serviço ─────────────────────────
-- Troca a receita inteira de um serviço do catálogo. p_items: [{"material": uuid, "qty": "0.250"}]; lista vazia limpa.
create function public.set_service_recipe(p_tenant uuid, p_service uuid, p_items jsonb) returns int
language plpgsql security definer set search_path = '' as
$$
declare e jsonb; v_m uuid; v_q numeric; v_seen uuid[] := '{}'; v_n int := 0;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_items is null or jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) > 30 then
    raise exception 'invalid recipe' using errcode = '22023';
  end if;
  perform 1 from public.catalog_items c where c.tenant_id = p_tenant and c.id = p_service and c.kind = 'service' for update;
  if not found then raise exception 'unknown service' using errcode = '22023'; end if;
  for e in select value from jsonb_array_elements(p_items) loop
    v_m := app.try_uuid(e ->> 'material');
    v_q := app.try_qty(e ->> 'qty');
    if v_m is null or v_q is null or v_m = any (v_seen)
       or not exists (select 1 from public.catalog_items c where c.tenant_id = p_tenant and c.id = v_m and c.kind = 'product') then
      raise exception 'invalid recipe item' using errcode = '22023';
    end if;
    v_seen := v_seen || v_m;
  end loop;
  delete from public.service_recipes where tenant_id = p_tenant and service_item_id = p_service;
  for e in select value from jsonb_array_elements(p_items) loop
    insert into public.service_recipes (tenant_id, service_item_id, material_item_id, qty, updated_by)
    values (p_tenant, p_service, app.try_uuid(e ->> 'material'), app.try_qty(e ->> 'qty'), app.uid());
    v_n := v_n + 1;
  end loop;
  perform app.audit(p_tenant, 'service_recipe_set', 'catalog_items', p_service::text, null,
                    jsonb_build_object('materials', v_n), 'receita do serviço');
  return v_n;
end $$;

create function public.service_recipes_list(p_tenant uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if not app.has_perm(p_tenant, 'catalog.read', null) then
    raise exception 'permission catalog.read required' using errcode = '42501';
  end if;
  return coalesce((select jsonb_agg(jsonb_build_object('service_id', s.id, 'service', s.name,
      'materials', (select jsonb_agg(jsonb_build_object('material_id', r.material_item_id, 'material', m.name, 'qty', r.qty) order by m.name)
                    from public.service_recipes r join public.catalog_items m on m.tenant_id = r.tenant_id and m.id = r.material_item_id
                    where r.tenant_id = s.tenant_id and r.service_item_id = s.id)) order by s.name)
    from public.catalog_items s
    where s.tenant_id = p_tenant and s.kind = 'service'
      and exists (select 1 from public.service_recipes r where r.tenant_id = s.tenant_id and r.service_item_id = s.id)), '[]'::jsonb);
end $$;

-- ───────────────────────── Lançar materiais na ordem ─────────────────────────
-- p_items: [{"stock_item": uuid, "qty": "1.5"}] (manual) e/ou p_use_recipe = true (expande a receita dos serviços do orçamento).
create function public.record_work_order_materials(p_tenant uuid, p_unit uuid, p_order uuid, p_items jsonb,
                                                   p_use_recipe boolean, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  w public.work_orders; e jsonb; r record; v_snapshot jsonb; v_lines jsonb := '[]'::jsonb; v_line jsonb; v_old int; v_existing jsonb; v_expected jsonb;
  v_si uuid; v_qty numeric; v_on numeric; v_avg bigint; v_cost_known boolean; v_id uuid; v_n int := 0; v_cost numeric := 0;
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  perform app.require_write(p_tenant, 'workorders.write', p_unit);
  if p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or p_use_recipe is null
     or (p_items is not null and (jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) > 100))
     or (coalesce(jsonb_array_length(p_items), 0) = 0 and not p_use_recipe) then
    raise exception 'invalid materials' using errcode = '22023';
  end if;
  select * into w from public.work_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order for update;
  if not found then raise exception 'unknown order' using errcode = '22023'; end if;
  -- Serializa a chave no escopo da empresa: a chave representa o lote inteiro, não cada item.
  perform pg_advisory_xact_lock(hashtextextended(p_tenant::text || ':' || p_key, 0));
  select count(*) into v_old from public.work_order_materials m where m.tenant_id = p_tenant and m.batch_key = p_key;
  if v_old > 0 and exists (select 1 from public.work_order_materials m where m.tenant_id = p_tenant and m.batch_key = p_key
                           and (m.unit_id <> p_unit or m.work_order_id <> p_order)) then
    raise exception 'idempotency key reused for another order' using errcode = '22023';
  end if;
  -- pedidos manuais primeiro; depois a receita
  for e in select value from jsonb_array_elements(coalesce(p_items, '[]'::jsonb)) loop
    v_si := app.try_uuid(e ->> 'stock_item');
    v_qty := app.try_qty(e ->> 'qty');
    if v_si is null or v_qty is null then raise exception 'invalid material' using errcode = '22023'; end if;
    v_lines := v_lines || jsonb_build_array(jsonb_build_object('s', v_si, 'q', v_qty, 'o', 'manual'));
  end loop;
  if p_use_recipe then
    if w.quote_id is null then raise exception 'recipe needs an order with a quote' using errcode = '22023'; end if;
    select s.materials into v_snapshot from public.work_order_recipe_snapshots s
     where s.tenant_id = p_tenant and s.work_order_id = p_order and s.quote_id = w.quote_id;
    if not found then raise exception 'recipe snapshot unavailable; use manual materials' using errcode = '22023'; end if;
    for r in select (x.value ->> 'material_item_id')::uuid as material_item_id,
                    (x.value ->> 'qty')::numeric as qty
             from jsonb_array_elements(v_snapshot) x order by x.value ->> 'material_item_id' loop
      select i.id into v_si from public.stock_items i
       where i.tenant_id = p_tenant and i.unit_id = p_unit and i.catalog_item_id = r.material_item_id;
      if v_si is null then raise exception 'recipe material has no stock item in this unit' using errcode = '22023'; end if;
      v_lines := v_lines || jsonb_build_array(jsonb_build_object('s', v_si, 'q', round(r.qty, 3), 'o', 'recipe'));
    end loop;
    if jsonb_array_length(v_lines) = 0 then raise exception 'the quote has no service with a recipe' using errcode = '22023'; end if;
  end if;
  -- um item de estoque só entra uma vez por lote; trava em ordem fixa para não travar entre si
  if (select count(*) from (select distinct l ->> 's' from jsonb_array_elements(v_lines) l) d) <> jsonb_array_length(v_lines) then
    raise exception 'repeated stock item' using errcode = '22023';
  end if;
  select coalesce(jsonb_agg(jsonb_build_object('stock_item', (x.value ->> 's')::uuid, 'qty', (x.value ->> 'q')::numeric, 'origin', x.value ->> 'o')
                            order by x.value ->> 's'), '[]'::jsonb)
    into v_expected from jsonb_array_elements(v_lines) x;
  if v_old > 0 then
    select coalesce(jsonb_agg(jsonb_build_object('stock_item', m.stock_item_id, 'qty', m.qty, 'origin', m.origin)
                              order by m.stock_item_id), '[]'::jsonb)
      into v_existing from public.work_order_materials m where m.tenant_id = p_tenant and m.batch_key = p_key;
    if v_existing is distinct from v_expected then
      raise exception 'idempotency key reused with different materials' using errcode = '22023';
    end if;
    return jsonb_build_object('replayed', true, 'lines', v_old);
  end if;
  if w.status not in ('in_progress', 'waiting', 'done') then
    raise exception 'materials only after the work started and never on a cancelled order' using errcode = '23514';
  end if;
  if p_use_recipe and exists (select 1 from public.work_order_materials m where m.tenant_id = p_tenant and m.unit_id = p_unit
                              and m.work_order_id = p_order and m.origin = 'recipe' and m.status = 'consumed') then
    raise exception 'recipe already applied to this order' using errcode = '23514';
  end if;
  for v_line in select l from jsonb_array_elements(v_lines) l order by l ->> 's' loop
    v_si := (v_line ->> 's')::uuid; v_qty := (v_line ->> 'q')::numeric;
    select i.on_hand into v_on from public.stock_items i where i.tenant_id = p_tenant and i.unit_id = p_unit and i.id = v_si for update;
    if not found then raise exception 'stock item does not belong to this unit' using errcode = '22023'; end if;
    if v_on < v_qty then raise exception 'insufficient stock' using errcode = '23514'; end if;
    select sr.avg_cost_cents into v_avg from public.stock_rules sr
     where sr.tenant_id = p_tenant and sr.unit_id = p_unit and sr.stock_item_id = v_si;
    v_cost_known := found and v_avg is not null;
    v_avg := coalesce(v_avg, 0);
    v_id := gen_random_uuid();
    insert into public.work_order_materials (tenant_id, unit_id, id, work_order_id, stock_item_id, qty, unit_cost_cents, unit_cost_known, origin, batch_key, created_by)
    values (p_tenant, p_unit, v_id, p_order, v_si, v_qty, v_avg, v_cost_known, v_line ->> 'o', p_key, app.uid());
    insert into public.stock_movements (tenant_id, unit_id, stock_item_id, delta, reason, source_type, source_id)
    values (p_tenant, p_unit, v_si, -v_qty, 'consumption', 'work_order_material', v_id::text);
    v_n := v_n + 1; v_cost := v_cost + v_qty * v_avg;
  end loop;
  perform app.audit(p_tenant, 'work_order_materials', 'work_orders', p_order::text, null,
                    jsonb_build_object('lines', v_n, 'cost_cents', round(v_cost)), 'materiais lançados');
  perform app.emit_event(p_tenant, 'work_order.materials_recorded', 'work_order', p_order,
                         jsonb_build_object('lines', v_n, 'cost_cents', round(v_cost)));
  return jsonb_build_object('replayed', false, 'lines', v_n, 'cost_cents', round(v_cost));
end $$;

-- Devolve um lançamento ao estoque (sobra, erro de lançamento). O custo do lançamento deixa de contar na margem.
create function public.return_work_order_material(p_tenant uuid, p_unit uuid, p_line uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare m public.work_order_materials;
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  perform app.require_write(p_tenant, 'workorders.write', p_unit);
  if p_reason is null or length(btrim(p_reason)) not between 3 and 200 then
    raise exception 'reason required' using errcode = '22023';
  end if;
  select * into m from public.work_order_materials x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_line for update;
  if not found then raise exception 'unknown material line' using errcode = '22023'; end if;
  if m.status <> 'consumed' then raise exception 'line already returned' using errcode = '23514'; end if;
  perform 1 from public.work_orders w where w.tenant_id = p_tenant and w.unit_id = p_unit and w.id = m.work_order_id for update;
  perform 1 from public.stock_items i where i.tenant_id = p_tenant and i.unit_id = p_unit and i.id = m.stock_item_id for update;
  insert into public.stock_movements (tenant_id, unit_id, stock_item_id, delta, reason, source_type, source_id)
  values (p_tenant, p_unit, m.stock_item_id, m.qty, 'return', 'work_order_material_return', m.id::text);
  update public.work_order_materials set status = 'returned', returned_at = now(), return_reason = btrim(p_reason)
   where tenant_id = p_tenant and id = p_line;
  perform app.audit(p_tenant, 'work_order_material_returned', 'work_orders', m.work_order_id::text, null,
                    jsonb_build_object('line', p_line), btrim(p_reason));
  perform app.emit_event(p_tenant, 'work_order.material_returned', 'work_order', m.work_order_id,
                         jsonb_build_object('line', p_line, 'cost_cents', round(m.qty * m.unit_cost_cents)));
end $$;

-- ───────────────────────── Leitura: materiais e margem ─────────────────────────
create function public.work_order_costing(p_tenant uuid, p_unit uuid, p_order uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare
  w public.work_orders; v_cost bigint; v_missing int;
  v_stock boolean := app.has_perm(p_tenant, 'stock.read', p_unit);
  v_fin boolean := app.has_perm(p_tenant, 'finance.read', p_unit);
  v_write boolean := app.has_perm(p_tenant, 'stock.write', p_unit) and app.has_perm(p_tenant, 'workorders.write', p_unit);
begin
  if p_unit is null or (not v_stock and not v_fin) or not app.module_enabled(p_tenant, 'inventory') then
    raise exception 'permission stock.read or finance.read required' using errcode = '42501';
  end if;
  select * into w from public.work_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order;
  if not found then raise exception 'unknown order' using errcode = '22023'; end if;
  select coalesce(sum(round(m.qty * m.unit_cost_cents)) filter (where m.unit_cost_known), 0),
         count(*) filter (where not m.unit_cost_known)
    into v_cost, v_missing from public.work_order_materials m
   where m.tenant_id = p_tenant and m.unit_id = p_unit and m.work_order_id = p_order and m.status = 'consumed';
  return jsonb_build_object(
    'order_status', w.status,
    'stock_access', v_stock,
    'can_write_materials', v_write,
    'materials_cost_cents', case when v_fin then v_cost end,
    'lines_without_cost', case when v_fin then v_missing end,
    'lines', case when v_stock then coalesce((select jsonb_agg(jsonb_build_object('id', m.id, 'stock_item_id', m.stock_item_id, 'item', c.name, 'qty', m.qty,
        'unit_cost_cents', case when v_fin and m.unit_cost_known then m.unit_cost_cents end, 'origin', m.origin, 'status', m.status,
        'created_at', m.created_at, 'returned_at', m.returned_at) order by m.created_at, m.id)
      from public.work_order_materials m
      join public.stock_items si on si.tenant_id = m.tenant_id and si.unit_id = m.unit_id and si.id = m.stock_item_id
      join public.catalog_items c on c.tenant_id = si.tenant_id and c.id = si.catalog_item_id
      where m.tenant_id = p_tenant and m.unit_id = p_unit and m.work_order_id = p_order), '[]'::jsonb) else '[]'::jsonb end,
    'expected_from_recipe', case when v_stock then coalesce((select jsonb_agg(jsonb_build_object('stock_item_id', si.id, 'item', mc.name, 'qty', x.qty) order by mc.name)
      from (select (e.value ->> 'material_item_id')::uuid as material_item_id, (e.value ->> 'qty')::numeric as qty
            from public.work_order_recipe_snapshots s, jsonb_array_elements(s.materials) e
            where s.tenant_id = p_tenant and s.work_order_id = p_order) x
      join public.catalog_items mc on mc.tenant_id = p_tenant and mc.id = x.material_item_id
      left join public.stock_items si on si.tenant_id = p_tenant and si.unit_id = p_unit and si.catalog_item_id = x.material_item_id), '[]'::jsonb) else '[]'::jsonb end,
    'finance', case when not v_fin then null else (
      select jsonb_build_object(
        'revenue_cents', rev.v,
        'margin_cents', case when v_missing = 0 then rev.v - v_cost end,
        'margin_pct', case when v_missing = 0 and rev.v > 0 then round(((rev.v - v_cost)::numeric / rev.v) * 100, 1) end,
        'basis', rev.basis, 'billed_cents', rev.billed, 'paid_cents', rev.paid)
      from (select
              coalesce((select qq.total_cents from public.quotes qq where qq.tenant_id = p_tenant and qq.unit_id = p_unit and qq.id = w.quote_id),
                       (select sum(r.total_cents) from public.receivables r where r.tenant_id = p_tenant and r.unit_id = p_unit
                         and r.source_type = 'work_order' and r.source_id = p_order and r.kind = 'charge' and r.status <> 'cancelled'), 0)::bigint as v,
              case when w.quote_id is not null then 'quote' else 'receivables' end as basis,
              coalesce((select sum(r.total_cents) from public.receivables r where r.tenant_id = p_tenant and r.unit_id = p_unit
                         and r.status <> 'cancelled' and ((r.source_type = 'work_order' and r.source_id = p_order)
                           or (w.quote_id is not null and r.source_type = 'quote' and r.source_id = w.quote_id))), 0)::bigint as billed,
              coalesce((select sum(r.paid_cents) from public.receivables r where r.tenant_id = p_tenant and r.unit_id = p_unit
                         and r.status <> 'cancelled' and ((r.source_type = 'work_order' and r.source_id = p_order)
                           or (w.quote_id is not null and r.source_type = 'quote' and r.source_id = w.quote_id))), 0)::bigint as paid) rev) end);
end $$;
revoke all on function public.set_service_recipe(uuid, uuid, jsonb), public.service_recipes_list(uuid),
  public.record_work_order_materials(uuid, uuid, uuid, jsonb, boolean, text),
  public.return_work_order_material(uuid, uuid, uuid, text), public.work_order_costing(uuid, uuid, uuid)
  from public, anon;
grant execute on function public.set_service_recipe(uuid, uuid, jsonb), public.service_recipes_list(uuid),
  public.record_work_order_materials(uuid, uuid, uuid, jsonb, boolean, text),
  public.return_work_order_material(uuid, uuid, uuid, text), public.work_order_costing(uuid, uuid, uuid)
  to authenticated;

create or replace function app.export_sections() returns table (section text, kind text, omit text[])
language sql immutable set search_path = '' as
$$
  select * from (values
    ('agenda_absences', 'uuid', '{}'),
    ('agenda_hours', 'uuid', '{}'),
    ('attachments', 'uuid', '{storage_key}'),
    ('audit_events', 'bigint', '{}'::text[]),
    ('bookings', 'uuid', '{}'),
    ('care_closures', 'uuid', '{}'),
    ('care_plans', 'uuid', '{}'),
    ('care_tasks', 'uuid', '{}'),
    ('care_template_steps', 'row', '{}'),
    ('care_templates', 'uuid', '{}'),
    ('catalog_items', 'uuid', '{}'),
    ('channel_checkins', 'uuid', '{}'),
    ('channel_events', 'uuid', '{}'),
    ('channel_holds', 'row', '{}'),
    ('channel_mutes', 'row', '{}'),
    ('channel_policies', 'row', '{}'),
    ('channel_replies', 'uuid', '{}'),
    ('channel_requests', 'uuid', '{}'),
    ('consent_records', 'uuid', '{}'),
    ('conversations', 'uuid', '{}'),
    ('customer_accesses', 'uuid', '{}'),
    ('customer_assets', 'uuid', '{}'),
    ('customer_guardians', 'uuid', '{cpf,declared_ip}'),
    ('customer_imports', 'uuid', '{}'),
    ('customer_links', 'uuid', '{token_hash}'),
    ('customer_relationships', 'row', '{}'),
    ('customer_reports', 'uuid', '{}'),
    ('customer_share_views', 'row', '{}'),
    ('customer_shares', 'uuid', '{}'),
    ('customer_transfers', 'uuid', '{}'),
    ('customers', 'uuid', '{}'),
    ('data_requests', 'uuid', '{}'),
    ('external_links', 'uuid', '{}'),
    ('field_visits', 'uuid', '{}'),
    ('fiscal_documents', 'uuid', '{idempotency_key}'),
    ('fiscal_events', 'uuid', '{}'),
    ('incident_notices', 'uuid', '{}'),
    ('ledger_entries', 'uuid', '{}'),
    ('legal_entities', 'uuid', '{}'),
    ('memberships', 'uuid', '{}'),
    ('messages', 'uuid', '{}'),
    ('payable_payments', 'uuid', '{idempotency_key}'),
    ('payables', 'uuid', '{}'),
    ('payment_attempts', 'uuid', '{idempotency_key}'),
    ('payment_disputes', 'uuid', '{}'),
    ('payment_events', 'uuid', '{}'),
    ('payment_references', 'uuid', '{}'),
    ('payment_refunds', 'uuid', '{}'),
    ('provider_accounts', 'uuid', '{secret_ref,secret_fingerprint}'),
    ('provider_settlements', 'uuid', '{}'),
    ('public_booking_policy', 'row', '{}'),
    ('public_booking_services', 'row', '{}'),
    ('public_contact_requests', 'uuid', '{contact_key}'),
    ('public_profile_services', 'row', '{}'),
    ('public_profiles', 'row', '{}'),
    ('purchase_order_items', 'uuid', '{}'),
    ('purchase_orders', 'uuid', '{idempotency_key}'),
    ('purchase_quote_items', 'uuid', '{}'),
    ('purchase_quotes', 'uuid', '{}'),
    ('purchase_receipt_items', 'uuid', '{}'),
    ('purchase_receipts', 'uuid', '{idempotency_key}'),
    ('purchase_request_items', 'uuid', '{}'),
    ('purchase_requests', 'uuid', '{idempotency_key}'),
    ('purchase_settings', 'row', '{}'),
    ('quote_cancellations', 'uuid', '{}'),
    ('quote_lines', 'uuid', '{}'),
    ('quotes', 'uuid', '{}'),
    ('receivable_events', 'uuid', '{}'),
    ('receivable_payments', 'uuid', '{idempotency_key}'),
    ('receivables', 'uuid', '{}'),
    ('reconciliation_issues', 'uuid', '{}'),
    ('resource_services', 'row', '{}'),
    ('resources', 'uuid', '{}'),
    ('role_assignments', 'uuid', '{}'),
    ('role_permissions', 'row', '{}'),
    ('roles', 'uuid', '{}'),
    ('sentinel_decisions', 'row', '{}'),
    ('service_recipes', 'uuid', '{}'),
    ('service_requests', 'uuid', '{}'),
    ('stock_items', 'uuid', '{}'),
    ('stock_movements', 'uuid', '{}'),
    ('stock_rules', 'row', '{}'),
    ('supplier_items', 'uuid', '{}'),
    ('suppliers', 'uuid', '{}'),
    ('support_access', 'uuid', '{}'),
    ('support_access_log', 'bigint', '{}'),
    ('tenant_entitlements', 'row', '{}'),
    ('tenant_features', 'row', '{}'),
    ('tenant_limits', 'row', '{}'),
    ('tenant_modules', 'row', '{}'),
    ('unit_closures', 'uuid', '{}'),
    ('units', 'uuid', '{}'),
    ('work_order_materials', 'uuid', '{}'),
    ('work_order_recipe_snapshots', 'row', '{}'),
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;
