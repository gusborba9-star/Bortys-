-- Bloco A5 — ciclo de compras: necessidade → cotação → aprovação → pedido → recebimento → estoque → contas a pagar → caixa.
--
-- Problema: o estoque só tinha saldo e movimento; ninguém sabia o que comprar, de quem, por quanto, nem o que já estava
-- pedido. Entrada de mercadoria não gerava conta a pagar e o caixa só enxergava entradas.
--
-- Esta migração acrescenta (tudo por função; tabelas sem acesso direto):
--  * suppliers / supplier_items: fornecedores da unidade e o preço, prazo e pedido mínimo de cada item por fornecedor.
--  * stock_rules: estoque mínimo/máximo e custo médio ponderado por item (o saldo continua só nos movimentos).
--  * purchase_needs(): necessidade de compra calculada do consumo real (vendas e baixas em ordens), do que já está pedido
--    e do prazo do melhor fornecedor; aponta também excesso parado.
--  * purchase_requests / quotes: pedido de cotação, cotações por fornecedor, comparação e adjudicação por item.
--  * purchase_orders: pedido com aprovação por alçada (acima do limite, quem aprova não é quem criou), envio, recebimento
--    parcial, cancelamento/encerramento.
--  * purchase_receipts: recebimento imutável. Entra no estoque (movimento 'receipt', sem repetir por chave), recalcula o
--    custo médio, registra variação de preço e diferença contra a nota. Nunca recebe acima do pedido.
--  * payables / payable_payments: contas a pagar (de recebimento, parceladas, ou avulsas) com baixa parcial, estorno e
--    lançamento de SAÍDA no ledger (origens reservadas payable_payment / payable_reversal).
--  * cash_report passa a trazer pagamentos, saldo do período e previsão de saídas por semana.
--
-- risco: aditiva, exceto: public.cash_report (mesma assinatura, só acrescenta chaves) e app.export_sections.
-- Para desfazer: remover as funções e tabelas novas (só sem pagamentos gravados) e restaurar cash_report e export_sections.

-- ───────────────────────── Auxiliares ─────────────────────────
create function app.try_uuid(p text) returns uuid
language sql immutable set search_path = '' as
$$ select case when p ~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' then p::uuid end $$;

-- quantidade positiva com até 3 casas, ou nulo
create function app.try_qty(p text) returns numeric
language sql immutable set search_path = '' as
$$ select case when p ~ '^[0-9]{1,9}(\.[0-9]{1,3})?$' and p::numeric > 0 then p::numeric end $$;

create function app.try_cents(p text) returns bigint
language sql immutable set search_path = '' as
$$ select case when p ~ '^[0-9]{1,12}$' and p::bigint between 1 and 1000000000000 then p::bigint end $$;

create function app.stock_gate(p_tenant uuid, p_unit uuid, p_code text) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_write(p_tenant, p_code, p_unit);
  if p_unit is null or not app.module_enabled(p_tenant, 'inventory') then
    raise exception 'inventory module is not enabled' using errcode = '42501';
  end if;
end $$;
revoke all on function app.try_uuid(text), app.try_qty(text), app.try_cents(text) from public, anon, authenticated;
revoke all on function app.stock_gate(uuid, uuid, text) from public, anon, authenticated;

-- ───────────────────────── Tabelas ─────────────────────────
create table public.suppliers (
  tenant_id          uuid not null,
  unit_id            uuid not null,
  id                 uuid not null default gen_random_uuid(),
  legal_entity_id    uuid not null,
  name               text not null check (length(btrim(name)) between 2 and 120),
  document           text check (document is null or length(document) between 5 and 20),
  contact            text check (contact is null or length(contact) <= 200),
  payment_terms_days int not null default 30 check (payment_terms_days between 0 and 180),
  lead_time_days     int not null default 7 check (lead_time_days between 0 and 120),
  active             boolean not null default true,
  created_at         timestamptz not null default now(),
  created_by         uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  foreign key (tenant_id, legal_entity_id, unit_id) references public.units (tenant_id, legal_entity_id, id)
);
create index suppliers_unit_fk on public.suppliers (tenant_id, legal_entity_id, unit_id);
create unique index suppliers_name_unit on public.suppliers (tenant_id, unit_id, lower(btrim(name)));

create table public.stock_rules (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  stock_item_id   uuid not null,
  min_qty         numeric(14, 3) not null default 0 check (min_qty >= 0),
  max_qty         numeric(14, 3) check (max_qty is null or max_qty >= min_qty),
  avg_cost_cents  bigint not null default 0 check (avg_cost_cents >= 0),
  last_cost_cents bigint check (last_cost_cents is null or last_cost_cents >= 0),
  updated_at      timestamptz not null default now(),
  primary key (tenant_id, unit_id, stock_item_id),
  foreign key (tenant_id, unit_id, stock_item_id) references public.stock_items (tenant_id, unit_id, id)
);

create table public.supplier_items (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  supplier_id     uuid not null,
  stock_item_id   uuid not null,
  unit_cost_cents bigint not null check (unit_cost_cents between 1 and 1000000000000),
  min_order_qty   numeric(14, 3) not null default 1 check (min_order_qty > 0),
  lead_time_days  int check (lead_time_days is null or lead_time_days between 0 and 120),
  updated_at      timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, supplier_id, stock_item_id),
  foreign key (tenant_id, unit_id, supplier_id) references public.suppliers (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, stock_item_id) references public.stock_items (tenant_id, unit_id, id)
);
create index supplier_items_item_fk on public.supplier_items (tenant_id, unit_id, stock_item_id);

create table public.purchase_settings (
  tenant_id                uuid not null,
  unit_id                  uuid not null,
  approval_threshold_cents bigint check (approval_threshold_cents is null or approval_threshold_cents >= 0),
  updated_at               timestamptz not null default now(),
  primary key (tenant_id, unit_id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);

create table public.purchase_requests (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  status          text not null default 'open' check (status in ('open', 'awarded', 'cancelled')),
  note            text check (note is null or length(note) <= 300),
  idempotency_key text not null check (idempotency_key ~ '^[A-Za-z0-9_-]{22,64}$'),
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, idempotency_key),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);

create table public.purchase_request_items (
  tenant_id     uuid not null,
  unit_id       uuid not null,
  id            uuid not null default gen_random_uuid(),
  request_id    uuid not null,
  stock_item_id uuid not null,
  qty           numeric(14, 3) not null check (qty > 0),
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, request_id, stock_item_id),
  foreign key (tenant_id, unit_id, request_id) references public.purchase_requests (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, stock_item_id) references public.stock_items (tenant_id, unit_id, id)
);
create index purchase_request_items_item_fk on public.purchase_request_items (tenant_id, unit_id, stock_item_id);

create table public.purchase_quotes (
  tenant_id      uuid not null,
  unit_id        uuid not null,
  id             uuid not null default gen_random_uuid(),
  request_id     uuid not null,
  supplier_id    uuid not null,
  lead_time_days int not null default 0 check (lead_time_days between 0 and 120),
  valid_until    date,
  note           text check (note is null or length(note) <= 300),
  created_at     timestamptz not null default now(),
  created_by     uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, request_id, supplier_id),
  foreign key (tenant_id, unit_id, request_id) references public.purchase_requests (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, supplier_id) references public.suppliers (tenant_id, unit_id, id)
);
create index purchase_quotes_supplier_fk on public.purchase_quotes (tenant_id, unit_id, supplier_id);

create table public.purchase_quote_items (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  quote_id        uuid not null,
  request_item_id uuid not null,
  unit_cost_cents bigint not null check (unit_cost_cents between 1 and 1000000000000),
  primary key (tenant_id, id),
  unique (tenant_id, quote_id, request_item_id),
  foreign key (tenant_id, unit_id, quote_id) references public.purchase_quotes (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, request_item_id) references public.purchase_request_items (tenant_id, unit_id, id)
);
create index purchase_quote_items_item_fk on public.purchase_quote_items (tenant_id, unit_id, request_item_id);

create table public.purchase_orders (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  supplier_id     uuid not null,
  request_id      uuid,
  status          text not null default 'approved'
                  check (status in ('pending_approval', 'approved', 'sent', 'partial', 'received', 'cancelled', 'closed')),
  total_cents     bigint not null check (total_cents between 1 and 1000000000000),
  currency        text not null default 'BRL' check (currency ~ '^[A-Z]{3}$'),
  expected_on     date,
  idempotency_key text check (idempotency_key is null or idempotency_key ~ '^[A-Za-z0-9_-]{22,64}$'),
  approved_by     uuid,
  approved_at     timestamptz,
  sent_at         timestamptz,
  closed_at       timestamptz,
  close_reason    text check (close_reason is null or length(close_reason) <= 200),
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, idempotency_key),
  check ((status in ('cancelled', 'closed')) = (closed_at is not null)),
  foreign key (tenant_id, unit_id, supplier_id) references public.suppliers (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, request_id) references public.purchase_requests (tenant_id, unit_id, id)
);
create index purchase_orders_supplier_fk on public.purchase_orders (tenant_id, unit_id, supplier_id);
create index purchase_orders_request_fk on public.purchase_orders (tenant_id, unit_id, request_id);
create index purchase_orders_list on public.purchase_orders (tenant_id, unit_id, status, created_at);

create table public.purchase_order_items (
  tenant_id            uuid not null,
  unit_id              uuid not null,
  id                   uuid not null default gen_random_uuid(),
  order_id             uuid not null,
  stock_item_id        uuid not null,
  qty                  numeric(14, 3) not null check (qty > 0),
  received_qty         numeric(14, 3) not null default 0 check (received_qty >= 0),
  unit_cost_cents      bigint not null check (unit_cost_cents between 1 and 1000000000000),
  reference_cost_cents bigint not null default 0 check (reference_cost_cents >= 0),
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, order_id, stock_item_id),
  check (received_qty <= qty),
  foreign key (tenant_id, unit_id, order_id) references public.purchase_orders (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, stock_item_id) references public.stock_items (tenant_id, unit_id, id)
);
create index purchase_order_items_item_fk on public.purchase_order_items (tenant_id, unit_id, stock_item_id);

create table public.purchase_receipts (
  tenant_id          uuid not null,
  unit_id            uuid not null,
  id                 uuid not null default gen_random_uuid(),
  order_id           uuid not null,
  received_on        date not null,
  invoice_number     text check (invoice_number is null or length(invoice_number) between 1 and 60),
  invoice_total_cents bigint check (invoice_total_cents is null or invoice_total_cents between 1 and 1000000000000),
  goods_cents        bigint not null check (goods_cents >= 0),
  variance_cents     bigint not null default 0,
  idempotency_key    text not null check (idempotency_key ~ '^[A-Za-z0-9_-]{22,64}$'),
  note               text check (note is null or length(note) <= 200),
  created_at         timestamptz not null default now(),
  created_by         uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, idempotency_key),
  foreign key (tenant_id, unit_id, order_id) references public.purchase_orders (tenant_id, unit_id, id)
);
create index purchase_receipts_order_fk on public.purchase_receipts (tenant_id, unit_id, order_id);

create table public.purchase_receipt_items (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  receipt_id      uuid not null,
  order_item_id   uuid not null,
  stock_item_id   uuid not null,
  qty             numeric(14, 3) not null check (qty > 0),
  unit_cost_cents bigint not null check (unit_cost_cents between 1 and 1000000000000),
  primary key (tenant_id, id),
  unique (tenant_id, receipt_id, order_item_id),
  foreign key (tenant_id, unit_id, receipt_id) references public.purchase_receipts (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, order_item_id) references public.purchase_order_items (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, stock_item_id) references public.stock_items (tenant_id, unit_id, id)
);
create index purchase_receipt_items_order_item_fk on public.purchase_receipt_items (tenant_id, unit_id, order_item_id);
create index purchase_receipt_items_item_fk on public.purchase_receipt_items (tenant_id, unit_id, stock_item_id);

create table public.payables (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  supplier_id     uuid,
  receipt_id      uuid,
  source_type     text not null check (source_type in ('receipt', 'manual')),
  title           text not null check (length(btrim(title)) between 2 and 120),
  total_cents     bigint not null check (total_cents between 1 and 1000000000000),
  currency        text not null default 'BRL' check (currency ~ '^[A-Z]{3}$'),
  due_on          date not null,
  installment_no  int not null default 1 check (installment_no between 1 and 12),
  installments    int not null default 1 check (installments between 1 and 12),
  paid_cents      bigint not null default 0 check (paid_cents >= 0),
  status          text not null default 'open' check (status in ('open', 'partial', 'paid', 'cancelled')),
  cancelled_at    timestamptz,
  cancel_reason   text check (cancel_reason is null or length(cancel_reason) <= 200),
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  check (paid_cents <= total_cents),
  check (installment_no <= installments),
  check ((source_type = 'receipt') = (receipt_id is not null)),
  check ((status = 'paid') = (paid_cents = total_cents)),
  check ((status = 'cancelled') = (cancelled_at is not null)),
  foreign key (tenant_id, legal_entity_id, unit_id) references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, unit_id, supplier_id) references public.suppliers (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, receipt_id) references public.purchase_receipts (tenant_id, unit_id, id)
);
create index payables_unit_fk on public.payables (tenant_id, legal_entity_id, unit_id);
create index payables_supplier_fk on public.payables (tenant_id, unit_id, supplier_id);
create index payables_receipt_fk on public.payables (tenant_id, unit_id, receipt_id);
create index payables_list on public.payables (tenant_id, unit_id, status, due_on);
-- cada recebimento vira contas a pagar uma única vez (parcelas diferentes, números diferentes)
create unique index payables_one_per_receipt on public.payables (tenant_id, unit_id, receipt_id, installment_no)
  where receipt_id is not null and status <> 'cancelled';

create table public.payable_payments (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null,
  payable_id      uuid not null,
  kind            text not null check (kind in ('payment', 'reversal')),
  amount_cents    bigint not null check (amount_cents between 1 and 1000000000000),
  method          text not null check (method in ('cash', 'pix', 'card', 'transfer', 'boleto', 'other')),
  paid_on         date not null,
  idempotency_key text not null check (idempotency_key ~ '^[A-Za-z0-9_-]{22,64}$'),
  ledger_entry_id uuid not null,
  reverses_id     uuid,
  note            text check (note is null or length(note) <= 200),
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  unique (tenant_id, idempotency_key),
  unique (tenant_id, reverses_id),
  unique (tenant_id, unit_id, ledger_entry_id),
  check ((kind = 'reversal') = (reverses_id is not null)),
  foreign key (tenant_id, unit_id, payable_id) references public.payables (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, ledger_entry_id) references public.ledger_entries (tenant_id, unit_id, id),
  foreign key (tenant_id, reverses_id) references public.payable_payments (tenant_id, id)
);
create index payable_payments_payable_fk on public.payable_payments (tenant_id, unit_id, payable_id);

create index purchase_order_items_order_fk on public.purchase_order_items (tenant_id, unit_id, order_id);
create index purchase_request_items_request_fk on public.purchase_request_items (tenant_id, unit_id, request_id);
create index purchase_quotes_request_fk on public.purchase_quotes (tenant_id, unit_id, request_id);
create index purchase_quote_items_quote_fk on public.purchase_quote_items (tenant_id, unit_id, quote_id);
create index purchase_receipt_items_receipt_fk on public.purchase_receipt_items (tenant_id, unit_id, receipt_id);

do $$
declare t text;
begin
  foreach t in array array['suppliers', 'stock_rules', 'supplier_items', 'purchase_settings', 'purchase_requests',
    'purchase_request_items', 'purchase_quotes', 'purchase_quote_items', 'purchase_orders', 'purchase_order_items',
    'purchase_receipts', 'purchase_receipt_items', 'payables', 'payable_payments'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated', t);
    execute format('create trigger q_unit_state after insert or update or delete on public.%I
                    for each row execute function app.guard_unit_state()', t);
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
    execute format('create trigger no_truncate before truncate on public.%I
                    for each statement execute function app.forbid_change()', t);
  end loop;
  -- recebimento e pagamento nunca se editam: o erro se corrige com novo registro (estorno)
  foreach t in array array['purchase_receipts', 'purchase_receipt_items', 'payable_payments'] loop
    execute format('create trigger a_append_only before update or delete on public.%I
                    for each row execute function app.forbid_change()', t);
  end loop;
end $$;

-- ───────────────────────── Ledger: saída de contas a pagar só pelas funções abaixo ─────────────────────────
create function app.guard_payable_ledger() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  if new.source_type in ('payable_payment', 'payable_reversal') then
    if not exists (select 1 from app.write_grants g
         where g.xid = pg_current_xact_id() and g.table_name = 'ledger_entries' and g.row_id = new.id
           and g.operation = 'insert') then
      raise exception 'source is reserved to its own operation' using errcode = '23514';
    end if;
    if (new.source_type = 'payable_payment' and (new.direction <> 'out' or new.reverses_id is not null))
       or (new.source_type = 'payable_reversal' and (new.direction <> 'in' or new.reverses_id is null)) then
      raise exception 'invalid payable entry' using errcode = '23514';
    end if;
  end if;
  -- o lançamento de um pagamento só se estorna pela função de estorno (que devolve o saldo da conta)
  if new.reverses_id is not null and new.source_type <> 'payable_reversal' and exists (
       select 1 from public.payable_payments p
       where p.tenant_id = new.tenant_id and p.unit_id = new.unit_id and p.ledger_entry_id = new.reverses_id) then
    raise exception 'a payable payment is reversed through its payable' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger b_payable_src before insert on public.ledger_entries
  for each row execute function app.guard_payable_ledger();

-- ───────────────────────── Cadastro: fornecedores, preços e regras de estoque ─────────────────────────
create function public.upsert_supplier(p_tenant uuid, p_unit uuid, p_id uuid, p_name text, p_document text, p_contact text,
                                       p_terms int, p_lead int, p_active boolean) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid; v_le uuid;
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  if p_name is null or length(btrim(p_name)) not between 2 and 120
     or (p_document is not null and length(p_document) not between 5 and 20)
     or (p_contact is not null and length(p_contact) > 200)
     or p_terms is null or p_terms not between 0 and 180 or p_lead is null or p_lead not between 0 and 120
     or p_active is null then
    raise exception 'invalid supplier' using errcode = '22023';
  end if;
  if p_id is null then
    select u.legal_entity_id into v_le from public.units u where u.tenant_id = p_tenant and u.id = p_unit;
    if exists (select 1 from public.suppliers s where s.tenant_id = p_tenant and s.unit_id = p_unit
               and lower(btrim(s.name)) = lower(btrim(p_name))) then
      raise exception 'supplier already exists' using errcode = '23514';
    end if;
    insert into public.suppliers (tenant_id, unit_id, legal_entity_id, name, document, contact, payment_terms_days,
                                  lead_time_days, active, created_by)
    values (p_tenant, p_unit, v_le, btrim(p_name), nullif(btrim(p_document), ''), nullif(btrim(p_contact), ''), p_terms,
            p_lead, p_active, app.uid())
    returning id into v_id;
  else
    if exists (select 1 from public.suppliers s where s.tenant_id = p_tenant and s.unit_id = p_unit and s.id <> p_id
               and lower(btrim(s.name)) = lower(btrim(p_name))) then
      raise exception 'supplier already exists' using errcode = '23514';
    end if;
    update public.suppliers set name = btrim(p_name), document = nullif(btrim(p_document), ''),
           contact = nullif(btrim(p_contact), ''), payment_terms_days = p_terms, lead_time_days = p_lead, active = p_active
     where tenant_id = p_tenant and unit_id = p_unit and id = p_id
    returning id into v_id;
    if v_id is null then raise exception 'unknown supplier' using errcode = '22023'; end if;
  end if;
  perform app.audit(p_tenant, 'supplier_saved', 'suppliers', v_id::text, null, null, 'fornecedor salvo');
  return v_id;
end $$;

-- preço de um item num fornecedor (custo nulo remove o vínculo)
create function public.set_supplier_price(p_tenant uuid, p_unit uuid, p_supplier uuid, p_item uuid, p_cost bigint,
                                          p_min_qty numeric, p_lead int) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  if not exists (select 1 from public.suppliers s where s.tenant_id = p_tenant and s.unit_id = p_unit and s.id = p_supplier)
     or not exists (select 1 from public.stock_items i where i.tenant_id = p_tenant and i.unit_id = p_unit and i.id = p_item) then
    raise exception 'unknown supplier or item' using errcode = '22023';
  end if;
  if p_cost is null then
    delete from public.supplier_items where tenant_id = p_tenant and unit_id = p_unit and supplier_id = p_supplier
      and stock_item_id = p_item;
    return;
  end if;
  if p_cost not between 1 and 1000000000000 or p_min_qty is null or p_min_qty <= 0 or p_min_qty > 1000000000
     or (p_lead is not null and p_lead not between 0 and 120) then
    raise exception 'invalid price' using errcode = '22023';
  end if;
  insert into public.supplier_items (tenant_id, unit_id, supplier_id, stock_item_id, unit_cost_cents, min_order_qty, lead_time_days)
  values (p_tenant, p_unit, p_supplier, p_item, p_cost, round(p_min_qty, 3), p_lead)
  on conflict (tenant_id, unit_id, supplier_id, stock_item_id)
  do update set unit_cost_cents = excluded.unit_cost_cents, min_order_qty = excluded.min_order_qty,
                lead_time_days = excluded.lead_time_days, updated_at = now();
end $$;

create function public.set_stock_rule(p_tenant uuid, p_unit uuid, p_item uuid, p_min numeric, p_max numeric) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  if not exists (select 1 from public.stock_items i where i.tenant_id = p_tenant and i.unit_id = p_unit and i.id = p_item) then
    raise exception 'unknown item' using errcode = '22023';
  end if;
  if p_min is null or p_min < 0 or p_min > 1000000000 or (p_max is not null and (p_max < p_min or p_max > 1000000000)) then
    raise exception 'invalid stock rule' using errcode = '22023';
  end if;
  insert into public.stock_rules (tenant_id, unit_id, stock_item_id, min_qty, max_qty)
  values (p_tenant, p_unit, p_item, round(p_min, 3), round(p_max, 3))
  on conflict (tenant_id, unit_id, stock_item_id)
  do update set min_qty = excluded.min_qty, max_qty = excluded.max_qty, updated_at = now();
end $$;

-- alçada: acima do limite o pedido exige aprovação de outra pessoa. Nulo desliga a exigência.
create function public.set_purchase_settings(p_tenant uuid, p_unit uuid, p_threshold bigint) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.stock_gate(p_tenant, p_unit, 'finance.reverse');
  if p_threshold is not null and p_threshold not between 0 and 1000000000000 then
    raise exception 'invalid threshold' using errcode = '22023';
  end if;
  insert into public.purchase_settings (tenant_id, unit_id, approval_threshold_cents)
  values (p_tenant, p_unit, p_threshold)
  on conflict (tenant_id, unit_id) do update set approval_threshold_cents = excluded.approval_threshold_cents, updated_at = now();
  perform app.audit(p_tenant, 'purchase_settings_changed', 'purchase_settings', p_unit::text, null, null, 'alçada de compra alterada');
end $$;

-- ───────────────────────── Necessidade de compra (previsão a partir do consumo real) ─────────────────────────
-- Consumo diário = baixas por venda/serviço (menos devoluções) dos últimos 60 dias. Ponto de pedido = maior entre o mínimo
-- e o consumo durante o prazo do melhor fornecedor (7 dias sem fornecedor). Compra sugerida leva a posição (saldo + o que já
-- está pedido) até o máximo, ou até prazo + horizonte de consumo. Excesso = saldo acima de três vezes essa cobertura.
create function public.purchase_needs(p_tenant uuid, p_unit uuid, p_horizon int default 30) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'stock.read', p_unit) or not app.module_enabled(p_tenant, 'inventory') then
    raise exception 'permission stock.read required' using errcode = '42501';
  end if;
  if p_horizon is null or p_horizon not between 1 and 180 then
    raise exception 'invalid horizon' using errcode = '22023';
  end if;
  return coalesce((select jsonb_agg(to_jsonb(x) order by (x.status = 'needs') desc, x.days_cover nulls last, x.name) from (
    select y.*,
      case when y.avg_daily > 0 or y.min_qty > 0 then
             case when y.on_hand + y.on_order <= y.reorder_point then 'needs'
                  when y.avg_daily > 0 and y.on_hand > greatest(coalesce(y.max_qty, 0), y.avg_daily * (y.lead_days + p_horizon) * 3)
                       then 'excess'
                  else 'ok' end
           else 'ok' end as status,
      case when y.avg_daily > 0 then round(y.on_hand / y.avg_daily, 1) end as days_cover,
      greatest(ceil(greatest(y.target - (y.on_hand + y.on_order), 0)), case when y.on_hand + y.on_order <= y.reorder_point
               then coalesce(y.best_min_order, 0) else 0 end) as suggested_qty,
      case when y.avg_daily > 0 and y.on_hand > greatest(coalesce(y.max_qty, 0), y.avg_daily * (y.lead_days + p_horizon) * 3)
           then round((y.on_hand - greatest(coalesce(y.max_qty, 0), y.avg_daily * (y.lead_days + p_horizon) * 3)) * y.avg_cost_cents)
      end::bigint as excess_cents
    from (
      select z.*, greatest(z.min_qty, z.avg_daily * z.lead_days) as reorder_point,
             coalesce(z.max_qty, greatest(z.avg_daily * (z.lead_days + p_horizon), z.min_qty * 2)) as target
      from (
        select i.id as stock_item_id, c.name, i.on_hand, coalesce(r.min_qty, 0) as min_qty, r.max_qty,
               coalesce(r.avg_cost_cents, 0) as avg_cost_cents, r.last_cost_cents,
               round(coalesce(u.used, 0) / 60.0, 4) as avg_daily,
               coalesce(o.pending, 0) as on_order,
               b.supplier_id as best_supplier_id, b.supplier_name as best_supplier, b.unit_cost_cents as best_cost_cents,
               b.min_order_qty as best_min_order, coalesce(b.lead, 7) as lead_days,
               b.second_cost_cents
        from public.stock_items i
        join public.catalog_items c on c.tenant_id = i.tenant_id and c.id = i.catalog_item_id
        left join public.stock_rules r on r.tenant_id = i.tenant_id and r.unit_id = i.unit_id and r.stock_item_id = i.id
        left join lateral (
          select greatest(-sum(m.delta), 0) as used from public.stock_movements m
          where m.tenant_id = i.tenant_id and m.unit_id = i.unit_id and m.stock_item_id = i.id
            and m.reason in ('sale', 'consumption', 'return') and m.created_at >= now() - interval '60 days') u on true
        left join lateral (
          select coalesce(sum(oi.qty - oi.received_qty), 0) as pending
          from public.purchase_order_items oi
          join public.purchase_orders po on po.tenant_id = oi.tenant_id and po.unit_id = oi.unit_id and po.id = oi.order_id
          where oi.tenant_id = i.tenant_id and oi.unit_id = i.unit_id and oi.stock_item_id = i.id
            and po.status in ('pending_approval', 'approved', 'sent', 'partial')) o on true
        left join lateral (
          select si.supplier_id, s.name as supplier_name, si.unit_cost_cents, si.min_order_qty,
                 coalesce(si.lead_time_days, s.lead_time_days) as lead,
                 (select min(si2.unit_cost_cents) from public.supplier_items si2
                   join public.suppliers s2 on s2.tenant_id = si2.tenant_id and s2.unit_id = si2.unit_id and s2.id = si2.supplier_id
                  where si2.tenant_id = i.tenant_id and si2.unit_id = i.unit_id and si2.stock_item_id = i.id
                    and s2.active and si2.supplier_id <> si.supplier_id) as second_cost_cents
          from public.supplier_items si
          join public.suppliers s on s.tenant_id = si.tenant_id and s.unit_id = si.unit_id and s.id = si.supplier_id and s.active
          where si.tenant_id = i.tenant_id and si.unit_id = i.unit_id and si.stock_item_id = i.id
          order by si.unit_cost_cents, coalesce(si.lead_time_days, s.lead_time_days), s.id limit 1) b on true
        where i.tenant_id = p_tenant and i.unit_id = p_unit) z) y) x
    limit 500), '[]'::jsonb);
end $$;

-- ───────────────────────── Pedido de cotação, cotações, comparação ─────────────────────────
create function public.create_purchase_request(p_tenant uuid, p_unit uuid, p_items jsonb, p_note text, p_key text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid; e jsonb; v_item uuid; v_qty numeric; v_seen uuid[] := '{}';
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  if p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or (p_note is not null and length(p_note) > 300)
     or p_items is null or jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) not between 1 and 100 then
    raise exception 'invalid request' using errcode = '22023';
  end if;
  select r.id into v_id from public.purchase_requests r where r.tenant_id = p_tenant and r.idempotency_key = p_key;
  if found then return v_id; end if;
  insert into public.purchase_requests (tenant_id, unit_id, note, idempotency_key, created_by)
  values (p_tenant, p_unit, nullif(btrim(p_note), ''), p_key, app.uid()) returning id into v_id;
  for e in select value from jsonb_array_elements(p_items) loop
    v_item := app.try_uuid(e ->> 'stock_item');
    v_qty := app.try_qty(e ->> 'qty');
    if v_item is null or v_qty is null or v_item = any (v_seen)
       or not exists (select 1 from public.stock_items i where i.tenant_id = p_tenant and i.unit_id = p_unit and i.id = v_item) then
      raise exception 'invalid request item' using errcode = '22023';
    end if;
    v_seen := v_seen || v_item;
    insert into public.purchase_request_items (tenant_id, unit_id, request_id, stock_item_id, qty)
    values (p_tenant, p_unit, v_id, v_item, v_qty);
  end loop;
  perform app.audit(p_tenant, 'purchase_request_created', 'purchase_requests', v_id::text, null, null, 'pedido de cotação criado');
  return v_id;
end $$;

-- cotação de um fornecedor para o pedido (refazer substitui a anterior, enquanto o pedido está aberto)
create function public.add_purchase_quote(p_tenant uuid, p_unit uuid, p_request uuid, p_supplier uuid, p_lead int,
                                          p_valid_until date, p_note text, p_items jsonb) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_req public.purchase_requests; v_q uuid; e jsonb; v_ri uuid; v_cost bigint; v_seen uuid[] := '{}';
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  if p_lead is null or p_lead not between 0 and 120 or (p_note is not null and length(p_note) > 300)
     or p_items is null or jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) not between 1 and 100 then
    raise exception 'invalid quote' using errcode = '22023';
  end if;
  select * into v_req from public.purchase_requests r where r.tenant_id = p_tenant and r.unit_id = p_unit and r.id = p_request for update;
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  if v_req.status <> 'open' then raise exception 'request is closed' using errcode = '23514'; end if;
  if not exists (select 1 from public.suppliers s where s.tenant_id = p_tenant and s.unit_id = p_unit and s.id = p_supplier and s.active) then
    raise exception 'unknown or inactive supplier' using errcode = '22023';
  end if;
  delete from public.purchase_quote_items qi using public.purchase_quotes q
   where q.tenant_id = p_tenant and q.unit_id = p_unit and q.request_id = p_request and q.supplier_id = p_supplier
     and qi.tenant_id = q.tenant_id and qi.quote_id = q.id;
  delete from public.purchase_quotes where tenant_id = p_tenant and unit_id = p_unit and request_id = p_request and supplier_id = p_supplier;
  insert into public.purchase_quotes (tenant_id, unit_id, request_id, supplier_id, lead_time_days, valid_until, note, created_by)
  values (p_tenant, p_unit, p_request, p_supplier, p_lead, p_valid_until, nullif(btrim(p_note), ''), app.uid()) returning id into v_q;
  for e in select value from jsonb_array_elements(p_items) loop
    v_ri := app.try_uuid(e ->> 'request_item');
    v_cost := app.try_cents(e ->> 'unit_cost_cents');
    if v_ri is null or v_cost is null or v_ri = any (v_seen)
       or not exists (select 1 from public.purchase_request_items ri where ri.tenant_id = p_tenant and ri.unit_id = p_unit
                      and ri.request_id = p_request and ri.id = v_ri) then
      raise exception 'invalid quote item' using errcode = '22023';
    end if;
    v_seen := v_seen || v_ri;
    insert into public.purchase_quote_items (tenant_id, unit_id, quote_id, request_item_id, unit_cost_cents)
    values (p_tenant, p_unit, v_q, v_ri, v_cost);
  end loop;
  return v_q;
end $$;

create function public.compare_purchase_quotes(p_tenant uuid, p_unit uuid, p_request uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v jsonb;
begin
  if p_unit is null or not app.has_perm(p_tenant, 'stock.read', p_unit) or not app.module_enabled(p_tenant, 'inventory') then
    raise exception 'permission stock.read required' using errcode = '42501';
  end if;
  if not exists (select 1 from public.purchase_requests r where r.tenant_id = p_tenant and r.unit_id = p_unit and r.id = p_request) then
    raise exception 'unknown request' using errcode = '22023';
  end if;
  with items as (
    select ri.id as request_item_id, ri.stock_item_id, ri.qty, c.name, coalesce(sr.avg_cost_cents, 0) as reference_cost_cents
      from public.purchase_request_items ri
      join public.stock_items si on si.tenant_id = ri.tenant_id and si.unit_id = ri.unit_id and si.id = ri.stock_item_id
      join public.catalog_items c on c.tenant_id = si.tenant_id and c.id = si.catalog_item_id
      left join public.stock_rules sr on sr.tenant_id = ri.tenant_id and sr.unit_id = ri.unit_id and sr.stock_item_id = ri.stock_item_id
     where ri.tenant_id = p_tenant and ri.unit_id = p_unit and ri.request_id = p_request),
  offers as (
    select qi.request_item_id, q.id as quote_id, q.supplier_id, s.name as supplier_name, q.lead_time_days, qi.unit_cost_cents,
           row_number() over (partition by qi.request_item_id order by qi.unit_cost_cents, q.lead_time_days, q.supplier_id) as rk
      from public.purchase_quote_items qi
      join public.purchase_quotes q on q.tenant_id = qi.tenant_id and q.unit_id = qi.unit_id and q.id = qi.quote_id
      join public.suppliers s on s.tenant_id = q.tenant_id and s.unit_id = q.unit_id and s.id = q.supplier_id
     where qi.tenant_id = p_tenant and qi.unit_id = p_unit and q.request_id = p_request),
  per_supplier as (
    select o.supplier_id, o.supplier_name, count(*) as covered, sum(o.unit_cost_cents * i.qty)::bigint as total_cents
      from offers o join items i using (request_item_id) group by 1, 2),
  best as (select o.request_item_id, o.unit_cost_cents, i.qty from offers o join items i using (request_item_id) where o.rk = 1),
  worst as (select o.request_item_id, max(o.unit_cost_cents) as unit_cost_cents from offers o group by 1)
  select jsonb_build_object(
    'items', coalesce((select jsonb_agg(jsonb_build_object(
        'request_item_id', i.request_item_id, 'stock_item_id', i.stock_item_id, 'name', i.name, 'qty', i.qty,
        'reference_cost_cents', i.reference_cost_cents,
        'offers', coalesce((select jsonb_agg(jsonb_build_object('quote_id', o.quote_id, 'supplier_id', o.supplier_id,
              'supplier_name', o.supplier_name, 'lead_time_days', o.lead_time_days, 'unit_cost_cents', o.unit_cost_cents,
              'best', o.rk = 1) order by o.rk) from offers o where o.request_item_id = i.request_item_id), '[]'::jsonb))
        order by i.name) from items i), '[]'::jsonb),
    'suppliers', coalesce((select jsonb_agg(jsonb_build_object('supplier_id', p.supplier_id, 'supplier_name', p.supplier_name,
        'covers_all', p.covered = (select count(*) from items), 'total_cents', p.total_cents) order by p.total_cents) from per_supplier p), '[]'::jsonb),
    'all_covered', (select count(*) from items) > 0 and (select count(*) from items) = (select count(distinct request_item_id) from offers),
    'best_combination_cents', (select sum(b.unit_cost_cents * b.qty)::bigint from best b),
    'best_single_cents', (select min(p.total_cents) from per_supplier p where p.covered = (select count(*) from items)),
    'savings_vs_worst_cents', (select sum((w.unit_cost_cents - b.unit_cost_cents) * b.qty)::bigint from best b join worst w using (request_item_id)))
  into v;
  return v;
end $$;

-- ───────────────────────── Pedido de compra ─────────────────────────
-- Cria o pedido e aplica a alçada. Chamada só pelas funções públicas, que já fizeram a checagem de permissão.
create function app.create_order(p_tenant uuid, p_unit uuid, p_supplier uuid, p_request uuid, p_items jsonb, p_expected date,
                                 p_key text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_id uuid; e jsonb; v_item uuid; v_qty numeric; v_cost bigint; v_total numeric := 0; v_seen uuid[] := '{}';
  v_thr bigint; v_status text; v_today date := app.tenant_today(p_tenant);
begin
  if p_items is null or jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) not between 1 and 100
     or (p_expected is not null and (p_expected < v_today - 1 or p_expected > v_today + 365)) then
    raise exception 'invalid order' using errcode = '22023';
  end if;
  if not exists (select 1 from public.suppliers s where s.tenant_id = p_tenant and s.unit_id = p_unit and s.id = p_supplier and s.active) then
    raise exception 'unknown or inactive supplier' using errcode = '22023';
  end if;
  insert into public.purchase_orders (tenant_id, unit_id, supplier_id, request_id, status, total_cents, expected_on, idempotency_key, created_by)
  values (p_tenant, p_unit, p_supplier, p_request, 'pending_approval', 1, p_expected, p_key, app.uid()) returning id into v_id;
  for e in select value from jsonb_array_elements(p_items) loop
    v_item := app.try_uuid(e ->> 'stock_item');
    v_qty := app.try_qty(e ->> 'qty');
    v_cost := app.try_cents(e ->> 'unit_cost_cents');
    if v_item is null or v_qty is null or v_cost is null or v_item = any (v_seen)
       or not exists (select 1 from public.stock_items i where i.tenant_id = p_tenant and i.unit_id = p_unit and i.id = v_item) then
      raise exception 'invalid order item' using errcode = '22023';
    end if;
    v_seen := v_seen || v_item;
    insert into public.purchase_order_items (tenant_id, unit_id, order_id, stock_item_id, qty, unit_cost_cents, reference_cost_cents)
    values (p_tenant, p_unit, v_id, v_item, v_qty, v_cost,
            coalesce((select r.avg_cost_cents from public.stock_rules r where r.tenant_id = p_tenant and r.unit_id = p_unit
                       and r.stock_item_id = v_item), 0));
    v_total := v_total + round(v_qty * v_cost);
  end loop;
  if v_total < 1 or v_total > 1000000000000 then raise exception 'invalid order total' using errcode = '22023'; end if;
  select s.approval_threshold_cents into v_thr from public.purchase_settings s where s.tenant_id = p_tenant and s.unit_id = p_unit;
  v_status := case when v_thr is not null and v_total > v_thr then 'pending_approval' else 'approved' end;
  update public.purchase_orders set total_cents = v_total::bigint, status = v_status,
         approved_by = case when v_status = 'approved' then app.uid() end,
         approved_at = case when v_status = 'approved' then now() end
   where tenant_id = p_tenant and id = v_id;
  perform app.audit(p_tenant, 'purchase_order_created', 'purchase_orders', v_id::text, null, null, 'pedido de compra criado');
  return v_id;
end $$;
revoke all on function app.create_order(uuid, uuid, uuid, uuid, jsonb, date, text) from public, anon, authenticated;

create function public.create_purchase_order(p_tenant uuid, p_unit uuid, p_supplier uuid, p_items jsonb, p_expected date,
                                             p_key text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid; v_old public.purchase_orders;
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  if p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then raise exception 'invalid order' using errcode = '22023'; end if;
  select * into v_old from public.purchase_orders o where o.tenant_id = p_tenant and o.idempotency_key = p_key;
  if found then
    if v_old.unit_id <> p_unit or v_old.supplier_id <> p_supplier then
      raise exception 'idempotency key reused for another order' using errcode = '22023';
    end if;
    return v_old.id;
  end if;
  v_id := app.create_order(p_tenant, p_unit, p_supplier, null, p_items, p_expected, p_key);
  return v_id;
end $$;

-- Adjudica o pedido de cotação: um pedido de compra por fornecedor. Sem escolhas, leva o menor preço por item
-- (empate: menor prazo). Todo item precisa de uma cotação.
create function public.award_purchase_request(p_tenant uuid, p_unit uuid, p_request uuid, p_choices jsonb default null,
                                              p_expected date default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  v_req public.purchase_requests; v_orders jsonb := '[]'::jsonb; r record; v_items jsonb; v_o uuid; c jsonb; v_cnt int;
  v_items_n int; v_chosen int := 0; v_pick jsonb := '[]'::jsonb; v_one jsonb;
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  select * into v_req from public.purchase_requests x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_request for update;
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  if v_req.status <> 'open' then raise exception 'request is closed' using errcode = '23514'; end if;
  select count(*) into v_items_n from public.purchase_request_items ri where ri.tenant_id = p_tenant and ri.unit_id = p_unit and ri.request_id = p_request;
  if p_choices is null then
    select coalesce(jsonb_agg(jsonb_build_object('item', x.request_item_id, 'supplier', x.supplier_id, 'cost', x.cost)), '[]'::jsonb) into v_pick
      from (select distinct on (qi.request_item_id) qi.request_item_id, q.supplier_id, qi.unit_cost_cents as cost
              from public.purchase_quote_items qi
              join public.purchase_quotes q on q.tenant_id = qi.tenant_id and q.unit_id = qi.unit_id and q.id = qi.quote_id
              join public.suppliers s on s.tenant_id = q.tenant_id and s.unit_id = q.unit_id and s.id = q.supplier_id and s.active
             where qi.tenant_id = p_tenant and qi.unit_id = p_unit and q.request_id = p_request
             order by qi.request_item_id, qi.unit_cost_cents, q.lead_time_days, q.supplier_id) x;
  else
    if jsonb_typeof(p_choices) <> 'array' or jsonb_array_length(p_choices) > 100 then
      raise exception 'invalid choices' using errcode = '22023';
    end if;
    for c in select value from jsonb_array_elements(p_choices) loop
      select jsonb_build_object('item', qi.request_item_id, 'supplier', q.supplier_id, 'cost', qi.unit_cost_cents) into v_one
        from public.purchase_quote_items qi
        join public.purchase_quotes q on q.tenant_id = qi.tenant_id and q.unit_id = qi.unit_id and q.id = qi.quote_id
        join public.suppliers s on s.tenant_id = q.tenant_id and s.unit_id = q.unit_id and s.id = q.supplier_id and s.active
       where qi.tenant_id = p_tenant and qi.unit_id = p_unit and q.request_id = p_request
         and qi.request_item_id = app.try_uuid(c ->> 'request_item') and q.id = app.try_uuid(c ->> 'quote');
      if v_one is null then raise exception 'choice does not match a quote' using errcode = '22023'; end if;
      if exists (select 1 from jsonb_array_elements(v_pick) e where e ->> 'item' = v_one ->> 'item') then
        raise exception 'item chosen twice' using errcode = '22023';
      end if;
      v_pick := v_pick || v_one;
    end loop;
  end if;
  v_chosen := jsonb_array_length(v_pick);
  if v_chosen <> v_items_n then raise exception 'every item needs a quote' using errcode = '22023'; end if;
  for r in select distinct (e ->> 'supplier')::uuid as supplier_id from jsonb_array_elements(v_pick) e loop
    select jsonb_agg(jsonb_build_object('stock_item', ri.stock_item_id, 'qty', ri.qty, 'unit_cost_cents', (e ->> 'cost')::bigint))
      into v_items
      from jsonb_array_elements(v_pick) e
      join public.purchase_request_items ri on ri.tenant_id = p_tenant and ri.unit_id = p_unit and ri.id = (e ->> 'item')::uuid
     where (e ->> 'supplier')::uuid = r.supplier_id;
    v_o := app.create_order(p_tenant, p_unit, r.supplier_id, p_request, v_items, p_expected, null);
    v_orders := v_orders || to_jsonb(v_o);
  end loop;
  update public.purchase_requests set status = 'awarded' where tenant_id = p_tenant and id = p_request;
  perform app.audit(p_tenant, 'purchase_request_awarded', 'purchase_requests', p_request::text, null, null, 'cotação adjudicada');
  return jsonb_build_object('orders', v_orders);
end $$;

create function public.cancel_purchase_request(p_tenant uuid, p_unit uuid, p_request uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.purchase_requests;
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  select * into v from public.purchase_requests x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_request for update;
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  if v.status = 'cancelled' then return; end if;
  if v.status <> 'open' then raise exception 'request is closed' using errcode = '23514'; end if;
  update public.purchase_requests set status = 'cancelled' where tenant_id = p_tenant and id = p_request;
end $$;

-- Aprovação por alçada: quem criou o pedido não o aprova quando ele passou do limite.
create function public.approve_purchase_order(p_tenant uuid, p_unit uuid, p_order uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare o public.purchase_orders;
begin
  perform app.stock_gate(p_tenant, p_unit, 'finance.write');
  select * into o from public.purchase_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order for update;
  if not found then raise exception 'unknown order' using errcode = '22023'; end if;
  if o.status <> 'pending_approval' then raise exception 'order is not waiting for approval' using errcode = '23514'; end if;
  if o.created_by is not distinct from app.uid() then
    raise exception 'a second person must approve this order' using errcode = '23514';
  end if;
  update public.purchase_orders set status = 'approved', approved_by = app.uid(), approved_at = now()
   where tenant_id = p_tenant and id = p_order;
  perform app.audit(p_tenant, 'purchase_order_approved', 'purchase_orders', p_order::text, null, null, 'pedido aprovado');
end $$;

create function public.send_purchase_order(p_tenant uuid, p_unit uuid, p_order uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare o public.purchase_orders;
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  select * into o from public.purchase_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order for update;
  if not found then raise exception 'unknown order' using errcode = '22023'; end if;
  if o.status = 'sent' then return; end if;
  if o.status <> 'approved' then raise exception 'only an approved order is sent' using errcode = '23514'; end if;
  update public.purchase_orders set status = 'sent', sent_at = now() where tenant_id = p_tenant and id = p_order;
end $$;

-- Cancela (sem recebimento) ou encerra (com recebimento parcial: o resto deixa de ser esperado)
create function public.close_purchase_order(p_tenant uuid, p_unit uuid, p_order uuid, p_reason text) returns text
language plpgsql security definer set search_path = '' as
$$
declare o public.purchase_orders; v_status text;
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  if p_reason is null or length(btrim(p_reason)) not between 3 and 200 then
    raise exception 'a reason is required' using errcode = '22023';
  end if;
  select * into o from public.purchase_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order for update;
  if not found then raise exception 'unknown order' using errcode = '22023'; end if;
  if o.status in ('cancelled', 'closed') then return o.status; end if;
  if o.status = 'received' then raise exception 'order is already fully received' using errcode = '23514'; end if;
  v_status := case when o.status = 'partial' then 'closed' else 'cancelled' end;
  update public.purchase_orders set status = v_status, closed_at = now(), close_reason = btrim(p_reason)
   where tenant_id = p_tenant and id = p_order;
  perform app.audit(p_tenant, 'purchase_order_' || v_status, 'purchase_orders', p_order::text, null, null, btrim(p_reason));
  return v_status;
end $$;

-- ───────────────────────── Recebimento → estoque ─────────────────────────
create function public.receive_purchase_order(p_tenant uuid, p_unit uuid, p_order uuid, p_items jsonb, p_received_on date,
                                              p_invoice text, p_invoice_total bigint, p_key text, p_note text default null)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  o public.purchase_orders; v_old public.purchase_receipts; v_rid uuid := gen_random_uuid(); e jsonb; oi public.purchase_order_items;
  v_ois uuid[] := '{}'; v_oi uuid; v_qty numeric; v_cost bigint; v_goods numeric := 0; v_var numeric := 0; v_n int := 0;
  v_today date := app.tenant_today(p_tenant); v_on_hand numeric; v_avg bigint; v_new_avg bigint; v_status text; v_open numeric;
  v_item_id uuid;
begin
  perform app.stock_gate(p_tenant, p_unit, 'stock.write');
  if p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or p_received_on is null or p_received_on > v_today
     or p_received_on < v_today - 366 or (p_invoice is not null and length(p_invoice) not between 1 and 60)
     or (p_invoice_total is not null and p_invoice_total not between 1 and 1000000000000)
     or (p_note is not null and length(p_note) > 200)
     or p_items is null or jsonb_typeof(p_items) <> 'array' or jsonb_array_length(p_items) not between 1 and 100 then
    raise exception 'invalid receipt' using errcode = '22023';
  end if;
  select * into v_old from public.purchase_receipts r where r.tenant_id = p_tenant and r.idempotency_key = p_key;
  if found then
    if v_old.unit_id <> p_unit or v_old.order_id <> p_order then
      raise exception 'idempotency key reused for another receipt' using errcode = '22023';
    end if;
    return jsonb_build_object('receipt', v_old.id, 'goods_cents', v_old.goods_cents, 'replayed', true);
  end if;
  select * into o from public.purchase_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order for update;
  if not found then raise exception 'unknown order' using errcode = '22023'; end if;
  -- outra chamada com a mesma chave pode ter vencido a espera pelo travamento
  select * into v_old from public.purchase_receipts r where r.tenant_id = p_tenant and r.idempotency_key = p_key;
  if found then return jsonb_build_object('receipt', v_old.id, 'goods_cents', v_old.goods_cents, 'replayed', true); end if;
  if o.status not in ('approved', 'sent', 'partial') then
    raise exception 'order cannot receive goods in its current state' using errcode = '23514';
  end if;
  -- 1ª passada: valida (saldo do pedido, sem item repetido) e soma o valor das mercadorias
  for e in select value from jsonb_array_elements(p_items) loop
    v_oi := app.try_uuid(e ->> 'order_item');
    v_qty := app.try_qty(e ->> 'qty');
    v_cost := case when e ->> 'unit_cost_cents' is null then null else app.try_cents(e ->> 'unit_cost_cents') end;
    if v_oi is null or v_qty is null or v_oi = any (v_ois) or (e ->> 'unit_cost_cents' is not null and v_cost is null) then
      raise exception 'invalid receipt item' using errcode = '22023';
    end if;
    v_ois := v_ois || v_oi;
    select * into oi from public.purchase_order_items i
     where i.tenant_id = p_tenant and i.unit_id = p_unit and i.order_id = p_order and i.id = v_oi for update;
    if not found then raise exception 'item does not belong to this order' using errcode = '22023'; end if;
    v_open := oi.qty - oi.received_qty;
    if v_qty > v_open then raise exception 'quantity exceeds what is still open on the order' using errcode = '23514'; end if;
    v_goods := v_goods + round(v_qty * coalesce(v_cost, oi.unit_cost_cents));
    v_var := v_var + round(v_qty * (coalesce(v_cost, oi.unit_cost_cents) - oi.unit_cost_cents));
  end loop;
  insert into public.purchase_receipts (tenant_id, unit_id, id, order_id, received_on, invoice_number, invoice_total_cents,
                                        goods_cents, variance_cents, idempotency_key, note, created_by)
  values (p_tenant, p_unit, v_rid, p_order, p_received_on, nullif(btrim(p_invoice), ''), p_invoice_total, v_goods::bigint,
          v_var::bigint, p_key, nullif(btrim(p_note), ''), app.uid());
  -- 2ª passada: grava item, movimento de estoque (entrada), custo médio e saldo do pedido
  for e in select value from jsonb_array_elements(p_items) loop
    v_oi := app.try_uuid(e ->> 'order_item');
    v_qty := app.try_qty(e ->> 'qty');
    select * into oi from public.purchase_order_items i where i.tenant_id = p_tenant and i.unit_id = p_unit and i.id = v_oi;
    v_cost := coalesce(app.try_cents(e ->> 'unit_cost_cents'), oi.unit_cost_cents);
    v_item_id := gen_random_uuid();
    insert into public.purchase_receipt_items (tenant_id, unit_id, id, receipt_id, order_item_id, stock_item_id, qty, unit_cost_cents)
    values (p_tenant, p_unit, v_item_id, v_rid, oi.id, oi.stock_item_id, v_qty, v_cost);
    select i.on_hand into v_on_hand from public.stock_items i
     where i.tenant_id = p_tenant and i.unit_id = p_unit and i.id = oi.stock_item_id for update;
    select coalesce(r.avg_cost_cents, 0) into v_avg from public.stock_rules r
     where r.tenant_id = p_tenant and r.unit_id = p_unit and r.stock_item_id = oi.stock_item_id;
    v_avg := coalesce(v_avg, 0);
    v_new_avg := case when v_on_hand <= 0 or v_avg = 0 then v_cost
                      else round((v_on_hand * v_avg + v_qty * v_cost) / (v_on_hand + v_qty)) end;
    insert into public.stock_movements (tenant_id, unit_id, stock_item_id, delta, reason, source_type, source_id)
    values (p_tenant, p_unit, oi.stock_item_id, v_qty, 'receipt', 'purchase_receipt', v_item_id::text);
    insert into public.stock_rules (tenant_id, unit_id, stock_item_id, avg_cost_cents, last_cost_cents)
    values (p_tenant, p_unit, oi.stock_item_id, v_new_avg, v_cost)
    on conflict (tenant_id, unit_id, stock_item_id)
    do update set avg_cost_cents = excluded.avg_cost_cents, last_cost_cents = excluded.last_cost_cents, updated_at = now();
    update public.purchase_order_items set received_qty = received_qty + v_qty where tenant_id = p_tenant and id = oi.id;
    v_n := v_n + 1;
  end loop;
  v_status := case when exists (select 1 from public.purchase_order_items i where i.tenant_id = p_tenant and i.unit_id = p_unit
                                 and i.order_id = p_order and i.received_qty < i.qty) then 'partial' else 'received' end;
  update public.purchase_orders set status = v_status where tenant_id = p_tenant and id = p_order;
  perform app.audit(p_tenant, 'purchase_received', 'purchase_orders', p_order::text, null, null, 'mercadoria recebida');
  return jsonb_build_object('receipt', v_rid, 'goods_cents', v_goods::bigint, 'variance_cents', v_var::bigint,
                            'invoice_diff_cents', case when p_invoice_total is null then null else p_invoice_total - v_goods::bigint end,
                            'order_status', v_status, 'items', v_n, 'replayed', false);
end $$;

-- ───────────────────────── Contas a pagar ─────────────────────────
-- Lança o recebimento como contas a pagar (valor da nota, se informada; senão o das mercadorias), em 1 a 12 parcelas.
create function public.bill_purchase_receipt(p_tenant uuid, p_unit uuid, p_receipt uuid, p_installments int default 1,
                                             p_first_due date default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  r public.purchase_receipts; o public.purchase_orders; s public.suppliers; v_le uuid; v_total bigint; v_part bigint;
  v_today date := app.tenant_today(p_tenant); v_ids jsonb := '[]'::jsonb; v_id uuid; i int; v_due date;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_installments is null or p_installments not between 1 and 12 then
    raise exception 'invalid installments' using errcode = '22023';
  end if;
  select * into r from public.purchase_receipts x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_receipt;
  if not found then raise exception 'unknown receipt' using errcode = '22023'; end if;
  -- serializa com outra cobrança do mesmo recebimento
  select * into o from public.purchase_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = r.order_id for update;
  select * into s from public.suppliers x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = o.supplier_id;
  if exists (select 1 from public.payables p where p.tenant_id = p_tenant and p.unit_id = p_unit and p.receipt_id = r.id
             and p.status <> 'cancelled') then
    raise exception 'receipt already billed' using errcode = '23514';
  end if;
  v_due := coalesce(p_first_due, r.received_on + s.payment_terms_days);
  if v_due < v_today - 366 or v_due > v_today + 1830 then raise exception 'invalid due date' using errcode = '22023'; end if;
  v_total := coalesce(r.invoice_total_cents, r.goods_cents);
  if v_total < 1 then raise exception 'nothing to bill' using errcode = '22023'; end if;
  if v_total < p_installments then raise exception 'invalid installments' using errcode = '22023'; end if;
  select u.legal_entity_id into v_le from public.units u where u.tenant_id = p_tenant and u.id = p_unit;
  v_part := v_total / p_installments;
  for i in 1..p_installments loop
    insert into public.payables (tenant_id, unit_id, legal_entity_id, supplier_id, receipt_id, source_type, title, total_cents,
                                 due_on, installment_no, installments, created_by)
    values (p_tenant, p_unit, v_le, s.id, r.id, 'receipt',
            left('Compra ' || s.name || coalesce(' NF ' || r.invoice_number, ''), 120),
            case when i = p_installments then v_total - v_part * (p_installments - 1) else v_part end,
            (v_due + ((i - 1) * interval '1 month'))::date, i, p_installments, app.uid())
    returning id into v_id;
    v_ids := v_ids || to_jsonb(v_id);
  end loop;
  perform app.audit(p_tenant, 'payable_opened', 'purchase_receipts', r.id::text, null, null, 'contas a pagar lançadas');
  return jsonb_build_object('payables', v_ids, 'total_cents', v_total,
                            'invoice_diff_cents', case when r.invoice_total_cents is null then null else r.invoice_total_cents - r.goods_cents end);
end $$;

create function public.open_payable(p_tenant uuid, p_unit uuid, p_supplier uuid, p_title text, p_total bigint, p_due date) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_le uuid; v_id uuid; v_today date := app.tenant_today(p_tenant);
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_title is null or length(btrim(p_title)) not between 2 and 120 or p_total is null
     or p_total not between 1 and 1000000000000 or p_due is null or p_due < v_today - 366 or p_due > v_today + 1830 then
    raise exception 'invalid payable' using errcode = '22023';
  end if;
  if p_supplier is not null and not exists (select 1 from public.suppliers s where s.tenant_id = p_tenant and s.unit_id = p_unit and s.id = p_supplier) then
    raise exception 'unknown supplier' using errcode = '22023';
  end if;
  select u.legal_entity_id into v_le from public.units u where u.tenant_id = p_tenant and u.id = p_unit;
  insert into public.payables (tenant_id, unit_id, legal_entity_id, supplier_id, source_type, title, total_cents, due_on, created_by)
  values (p_tenant, p_unit, v_le, p_supplier, 'manual', btrim(p_title), p_total, p_due, app.uid()) returning id into v_id;
  perform app.audit(p_tenant, 'payable_opened', 'payables', v_id::text, null, null, 'conta a pagar avulsa');
  return v_id;
end $$;

create function public.pay_payable(p_tenant uuid, p_unit uuid, p_payable uuid, p_amount bigint, p_method text, p_paid_on date,
                                   p_key text, p_note text default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  r public.payables; v_old public.payable_payments; v_id uuid := gen_random_uuid(); v_paid bigint; v_status text;
  v_today date := app.tenant_today(p_tenant);
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_amount is null or p_amount not between 1 and 1000000000000 or p_method is null
     or p_method not in ('cash', 'pix', 'card', 'transfer', 'boleto', 'other') or p_key is null
     or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or p_paid_on is null
     or p_paid_on > v_today or p_paid_on < v_today - 1830 or (p_note is not null and length(p_note) > 200) then
    raise exception 'invalid payment' using errcode = '22023';
  end if;
  select * into v_old from public.payable_payments p where p.tenant_id = p_tenant and p.idempotency_key = p_key;
  if found then
    if v_old.unit_id <> p_unit or v_old.payable_id <> p_payable or v_old.kind <> 'payment' or v_old.amount_cents <> p_amount then
      raise exception 'idempotency key reused for another payment' using errcode = '22023';
    end if;
    select * into r from public.payables x where x.tenant_id = p_tenant and x.id = p_payable;
    return jsonb_build_object('payment', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  select * into r from public.payables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_payable for update;
  if not found then raise exception 'unknown payable' using errcode = '22023'; end if;
  select * into v_old from public.payable_payments p where p.tenant_id = p_tenant and p.idempotency_key = p_key;
  if found then
    return jsonb_build_object('payment', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  if r.status in ('cancelled', 'paid') then raise exception 'payable is closed' using errcode = '23514'; end if;
  if p_amount > r.total_cents - r.paid_cents then raise exception 'amount exceeds the balance' using errcode = '23514'; end if;
  perform app.grant_write('ledger_entries', v_id, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, legal_entity_id, direction, amount_cents, currency, source_type, source_id)
  values (p_tenant, p_unit, v_id, r.legal_entity_id, 'out', p_amount, r.currency, 'payable_payment', v_id::text);
  perform app.consume_grant('ledger_entries', v_id, 'insert');
  insert into public.payable_payments (tenant_id, unit_id, id, payable_id, kind, amount_cents, method, paid_on, idempotency_key,
                                       ledger_entry_id, note, created_by)
  values (p_tenant, p_unit, v_id, r.id, 'payment', p_amount, p_method, p_paid_on, p_key, v_id, p_note, app.uid());
  v_paid := r.paid_cents + p_amount;
  v_status := case when v_paid = r.total_cents then 'paid' else 'partial' end;
  update public.payables set paid_cents = v_paid, status = v_status where tenant_id = p_tenant and id = r.id;
  perform app.audit(p_tenant, 'payable_paid', 'payables', r.id::text, null, null, 'pagamento registrado');
  return jsonb_build_object('payment', v_id, 'status', v_status, 'paid_cents', v_paid, 'replayed', false);
end $$;

create function public.reverse_payable_payment(p_tenant uuid, p_unit uuid, p_payment uuid, p_key text, p_note text default null)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  p public.payable_payments; r public.payables; v_old public.payable_payments; v_id uuid := gen_random_uuid();
  v_paid bigint; v_status text;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  if p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or (p_note is not null and length(p_note) > 200) then
    raise exception 'invalid reversal' using errcode = '22023';
  end if;
  select * into v_old from public.payable_payments x where x.tenant_id = p_tenant and x.idempotency_key = p_key;
  if found then
    if v_old.kind <> 'reversal' or v_old.reverses_id <> p_payment or v_old.unit_id <> p_unit then
      raise exception 'idempotency key reused for another reversal' using errcode = '22023';
    end if;
    select * into r from public.payables x where x.tenant_id = p_tenant and x.id = v_old.payable_id;
    return jsonb_build_object('reversal', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  select * into p from public.payable_payments x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_payment and x.kind = 'payment';
  if not found then raise exception 'unknown payment' using errcode = '22023'; end if;
  select * into r from public.payables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p.payable_id for update;
  if exists (select 1 from public.payable_payments x where x.tenant_id = p_tenant and x.reverses_id = p.id) then
    raise exception 'payment already reversed' using errcode = '23514';
  end if;
  perform app.grant_write('ledger_entries', v_id, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, legal_entity_id, direction, amount_cents, currency, source_type,
                                     source_id, reverses_id)
  values (p_tenant, p_unit, v_id, r.legal_entity_id, 'in', p.amount_cents, r.currency, 'payable_reversal', v_id::text, p.ledger_entry_id);
  perform app.consume_grant('ledger_entries', v_id, 'insert');
  insert into public.payable_payments (tenant_id, unit_id, id, payable_id, kind, amount_cents, method, paid_on, idempotency_key,
                                       ledger_entry_id, reverses_id, note, created_by)
  values (p_tenant, p_unit, v_id, r.id, 'reversal', p.amount_cents, p.method, app.tenant_today(p_tenant), p_key, v_id, p.id, p_note, app.uid());
  v_paid := r.paid_cents - p.amount_cents;
  v_status := case when r.status = 'cancelled' then 'cancelled' when v_paid = 0 then 'open' else 'partial' end;
  update public.payables set paid_cents = v_paid, status = v_status where tenant_id = p_tenant and id = r.id;
  perform app.audit(p_tenant, 'payable_reversed', 'payables', r.id::text, null, null, 'pagamento estornado');
  return jsonb_build_object('reversal', v_id, 'status', v_status, 'paid_cents', v_paid, 'replayed', false);
end $$;

create function public.cancel_payable(p_tenant uuid, p_unit uuid, p_payable uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare r public.payables;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_reason is null or length(btrim(p_reason)) not between 3 and 200 then
    raise exception 'a reason is required' using errcode = '22023';
  end if;
  select * into r from public.payables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_payable for update;
  if not found then raise exception 'unknown payable' using errcode = '22023'; end if;
  if r.status = 'cancelled' then return; end if;
  if r.paid_cents > 0 then raise exception 'reverse the payments before cancelling' using errcode = '23514'; end if;
  update public.payables set status = 'cancelled', cancelled_at = now(), cancel_reason = btrim(p_reason)
   where tenant_id = p_tenant and id = r.id;
  perform app.audit(p_tenant, 'payable_cancelled', 'payables', r.id::text, null, null, 'conta a pagar cancelada');
end $$;

-- ───────────────────────── Leituras ─────────────────────────
create function public.purchasing_overview(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'stock.read', p_unit) or not app.module_enabled(p_tenant, 'inventory') then
    raise exception 'permission stock.read required' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'today', app.tenant_today(p_tenant),
    'threshold_cents', (select s.approval_threshold_cents from public.purchase_settings s where s.tenant_id = p_tenant and s.unit_id = p_unit),
    'suppliers', coalesce((select jsonb_agg(jsonb_build_object('id', s.id, 'name', s.name, 'document', s.document, 'contact', s.contact,
        'payment_terms_days', s.payment_terms_days, 'lead_time_days', s.lead_time_days, 'active', s.active,
        'prices', coalesce((select jsonb_agg(jsonb_build_object('stock_item_id', si.stock_item_id, 'unit_cost_cents', si.unit_cost_cents,
            'min_order_qty', si.min_order_qty, 'lead_time_days', si.lead_time_days) order by si.stock_item_id)
          from public.supplier_items si where si.tenant_id = s.tenant_id and si.unit_id = s.unit_id and si.supplier_id = s.id), '[]'::jsonb))
        order by s.active desc, lower(s.name))
      from public.suppliers s where s.tenant_id = p_tenant and s.unit_id = p_unit), '[]'::jsonb),
    'items', coalesce((select jsonb_agg(jsonb_build_object('id', i.id, 'name', c.name, 'on_hand', i.on_hand,
        'min_qty', coalesce(r.min_qty, 0), 'max_qty', r.max_qty, 'avg_cost_cents', coalesce(r.avg_cost_cents, 0),
        'last_cost_cents', r.last_cost_cents) order by c.name)
      from public.stock_items i join public.catalog_items c on c.tenant_id = i.tenant_id and c.id = i.catalog_item_id
      left join public.stock_rules r on r.tenant_id = i.tenant_id and r.unit_id = i.unit_id and r.stock_item_id = i.id
      where i.tenant_id = p_tenant and i.unit_id = p_unit), '[]'::jsonb),
    'requests', coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from (
        select r.id, r.status, r.note, r.created_at,
               (select jsonb_agg(jsonb_build_object('id', ri.id, 'stock_item_id', ri.stock_item_id, 'qty', ri.qty, 'name', c.name) order by c.name)
                  from public.purchase_request_items ri
                  join public.stock_items si on si.tenant_id = ri.tenant_id and si.unit_id = ri.unit_id and si.id = ri.stock_item_id
                  join public.catalog_items c on c.tenant_id = si.tenant_id and c.id = si.catalog_item_id
                 where ri.tenant_id = r.tenant_id and ri.unit_id = r.unit_id and ri.request_id = r.id) as items,
               (select count(*) from public.purchase_quotes q where q.tenant_id = r.tenant_id and q.unit_id = r.unit_id and q.request_id = r.id) as quotes
          from public.purchase_requests r where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status = 'open'
         order by r.created_at desc limit 30) x), '[]'::jsonb),
    'orders', coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from (
        select o.id, o.status, o.total_cents, o.expected_on, o.created_at, o.approved_at, o.sent_at, o.close_reason,
               o.supplier_id, s.name as supplier_name, (o.created_by = app.uid()) as created_by_me,
               (select jsonb_agg(jsonb_build_object('id', oi.id, 'stock_item_id', oi.stock_item_id, 'name', c.name, 'qty', oi.qty,
                   'received_qty', oi.received_qty, 'unit_cost_cents', oi.unit_cost_cents, 'reference_cost_cents', oi.reference_cost_cents)
                   order by c.name)
                  from public.purchase_order_items oi
                  join public.stock_items si on si.tenant_id = oi.tenant_id and si.unit_id = oi.unit_id and si.id = oi.stock_item_id
                  join public.catalog_items c on c.tenant_id = si.tenant_id and c.id = si.catalog_item_id
                 where oi.tenant_id = o.tenant_id and oi.unit_id = o.unit_id and oi.order_id = o.id) as items
          from public.purchase_orders o
          join public.suppliers s on s.tenant_id = o.tenant_id and s.unit_id = o.unit_id and s.id = o.supplier_id
         where o.tenant_id = p_tenant and o.unit_id = p_unit
         order by o.created_at desc limit 100) x), '[]'::jsonb),
    'savings_cents', (select coalesce(sum(greatest(oi.reference_cost_cents - oi.unit_cost_cents, 0) * oi.qty), 0)::bigint
                        from public.purchase_order_items oi join public.purchase_orders o
                          on o.tenant_id = oi.tenant_id and o.unit_id = oi.unit_id and o.id = oi.order_id
                       where oi.tenant_id = p_tenant and oi.unit_id = p_unit and o.status not in ('cancelled', 'pending_approval')
                         and oi.reference_cost_cents > 0));
end $$;

create function public.payables_overview(p_tenant uuid, p_unit uuid, p_status text default null, p_limit int default 100) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_today date := app.tenant_today(p_tenant);
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  if p_status is not null and p_status not in ('open', 'partial', 'paid', 'cancelled', 'overdue') then
    raise exception 'invalid status' using errcode = '22023';
  end if;
  return jsonb_build_object(
    'today', v_today,
    'summary', (select jsonb_build_object(
        'to_pay_cents', coalesce(sum(p.total_cents - p.paid_cents) filter (where p.status in ('open', 'partial')), 0),
        'overdue_cents', coalesce(sum(p.total_cents - p.paid_cents) filter (where p.status in ('open', 'partial') and p.due_on < v_today), 0),
        'due_7_cents', coalesce(sum(p.total_cents - p.paid_cents) filter (where p.status in ('open', 'partial') and p.due_on between v_today and v_today + 7), 0),
        'due_30_cents', coalesce(sum(p.total_cents - p.paid_cents) filter (where p.status in ('open', 'partial') and p.due_on between v_today and v_today + 30), 0),
        'paid_cents', coalesce(sum(p.paid_cents) filter (where p.status <> 'cancelled'), 0))
      from public.payables p where p.tenant_id = p_tenant and p.unit_id = p_unit),
    'items', coalesce((select jsonb_agg(to_jsonb(x) order by x.due_on, x.created_at) from (
        select p.id, p.title, p.supplier_id, s.name as supplier_name, p.source_type, p.receipt_id, p.total_cents, p.paid_cents,
               p.currency, p.due_on, p.installment_no, p.installments, p.status,
               (p.status in ('open', 'partial') and p.due_on < v_today) as overdue, p.created_at,
               coalesce((select jsonb_agg(jsonb_build_object('id', pp.id, 'kind', pp.kind, 'amount_cents', pp.amount_cents,
                   'method', pp.method, 'paid_on', pp.paid_on, 'reverses_id', pp.reverses_id) order by pp.created_at)
                 from public.payable_payments pp where pp.tenant_id = p.tenant_id and pp.unit_id = p.unit_id and pp.payable_id = p.id), '[]'::jsonb) as payments
          from public.payables p
          left join public.suppliers s on s.tenant_id = p.tenant_id and s.unit_id = p.unit_id and s.id = p.supplier_id
         where p.tenant_id = p_tenant and p.unit_id = p_unit
           and (p_status is null or (p_status = 'overdue' and p.status in ('open', 'partial') and p.due_on < v_today) or p.status = p_status)
         order by p.due_on, p.created_at limit least(greatest(coalesce(p_limit, 100), 1), 500)) x), '[]'::jsonb),
    -- recebido e ainda sem conta a pagar: fila de trabalho do financeiro
    'unbilled', coalesce((select jsonb_agg(to_jsonb(x) order by x.received_on) from (
        select r.id, r.received_on, r.invoice_number, r.goods_cents, r.invoice_total_cents, r.variance_cents,
               s.name as supplier_name, s.payment_terms_days
          from public.purchase_receipts r
          join public.purchase_orders o on o.tenant_id = r.tenant_id and o.unit_id = r.unit_id and o.id = r.order_id
          join public.suppliers s on s.tenant_id = o.tenant_id and s.unit_id = o.unit_id and s.id = o.supplier_id
         where r.tenant_id = p_tenant and r.unit_id = p_unit
           and not exists (select 1 from public.payables p where p.tenant_id = r.tenant_id and p.unit_id = r.unit_id
                           and p.receipt_id = r.id and p.status <> 'cancelled')
         order by r.received_on limit 100) x), '[]'::jsonb));
end $$;

create function public.payables_report(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_today date := app.tenant_today(p_tenant);
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'aging', (select jsonb_build_object(
        'not_due', coalesce(sum(p.total_cents - p.paid_cents) filter (where p.due_on >= v_today), 0),
        'd1_30', coalesce(sum(p.total_cents - p.paid_cents) filter (where p.due_on < v_today and p.due_on >= v_today - 30), 0),
        'd31_60', coalesce(sum(p.total_cents - p.paid_cents) filter (where p.due_on < v_today - 30 and p.due_on >= v_today - 60), 0),
        'd61_90', coalesce(sum(p.total_cents - p.paid_cents) filter (where p.due_on < v_today - 60 and p.due_on >= v_today - 90), 0),
        'd90_plus', coalesce(sum(p.total_cents - p.paid_cents) filter (where p.due_on < v_today - 90), 0))
      from public.payables p where p.tenant_id = p_tenant and p.unit_id = p_unit and p.status in ('open', 'partial')),
    'by_supplier', coalesce((select jsonb_agg(to_jsonb(x) order by x.open_cents desc) from (
        select coalesce(s.name, '—') as supplier, sum(p.total_cents - p.paid_cents)::bigint as open_cents, count(*) as installments
          from public.payables p left join public.suppliers s on s.tenant_id = p.tenant_id and s.unit_id = p.unit_id and s.id = p.supplier_id
         where p.tenant_id = p_tenant and p.unit_id = p_unit and p.status in ('open', 'partial')
         group by 1 order by 2 desc limit 10) x), '[]'::jsonb));
end $$;

-- Conferência: pago = pagamentos − estornos; cada pagamento tem o seu lançamento (valor, moeda, direção)
create function public.payables_integrity(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'balance_mismatches', (select count(*) from public.payables p
       where p.tenant_id = p_tenant and p.unit_id = p_unit and p.paid_cents <> coalesce((select sum(case when pp.kind = 'payment'
         then pp.amount_cents else -pp.amount_cents end) from public.payable_payments pp
         where pp.tenant_id = p.tenant_id and pp.unit_id = p.unit_id and pp.payable_id = p.id), 0)),
    'ledger_mismatches', (select count(*) from public.payable_payments pp
       left join public.ledger_entries l on l.tenant_id = pp.tenant_id and l.unit_id = pp.unit_id and l.id = pp.ledger_entry_id
       where pp.tenant_id = p_tenant and pp.unit_id = p_unit
         and (l.id is null or l.amount_cents <> pp.amount_cents
              or l.direction <> case when pp.kind = 'payment' then 'out' else 'in' end)),
    'stock_mismatches', (select count(*) from public.purchase_order_items oi
       where oi.tenant_id = p_tenant and oi.unit_id = p_unit and oi.received_qty <> coalesce((select sum(ri.qty)
         from public.purchase_receipt_items ri where ri.tenant_id = oi.tenant_id and ri.unit_id = oi.unit_id
          and ri.order_item_id = oi.id), 0)));
end $$;

-- ───────────────────────── Caixa: entradas, saídas e saldo ─────────────────────────
create or replace function public.cash_report(p_tenant uuid, p_unit uuid, p_from date default null, p_to date default null) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_today date; v_from date; v_to date; v_received bigint; v_reversed bigint; v_paid bigint; v_paid_rev bigint;
  v_tz text := coalesce((select t.timezone from public.tenants t where t.id = p_tenant), 'America/Sao_Paulo');
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  v_today := app.tenant_today(p_tenant);
  v_from := coalesce(p_from, v_today - 29);
  v_to := coalesce(p_to, v_today);
  if v_from > v_to or v_to - v_from > 366 then raise exception 'invalid period' using errcode = '22023'; end if;
  select coalesce(sum(p.amount_cents) filter (where p.kind = 'payment'), 0), coalesce(sum(p.amount_cents) filter (where p.kind = 'reversal'), 0)
    into v_received, v_reversed
    from public.receivable_payments p where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to;
  select coalesce(sum(p.amount_cents) filter (where p.kind = 'payment'), 0), coalesce(sum(p.amount_cents) filter (where p.kind = 'reversal'), 0)
    into v_paid, v_paid_rev
    from public.payable_payments p where p.tenant_id = p_tenant and p.unit_id = p_unit and p.paid_on between v_from and v_to;
  return jsonb_build_object(
    'period', jsonb_build_object('from', v_from, 'to', v_to), 'today', v_today,
    'received_cents', v_received, 'reversed_cents', v_reversed,
    'paid_cents', v_paid, 'paid_reversed_cents', v_paid_rev,
    'net_cents', v_received - v_reversed - v_paid + v_paid_rev,
    'fees_cents', (select coalesce(sum(a.fee_cents), 0) from public.payment_attempts a
                    where a.tenant_id = p_tenant and a.unit_id = p_unit and a.status in ('confirmed', 'settled')
                      and (a.confirmed_at at time zone v_tz)::date between v_from and v_to),
    'by_day', coalesce((select jsonb_agg(to_jsonb(d) order by d.day) from (
        select p.received_on as day,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'payment'), 0) as received_cents,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'reversal'), 0) as reversed_cents
          from public.receivable_payments p
         where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to
         group by p.received_on) d), '[]'::jsonb),
    'paid_by_day', coalesce((select jsonb_agg(to_jsonb(d) order by d.day) from (
        select p.paid_on as day,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'payment'), 0) as paid_cents,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'reversal'), 0) as reversed_cents
          from public.payable_payments p
         where p.tenant_id = p_tenant and p.unit_id = p_unit and p.paid_on between v_from and v_to
         group by p.paid_on) d), '[]'::jsonb),
    'by_method', coalesce((select jsonb_agg(to_jsonb(m) order by m.method) from (
        select p.method,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'payment'), 0) as received_cents,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'reversal'), 0) as reversed_cents
          from public.receivable_payments p
         where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to
         group by p.method) m), '[]'::jsonb),
    'overdue_cents', (select coalesce(sum(r.total_cents - r.paid_cents), 0) from public.receivables r
                       where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status in ('open', 'partial') and r.due_on < v_today),
    'payables_overdue_cents', (select coalesce(sum(p.total_cents - p.paid_cents), 0) from public.payables p
                       where p.tenant_id = p_tenant and p.unit_id = p_unit and p.status in ('open', 'partial') and p.due_on < v_today),
    'forecast', coalesce((select jsonb_agg(to_jsonb(w) order by w.week_start) from (
        select date_trunc('week', r.due_on::timestamp)::date as week_start, sum(r.total_cents - r.paid_cents) as cents, count(*) as installments
          from public.receivables r
         where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status in ('open', 'partial')
           and r.due_on >= v_today and r.due_on < v_today + 56
         group by 1) w), '[]'::jsonb),
    'outflow_forecast', coalesce((select jsonb_agg(to_jsonb(w) order by w.week_start) from (
        select date_trunc('week', p.due_on::timestamp)::date as week_start, sum(p.total_cents - p.paid_cents) as cents, count(*) as installments
          from public.payables p
         where p.tenant_id = p_tenant and p.unit_id = p_unit and p.status in ('open', 'partial')
           and p.due_on >= v_today and p.due_on < v_today + 56
         group by 1) w), '[]'::jsonb));
end $$;

-- ───────────────────────── Permissões de execução ─────────────────────────
do $$
declare f text;
begin
  foreach f in array array[
    'public.upsert_supplier(uuid, uuid, uuid, text, text, text, int, int, boolean)',
    'public.set_supplier_price(uuid, uuid, uuid, uuid, bigint, numeric, int)',
    'public.set_stock_rule(uuid, uuid, uuid, numeric, numeric)',
    'public.set_purchase_settings(uuid, uuid, bigint)',
    'public.purchase_needs(uuid, uuid, int)',
    'public.create_purchase_request(uuid, uuid, jsonb, text, text)',
    'public.add_purchase_quote(uuid, uuid, uuid, uuid, int, date, text, jsonb)',
    'public.compare_purchase_quotes(uuid, uuid, uuid)',
    'public.create_purchase_order(uuid, uuid, uuid, jsonb, date, text)',
    'public.award_purchase_request(uuid, uuid, uuid, jsonb, date)',
    'public.cancel_purchase_request(uuid, uuid, uuid)',
    'public.approve_purchase_order(uuid, uuid, uuid)',
    'public.send_purchase_order(uuid, uuid, uuid)',
    'public.close_purchase_order(uuid, uuid, uuid, text)',
    'public.receive_purchase_order(uuid, uuid, uuid, jsonb, date, text, bigint, text, text)',
    'public.bill_purchase_receipt(uuid, uuid, uuid, int, date)',
    'public.open_payable(uuid, uuid, uuid, text, bigint, date)',
    'public.pay_payable(uuid, uuid, uuid, bigint, text, date, text, text)',
    'public.reverse_payable_payment(uuid, uuid, uuid, text, text)',
    'public.cancel_payable(uuid, uuid, uuid, text)',
    'public.purchasing_overview(uuid, uuid)',
    'public.payables_overview(uuid, uuid, text, int)',
    'public.payables_report(uuid, uuid)',
    'public.payables_integrity(uuid, uuid)',
    'public.cash_report(uuid, uuid, date, date)'] loop
    execute format('revoke all on function %s from public, anon, authenticated', f);
    execute format('grant execute on function %s to authenticated', f);
  end loop;
end $$;

-- ───────────────────────── Exportação da empresa: tabelas novas entram nas seções ─────────────────────────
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
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;
