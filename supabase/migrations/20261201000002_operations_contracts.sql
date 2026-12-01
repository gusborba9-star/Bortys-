-- Bortys · contratos mínimos do núcleo operacional (Roadmap §32.2) e regras críticas (§22-A).
-- Congela entidades, estados e invariantes. Telas e fluxos completos são da Onda 3.

insert into public.modules (key, name) values
  ('crm', 'Clientes, itens atendidos, catálogo e conversas'),
  ('sales', 'Solicitações e orçamentos'),
  ('scheduling', 'Agenda e capacidade'),
  ('service', 'Ordens de serviço'),
  ('inventory', 'Estoque'),
  ('finance', 'Financeiro operacional'),
  ('connect', 'Vínculos com sistemas externos');
insert into public.module_dependencies (module_key, depends_on) values
  ('sales', 'crm'), ('scheduling', 'crm'), ('service', 'crm'), ('inventory', 'crm');

-- ───────────────────────── cadastros ─────────────────────────

-- O cliente pertence a uma empresa legal; não é compartilhado com outra empresa da mesma conta.
create table public.customers (
  tenant_id  uuid not null references public.tenants (id),
  id         uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  name       text not null check (length(btrim(name)) between 1 and 200),
  phone      text check (length(phone) <= 40),
  email      text check (length(email) <= 254),
  status     text not null default 'active',
  created_at timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, legal_entity_id) references public.legal_entities (tenant_id, id)
);

-- Item atendido: animal, equipamento, veículo… sem verticalizar o núcleo.
create table public.customer_assets (
  tenant_id   uuid not null,
  id          uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  customer_id uuid not null,
  kind        text not null check (kind ~ '^[a-z_]{2,40}$'),
  label       text not null check (length(btrim(label)) between 1 and 200),
  attributes  jsonb not null default '{}' check (jsonb_typeof(attributes) = 'object'
                and pg_column_size(attributes) <= 8192),
  primary key (tenant_id, id),
  unique (tenant_id, customer_id, id),
  foreign key (tenant_id, legal_entity_id, customer_id)
    references public.customers (tenant_id, legal_entity_id, id)
);

create table public.catalog_items (
  tenant_id     uuid not null references public.tenants (id),
  id            uuid not null default gen_random_uuid(),
  kind          text not null check (kind in ('service', 'product')),
  name          text not null check (length(btrim(name)) between 1 and 200),
  price_cents   bigint not null check (price_cents between 0 and 1000000000000),
  duration_min  int check (duration_min between 1 and 10080),
  buffer_before int not null default 0 check (buffer_before between 0 and 1440),
  buffer_after  int not null default 0 check (buffer_after between 0 and 1440),
  active        boolean not null default true,
  primary key (tenant_id, id)
);

create table public.service_requests (
  tenant_id   uuid not null,
  unit_id     uuid not null,
  id          uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  customer_id uuid not null,
  asset_id    uuid,
  summary     text not null check (length(btrim(summary)) between 1 and 2000),
  -- origem do pedido (site, link, canal externo, marketplace...), para atribuição (Roadmap §34.1)
  source_channel text check (source_channel ~ '^[a-z_]{2,40}$'),
  status      text not null default 'new',
  created_at  timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, customer_id, id),
  foreign key (tenant_id, legal_entity_id, unit_id)
    references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, legal_entity_id, customer_id)
    references public.customers (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, customer_id, asset_id) references public.customer_assets (tenant_id, customer_id, id)
);

create table public.quotes (
  tenant_id   uuid not null,
  unit_id     uuid not null,
  id          uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  customer_id uuid not null,
  request_id  uuid,
  status      text not null default 'draft',
  currency    text not null default 'BRL' check (currency ~ '^[A-Z]{3}$'),
  total_cents bigint not null default 0 check (total_cents >= 0),
  valid_until timestamptz,
  approved_at timestamptz,  -- gravados pelo banco na aprovação; nunca mudam depois
  approved_by uuid,
  created_at  timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, unit_id, customer_id, id),
  foreign key (tenant_id, legal_entity_id, unit_id)
    references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, legal_entity_id, customer_id)
    references public.customers (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, unit_id, customer_id, request_id)
    references public.service_requests (tenant_id, unit_id, customer_id, id)
);

create table public.quote_lines (
  tenant_id        uuid not null,
  unit_id          uuid not null,
  id               uuid not null default gen_random_uuid(),
  quote_id         uuid not null,
  catalog_item_id  uuid,
  description      text not null check (length(btrim(description)) between 1 and 500),
  quantity         numeric(12, 3) not null check (quantity > 0),
  unit_price_cents bigint not null check (unit_price_cents between 0 and 1000000000000),
  primary key (tenant_id, id),
  foreign key (tenant_id, unit_id, quote_id) references public.quotes (tenant_id, unit_id, id),
  foreign key (tenant_id, catalog_item_id) references public.catalog_items (tenant_id, id)
);

-- ───────────────────────── agenda ─────────────────────────

create table public.resources (
  tenant_id uuid not null,
  unit_id   uuid not null,
  id        uuid not null default gen_random_uuid(),
  name      text not null check (length(btrim(name)) between 1 and 200),
  active    boolean not null default true,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);

create table public.bookings (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  resource_id     uuid not null,
  customer_id     uuid not null,
  asset_id        uuid,
  starts_at       timestamptz not null,
  ends_at         timestamptz not null,
  buffer_before   int not null default 0 check (buffer_before between 0 and 1440),
  buffer_after    int not null default 0 check (buffer_after between 0 and 1440),
  busy            tstzrange not null,  -- calculado pelo gatilho
  status          text not null default 'held',
  hold_expires_at timestamptz,
  source_channel  text check (source_channel ~ '^[a-z_]{2,40}$'),
  created_at      timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, customer_id, id),
  check (ends_at > starts_at and ends_at - starts_at <= interval '31 days'),
  foreign key (tenant_id, legal_entity_id, unit_id)
    references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, unit_id, resource_id) references public.resources (tenant_id, unit_id, id),
  foreign key (tenant_id, legal_entity_id, customer_id)
    references public.customers (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, customer_id, asset_id) references public.customer_assets (tenant_id, customer_id, id),
  constraint bookings_no_double exclude using gist
    (tenant_id with =, resource_id with =, busy with &&)
    where (status in ('held', 'confirmed', 'in_progress'))
);

-- ───────────────────────── execução ─────────────────────────

create table public.work_orders (
  tenant_id   uuid not null,
  unit_id     uuid not null,
  id          uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  customer_id uuid not null,
  asset_id    uuid,
  quote_id    uuid,
  booking_id  uuid,
  status      text not null default 'open',
  created_at  timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, legal_entity_id, unit_id)
    references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, legal_entity_id, customer_id)
    references public.customers (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, customer_id, asset_id) references public.customer_assets (tenant_id, customer_id, id),
  foreign key (tenant_id, unit_id, customer_id, quote_id) references public.quotes (tenant_id, unit_id, customer_id, id),
  foreign key (tenant_id, unit_id, customer_id, booking_id) references public.bookings (tenant_id, unit_id, customer_id, id)
);
-- um orçamento aprovado gera no máximo uma ordem ativa
create unique index work_orders_one_per_quote on public.work_orders (tenant_id, quote_id)
  where quote_id is not null and status <> 'cancelled';

-- ───────────────────────── estoque ─────────────────────────

create table public.stock_items (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  catalog_item_id uuid not null,
  on_hand         numeric(14, 3) not null default 0 check (on_hand >= 0),
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, unit_id, catalog_item_id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, catalog_item_id) references public.catalog_items (tenant_id, id)
);

create table public.stock_movements (
  tenant_id     uuid not null,
  unit_id       uuid not null,
  id            uuid not null default gen_random_uuid(),
  stock_item_id uuid not null,
  delta         numeric(14, 3) not null check (delta <> 0),
  reason        text not null check (reason in ('receipt', 'consumption', 'sale', 'return', 'adjustment')),
  source_type   text not null check (source_type ~ '^[a-z][a-z0-9_]{0,59}$'),
  source_id     text not null check (length(source_id) between 1 and 200),
  created_at    timestamptz not null default now(),
  created_by    uuid,
  primary key (tenant_id, id),
  check ((reason in ('receipt', 'return') and delta > 0) or (reason in ('consumption', 'sale') and delta < 0)
         or reason = 'adjustment'),
  unique (tenant_id, stock_item_id, source_type, source_id),
  foreign key (tenant_id, unit_id, stock_item_id) references public.stock_items (tenant_id, unit_id, id)
);

-- ───────────────────────── financeiro operacional (não é contabilidade) ─────────────────────────

create table public.ledger_entries (
  tenant_id    uuid not null,
  unit_id      uuid not null,
  id           uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  direction    text not null check (direction in ('in', 'out')),
  amount_cents bigint not null check (amount_cents between 1 and 1000000000000),
  currency     text not null default 'BRL' check (currency ~ '^[A-Z]{3}$'),
  source_type  text not null check (source_type ~ '^[a-z][a-z0-9_]{0,59}$'),
  source_id    text not null check (length(source_id) between 1 and 200),
  reverses_id  uuid,
  created_at   timestamptz not null default now(),
  created_by   uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  -- por unidade: quem grava numa unidade não consegue ocupar a origem de outra
  unique (tenant_id, unit_id, source_type, source_id),
  unique (tenant_id, reverses_id),
  foreign key (tenant_id, legal_entity_id, unit_id)
    references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, unit_id, reverses_id) references public.ledger_entries (tenant_id, unit_id, id)
);

-- Referência a um pagamento em provedor externo; nunca guarda dado de cartão.
create table public.payment_references (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  ledger_entry_id uuid,
  provider        text not null check (provider ~ '^[a-z_]{2,40}$'),
  external_id     text not null check (length(external_id) between 1 and 200),
  status          text not null default 'pending',
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, provider, external_id),
  foreign key (tenant_id, legal_entity_id, unit_id)
    references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, unit_id, ledger_entry_id) references public.ledger_entries (tenant_id, unit_id, id)
);

-- Cada acerto feito em unidade em encerramento ou encerrada por operação nomeada.
create table public.post_closure_operations (
  tenant_id       uuid not null,
  id              uuid not null default gen_random_uuid(),
  unit_id         uuid not null,
  idempotency_key text not null check (length(idempotency_key) between 8 and 200),
  kind            text not null check (kind in
                    ('reverse', 'restore', 'record_receipt', 'register_payment', 'settle_payment', 'link_payment')),
  source_table    text not null,   -- registro que já existia
  source_id       uuid not null,
  target_table    text not null,   -- registro criado ou alterado
  target_id       uuid not null,
  request         jsonb not null,
  reason          text not null check (length(btrim(reason)) >= 5 and length(reason) <= 2000),
  actor_id        uuid not null,
  occurred_at     timestamptz not null default clock_timestamp(),
  primary key (tenant_id, id),
  unique (tenant_id, idempotency_key),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);

-- Cancelamento de orçamento aprovado que nunca virou ordem, em unidade reaberta para pendências.
-- A aprovação continua registrada no orçamento; valores já lançados não mudam.
create table public.quote_cancellations (
  tenant_id   uuid not null,
  id          uuid not null default gen_random_uuid(),
  unit_id     uuid not null,
  quote_id    uuid not null,
  reason      text not null check (length(btrim(reason)) >= 5 and length(reason) <= 2000),
  actor_id    uuid not null,
  occurred_at timestamptz not null default clock_timestamp(),
  primary key (tenant_id, id),
  unique (tenant_id, quote_id),
  foreign key (tenant_id, unit_id, quote_id) references public.quotes (tenant_id, unit_id, id)
);

-- ───────────────────────── relacionamento e integração ─────────────────────────

create table public.conversations (
  tenant_id   uuid not null,
  unit_id     uuid not null,
  id          uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  customer_id uuid not null,
  channel     text not null check (channel in ('portal', 'email', 'whatsapp', 'phone', 'in_person')),
  -- venda, atendimento, campanha e recuperação não se confundem (Roadmap §30.4 e §31.4)
  kind        text not null default 'support' check (kind in ('sales', 'support', 'campaign', 'recovery')),
  status      text not null default 'open',
  created_at  timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  foreign key (tenant_id, legal_entity_id, unit_id)
    references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, legal_entity_id, customer_id)
    references public.customers (tenant_id, legal_entity_id, id)
);

create table public.messages (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  conversation_id uuid not null,
  direction       text not null check (direction in ('inbound', 'outbound')),
  body            text not null check (length(body) between 1 and 10000),
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  foreign key (tenant_id, unit_id, conversation_id) references public.conversations (tenant_id, unit_id, id)
);

create table public.consent_records (
  tenant_id   uuid not null,
  id          uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  customer_id uuid not null,
  purpose     text not null check (purpose ~ '^[a-z_]{2,60}$'),
  -- consentimento vale por canal; não existe valor "todos" (Roadmap §31.4)
  channel     text not null check (channel in
                ('email', 'whatsapp', 'sms', 'phone', 'push', 'portal', 'in_person', 'not_applicable')),
  version     text not null check (length(version) between 1 and 40),
  granted     boolean not null,
  origin      text not null check (length(origin) between 1 and 120),
  recorded_at timestamptz not null default clock_timestamp(),
  recorded_by uuid,
  primary key (tenant_id, id),
  foreign key (tenant_id, legal_entity_id, customer_id)
    references public.customers (tenant_id, legal_entity_id, id)
);

create table public.external_links (
  tenant_id       uuid not null references public.tenants (id),
  id              uuid not null default gen_random_uuid(),
  entity_type     text not null check (entity_type in ('customer', 'catalog_item', 'work_order', 'ledger_entry')),
  entity_id       uuid not null,
  system          text not null check (system ~ '^[a-z0-9_]{2,60}$'),
  external_id     text not null check (length(external_id) between 1 and 200),
  direction       text not null check (direction in ('inbound', 'outbound', 'bidirectional')),
  source_of_truth text not null check (source_of_truth in ('bortys', 'external')),
  primary key (tenant_id, id),
  unique (tenant_id, system, entity_type, external_id),
  unique (tenant_id, system, entity_type, entity_id)
);

-- ───────────────────────── máquinas de estado ─────────────────────────
-- Espelho de contracts/state-machines.json (um teste compara os dois).

create table app.state_transitions (
  machine    text not null,
  from_state text not null,
  to_state   text not null,
  permission text not null references public.permissions (code),
  primary key (machine, from_state, to_state)
);
create table app.state_initial (
  machine text not null,
  state   text not null,
  primary key (machine, state)
);

insert into app.state_initial (machine, state) values
  ('customers', 'active'), ('service_requests', 'new'), ('quotes', 'draft'), ('bookings', 'held'),
  ('bookings', 'confirmed'), ('work_orders', 'open'), ('payment_references', 'pending'), ('conversations', 'open');

insert into app.state_transitions (machine, from_state, to_state, permission) values
  ('customers', 'active', 'inactive', 'customers.write'),
  ('customers', 'inactive', 'active', 'customers.write'),
  ('customers', 'active', 'closed', 'customers.write'),
  ('customers', 'inactive', 'closed', 'customers.write'),
  ('service_requests', 'new', 'triaged', 'requests.write'),
  ('service_requests', 'new', 'cancelled', 'requests.write'),
  ('service_requests', 'triaged', 'converted', 'requests.write'),
  ('service_requests', 'triaged', 'cancelled', 'requests.write'),
  ('quotes', 'draft', 'sent', 'quotes.write'),
  ('quotes', 'draft', 'cancelled', 'quotes.write'),
  ('quotes', 'sent', 'approved', 'quotes.approve'),
  ('quotes', 'sent', 'rejected', 'quotes.approve'),
  ('quotes', 'sent', 'expired', 'quotes.write'),
  ('quotes', 'sent', 'cancelled', 'quotes.write'),
  ('bookings', 'held', 'confirmed', 'schedule.write'),
  ('bookings', 'held', 'cancelled', 'schedule.write'),
  ('bookings', 'held', 'expired', 'schedule.write'),
  ('bookings', 'confirmed', 'in_progress', 'schedule.write'),
  ('bookings', 'confirmed', 'cancelled', 'schedule.write'),
  ('bookings', 'confirmed', 'no_show', 'schedule.write'),
  ('bookings', 'in_progress', 'completed', 'schedule.write'),
  ('work_orders', 'open', 'in_progress', 'workorders.write'),
  ('work_orders', 'open', 'cancelled', 'workorders.write'),
  ('work_orders', 'in_progress', 'waiting', 'workorders.write'),
  ('work_orders', 'in_progress', 'done', 'workorders.write'),
  ('work_orders', 'in_progress', 'cancelled', 'workorders.write'),
  ('work_orders', 'waiting', 'in_progress', 'workorders.write'),
  ('work_orders', 'waiting', 'cancelled', 'workorders.write'),
  ('payment_references', 'pending', 'confirmed', 'finance.write'),
  ('payment_references', 'pending', 'failed', 'finance.write'),
  ('payment_references', 'confirmed', 'refunded', 'finance.reverse'),
  ('conversations', 'open', 'waiting_customer', 'conversations.write'),
  ('conversations', 'waiting_customer', 'open', 'conversations.write'),
  ('conversations', 'open', 'closed', 'conversations.write'),
  ('conversations', 'waiting_customer', 'closed', 'conversations.write'),
  ('conversations', 'closed', 'open', 'conversations.write');

create function app.enforce_state() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare
  v_perm text;
  v_unit uuid := nullif(to_jsonb(new) ->> 'unit_id', '')::uuid;
  v_ok boolean;
begin
  if app.uid() is null and not app.is_db_admin() then
    raise exception 'authentication required' using errcode = '42501';
  end if;
  if tg_op = 'INSERT' then
    if not exists (select 1 from app.state_initial where machine = tg_table_name and state = new.status) then
      raise exception '% cannot start as %', tg_table_name, new.status using errcode = '23514';
    end if;
    return new;
  end if;
  if new.status = old.status then return new; end if;
  select permission into v_perm from app.state_transitions
  where machine = tg_table_name and from_state = old.status and to_state = new.status;
  -- única exceção às transições declaradas: a função que cancela orçamento aprovado deixa a autorização
  if v_perm is null and tg_table_name = 'quotes' and old.status = 'approved' and new.status = 'cancelled' then
    if app.consume_grant('quotes', new.id, 'cancel_approved') then v_perm := 'quotes.approve'; end if;
  end if;
  if v_perm is null then
    raise exception '% cannot go from % to %', tg_table_name, old.status, new.status using errcode = '23514';
  end if;
  if app.uid() is not null then
    v_ok := case when tg_table_name = 'customers'
                 then app.has_perm_entity(new.tenant_id, v_perm, (to_jsonb(new) ->> 'legal_entity_id')::uuid)
                 else app.has_perm(new.tenant_id, v_perm, v_unit) end;
    if not v_ok then
      raise exception 'permission % required', v_perm using errcode = '42501';
    end if;
  end if;
  perform app.emit_event(new.tenant_id, tg_table_name || '.status_changed', tg_table_name, new.id,
    jsonb_build_object('from', old.status, 'to', new.status, 'unit_id', v_unit));
  return new;
end $$;

-- ───────────────────────── regras por entidade ─────────────────────────

-- Gatilhos "before" rodam antes da RLS. Toda função com privilégio elevado que consulta
-- outras linhas precisa autorizar primeiro, para não revelar dados de outra empresa.
create function app.require_write(p_tenant uuid, p_code text, p_unit uuid) returns void
language plpgsql stable set search_path = '' as
$$
begin
  if app.uid() is null then
    if not app.is_db_admin() then
      raise exception 'authentication required' using errcode = '42501';
    end if;
  elsif not app.has_perm(p_tenant, p_code, p_unit) then
    raise exception 'permission % required', p_code using errcode = '42501';
  end if;
end $$;

-- Quem pode mudar apenas o estado (ex.: aprovar) não pode editar o conteúdo.
create function app.guard_quote() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  if tg_op = 'INSERT' then
    new.total_cents := 0;
    return new;
  end if;
  if old.status <> 'draft' and
     (to_jsonb(new) - 'status') is distinct from (to_jsonb(old) - 'status') then
    raise exception 'quote content is frozen after leaving draft' using errcode = '23514';
  end if;
  if old.status = 'draft' then
    -- o total é sempre a soma das linhas; valor enviado pelo cliente é ignorado
    new.total_cents := coalesce((select sum(round(l.quantity * l.unit_price_cents))::bigint
      from public.quote_lines l where l.tenant_id = new.tenant_id and l.quote_id = new.id), 0);
  end if;
  if new.status <> old.status then
    if app.uid() is not null and new.status <> 'sent'
       and (to_jsonb(new) - 'status') is distinct from (to_jsonb(old) - 'status') then
      raise exception 'status change cannot edit content' using errcode = '23514';
    end if;
    if new.status = 'sent' and not exists (select 1 from public.quote_lines
                                           where tenant_id = new.tenant_id and quote_id = new.id) then
      raise exception 'quote without lines cannot be sent' using errcode = '23514';
    end if;
    if new.status = 'sent' and (new.valid_until is null or not isfinite(new.valid_until)
                                or new.valid_until <= now()) then
      raise exception 'sent quote needs a future validity' using errcode = '23514';
    end if;
    if new.status = 'approved' and old.valid_until <= now() then
      raise exception 'expired quote cannot be approved' using errcode = '23514';
    end if;
    if new.status = 'expired' and old.valid_until > now() then
      raise exception 'quote is still valid' using errcode = '23514';
    end if;
  end if;
  return new;
end $$;

-- Quem aprovou e quando. Roda depois das conferências de permissão sobre o que o cliente enviou.
create function app.stamp_approval() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'INSERT' then
    new.approved_at := null; new.approved_by := null;
  elsif new.status = 'approved' and old.status <> 'approved' then
    new.approved_at := clock_timestamp(); new.approved_by := app.uid();
  else
    new.approved_at := old.approved_at; new.approved_by := old.approved_by;
  end if;
  return new;
end $$;

create function app.guard_quote_line() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_line public.quote_lines; v_status text;
begin
  if tg_op = 'DELETE' then v_line := old; else v_line := new; end if;
  perform app.require_write(v_line.tenant_id, 'quotes.write', v_line.unit_id);
  if tg_op = 'UPDATE' and (new.quote_id <> old.quote_id or new.unit_id <> old.unit_id) then
    raise exception 'line cannot move between quotes' using errcode = '23514';
  end if;
  -- bloqueio do orçamento serializa inclusão de linha com envio
  select status into v_status from public.quotes
  where tenant_id = v_line.tenant_id and unit_id = v_line.unit_id and id = v_line.quote_id for update;
  if v_status is distinct from 'draft' then
    raise exception 'lines can only change while the quote is a draft' using errcode = '23514';
  end if;
  if tg_op = 'DELETE' then return old; end if;
  return new;
end $$;

create function app.recompute_quote_total() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_tenant uuid; v_quote uuid;
begin
  if tg_op = 'DELETE' then v_tenant := old.tenant_id; v_quote := old.quote_id;
  else v_tenant := new.tenant_id; v_quote := new.quote_id; end if;
  update public.quotes q set total_cents = coalesce((
      select sum(round(l.quantity * l.unit_price_cents))::bigint from public.quote_lines l
      where l.tenant_id = v_tenant and l.quote_id = v_quote), 0)
  where q.tenant_id = v_tenant and q.id = v_quote;
  return null;
end $$;

create function app.guard_booking() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_write(new.tenant_id, 'schedule.write', new.unit_id);
  -- antes da restrição de conflito, para a mensagem não revelar a agenda de outra unidade
  if not exists (select 1 from public.resources r where r.tenant_id = new.tenant_id
                 and r.unit_id = new.unit_id and r.id = new.resource_id) then
    raise foreign_key_violation using message = 'resource does not belong to this unit';
  end if;
  if tg_op = 'UPDATE' then
    if new.status in ('cancelled', 'expired', 'no_show', 'completed') and new.status = old.status
       and to_jsonb(new) is distinct from to_jsonb(old) then
      raise exception 'finished booking is frozen' using errcode = '23514';
    end if;
    if new.status <> old.status and
       (new.starts_at, new.ends_at, new.resource_id, new.customer_id, new.buffer_before, new.buffer_after)
       is distinct from
       (old.starts_at, old.ends_at, old.resource_id, old.customer_id, old.buffer_before, old.buffer_after) then
      raise exception 'status change cannot move the booking' using errcode = '23514';
    end if;
    if old.status = 'held' and new.status = 'confirmed' and old.hold_expires_at <= now() then
      raise exception 'hold has expired' using errcode = '23514';
    end if;
    if old.status = 'held' and new.status = 'expired' and old.hold_expires_at > now() then
      raise exception 'hold is still valid' using errcode = '23514';
    end if;
  end if;
  new.busy := tstzrange(new.starts_at - make_interval(mins => new.buffer_before),
                        new.ends_at + make_interval(mins => new.buffer_after), '[)');
  if new.status = 'held' then
    if tg_op = 'INSERT' or new.hold_expires_at is distinct from old.hold_expires_at then
      if new.hold_expires_at is null or new.hold_expires_at <= now()
         or new.hold_expires_at > now() + interval '24 hours' then
        raise exception 'hold needs an expiry within 24 hours' using errcode = '23514';
      end if;
    end if;
  end if;
  return new;
end $$;

-- Reservas provisórias vencidas deixam de bloquear o horário.
create function app.release_expired_holds() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_write(new.tenant_id, 'schedule.write', new.unit_id);
  -- fila por recurso: a disputa termina em erro de conflito, não em deadlock
  perform pg_advisory_xact_lock(hashtextextended(new.tenant_id::text || new.resource_id::text, 0));
  update public.bookings set status = 'expired'
  where tenant_id = new.tenant_id and unit_id = new.unit_id and resource_id = new.resource_id
    and status = 'held' and hold_expires_at <= now();
  return new;
end $$;

create function app.guard_work_order() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_write(new.tenant_id, 'workorders.write', new.unit_id);
  if tg_op = 'UPDATE' and old.status in ('done', 'cancelled') and to_jsonb(new) is distinct from to_jsonb(old) then
    raise exception 'finished work order is frozen' using errcode = '23514';
  end if;
  -- o vínculo prova que o orçamento já virou ordem: depois de gravado, não muda nem é desfeito
  if tg_op = 'UPDATE' and old.quote_id is not null and new.quote_id is distinct from old.quote_id then
    raise exception 'work order keeps the quote that originated it' using errcode = '23514';
  end if;
  if new.quote_id is not null and (tg_op = 'INSERT' or new.quote_id is distinct from old.quote_id) then
    -- trava o orçamento: um cancelamento em andamento termina antes, e a situação é relida
    perform 1 from public.quotes where tenant_id = new.tenant_id and unit_id = new.unit_id
      and id = new.quote_id and status = 'approved' for share;
    if not found then
      raise exception 'work order requires an approved quote' using errcode = '23514';
    end if;
  end if;
  return new;
end $$;

create function app.guard_stock_movement() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_write(new.tenant_id, 'stock.write', new.unit_id);
  new.created_by := app.uid();
  -- antes do índice único: quem não é da unidade do item não descobre origens já usadas
  if not exists (select 1 from public.stock_items where tenant_id = new.tenant_id and unit_id = new.unit_id
                 and id = new.stock_item_id) then
    raise foreign_key_violation using message = 'stock item does not belong to this unit';
  end if;
  return new;
end $$;

-- Depois de gravar: um movimento descartado (`on conflict do nothing`) não chega aqui, e o saldo
-- nunca muda sem registro. Gatilho "before" de inclusão não escreve saldo nem valor em outra tabela.
create function app.apply_stock_movement() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  update public.stock_items set on_hand = on_hand + new.delta
  where tenant_id = new.tenant_id and unit_id = new.unit_id and id = new.stock_item_id;
  return null;
end $$;

create function app.guard_stock_item() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if new.on_hand <> 0 then
    raise exception 'balance only changes through movements' using errcode = '23514';
  end if;
  return new;
end $$;

create function app.guard_ledger() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v public.ledger_entries;
begin
  perform app.require_write(new.tenant_id, 'finance.write', new.unit_id);
  new.created_by := app.uid();
  new.created_at := clock_timestamp();
  if new.reverses_id is not null then
    perform app.require_write(new.tenant_id, 'finance.reverse', new.unit_id);
    select * into v from public.ledger_entries
    where tenant_id = new.tenant_id and unit_id = new.unit_id and id = new.reverses_id;
    if v.id is null or v.reverses_id is not null or v.amount_cents <> new.amount_cents
       or v.currency <> new.currency or v.direction = new.direction then
      raise exception 'reversal must mirror an original entry' using errcode = '23514';
    end if;
  end if;
  -- origens com significado próprio. As das operações pós-encerramento só as próprias funções gravam
  if starts_with(new.source_type, 'post_closure_') and not exists (select 1 from app.write_grants g
       where g.xid = pg_current_xact_id() and g.table_name = 'ledger_entries' and g.row_id = new.id
         and g.operation = 'insert') then
    raise exception 'source is reserved to post closure operations' using errcode = '23514';
  end if;
  return new;
end $$;

-- Conferência das origens com regra própria. Roda depois do estado da unidade (ordem alfabética dos
-- gatilhos), para uma unidade em encerramento ou encerrada continuar respondendo pelo seu estado.
create function app.guard_ledger_source() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  -- recebimento de ordem: ordem concluída desta unidade e, havendo orçamento, o valor aprovado.
  -- Sinal ou parcela usam outra origem.
  if new.source_type = 'work_order' and (new.reverses_id is not null or new.direction <> 'in' or not exists (
       select 1 from public.work_orders w
       where w.tenant_id = new.tenant_id and w.unit_id = new.unit_id and w.id::text = new.source_id
         and w.status = 'done' and (w.quote_id is null or exists (
           select 1 from public.quotes q
           where q.tenant_id = w.tenant_id and q.unit_id = w.unit_id and q.id = w.quote_id
             and q.status = 'approved' and q.total_cents = new.amount_cents and q.currency = new.currency)))) then
    raise exception 'receipt must match a finished work order of this unit' using errcode = '23514';
  end if;
  -- contestação ganha: devolve, uma vez e pelo mesmo valor, um recebimento contestado desta unidade
  if new.source_type = 'dispute_won' then
    perform app.require_write(new.tenant_id, 'finance.reverse', new.unit_id);
    if new.reverses_id is not null or new.direction <> 'in' or not exists (
         select 1 from public.ledger_entries l
         where l.tenant_id = new.tenant_id and l.unit_id = new.unit_id and l.id::text = new.source_id
           and l.reverses_id is not null and l.direction = 'out'
           and l.source_type in ('chargeback', 'post_closure_chargeback')
           and l.amount_cents = new.amount_cents and l.currency = new.currency) then
      raise exception 'only a charged back receipt of this unit can be restored' using errcode = '23514';
    end if;
  end if;
  return null;
end $$;

create function app.stamp_author() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_table_name = 'consent_records' then
    new.recorded_by := app.uid();
    new.recorded_at := clock_timestamp();
  else
    new.created_by := app.uid();
    new.created_at := clock_timestamp();
  end if;
  return new;
end $$;

create function app.guard_external_link() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_table text; v_found boolean;
begin
  perform app.require_write(new.tenant_id, 'integrations.write', null);
  v_table := case new.entity_type when 'customer' then 'customers' when 'catalog_item' then 'catalog_items'
                  when 'work_order' then 'work_orders' else 'ledger_entries' end;
  execute format('select exists (select 1 from public.%I where tenant_id = $1 and id = $2)', v_table)
    into v_found using new.tenant_id, new.entity_id;
  if not v_found then
    raise exception 'linked record does not exist in this tenant' using errcode = '23503';
  end if;
  return new;
end $$;

create function app.stamp_created() returns trigger
language plpgsql set search_path = '' as
$$
begin
  new.created_at := now();
  return new;
end $$;

-- A empresa legal nunca é escolhida pelo cliente em registros de unidade ou ligados a um cliente.
-- Sem privilégio elevado: quem não enxerga a origem recebe vazio e é recusado pela RLS.
create function app.entity_from_unit() returns trigger
language plpgsql set search_path = '' as
$$
begin
  new.legal_entity_id := (select u.legal_entity_id from public.units u
                          where u.tenant_id = new.tenant_id and u.id = new.unit_id);
  return new;
end $$;

create function app.entity_from_customer() returns trigger
language plpgsql set search_path = '' as
$$
begin
  new.legal_entity_id := (select c.legal_entity_id from public.customers c
                          where c.tenant_id = new.tenant_id and c.id = new.customer_id);
  return new;
end $$;

-- Cliente novo sem empresa legal informada: só há padrão quando existe exatamente uma ativa.
create function app.default_entity() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if new.legal_entity_id is null then
    select (array_agg(g.id))[1] into new.legal_entity_id from public.legal_entities g
    where g.tenant_id = new.tenant_id and g.active having count(*) = 1;
  end if;
  return new;
end $$;

-- Mudanças de estado ainda permitidas em unidade em encerramento. `after_deadline`: continua
-- permitida com o prazo vencido (cancelar ou concluir; nunca avançar).
-- Espelho do campo "closing" em contracts/state-machines.json (um teste compara os dois).
create table app.closing_transitions (
  machine        text not null,
  from_state     text not null,
  to_state       text not null,
  after_deadline boolean not null,
  primary key (machine, from_state, to_state)
);
insert into app.closing_transitions (machine, from_state, to_state, after_deadline) values
  ('service_requests', 'new', 'cancelled', true),
  ('service_requests', 'triaged', 'cancelled', true),
  ('quotes', 'draft', 'cancelled', true),
  ('quotes', 'sent', 'rejected', true),
  ('quotes', 'sent', 'expired', true),
  ('quotes', 'sent', 'cancelled', true),
  ('bookings', 'held', 'cancelled', true),
  ('bookings', 'held', 'expired', true),
  ('bookings', 'confirmed', 'cancelled', true),
  ('bookings', 'confirmed', 'no_show', true),
  ('bookings', 'confirmed', 'in_progress', false),
  ('bookings', 'in_progress', 'completed', true),
  ('work_orders', 'open', 'cancelled', true),
  ('work_orders', 'open', 'in_progress', false),
  ('work_orders', 'in_progress', 'waiting', false),
  ('work_orders', 'waiting', 'in_progress', false),
  ('work_orders', 'in_progress', 'done', true),
  ('work_orders', 'in_progress', 'cancelled', true),
  ('work_orders', 'waiting', 'cancelled', true),
  ('conversations', 'open', 'waiting_customer', false),
  ('conversations', 'waiting_customer', 'open', false),
  ('conversations', 'open', 'closed', true),
  ('conversations', 'waiting_customer', 'closed', true);

-- Lista fechada do que resolve algo que já existe. O que não está aqui é recusado.
create function app.closing_allows(p_table text, p_operation text, p_old jsonb, p_new jsonb, p_overdue boolean)
returns boolean
language plpgsql security definer set search_path = '' as
$$
declare v_tenant uuid := (p_new ->> 'tenant_id')::uuid; v_unit uuid := (p_new ->> 'unit_id')::uuid;
begin
  if p_operation = 'UPDATE' then
    if p_table = 'stock_items' then
      return (p_new - 'on_hand') = (p_old - 'on_hand');
    end if;
    if p_table = 'payment_references' then  -- liquidação e conciliação
      return (p_new - array['status', 'ledger_entry_id']) = (p_old - array['status', 'ledger_entry_id']);
    end if;
    return (p_new - 'status') = (p_old - 'status') and exists (
      select 1 from app.closing_transitions c where c.machine = p_table
        and c.from_state = p_old ->> 'status' and c.to_state = p_new ->> 'status'
        and (c.after_deadline or not p_overdue));
  end if;
  if p_operation <> 'INSERT' then return false; end if;
  case p_table
    when 'messages' then
      return not p_overdue and exists (select 1 from public.conversations c
        where c.tenant_id = v_tenant and c.unit_id = v_unit
          and c.id = (p_new ->> 'conversation_id')::uuid and c.status <> 'closed');
    when 'stock_movements' then  -- retirada de saldo, ou consumo de ordem que ainda está aberta
      return (p_new ->> 'delta')::numeric < 0 and (
        p_new ->> 'reason' = 'adjustment'
        or (not p_overdue and p_new ->> 'reason' = 'consumption' and p_new ->> 'source_type' = 'work_order'
            and exists (select 1 from public.work_orders w where w.tenant_id = v_tenant and w.unit_id = v_unit
                        and w.id::text = p_new ->> 'source_id' and w.status in ('open', 'in_progress', 'waiting'))));
    when 'ledger_entries' then   -- estorno, ou recebimento de ordem concluída pelo valor aprovado
      return p_new ->> 'reverses_id' is not null
        or (p_new ->> 'direction' = 'in' and p_new ->> 'source_type' = 'work_order'
            and exists (select 1 from public.work_orders w
              join public.quotes q on q.tenant_id = w.tenant_id and q.unit_id = w.unit_id and q.id = w.quote_id
              where w.tenant_id = v_tenant and w.unit_id = v_unit and w.id::text = p_new ->> 'source_id'
                and w.status = 'done' and q.status = 'approved'
                and q.total_cents = (p_new ->> 'amount_cents')::bigint and q.currency = p_new ->> 'currency'));
    when 'payment_references' then  -- conciliação de um lançamento que já existe
      return p_new ->> 'ledger_entry_id' is not null;
    when 'work_orders' then  -- executar o aprovado que ainda não teve ordem, dentro do prazo
      -- nunca em unidade reaberta só para resolver pendências, nem em conta bloqueada
      return not p_overdue and not exists (select 1 from public.units u where u.tenant_id = v_tenant
          and u.id = v_unit and (u.resolution_only or u.account_blocked))
        and exists (select 1 from public.quotes q where q.tenant_id = v_tenant
          and q.unit_id = v_unit and q.id = (p_new ->> 'quote_id')::uuid and q.status = 'approved')
        and not exists (select 1 from public.work_orders w where w.tenant_id = v_tenant
          and w.quote_id = (p_new ->> 'quote_id')::uuid and w.id <> (p_new ->> 'id')::uuid);
    else
      return false;
  end case;
end $$;

-- Unidade em encerramento só resolve o que existe; encerrada não grava, salvo pela operação nomeada
-- que deixou uma autorização de uso único. Vale para qualquer caminho de escrita; o histórico segue
-- legível. Gatilho "after": quem não tem acesso é recusado antes pela RLS e não descobre o estado.
-- Roda antes de a linha ser gravada, portanto antes de qualquer trava na unidade (inclusive a da
-- chave estrangeira).
create function app.gate_account_writes() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.lock_account_writes(case when tg_op = 'DELETE' then old.tenant_id else new.tenant_id end, false);
  return case when tg_op = 'DELETE' then old else new end;
end $$;

create function app.guard_unit_state() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare
  v_old jsonb; v_new jsonb; v_row jsonb; v_state text; v_deadline timestamptz; v_blocked boolean;
begin
  if tg_op <> 'INSERT' then v_old := to_jsonb(old); end if;
  if tg_op <> 'DELETE' then v_new := to_jsonb(new); end if;
  v_row := coalesce(v_new, v_old);
  -- trava compartilhada: serializa com a mudança de estado em andamento
  select state, closing_deadline, account_blocked into v_state, v_deadline, v_blocked from public.units
  where tenant_id = (v_row ->> 'tenant_id')::uuid and id = (v_row ->> 'unit_id')::uuid for share;
  if v_state is null then return null; end if;
  -- operação nomeada (autorização de uso único) nunca é recusada pelo bloqueio: não conta como uso
  if app.consume_grant(tg_table_name, (v_row ->> 'id')::uuid, lower(tg_op)) then return null; end if;
  -- liberação da conta ainda sem uso: a primeira gravação que o bloqueio recusaria a consome
  if v_state <> 'closed' and not v_blocked and exists (select 1 from public.operation_blocks b
       where b.tenant_id = (v_row ->> 'tenant_id')::uuid and b.scope = 'account'
         and b.released_at is not null and b.used_at is null) then
    if (tg_op = 'INSERT' and tg_table_name = 'work_orders')
       or not app.closing_allows(tg_table_name, tg_op, v_old, v_new, false) then
      update public.operation_blocks set used_at = clock_timestamp()
      where tenant_id = (v_row ->> 'tenant_id')::uuid and scope = 'account'
        and released_at is not null and used_at is null;
    end if;
  end if;
  if v_state = 'active' and not v_blocked then return null; end if;
  if v_state = 'closed' then
    raise exception 'unit is closed' using errcode = '55000';
  end if;
  if not app.closing_allows(tg_table_name, tg_op, v_old, v_new,
       coalesce(v_state = 'closing' and clock_timestamp() > v_deadline, false)) then
    if v_state = 'active' then
      raise exception 'account is blocked by Bortys: only existing items can be resolved'
        using errcode = '55000';
    end if;
    raise exception 'unit is closing: only existing items can be resolved' using errcode = '55000';
  end if;
  return null;
end $$;

-- Empresa legal desativada não recebe cadastro novo. Revogar consentimento é sempre possível.
create function app.require_active_customer_entity() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v_active boolean;
begin
  if tg_table_name = 'consent_records' and to_jsonb(new) ->> 'granted' = 'false' then return null; end if;
  select active into v_active from public.legal_entities
  where tenant_id = new.tenant_id and id = new.legal_entity_id for share;
  if v_active is false then
    raise exception 'legal entity is inactive' using errcode = '55000';
  end if;
  return null;
end $$;

-- Chaves de posse, origem e datas de criação nunca mudam.
create function app.guard_immutable() returns trigger
language plpgsql set search_path = '' as
$$
declare k text;
begin
  foreach k in array array['tenant_id', 'id', 'legal_entity_id', 'unit_id', 'created_at', 'source_channel'] loop
    if (to_jsonb(old) -> k) is distinct from (to_jsonb(new) -> k) then
      raise exception 'column % is immutable', k using errcode = '23514';
    end if;
  end loop;
  return new;
end $$;

-- Os gatilhos "before" do mesmo evento rodam em ordem alfabética do nome.
create trigger a_immutable before update on public.customers for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.customer_assets for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.catalog_items for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.service_requests for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.quotes for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.quote_lines for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.resources for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.bookings for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.work_orders for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.stock_items for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.payment_references for each row execute function app.guard_immutable();

-- A identidade no provedor não muda, e o lançamento ligado a uma referência não é trocado nem solto.
create function app.guard_payment_reference() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if new.provider is distinct from old.provider or new.external_id is distinct from old.external_id
     or (old.ledger_entry_id is not null and new.ledger_entry_id is distinct from old.ledger_entry_id) then
    raise exception 'payment reference identity and ledger link are immutable' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger c_payment_identity before update on public.payment_references
  for each row execute function app.guard_payment_reference();
create trigger a_immutable before update on public.conversations for each row execute function app.guard_immutable();
create trigger a_immutable before update on public.external_links for each row execute function app.guard_immutable();

create trigger b_guard before insert or update on public.quotes for each row execute function app.guard_quote();
create trigger e_approval before insert or update on public.quotes
  for each row execute function app.stamp_approval();
create trigger b_guard before insert or update or delete on public.quote_lines
  for each row execute function app.guard_quote_line();
create trigger c_total after insert or update or delete on public.quote_lines
  for each row execute function app.recompute_quote_total();
create trigger a_release before insert on public.bookings for each row execute function app.release_expired_holds();
create trigger b_guard before insert or update on public.bookings for each row execute function app.guard_booking();
create trigger b_guard before insert or update on public.work_orders
  for each row execute function app.guard_work_order();
create trigger b_guard before insert on public.stock_movements
  for each row execute function app.guard_stock_movement();
create trigger c_apply after insert on public.stock_movements
  for each row execute function app.apply_stock_movement();
create trigger b_guard before insert on public.stock_items for each row execute function app.guard_stock_item();
create trigger b_guard before insert on public.ledger_entries for each row execute function app.guard_ledger();
create trigger r_source after insert on public.ledger_entries
  for each row execute function app.guard_ledger_source();
create trigger b_author before insert on public.stock_movements for each row execute function app.stamp_author();
create trigger b_author before insert on public.messages for each row execute function app.stamp_author();
create trigger b_author before insert on public.consent_records for each row execute function app.stamp_author();
create trigger b_guard before insert or update on public.external_links
  for each row execute function app.guard_external_link();

do $$
declare t text;
begin
  -- a0_ roda antes dos demais gatilhos "before"
  foreach t in array array['service_requests', 'quotes', 'bookings', 'work_orders', 'conversations',
                           'ledger_entries', 'payment_references'] loop
    execute format('create trigger a0_entity before insert on public.%I
                    for each row execute function app.entity_from_unit()', t);
  end loop;
  foreach t in array array['customer_assets', 'consent_records'] loop
    execute format('create trigger a0_entity before insert on public.%I
                    for each row execute function app.entity_from_customer()', t);
  end loop;
  create trigger a0_entity before insert on public.customers
    for each row execute function app.default_entity();
  foreach t in array array['customers', 'customer_assets', 'consent_records'] loop
    execute format('create trigger q_entity_active after insert or update on public.%I
                    for each row execute function app.require_active_customer_entity()', t);
  end loop;
  foreach t in array array['service_requests', 'quotes', 'quote_lines', 'resources', 'bookings', 'work_orders',
    'stock_items', 'stock_movements', 'ledger_entries', 'payment_references', 'conversations', 'messages'] loop
    execute format('create trigger q_unit_state after insert or update or delete on public.%I
                    for each row execute function app.guard_unit_state()', t);
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
  end loop;
  foreach t in array array['customers', 'service_requests', 'quotes', 'bookings', 'work_orders',
                           'conversations'] loop
    execute format('create trigger a_created before insert on public.%I
                    for each row execute function app.stamp_created()', t);
  end loop;
  foreach t in array array['customers', 'service_requests', 'quotes', 'bookings', 'work_orders',
                           'payment_references', 'conversations'] loop
    execute format('create trigger d_state before insert or update on public.%I
                    for each row execute function app.enforce_state()', t);
  end loop;
  foreach t in array array['stock_movements', 'ledger_entries', 'messages', 'consent_records',
                           'post_closure_operations', 'quote_cancellations'] loop
    execute format('create trigger append_only before update or delete on public.%I
                    for each row execute function app.forbid_change()', t);
    execute format('create trigger no_truncate before truncate on public.%I
                    for each statement execute function app.forbid_change()', t);
  end loop;
  -- dados de negócio: a auditoria guarda quais colunas mudaram, não os valores
  foreach t in array array['customers', 'customer_assets', 'catalog_items', 'service_requests', 'quotes',
    'quote_lines', 'resources', 'bookings', 'work_orders', 'stock_items', 'stock_movements', 'ledger_entries',
    'payment_references', 'post_closure_operations', 'quote_cancellations', 'conversations', 'messages',
    'consent_records',
    'external_links'] loop
    execute format('create trigger zz_audit after insert or update or delete on public.%I
                    for each row execute function app.audit_row(''keys'')', t);
  end loop;
end $$;

-- ───────────────────────── RLS por módulo, permissão e unidade ─────────────────────────
-- Leitura exige permissão (o histórico segue visível com o módulo desativado).
-- Escrita exige também o módulo ativo.

do $$
declare
  r record;
  v_read text;
  v_write text;
  v_base text;
begin
  for r in
    select * from (values
      -- tabela,            módulo,       leitura,             escrita,               escopo,     atualiza
      ('customers',          'crm',        'customers.read',     'customers.write',     'entity', true),
      ('customer_assets',    'crm',        'customers.read',     'customers.write',     'entity', true),
      ('consent_records',    'crm',        'customers.read',     'customers.write',     'entity', false),
      ('catalog_items',      'crm',        'catalog.read',       'catalog.write',       'shared', true),
      ('conversations',      'crm',        'conversations.read', 'conversations.write', 'unit',   true),
      ('messages',           'crm',        'conversations.read', 'conversations.write', 'unit',   false),
      ('service_requests',   'sales',      'requests.read',      'requests.write',      'unit',   true),
      ('quotes',             'sales',      'quotes.read',        'quotes.write',        'unit',   true),
      ('quote_lines',        'sales',      'quotes.read',        'quotes.write',        'unit',   true),
      ('resources',          'scheduling', 'schedule.read',      'schedule.write',      'unit',   true),
      ('bookings',           'scheduling', 'schedule.read',      'schedule.write',      'unit',   true),
      ('work_orders',        'service',    'workorders.read',    'workorders.write',    'unit',   true),
      ('stock_items',        'inventory',  'stock.read',         'stock.write',         'unit',   false),
      ('stock_movements',    'inventory',  'stock.read',         'stock.write',         'unit',   false),
      ('ledger_entries',     'finance',    'finance.read',       'finance.write',       'unit',   false),
      ('payment_references', 'finance',    'finance.read',       'finance.write',       'unit',   true),
      ('external_links',     'connect',    'integrations.read',  'integrations.write',  'tenant', true)
    ) as s(tbl, module, read_perm, write_perm, scope, can_update)
  loop
    -- unit: unidade do registro; entity: empresa legal do cadastro; shared: qualquer unidade;
    -- tenant: conta inteira
    -- conjuntos entre `(select ...)`: calculados uma vez por consulta (ver a fundação)
    v_base := case r.scope
      when 'unit' then '(tenant_id = any ((select app.my_tenants())::uuid[]) and '
        || '(tenant_id = any ((select app.perm_tenants(%1$L))::uuid[]) or (tenant_id, unit_id) in '
        || '(select p.tenant_id, p.unit_id from app.perm_units(%1$L) p)))'
      when 'entity' then '(tenant_id = any ((select app.my_tenants())::uuid[]) and '
        || '(tenant_id = any ((select app.perm_tenants(%1$L))::uuid[]) or (tenant_id, legal_entity_id) in '
        || '(select p.tenant_id, p.legal_entity_id from app.perm_entities(%1$L) p)))'
      when 'shared' then 'tenant_id = any ((select app.perm_any_tenants(%1$L))::uuid[])'
      else 'tenant_id = any ((select app.perm_tenants(%1$L))::uuid[])' end;
    v_read := format(v_base, r.read_perm);
    v_write := format(v_base, r.write_perm);
    -- aprovar um orçamento não exige permissão de editar
    if r.tbl = 'quotes' then
      v_write := format('(%s or %s)', v_write, format(v_base, 'quotes.approve'));
    end if;
    if r.tbl = 'payment_references' then
      v_write := format('(%s or %s)', v_write, format(v_base, 'finance.reverse'));
    end if;
    v_write := format('tenant_id = any ((select app.module_tenants(%L))::uuid[]) and %s', r.module, v_write);

    execute format('alter table public.%I enable row level security', r.tbl);
    execute format('revoke all on public.%I from public, anon, authenticated, bortys_worker', r.tbl);
    execute format('create policy read on public.%I for select to authenticated using (%s)', r.tbl, v_read);
    execute format('create policy ins on public.%I for insert to authenticated with check (%s)', r.tbl,
      -- incluir exige a permissão de escrita: aprovar ou estornar não cria registro
      case when r.tbl in ('quotes', 'payment_references')
           then format('tenant_id = any ((select app.module_tenants(%L))::uuid[]) and %s',
                       r.module, format(v_base, r.write_perm))
           else v_write end);
    execute format('grant select, insert on public.%I to authenticated', r.tbl);
    if r.can_update then
      execute format('create policy upd on public.%I for update to authenticated using (%s) with check (%s)',
                     r.tbl, v_write, v_write);
      execute format('grant update on public.%I to authenticated', r.tbl);
    end if;
  end loop;
end $$;

-- Quem só aprova (ou só estorna) muda apenas o estado, nunca o conteúdo.
create function app.guard_status_only() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  if app.uid() is not null and not app.has_perm(new.tenant_id, tg_argv[0], new.unit_id)
     and (to_jsonb(new) - 'status') is distinct from (to_jsonb(old) - 'status') then
    raise exception 'permission % required to edit', tg_argv[0] using errcode = '42501';
  end if;
  return new;
end $$;
create trigger b_status_only before update on public.quotes
  for each row execute function app.guard_status_only('quotes.write');
create trigger b_status_only before update on public.payment_references
  for each row execute function app.guard_status_only('finance.write');

-- única exclusão permitida ao cliente: linha de orçamento em rascunho
create policy del on public.quote_lines for delete to authenticated using
  (tenant_id = any ((select app.module_tenants('sales'))::uuid[])
    and (tenant_id = any ((select app.my_tenants())::uuid[]) and (tenant_id = any ((select app.perm_tenants('quotes.write'))::uuid[])
    or (tenant_id, unit_id) in (select p.tenant_id, p.unit_id from app.perm_units('quotes.write') p))));
grant delete on public.quote_lines to authenticated;


alter table public.post_closure_operations enable row level security;
revoke all on public.post_closure_operations from public, anon, authenticated, bortys_worker;
create policy read on public.post_closure_operations for select to authenticated
  using ((tenant_id = any ((select app.my_tenants())::uuid[]) and (tenant_id = any ((select app.perm_tenants('finance.read'))::uuid[])
    or (tenant_id, unit_id) in (select p.tenant_id, p.unit_id from app.perm_units('finance.read') p))));
grant select on public.post_closure_operations to authenticated;

alter table public.quote_cancellations enable row level security;
revoke all on public.quote_cancellations from public, anon, authenticated, bortys_worker;
create policy read on public.quote_cancellations for select to authenticated
  using ((tenant_id = any ((select app.my_tenants())::uuid[]) and (tenant_id = any ((select app.perm_tenants('quotes.read'))::uuid[])
    or (tenant_id, unit_id) in (select p.tenant_id, p.unit_id from app.perm_units('quotes.read') p))));
grant select on public.quote_cancellations to authenticated;

-- ───────────────────────── encerramento de unidade ─────────────────────────

-- Retrato do que falta resolver na unidade, item a item, com os valores envolvidos.
-- Estes grupos impedem o encerramento normal. Orçamento aprovado só deixa de pesar quando gerou
-- uma ordem de serviço (concluída ou cancelada).
create function app.blocking_pendings() returns text[]
language sql immutable set search_path = '' as
$$ select array['service_requests', 'quotes', 'approved_quotes', 'bookings', 'work_orders',
                'conversations', 'stock_items'] $$;

-- Pagamento pendente e ordem concluída sem recebimento são informativos: resolvem-se depois.
create function app.unit_pending_items(p_tenant uuid, p_unit uuid) returns jsonb
language sql security definer set search_path = '' as
$$
  with items (kind, item) as (
    select 'service_requests', jsonb_build_object('id', r.id, 'status', r.status)
    from public.service_requests r
    where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status in ('new', 'triaged')
    union all
    select 'quotes', jsonb_build_object('id', q.id, 'status', q.status, 'amount_cents', q.total_cents,
                                        'currency', q.currency)
    from public.quotes q
    where q.tenant_id = p_tenant and q.unit_id = p_unit and q.status in ('draft', 'sent')
    union all
    select 'approved_quotes', jsonb_build_object('id', q.id, 'status', q.status,
                                                 'amount_cents', q.total_cents, 'currency', q.currency)
    from public.quotes q
    where q.tenant_id = p_tenant and q.unit_id = p_unit and q.status = 'approved'
      and not exists (select 1 from public.work_orders w
                      where w.tenant_id = q.tenant_id and w.unit_id = q.unit_id and w.quote_id = q.id)
    union all
    select 'bookings', jsonb_build_object('id', b.id, 'status', b.status)
    from public.bookings b
    where b.tenant_id = p_tenant and b.unit_id = p_unit and b.status in ('held', 'confirmed', 'in_progress')
    union all
    select 'work_orders', jsonb_build_object('id', w.id, 'status', w.status, 'quote_id', w.quote_id,
                                             'amount_cents', q.total_cents, 'currency', q.currency)
    from public.work_orders w
    left join public.quotes q on q.tenant_id = w.tenant_id and q.id = w.quote_id and q.status = 'approved'
    where w.tenant_id = p_tenant and w.unit_id = p_unit and w.status in ('open', 'in_progress', 'waiting')
    union all
    select 'conversations', jsonb_build_object('id', c.id, 'status', c.status)
    from public.conversations c
    where c.tenant_id = p_tenant and c.unit_id = p_unit and c.status in ('open', 'waiting_customer')
    union all
    select 'stock_items', jsonb_build_object('id', i.id, 'catalog_item_id', i.catalog_item_id,
                                             'on_hand', i.on_hand)
    from public.stock_items i
    where i.tenant_id = p_tenant and i.unit_id = p_unit and i.on_hand > 0
    union all
    select 'pending_payments', jsonb_build_object('id', y.id, 'provider', y.provider,
             'external_id', y.external_id, 'ledger_entry_id', y.ledger_entry_id,
             'direction', l.direction, 'amount_cents', l.amount_cents, 'currency', l.currency)
    from public.payment_references y
    left join public.ledger_entries l on l.tenant_id = y.tenant_id and l.id = y.ledger_entry_id
    where y.tenant_id = p_tenant and y.unit_id = p_unit and y.status = 'pending'
    union all
    select 'unreceived_orders', jsonb_build_object('id', w.id, 'quote_id', q.id,
                                                   'amount_cents', q.total_cents, 'currency', q.currency)
    from public.work_orders w
    join public.quotes q on q.tenant_id = w.tenant_id and q.id = w.quote_id and q.status = 'approved'
    where w.tenant_id = p_tenant and w.unit_id = p_unit and w.status = 'done' and q.total_cents > 0
      and not exists (select 1 from public.ledger_entries l where l.tenant_id = w.tenant_id
                      and l.unit_id = w.unit_id and l.source_type = 'work_order' and l.source_id = w.id::text)
  )
  select jsonb_object_agg(k.kind, coalesce(
           (select jsonb_agg(i.item order by i.item ->> 'id') from items i where i.kind = k.kind), '[]'))
  from unnest(app.blocking_pendings() || array['pending_payments', 'unreceived_orders']) k(kind)
$$;

create function app.pending_counts(p_items jsonb) returns jsonb
language sql immutable set search_path = '' as
$$ select jsonb_object_agg(e.key, jsonb_array_length(e.value)) from jsonb_each(p_items) e $$;

create function app.close_now(p_tenant uuid, p_unit uuid, p_scope text, p_pendings jsonb, p_reason text)
returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.units; v_resolution boolean; p_forced boolean := p_scope is not null; v_owners uuid[] := '{}';
begin
  -- o retrato das pendências precisa enxergar tudo o que foi confirmado antes da trava da unidade
  if current_setting('transaction_isolation') <> 'read committed' then
    raise exception 'closing a unit requires read committed isolation' using errcode = '0A000';
  end if;
  select resolution_only into v_resolution from public.units
  where tenant_id = p_tenant and id = p_unit for update;
  -- encerramento forçado exige, daqui em diante, liberação para voltar a operar
  if p_forced then
    perform app.grant_write('units', p_unit, 'operation_release');
    -- quem era proprietário num forçado anterior segue alcançado enquanto a unidade não voltou a operar
    v_owners := app.account_owners(p_tenant) || coalesce((select d.owner_ids from public.units n
      cross join lateral app.last_unit_block(n.tenant_id, n.id) d
      where n.tenant_id = p_tenant and n.id = p_unit and n.operation_release is not null), '{}');
  end if;
  update public.units set state = 'closed',
    operation_release = case when p_forced then 'required' else operation_release end
  where tenant_id = p_tenant and id = p_unit returning * into v;
  insert into public.unit_closures (tenant_id, unit_id, closing_started_at, closing_deadline, closed_at,
    retain_until, resolution_only, forced, block_scope, owner_ids, pendings, closed_by, reason)
  values (p_tenant, p_unit, v.closing_started_at, v.closing_deadline, v.closed_at, v.retain_until,
    v_resolution, p_forced, p_scope, v_owners, p_pendings, app.uid(), p_reason);
end $$;

create function public.unit_pendings(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'units.manage');
  if not exists (select 1 from public.units where tenant_id = p_tenant and id = p_unit) then
    raise exception 'unknown unit' using errcode = '22023';
  end if;
  return app.pending_counts(app.unit_pending_items(p_tenant, p_unit));
end $$;

create function public.close_unit(p_tenant uuid, p_unit uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v public.units; v_items jsonb;
begin
  -- trava a unidade: gravações em andamento terminam antes da contagem
  v := app.require_unit_manager(p_tenant, p_unit);
  if v.state <> 'closing' then raise exception 'unit is not closing' using errcode = '55000'; end if;
  v_items := app.unit_pending_items(p_tenant, p_unit);
  if exists (select 1 from unnest(app.blocking_pendings()) k where jsonb_array_length(v_items -> k) > 0) then
    raise exception 'unit has pending items: %', app.pending_counts(v_items) using errcode = '55000';
  end if;
  perform app.close_now(p_tenant, p_unit, null, v_items, null);
end $$;

-- Exceção administrativa: encerra mesmo com pendências, que ficam registradas e congeladas.
-- O alcance do bloqueio é escolhido aqui: só a unidade (padrão), ou, por decisão do proprietário da
-- Bortys, a empresa legal ou a conta inteira.
create function public.platform_close_unit(p_tenant uuid, p_unit uuid, p_reason text,
  p_scope text default 'unit', p_include_shared_roots boolean default null) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_state text; v_release text;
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
  select state, operation_release into v_state, v_release
  from public.units where tenant_id = p_tenant and id = p_unit for update;
  if v_state is null then
    raise exception 'unknown unit' using errcode = '22023';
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
  perform app.audit(p_tenant, 'force_close', 'units', p_unit::text, jsonb_build_object('state', v_state),
    jsonb_build_object('state', 'closed', 'block_scope', p_scope), p_reason);
end $$;

-- ───────────────────────── orçamento aprovado sem ordem de serviço ─────────────────────────

-- Só em unidade em encerramento que já não pode dar ordem ao orçamento: reaberta para resolver
-- pendências, ou com o prazo vencido. Encerra a pendência operacional: não apaga a aprovação nem
-- toca em lançamentos ou pagamentos, e o orçamento cancelado nunca vira ordem.
create function public.cancel_approved_quote(p_tenant uuid, p_unit uuid, p_quote uuid, p_reason text)
returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_state text; v_resolution boolean; v_deadline timestamptz; v_status text; v_id uuid;
begin
  -- a procura por ordem precisa enxergar a que foi confirmada enquanto esperava a trava do orçamento
  if current_setting('transaction_isolation') <> 'read committed' then
    raise exception 'cancelling an approved quote requires read committed isolation' using errcode = '0A000';
  end if;
  perform app.lock_tenant(p_tenant);
  if p_unit is null or not (app.module_enabled(p_tenant, 'sales')
      and app.has_perm(p_tenant, 'quotes.approve', p_unit)) then
    raise exception 'permission quotes.approve required' using errcode = '42501';
  end if;
  perform app.require_reason(p_reason);
  -- trava compartilhada: mudar a unidade exige a trava da conta, que já está tomada; exclusiva,
  -- entraria em impasse com uma ordem sendo gravada para o mesmo orçamento
  select state, resolution_only, closing_deadline into v_state, v_resolution, v_deadline from public.units
  where tenant_id = p_tenant and id = p_unit for share;
  if v_state is null then raise exception 'unknown unit' using errcode = '22023'; end if;
  if v_state <> 'closing' or not (v_resolution or clock_timestamp() > v_deadline) then
    raise exception 'only a unit past its closing deadline, or reopened for pending items, cancels an approved quote'
      using errcode = '55000';
  end if;
  select status into v_status from public.quotes
  where tenant_id = p_tenant and unit_id = p_unit and id = p_quote for update;
  if v_status is distinct from 'approved' or exists (select 1 from public.work_orders
       where tenant_id = p_tenant and quote_id = p_quote) then
    raise exception 'quote is not an approved quote without work order' using errcode = '22023';
  end if;
  perform app.grant_write('quotes', p_quote, 'cancel_approved');
  perform app.grant_write('quotes', p_quote, 'update');
  update public.quotes set status = 'cancelled'
  where tenant_id = p_tenant and unit_id = p_unit and id = p_quote;
  perform app.require_grant_used('quotes', p_quote, 'cancel_approved');
  perform app.require_grant_used('quotes', p_quote, 'update');
  insert into public.quote_cancellations (tenant_id, unit_id, quote_id, reason, actor_id)
  values (p_tenant, p_unit, p_quote, p_reason, app.uid()) returning id into v_id;
  return v_id;
end $$;

-- ───────────────────────── acertos pós-encerramento ─────────────────────────
-- Não existe permissão genérica de escrita: cada função faz uma gravação, ligada a um registro que
-- já existe, com permissão própria, motivo, chave de idempotência e rastro.

-- Autoriza antes de consultar qualquer registro. Devolve o alvo se a chave já foi usada.
create function app.post_closure_begin(p_tenant uuid, p_unit uuid, p_kind text, p_key text, p_reason text,
                                       p_request jsonb, p_reversal boolean) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v public.post_closure_operations; v_state text;
begin
  perform app.lock_tenant(p_tenant);
  if p_unit is null or not (app.module_enabled(p_tenant, 'finance')
      and app.has_perm(p_tenant, 'finance.post_closure', p_unit)
      and app.has_perm(p_tenant, 'finance.write', p_unit)
      and (not p_reversal or app.has_perm(p_tenant, 'finance.reverse', p_unit))) then
    raise exception 'post closure authorization required' using errcode = '42501';
  end if;
  perform app.require_reason(p_reason);
  if p_key is null or length(p_key) not between 8 and 200 then
    raise exception 'idempotency key required' using errcode = '22023';
  end if;
  select * into v from public.post_closure_operations where tenant_id = p_tenant and idempotency_key = p_key;
  if found then
    if v.unit_id <> p_unit or v.kind <> p_kind or v.request <> p_request then
      raise exception 'idempotency key reused with a different request' using errcode = '22023';
    end if;
    return v.target_id;
  end if;
  select state into v_state from public.units where tenant_id = p_tenant and id = p_unit for share;
  if v_state is null then raise exception 'unknown unit' using errcode = '22023'; end if;
  if v_state = 'active' then
    raise exception 'unit is operating: use the regular operations' using errcode = '55000';
  end if;
  return null;
end $$;

create function app.post_closure_finish(p_tenant uuid, p_unit uuid, p_kind text, p_key text, p_reason text,
  p_request jsonb, p_source_table text, p_source uuid, p_target_table text, p_target uuid, p_operation text)
returns uuid
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_grant_used(p_target_table, p_target, p_operation);
  insert into public.post_closure_operations (tenant_id, unit_id, idempotency_key, kind, source_table,
    source_id, target_table, target_id, request, reason, actor_id)
  values (p_tenant, p_unit, p_key, p_kind, p_source_table, p_source, p_target_table, p_target,
    p_request, p_reason, app.uid());
  return p_target;
end $$;

-- Reembolso, contestação ou estorno de um lançamento (valor integral).
create function public.post_closure_reverse(p_tenant uuid, p_unit uuid, p_entry uuid, p_kind text,
                                            p_reason text, p_key text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_request jsonb := jsonb_build_object('entry', p_entry, 'type', p_kind);
  v_done uuid; v public.ledger_entries; v_id uuid := gen_random_uuid();
begin
  v_done := app.post_closure_begin(p_tenant, p_unit, 'reverse', p_key, p_reason, v_request, true);
  if v_done is not null then return v_done; end if;
  if p_kind is null or p_kind not in ('refund', 'chargeback', 'reversal') then
    raise exception 'unknown reversal type' using errcode = '22023';
  end if;
  select * into v from public.ledger_entries where tenant_id = p_tenant and unit_id = p_unit and id = p_entry;
  if not found then raise exception 'unknown entry' using errcode = '22023'; end if;
  perform app.grant_write('ledger_entries', v_id, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, direction, amount_cents, currency,
    source_type, source_id, reverses_id)
  values (p_tenant, p_unit, v_id, case v.direction when 'in' then 'out' else 'in' end, v.amount_cents,
    v.currency, 'post_closure_' || p_kind, v.id::text, v.id);
  return app.post_closure_finish(p_tenant, p_unit, 'reverse', p_key, p_reason, v_request,
    'ledger_entries', p_entry, 'ledger_entries', v_id, 'insert');
end $$;

-- Contestação ganha: o valor de um recebimento contestado volta, uma única vez.
create function public.post_closure_restore(p_tenant uuid, p_unit uuid, p_reversal uuid, p_reason text,
                                            p_key text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_request jsonb := jsonb_build_object('reversal', p_reversal);
  v_done uuid; v public.ledger_entries; v_id uuid := gen_random_uuid();
begin
  v_done := app.post_closure_begin(p_tenant, p_unit, 'restore', p_key, p_reason, v_request, true);
  if v_done is not null then return v_done; end if;
  select * into v from public.ledger_entries
  where tenant_id = p_tenant and unit_id = p_unit and id = p_reversal;
  if not found or v.reverses_id is null or v.direction <> 'out'
     or v.source_type not in ('chargeback', 'post_closure_chargeback') then
    raise exception 'only a charged back receipt can be restored' using errcode = '22023';
  end if;
  perform app.grant_write('ledger_entries', v_id, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, direction, amount_cents, currency,
    source_type, source_id)
  values (p_tenant, p_unit, v_id, 'in', v.amount_cents, v.currency, 'dispute_won', v.id::text);
  return app.post_closure_finish(p_tenant, p_unit, 'restore', p_key, p_reason, v_request,
    'ledger_entries', p_reversal, 'ledger_entries', v_id, 'insert');
end $$;

-- Confirmação tardia: recebimento de uma ordem concluída, pelo total aprovado, uma única vez.
create function public.post_closure_record_receipt(p_tenant uuid, p_unit uuid, p_work_order uuid,
                                                   p_reason text, p_key text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_request jsonb := jsonb_build_object('work_order', p_work_order);
  v_done uuid; v_amount bigint; v_currency text; v_id uuid := gen_random_uuid();
begin
  v_done := app.post_closure_begin(p_tenant, p_unit, 'record_receipt', p_key, p_reason, v_request, false);
  if v_done is not null then return v_done; end if;
  select q.total_cents, q.currency into v_amount, v_currency
  from public.work_orders w
  join public.quotes q on q.tenant_id = w.tenant_id and q.unit_id = w.unit_id and q.id = w.quote_id
  where w.tenant_id = p_tenant and w.unit_id = p_unit and w.id = p_work_order
    and w.status = 'done' and q.status = 'approved' and q.total_cents > 0;
  if not found then
    raise exception 'work order has no approved amount to receive' using errcode = '22023';
  end if;
  perform app.grant_write('ledger_entries', v_id, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, direction, amount_cents, currency,
    source_type, source_id)
  values (p_tenant, p_unit, v_id, 'in', v_amount, v_currency, 'work_order', p_work_order::text);
  return app.post_closure_finish(p_tenant, p_unit, 'record_receipt', p_key, p_reason, v_request,
    'work_orders', p_work_order, 'ledger_entries', v_id, 'insert');
end $$;

-- Referência de pagamento do provedor para um lançamento que já existe.
create function public.post_closure_register_payment(p_tenant uuid, p_unit uuid, p_entry uuid,
  p_provider text, p_external_id text, p_reason text, p_key text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_request jsonb := jsonb_build_object('entry', p_entry, 'provider', p_provider, 'external_id', p_external_id);
  v_done uuid; v_id uuid := gen_random_uuid();
begin
  v_done := app.post_closure_begin(p_tenant, p_unit, 'register_payment', p_key, p_reason, v_request, false);
  if v_done is not null then return v_done; end if;
  if not exists (select 1 from public.ledger_entries
                 where tenant_id = p_tenant and unit_id = p_unit and id = p_entry) then
    raise exception 'unknown entry' using errcode = '22023';
  end if;
  perform app.grant_write('payment_references', v_id, 'insert');
  insert into public.payment_references (tenant_id, unit_id, id, ledger_entry_id, provider, external_id)
  values (p_tenant, p_unit, v_id, p_entry, p_provider, p_external_id);
  return app.post_closure_finish(p_tenant, p_unit, 'register_payment', p_key, p_reason, v_request,
    'ledger_entries', p_entry, 'payment_references', v_id, 'insert');
end $$;

-- Liquidação: muda a situação de um pagamento existente, pelas transições normais.
create function public.post_closure_settle_payment(p_tenant uuid, p_unit uuid, p_payment uuid, p_status text,
                                                   p_reason text, p_key text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_request jsonb := jsonb_build_object('payment', p_payment, 'status', p_status);
  v_done uuid; v_status text;
begin
  v_done := app.post_closure_begin(p_tenant, p_unit, 'settle_payment', p_key, p_reason, v_request,
                                   p_status is not distinct from 'refunded');
  if v_done is not null then return v_done; end if;
  select status into v_status from public.payment_references
  where tenant_id = p_tenant and unit_id = p_unit and id = p_payment for update;
  if not found or p_status is null or p_status = v_status then
    raise exception 'nothing to settle' using errcode = '22023';
  end if;
  perform app.grant_write('payment_references', p_payment, 'update');
  update public.payment_references set status = p_status
  where tenant_id = p_tenant and unit_id = p_unit and id = p_payment;
  return app.post_closure_finish(p_tenant, p_unit, 'settle_payment', p_key, p_reason, v_request,
    'payment_references', p_payment, 'payment_references', p_payment, 'update');
end $$;

-- Conciliação: liga um pagamento ainda sem lançamento a um lançamento existente.
create function public.post_closure_link_payment(p_tenant uuid, p_unit uuid, p_payment uuid, p_entry uuid,
                                                 p_reason text, p_key text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_request jsonb := jsonb_build_object('payment', p_payment, 'entry', p_entry);
  v_done uuid;
begin
  v_done := app.post_closure_begin(p_tenant, p_unit, 'link_payment', p_key, p_reason, v_request, false);
  if v_done is not null then return v_done; end if;
  perform 1 from public.payment_references
  where tenant_id = p_tenant and unit_id = p_unit and id = p_payment and ledger_entry_id is null for update;
  if not found or not exists (select 1 from public.ledger_entries
       where tenant_id = p_tenant and unit_id = p_unit and id = p_entry) then
    raise exception 'nothing to reconcile' using errcode = '22023';
  end if;
  perform app.grant_write('payment_references', p_payment, 'update');
  update public.payment_references set ledger_entry_id = p_entry
  where tenant_id = p_tenant and unit_id = p_unit and id = p_payment;
  return app.post_closure_finish(p_tenant, p_unit, 'link_payment', p_key, p_reason, v_request,
    'payment_references', p_payment, 'payment_references', p_payment, 'update');
end $$;

revoke execute on all functions in schema app from public;
revoke execute on all functions in schema public from public, anon;
grant execute on function public.unit_pendings(uuid, uuid), public.close_unit(uuid, uuid),
  public.platform_close_unit(uuid, uuid, text, text, boolean),
  public.cancel_approved_quote(uuid, uuid, uuid, text),
  public.post_closure_reverse(uuid, uuid, uuid, text, text, text),
  public.post_closure_restore(uuid, uuid, uuid, text, text),
  public.post_closure_record_receipt(uuid, uuid, uuid, text, text),
  public.post_closure_register_payment(uuid, uuid, uuid, text, text, text, text),
  public.post_closure_settle_payment(uuid, uuid, uuid, text, text, text),
  public.post_closure_link_payment(uuid, uuid, uuid, uuid, text, text) to authenticated;

-- Cada chave estrangeira tem índice que começa pelas colunas dela: sem ele, apagar ou alterar a
-- linha referenciada e cruzar as duas tabelas varre a tabela inteira.
create index bookings_customer_asset_fk_idx on public.bookings (tenant_id, customer_id, asset_id);
create index bookings_legal_entity_customer_fk_idx on public.bookings (tenant_id, legal_entity_id, customer_id);
create index bookings_legal_entity_unit_fk_idx on public.bookings (tenant_id, legal_entity_id, unit_id);
create index bookings_unit_resource_fk_idx on public.bookings (tenant_id, unit_id, resource_id);
create index consent_records_legal_entity_customer_fk_idx on public.consent_records (tenant_id, legal_entity_id, customer_id);
create index conversations_legal_entity_customer_fk_idx on public.conversations (tenant_id, legal_entity_id, customer_id);
create index conversations_legal_entity_unit_fk_idx on public.conversations (tenant_id, legal_entity_id, unit_id);
create index customer_assets_legal_entity_customer_fk_idx on public.customer_assets (tenant_id, legal_entity_id, customer_id);
create index ledger_entries_legal_entity_unit_fk_idx on public.ledger_entries (tenant_id, legal_entity_id, unit_id);
create index ledger_entries_unit_reverses_fk_idx on public.ledger_entries (tenant_id, unit_id, reverses_id);
create index messages_unit_conversation_fk_idx on public.messages (tenant_id, unit_id, conversation_id);
create index payment_references_legal_entity_unit_fk_idx on public.payment_references (tenant_id, legal_entity_id, unit_id);
create index payment_references_unit_ledger_entry_fk_idx on public.payment_references (tenant_id, unit_id, ledger_entry_id);
create index post_closure_operations_unit_fk_idx on public.post_closure_operations (tenant_id, unit_id);
create index quote_cancellations_unit_quote_fk_idx on public.quote_cancellations (tenant_id, unit_id, quote_id);
create index quote_lines_unit_quote_fk_idx on public.quote_lines (tenant_id, unit_id, quote_id);
create index quote_lines_catalog_item_fk_idx on public.quote_lines (tenant_id, catalog_item_id);
create index quotes_unit_customer_request_fk_idx on public.quotes (tenant_id, unit_id, customer_id, request_id);
create index quotes_legal_entity_customer_fk_idx on public.quotes (tenant_id, legal_entity_id, customer_id);
create index quotes_legal_entity_unit_fk_idx on public.quotes (tenant_id, legal_entity_id, unit_id);
create index service_requests_customer_asset_fk_idx on public.service_requests (tenant_id, customer_id, asset_id);
create index service_requests_legal_entity_customer_fk_idx on public.service_requests (tenant_id, legal_entity_id, customer_id);
create index service_requests_legal_entity_unit_fk_idx on public.service_requests (tenant_id, legal_entity_id, unit_id);
create index stock_items_catalog_item_fk_idx on public.stock_items (tenant_id, catalog_item_id);
create index stock_movements_unit_stock_item_fk_idx on public.stock_movements (tenant_id, unit_id, stock_item_id);
create index work_orders_unit_customer_booking_fk_idx on public.work_orders (tenant_id, unit_id, customer_id, booking_id);
create index work_orders_unit_customer_quote_fk_idx on public.work_orders (tenant_id, unit_id, customer_id, quote_id);
create index work_orders_customer_asset_fk_idx on public.work_orders (tenant_id, customer_id, asset_id);
create index work_orders_legal_entity_customer_fk_idx on public.work_orders (tenant_id, legal_entity_id, customer_id);
create index work_orders_legal_entity_unit_fk_idx on public.work_orders (tenant_id, legal_entity_id, unit_id);
