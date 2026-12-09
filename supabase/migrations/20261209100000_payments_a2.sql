-- A2: pagamentos integrados e fiscal, SEM provedor real.
-- O banco guarda o que o Bortys decide e prova; o formato de cada provedor fica nos adaptadores (aplicação), que entregam
-- aqui eventos já normalizados. Seis coisas separadas:
--   recebível/parcela      receivables                (A1)
--   tentativa de pagamento payment_attempts           (a intenção de cobrar, por meio, ligada à parcela)
--   evento externo         payment_events             (caixa de entrada: persiste antes de qualquer lógica; fiscal usa a mesma)
--   baixa                  receivable_payments        (origin 'external', com taxa; reembolso = kind 'refund')
--   repasse (liquidação)   provider_settlements       (o dinheiro que o provedor repassa, em lote, já líquido)
--   documento fiscal       fiscal_documents + fiscal_events
-- Pagamento aprovado NÃO é liquidação: a parcela baixa na confirmação; a tentativa só vira 'settled' quando um repasse a cobre.
-- risco: aditiva, exceto receivable_payments (kind 'refund' + refund_of; check de kind recriado), receivable_events (check de
-- kind recriado) e app.export_sections. Nenhum provedor, credencial ou certificado: modo 'live' é recusado pela estrutura.
-- Para desfazer: remover tabelas e funções novas e restaurar os dois checks (só sem reembolsos gravados).

-- ───────────────────────── reembolso parcial ou total vindo do provedor ─────────────────────────
alter table public.receivable_payments drop constraint receivable_payments_kind_check;
alter table public.receivable_payments
  add column refund_of uuid,
  add constraint receivable_payments_kind_check check (kind in ('payment', 'reversal', 'refund')),
  add check ((kind = 'refund') = (refund_of is not null)),
  add check (kind <> 'refund' or origin = 'external'),
  add foreign key (tenant_id, refund_of) references public.receivable_payments (tenant_id, id);
create index receivable_payments_refund_fk on public.receivable_payments (tenant_id, refund_of);
alter table public.receivable_events drop constraint receivable_events_kind_check;
alter table public.receivable_events
  add constraint receivable_events_kind_check
  check (kind in ('opened', 'paid', 'payment_reversed', 'rescheduled', 'cancelled', 'refunded'));

-- ───────────────────────── contas de provedor ─────────────────────────
-- Nunca o segredo: só a referência (nome no cofre) e a impressão digital para conferir a troca. 'live' não existe ainda.
create table public.provider_accounts (
  tenant_id          uuid not null,
  unit_id            uuid not null,
  id                 uuid not null default gen_random_uuid(),
  legal_entity_id    uuid not null,
  provider           text not null check (provider ~ '^[a-z_]{2,40}$'),
  channel            text not null check (channel in ('payments', 'fiscal')),
  mode               text not null check (mode in ('simulator', 'sandbox')),
  status             text not null default 'active' check (status in ('active', 'disabled')),
  secret_ref         text not null check (secret_ref ~ '^[A-Za-z0-9_./-]{1,120}$'),
  secret_fingerprint text not null check (secret_fingerprint ~ '^[0-9a-f]{16,64}$'),
  created_at         timestamptz not null default now(),
  created_by         uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, unit_id, provider, channel, mode),
  foreign key (tenant_id, legal_entity_id, unit_id) references public.units (tenant_id, legal_entity_id, id)
);
create index provider_accounts_unit_fk on public.provider_accounts (tenant_id, legal_entity_id, unit_id);

-- ───────────────────────── tentativas de pagamento ─────────────────────────
create table public.payment_attempts (
  tenant_id           uuid not null,
  unit_id             uuid not null,
  id                  uuid not null default gen_random_uuid(),
  legal_entity_id     uuid not null,
  receivable_id       uuid not null,
  provider_account_id uuid not null,
  method              text not null check (method in ('pix', 'boleto', 'card', 'link')),
  amount_cents        bigint not null check (amount_cents between 1 and 1000000000000),
  currency            text not null default 'BRL' check (currency ~ '^[A-Z]{3}$'),
  status              text not null default 'created'
                      check (status in ('created', 'pending', 'confirmed', 'settled', 'failed', 'expired', 'cancelled')),
  external_id         text check (external_id is null or length(external_id) between 1 and 200),
  idempotency_key     text not null check (idempotency_key ~ '^[A-Za-z0-9_-]{22,64}$'),
  expires_at          timestamptz,
  fee_cents           bigint not null default 0 check (fee_cents >= 0),
  refunded_cents      bigint not null default 0 check (refunded_cents >= 0),
  payment_id          uuid,           -- a baixa que esta tentativa gerou
  confirmed_at        timestamptz,
  settled_at          timestamptz,
  lease_token         uuid,
  locked_until        timestamptz,
  attempts            int not null default 0,
  next_attempt_at     timestamptz not null default now(),
  last_error          text check (last_error is null or length(last_error) <= 500),
  created_at          timestamptz not null default now(),
  created_by          uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, idempotency_key),
  check (fee_cents <= amount_cents),
  check (refunded_cents <= amount_cents),
  check ((status in ('confirmed', 'settled')) = (confirmed_at is not null)),
  check ((status = 'settled') = (settled_at is not null)),
  foreign key (tenant_id, unit_id, receivable_id) references public.receivables (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, provider_account_id) references public.provider_accounts (tenant_id, unit_id, id),
  foreign key (tenant_id, legal_entity_id, unit_id) references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, payment_id) references public.receivable_payments (tenant_id, id)
);
create index payment_attempts_receivable_fk on public.payment_attempts (tenant_id, unit_id, receivable_id);
create index payment_attempts_account_fk on public.payment_attempts (tenant_id, unit_id, provider_account_id);
create index payment_attempts_unit_fk on public.payment_attempts (tenant_id, legal_entity_id, unit_id);
create index payment_attempts_payment_fk on public.payment_attempts (tenant_id, payment_id);
create unique index payment_attempts_external on public.payment_attempts (tenant_id, provider_account_id, external_id)
  where external_id is not null;
-- uma tentativa viva por parcela e meio; o cliente não paga duas vezes a mesma coisa sem querer
create unique index payment_attempts_one_live on public.payment_attempts (tenant_id, unit_id, receivable_id, method)
  where status in ('created', 'pending');
create index payment_attempts_work on public.payment_attempts (status, next_attempt_at);

-- ───────────────────────── caixa de entrada de eventos (pagamento e fiscal) ─────────────────────────
-- Grava antes de processar. A chave (conta, id do evento) torna a repetição inofensiva. O conteúdo é só o que o adaptador
-- normalizou, sem dado do pagador: chaves fora da lista e conteúdo grande são recusados.
create table public.payment_events (
  tenant_id           uuid not null,
  unit_id             uuid not null,
  id                  uuid not null default gen_random_uuid(),
  provider_account_id uuid not null,
  provider_event_id   text not null check (length(provider_event_id) between 1 and 200),
  event_type          text not null check (event_type in (
    'payment.pending', 'payment.confirmed', 'payment.failed', 'payment.expired', 'payment.cancelled',
    'refund.created', 'dispute.opened', 'dispute.won', 'dispute.lost',
    'fiscal.processing', 'fiscal.authorized', 'fiscal.rejected', 'fiscal.contingency',
    'fiscal.cancelled', 'fiscal.cancel_rejected', 'fiscal.substituted')),
  occurred_at         timestamptz not null,
  payload             jsonb not null check (jsonb_typeof(payload) = 'object' and pg_column_size(payload) <= 4096),
  status              text not null default 'received' check (status in ('received', 'applied', 'stale', 'issue', 'dead')),
  outcome             text check (outcome is null or length(outcome) <= 500),
  attempts            int not null default 0,
  next_attempt_at     timestamptz not null default now(),
  lease_token         uuid,
  locked_until        timestamptz,
  last_error          text check (last_error is null or length(last_error) <= 500),
  received_at         timestamptz not null default now(),
  processed_at        timestamptz,
  primary key (tenant_id, id),
  unique (tenant_id, provider_account_id, provider_event_id),
  check (payload - array['attempt', 'refund', 'dispute', 'document', 'amount_cents', 'fee_cents', 'received_on',
                         'number', 'series', 'access_key', 'code', 'message', 'replaced_by', 'cause'] = '{}'::jsonb),
  foreign key (tenant_id, unit_id, provider_account_id) references public.provider_accounts (tenant_id, unit_id, id)
);
create index payment_events_account_fk on public.payment_events (tenant_id, unit_id, provider_account_id);
create index payment_events_work on public.payment_events (status, next_attempt_at);

-- ───────────────────────── reembolsos e disputas ─────────────────────────
create table public.payment_refunds (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  attempt_id      uuid not null,
  external_id     text not null check (length(external_id) between 1 and 200),
  amount_cents    bigint not null check (amount_cents between 1 and 1000000000000),
  cause           text not null check (cause in ('refund', 'chargeback')),
  payment_id      uuid not null,   -- a linha 'refund' em receivable_payments
  created_at      timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, attempt_id, external_id),
  foreign key (tenant_id, unit_id, attempt_id) references public.payment_attempts (tenant_id, unit_id, id),
  foreign key (tenant_id, payment_id) references public.receivable_payments (tenant_id, id)
);
create index payment_refunds_attempt_fk on public.payment_refunds (tenant_id, unit_id, attempt_id);
create index payment_refunds_payment_fk on public.payment_refunds (tenant_id, payment_id);

create table public.payment_disputes (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  attempt_id      uuid not null,
  external_id     text not null check (length(external_id) between 1 and 200),
  amount_cents    bigint not null check (amount_cents between 1 and 1000000000000),
  status          text not null default 'open' check (status in ('open', 'won', 'lost')),
  opened_at       timestamptz not null default now(),
  closed_at       timestamptz,
  primary key (tenant_id, id),
  unique (tenant_id, attempt_id, external_id),
  check ((status = 'open') = (closed_at is null)),
  foreign key (tenant_id, unit_id, attempt_id) references public.payment_attempts (tenant_id, unit_id, id)
);
create index payment_disputes_attempt_fk on public.payment_disputes (tenant_id, unit_id, attempt_id);

-- ───────────────────────── repasses e conciliação ─────────────────────────
create table public.provider_settlements (
  tenant_id           uuid not null,
  unit_id             uuid not null,
  id                  uuid not null default gen_random_uuid(),
  provider_account_id uuid not null,
  external_id         text not null check (length(external_id) between 1 and 200),
  paid_on             date not null,
  gross_cents         bigint not null check (gross_cents >= 0),
  fee_cents           bigint not null check (fee_cents >= 0),
  net_cents           bigint not null check (net_cents >= 0),
  items               int not null check (items between 0 and 5000),
  created_at          timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, provider_account_id, external_id),
  check (net_cents = gross_cents - fee_cents),
  foreign key (tenant_id, unit_id, provider_account_id) references public.provider_accounts (tenant_id, unit_id, id)
);
create index provider_settlements_account_fk on public.provider_settlements (tenant_id, unit_id, provider_account_id);

create table public.reconciliation_issues (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  kind            text not null check (kind in ('payment_not_applicable', 'amount_mismatch', 'refund_exceeds_payment',
                    'settlement_unmatched', 'settlement_amount', 'settlement_fee', 'settlement_missing', 'dead_event')),
  attempt_id      uuid,
  settlement_id   uuid,
  event_id        uuid,
  detail          text not null check (length(detail) between 1 and 2000),
  status          text not null default 'open' check (status in ('open', 'resolved')),
  resolution      text check (resolution is null or length(resolution) between 3 and 2000),
  created_at      timestamptz not null default now(),
  resolved_at     timestamptz,
  resolved_by     uuid,
  primary key (tenant_id, id),
  check ((status = 'resolved') = (resolved_at is not null and resolution is not null)),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, unit_id, attempt_id) references public.payment_attempts (tenant_id, unit_id, id),
  foreign key (tenant_id, settlement_id) references public.provider_settlements (tenant_id, id),
  foreign key (tenant_id, event_id) references public.payment_events (tenant_id, id)
);
create index reconciliation_issues_unit_fk on public.reconciliation_issues (tenant_id, unit_id);
create index reconciliation_issues_attempt_fk on public.reconciliation_issues (tenant_id, unit_id, attempt_id);
create index reconciliation_issues_settlement_fk on public.reconciliation_issues (tenant_id, settlement_id);
create index reconciliation_issues_event_fk on public.reconciliation_issues (tenant_id, event_id);
-- a mesma divergência não se repete a cada varredura
create unique index reconciliation_issues_once on public.reconciliation_issues (tenant_id, kind, coalesce(attempt_id, settlement_id, event_id))
  where status = 'open';

-- ───────────────────────── documentos fiscais ─────────────────────────
-- Documento fiscal não é pagamento: tem ciclo próprio. Não guarda XML nem PDF em linha (isso é anexo); guarda a chave e o estado.
create table public.fiscal_documents (
  tenant_id           uuid not null,
  unit_id             uuid not null,
  id                  uuid not null default gen_random_uuid(),
  legal_entity_id     uuid not null,
  receivable_id       uuid not null,
  provider_account_id uuid not null,
  kind                text not null check (kind in ('nfse', 'nfe', 'nfce')),
  status              text not null default 'queued' check (status in (
    'queued', 'processing', 'contingency', 'authorized', 'rejected', 'cancel_requested', 'cancelled', 'substituted')),
  external_id         text check (external_id is null or length(external_id) between 1 and 200),
  idempotency_key     text not null check (idempotency_key ~ '^[A-Za-z0-9_-]{22,64}$'),
  number              text check (number is null or length(number) between 1 and 20),
  series              text check (series is null or length(series) between 1 and 10),
  access_key          text check (access_key is null or access_key ~ '^[0-9]{44,50}$'),
  reject_code         text check (reject_code is null or length(reject_code) <= 40),
  reject_message      text check (reject_message is null or length(reject_message) <= 500),
  cancel_reason       text check (cancel_reason is null or length(cancel_reason) between 15 and 2000),
  replaced_by         uuid,
  authorized_at       timestamptz,
  lease_token         uuid,
  locked_until        timestamptz,
  attempts            int not null default 0,
  next_attempt_at     timestamptz not null default now(),
  last_error          text check (last_error is null or length(last_error) <= 500),
  created_at          timestamptz not null default now(),
  created_by          uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, idempotency_key),
  check ((authorized_at is not null) = (status in ('authorized', 'cancel_requested', 'cancelled', 'substituted'))),
  check ((status in ('authorized', 'cancel_requested', 'cancelled', 'substituted')) = (number is not null)),
  check ((status in ('cancel_requested', 'cancelled')) = (cancel_reason is not null)),
  check ((status = 'rejected') = (reject_code is not null)),
  foreign key (tenant_id, unit_id, receivable_id) references public.receivables (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, provider_account_id) references public.provider_accounts (tenant_id, unit_id, id),
  foreign key (tenant_id, legal_entity_id, unit_id) references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, unit_id, replaced_by) references public.fiscal_documents (tenant_id, unit_id, id)
);
create index fiscal_documents_receivable_fk on public.fiscal_documents (tenant_id, unit_id, receivable_id);
create index fiscal_documents_account_fk on public.fiscal_documents (tenant_id, unit_id, provider_account_id);
create index fiscal_documents_unit_fk on public.fiscal_documents (tenant_id, legal_entity_id, unit_id);
create index fiscal_documents_replaced_fk on public.fiscal_documents (tenant_id, unit_id, replaced_by);
create unique index fiscal_documents_external on public.fiscal_documents (tenant_id, provider_account_id, external_id)
  where external_id is not null;
create unique index fiscal_documents_one_live on public.fiscal_documents (tenant_id, unit_id, receivable_id, kind)
  where status not in ('rejected', 'cancelled', 'substituted');
create index fiscal_documents_work on public.fiscal_documents (status, next_attempt_at);

create table public.fiscal_events (
  tenant_id      uuid not null,
  unit_id        uuid not null,
  id             uuid not null default gen_random_uuid(),
  document_id    uuid not null,
  kind           text not null check (length(kind) between 3 and 40),
  from_status    text,
  to_status      text not null,
  detail         text check (detail is null or length(detail) <= 2000),
  created_at     timestamptz not null default clock_timestamp(),
  created_by     uuid,
  primary key (tenant_id, id),
  foreign key (tenant_id, unit_id, document_id) references public.fiscal_documents (tenant_id, unit_id, id)
);
create index fiscal_events_document_fk on public.fiscal_events (tenant_id, unit_id, document_id, created_at);

-- ───────────────────────── mesmas travas de todo o financeiro ─────────────────────────
do $$
declare t text;
begin
  foreach t in array array['provider_accounts', 'payment_attempts', 'payment_events', 'payment_refunds', 'payment_disputes',
                           'provider_settlements', 'reconciliation_issues', 'fiscal_documents', 'fiscal_events'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated', t);
    execute format('create trigger no_truncate before truncate on public.%I for each statement execute function app.forbid_change()', t);
    execute format('create trigger q_unit_state after insert or update or delete on public.%I
                    for each row execute function app.guard_unit_state()', t);
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
  end loop;
  -- só se acrescenta
  foreach t in array array['payment_refunds', 'provider_settlements', 'fiscal_events'] loop
    execute format('create trigger a_append_only before update on public.%I for each row execute function app.guard_receivable_payment()', t);
  end loop;
end $$;
-- eventos: só o processamento muda estado, resultado e tentativas; o conteúdo e a identidade são imutáveis
create function app.guard_payment_event() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if (new.tenant_id, new.unit_id, new.id, new.provider_account_id, new.provider_event_id, new.event_type, new.occurred_at, new.payload, new.received_at)
     is distinct from
     (old.tenant_id, old.unit_id, old.id, old.provider_account_id, old.provider_event_id, old.event_type, old.occurred_at, old.payload, old.received_at) then
    raise exception 'a received event is immutable' using errcode = '23514';
  end if;
  if old.status in ('applied', 'stale', 'issue', 'dead') and new.status is distinct from old.status then
    raise exception 'a processed event keeps its result' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger a_immutable before update on public.payment_events for each row execute function app.guard_payment_event();
-- tentativa e documento: identidade e valor imutáveis (só estado e resultado andam)
create function app.guard_a2_identity() returns trigger
language plpgsql set search_path = '' as
$$
declare k text;
begin
  foreach k in array array['tenant_id', 'id', 'unit_id', 'legal_entity_id', 'receivable_id', 'provider_account_id', 'method',
                           'amount_cents', 'currency', 'kind', 'idempotency_key', 'created_at', 'provider', 'channel', 'mode'] loop
    if (to_jsonb(old) -> k) is distinct from (to_jsonb(new) -> k) then
      raise exception 'column % is immutable', k using errcode = '23514';
    end if;
  end loop;
  return new;
end $$;
create trigger a_immutable before update on public.payment_attempts for each row execute function app.guard_a2_identity();
create trigger a_immutable before update on public.fiscal_documents for each row execute function app.guard_a2_identity();
create trigger a_immutable before update on public.payment_disputes for each row execute function app.guard_a2_identity();
create trigger a_immutable before update on public.provider_accounts for each row execute function app.guard_a2_identity();
create trigger a_immutable before update on public.reconciliation_issues for each row execute function app.guard_a2_identity();

-- Escrita do sistema (sem usuário) numa linha com gravação nomeada, dentro de uma função do A2 que já conferiu a autoridade.
create function app.a2_system_write(p_table text, p_id uuid) returns boolean
language sql stable security definer set search_path = '' as
$$ select coalesce(pg_catalog.current_setting('app.a2_system', true), '') = 'on'
     and exists (select 1 from app.write_grants g where g.xid = pg_current_xact_id() and g.table_name = p_table and g.row_id = p_id) $$;
revoke all on function app.a2_system_write(text, uuid) from public, anon, authenticated;

-- A máquina de estados continua valendo (inicia em pending; transições declaradas); só a identidade é dispensada para a gravação do sistema.
create or replace function app.enforce_state() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare
  v_perm text;
  v_unit uuid := nullif(to_jsonb(new) ->> 'unit_id', '')::uuid;
  v_ok boolean;
begin
  if app.uid() is null and not app.is_db_admin()
     and not (app.public_booking_op() and tg_table_name = 'bookings')
     and not (tg_table_name = 'payment_references' and app.a2_system_write('payment_references', new.id)) then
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

-- ───────────────────────── o ledger aceita a baixa e o reembolso vindos do provedor (sem usuário) ─────────────────────────
create or replace function app.guard_ledger() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v public.ledger_entries; v_system boolean;
begin
  -- A gravação nomeada de uma função do A2 (baixa e reembolso de origem externa) já teve a autoridade conferida: não há usuário,
  -- o evento vem do provedor. Exige a marca da transação, a gravação nomeada desta linha e uma origem reservada.
  v_system := coalesce(pg_catalog.current_setting('app.a2_system', true), '') = 'on'
    and new.source_type in ('receivable_payment', 'receivable_reversal')
    and exists (select 1 from app.write_grants g
       where g.xid = pg_current_xact_id() and g.table_name = 'ledger_entries' and g.row_id = new.id and g.operation = 'insert');
  if not v_system then perform app.require_write(new.tenant_id, 'finance.write', new.unit_id); end if;
  new.created_by := app.uid();
  new.created_at := clock_timestamp();
  if new.reverses_id is not null then
    if not v_system then perform app.require_write(new.tenant_id, 'finance.reverse', new.unit_id); end if;
    select * into v from public.ledger_entries
    where tenant_id = new.tenant_id and unit_id = new.unit_id and id = new.reverses_id;
    if v.id is null or v.reverses_id is not null or v.amount_cents <> new.amount_cents
       or v.currency <> new.currency or v.direction = new.direction then
      raise exception 'reversal must mirror an original entry' using errcode = '23514';
    end if;
  end if;
  -- origens com significado próprio. As das operações pós-encerramento e as dos recebíveis só as próprias funções gravam
  if (starts_with(new.source_type, 'post_closure_') or new.source_type in ('receivable_payment', 'receivable_reversal'))
     and not exists (select 1 from app.write_grants g
       where g.xid = pg_current_xact_id() and g.table_name = 'ledger_entries' and g.row_id = new.id
         and g.operation = 'insert') then
    raise exception 'source is reserved to its own operation' using errcode = '23514';
  end if;
  -- um lançamento de baixa só se estorna pela função de estorno do recebível (que mantém o saldo do recebível correto)
  if new.reverses_id is not null and new.source_type <> 'receivable_reversal' and exists (
       select 1 from public.receivable_payments p
       where p.tenant_id = new.tenant_id and p.unit_id = new.unit_id and p.ledger_entry_id = new.reverses_id) then
    raise exception 'a receivable payment is reversed through its receivable' using errcode = '23514';
  end if;
  return new;
end $$;


-- ───────────────────────── cancelar o recebível cuida das tentativas e do fiscal ─────────────────────────
create function app.guard_receivable_a2() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare v uuid;
begin
  if new.status = 'cancelled' and old.status <> 'cancelled' then
    -- nota autorizada se cancela primeiro (é um ato fiscal), depois a cobrança
    if exists (select 1 from public.fiscal_documents d where d.tenant_id = new.tenant_id and d.unit_id = new.unit_id
               and d.receivable_id = new.id and d.status in ('authorized', 'cancel_requested', 'processing', 'contingency')) then
      raise exception 'cancel the fiscal document first' using errcode = '23514';
    end if;
    -- gravação nomeada: o cancelamento do orçamento pode rodar em unidade em encerramento
    for v in select x.id from public.payment_attempts x where x.tenant_id = new.tenant_id and x.unit_id = new.unit_id
             and x.receivable_id = new.id and x.status in ('created', 'pending') for update loop
      perform app.grant_write('payment_attempts', v, 'update');
      update public.payment_attempts set status = 'cancelled' where tenant_id = new.tenant_id and id = v;
      perform app.require_grant_used('payment_attempts', v, 'update');
    end loop;
    for v in select x.id from public.fiscal_documents x where x.tenant_id = new.tenant_id and x.unit_id = new.unit_id
             and x.receivable_id = new.id and x.status = 'queued' for update loop
      perform app.grant_write('fiscal_documents', v, 'update');
      update public.fiscal_documents set status = 'rejected', reject_code = 'CANCELLED', reject_message = 'receivable cancelled'
       where tenant_id = new.tenant_id and id = v;
      perform app.require_grant_used('fiscal_documents', v, 'update');
    end loop;
  end if;
  return null;
end $$;
create trigger r_a2 after update on public.receivables for each row execute function app.guard_receivable_a2();

-- ───────────────────────── núcleo: baixa e reembolso de origem externa ─────────────────────────
create function app.a2_method(p_method text) returns text language sql immutable set search_path = '' as
$$ select case p_method when 'pix' then 'pix' when 'card' then 'card' else 'other' end $$;

create function app.a2_issue(p_tenant uuid, p_unit uuid, p_kind text, p_attempt uuid, p_settlement uuid, p_event uuid, p_detail text)
returns void language plpgsql security definer set search_path = '' as
$$
begin
  insert into public.reconciliation_issues (tenant_id, unit_id, kind, attempt_id, settlement_id, event_id, detail)
  values (p_tenant, p_unit, p_kind, p_attempt, p_settlement, p_event, left(p_detail, 2000))
  on conflict (tenant_id, kind, coalesce(attempt_id, settlement_id, event_id)) where status = 'open' do nothing;
end $$;

create function app.a2_pay(a public.payment_attempts, p_fee bigint, p_received date, p_seed text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  r public.receivables; v_id uuid := gen_random_uuid(); v_ref uuid := gen_random_uuid(); acc public.provider_accounts;
  v_paid bigint; v_status text;
  v_key text := 'ex' || substr(encode(sha256(convert_to(p_seed, 'utf8')), 'hex'), 1, 40);
begin
  select * into r from public.receivables x where x.tenant_id = a.tenant_id and x.unit_id = a.unit_id and x.id = a.receivable_id for update;
  select * into acc from public.provider_accounts x where x.tenant_id = a.tenant_id and x.id = a.provider_account_id;
  perform pg_catalog.set_config('app.a2_system', 'on', true);
  perform app.grant_write('ledger_entries', v_id, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, legal_entity_id, direction, amount_cents, currency, source_type, source_id)
  values (a.tenant_id, a.unit_id, v_id, r.legal_entity_id, 'in', a.amount_cents, r.currency, 'receivable_payment', v_id::text);
  perform app.consume_grant('ledger_entries', v_id, 'insert');
  perform app.grant_write('payment_references', v_ref, 'insert');
  insert into public.payment_references (tenant_id, unit_id, id, legal_entity_id, ledger_entry_id, provider, external_id, status)
  values (a.tenant_id, a.unit_id, v_ref, r.legal_entity_id, v_id, acc.provider, a.external_id, 'pending');
  perform app.consume_grant('payment_references', v_ref, 'insert');
  perform app.grant_write('payment_references', v_ref, 'update');
  update public.payment_references set status = 'confirmed' where tenant_id = a.tenant_id and id = v_ref;
  perform app.consume_grant('payment_references', v_ref, 'update');
  insert into public.receivable_payments (tenant_id, unit_id, id, receivable_id, kind, amount_cents, method, received_on, idempotency_key,
                                          ledger_entry_id, origin, fee_cents, payment_reference_id, note)
  values (a.tenant_id, a.unit_id, v_id, r.id, 'payment', a.amount_cents, app.a2_method(a.method), p_received, v_key, v_id,
          'external', p_fee, v_ref, 'pagamento confirmado pelo provedor');
  v_paid := r.paid_cents + a.amount_cents;
  v_status := case when v_paid = r.total_cents then 'paid' else 'partial' end;
  update public.receivables set paid_cents = v_paid, status = v_status where tenant_id = a.tenant_id and id = r.id;
  perform app.receivable_event(a.tenant_id, a.unit_id, r.id, 'paid', a.amount_cents, null, null, v_id, 'provedor');
  perform app.audit(a.tenant_id, 'receivable_paid_external', 'receivables', r.id::text, null, null, 'baixa por pagamento confirmado');
  perform pg_catalog.set_config('app.a2_system', 'off', true);
  return v_id;
end $$;

create function app.a2_refund(a public.payment_attempts, p_ref text, p_amount bigint, p_cause text, p_seed text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  p public.receivable_payments; r public.receivables; v_id uuid := gen_random_uuid(); v_paid bigint; v_status text;
  v_key text := 'rf' || substr(encode(sha256(convert_to(p_seed, 'utf8')), 'hex'), 1, 40);
begin
  select * into p from public.receivable_payments x where x.tenant_id = a.tenant_id and x.id = a.payment_id;
  select * into r from public.receivables x where x.tenant_id = a.tenant_id and x.unit_id = a.unit_id and x.id = p.receivable_id for update;
  perform pg_catalog.set_config('app.a2_system', 'on', true);
  perform app.grant_write('ledger_entries', v_id, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, legal_entity_id, direction, amount_cents, currency, source_type, source_id)
  values (a.tenant_id, a.unit_id, v_id, r.legal_entity_id, 'out', p_amount, r.currency, 'receivable_reversal', v_id::text);
  perform app.consume_grant('ledger_entries', v_id, 'insert');
  insert into public.receivable_payments (tenant_id, unit_id, id, receivable_id, kind, amount_cents, method, received_on, idempotency_key,
                                          ledger_entry_id, origin, payment_reference_id, refund_of, note)
  values (a.tenant_id, a.unit_id, v_id, r.id, 'refund', p_amount, p.method, app.tenant_today(a.tenant_id), v_key, v_id,
          'external', p.payment_reference_id, p.id, case p_cause when 'chargeback' then 'chargeback' else 'reembolso' end);
  v_paid := r.paid_cents - p_amount;
  v_status := case when r.status = 'cancelled' then 'cancelled' when v_paid = 0 then 'open' else 'partial' end;
  update public.receivables set paid_cents = v_paid, status = v_status where tenant_id = a.tenant_id and id = r.id;
  insert into public.payment_refunds (tenant_id, unit_id, attempt_id, external_id, amount_cents, cause, payment_id)
  values (a.tenant_id, a.unit_id, a.id, p_ref, p_amount, p_cause, v_id);
  update public.payment_attempts set refunded_cents = refunded_cents + p_amount where tenant_id = a.tenant_id and id = a.id;
  if a.refunded_cents + p_amount = a.amount_cents then
    perform app.grant_write('payment_references', p.payment_reference_id, 'update');
    update public.payment_references set status = 'refunded' where tenant_id = a.tenant_id and id = p.payment_reference_id;
    perform app.consume_grant('payment_references', p.payment_reference_id, 'update');
  end if;
  perform app.receivable_event(a.tenant_id, a.unit_id, r.id, 'refunded', p_amount, null, null, v_id, p_cause);
  perform app.audit(a.tenant_id, 'receivable_refunded', 'receivables', r.id::text, null, null, p_cause);
  perform pg_catalog.set_config('app.a2_system', 'off', true);
end $$;

-- ───────────────────────── aplicar um evento (pagamento) ─────────────────────────
-- Devolve 'applied', 'stale' (chegou atrasado ou repetido por outro caminho), 'issue' (virou pendência) ou 'deferred'
-- (depende de algo que ainda não chegou: tenta de novo mais tarde).
create function app.a2_apply_payment(e public.payment_events) returns text
language plpgsql security definer set search_path = '' as
$$
declare
  a public.payment_attempts; r public.receivables; d public.payment_disputes; v_amount bigint; v_fee bigint; v_id uuid;
  v_ref text; v_today date := app.tenant_today(e.tenant_id); v_received date; v_left bigint;
begin
  select * into a from public.payment_attempts x where x.tenant_id = e.tenant_id and x.unit_id = e.unit_id
    and x.provider_account_id = e.provider_account_id and x.external_id = e.payload ->> 'attempt' for update;
  if not found then return 'deferred'; end if;   -- o evento chegou antes de a tentativa guardar o id externo
  v_amount := coalesce((e.payload ->> 'amount_cents')::bigint, a.amount_cents);
  case e.event_type
    when 'payment.pending' then
      if a.status = 'created' then update public.payment_attempts set status = 'pending' where tenant_id = a.tenant_id and id = a.id; return 'applied'; end if;
      return 'stale';
    when 'payment.failed', 'payment.expired', 'payment.cancelled' then
      if a.status in ('created', 'pending') then
        update public.payment_attempts set status = substr(e.event_type, 9) where tenant_id = a.tenant_id and id = a.id;
        return 'applied';
      end if;
      return 'stale';
    when 'payment.confirmed' then
      if a.status in ('confirmed', 'settled') then return 'stale'; end if;
      v_fee := coalesce((e.payload ->> 'fee_cents')::bigint, 0);
      if v_amount <> a.amount_cents or v_fee < 0 or v_fee > a.amount_cents then
        perform app.a2_issue(e.tenant_id, e.unit_id, 'amount_mismatch', a.id, null, e.id,
                             'o provedor confirmou um valor ou taxa diferente da tentativa; nada foi baixado');
        return 'issue';
      end if;
      select * into r from public.receivables x where x.tenant_id = a.tenant_id and x.unit_id = a.unit_id and x.id = a.receivable_id for update;
      if r.status in ('cancelled', 'paid') or a.amount_cents > r.total_cents - r.paid_cents then
        -- o dinheiro entrou, mas a parcela não pode recebê-lo: nunca se perde, vira pendência para devolver ou realocar
        update public.payment_attempts set status = 'confirmed', confirmed_at = clock_timestamp(), fee_cents = v_fee
          where tenant_id = a.tenant_id and id = a.id;
        perform app.a2_issue(e.tenant_id, e.unit_id, 'payment_not_applicable', a.id, null, e.id,
                             'pagamento confirmado para uma parcela cancelada, quitada ou sem saldo; resolver com o provedor');
        return 'issue';
      end if;
      v_received := least(coalesce((e.payload ->> 'received_on')::date, v_today), v_today);
      v_id := app.a2_pay(a, v_fee, v_received, e.provider_account_id::text || ':' || e.provider_event_id);
      update public.payment_attempts set status = 'confirmed', confirmed_at = clock_timestamp(), fee_cents = v_fee, payment_id = v_id
        where tenant_id = a.tenant_id and id = a.id;
      return 'applied';
    when 'refund.created' then
      if a.payment_id is null then
        return case when a.status in ('confirmed', 'settled') then 'issue' else 'deferred' end;  -- sem baixa não há o que reembolsar
      end if;
      v_ref := e.payload ->> 'refund';
      if v_ref is null or v_amount <= 0 then raise exception 'refund event without id or amount' using errcode = '22023'; end if;
      if exists (select 1 from public.payment_refunds x where x.tenant_id = a.tenant_id and x.attempt_id = a.id and x.external_id = v_ref) then
        return 'stale';
      end if;
      if v_amount > a.amount_cents - a.refunded_cents then
        perform app.a2_issue(e.tenant_id, e.unit_id, 'refund_exceeds_payment', a.id, null, e.id,
                             'reembolso maior que o saldo pago da tentativa; nada foi estornado');
        return 'issue';
      end if;
      perform app.a2_refund(a, v_ref, v_amount, 'refund', e.provider_account_id::text || ':' || e.provider_event_id);
      return 'applied';
    when 'dispute.opened' then
      if a.payment_id is null then return case when a.status in ('confirmed', 'settled') then 'issue' else 'deferred' end; end if;
      v_ref := e.payload ->> 'dispute';
      if v_ref is null then raise exception 'dispute event without id' using errcode = '22023'; end if;
      if exists (select 1 from public.payment_disputes x where x.tenant_id = a.tenant_id and x.attempt_id = a.id and x.external_id = v_ref) then
        return 'stale';
      end if;
      insert into public.payment_disputes (tenant_id, unit_id, attempt_id, external_id, amount_cents)
      values (a.tenant_id, a.unit_id, a.id, v_ref, least(v_amount, a.amount_cents));
      return 'applied';
    when 'dispute.won', 'dispute.lost' then
      select * into d from public.payment_disputes x where x.tenant_id = a.tenant_id and x.attempt_id = a.id
        and x.external_id = e.payload ->> 'dispute' for update;
      if not found then return 'deferred'; end if;
      if d.status <> 'open' then return 'stale'; end if;
      update public.payment_disputes set status = substr(e.event_type, 9), closed_at = clock_timestamp()
        where tenant_id = d.tenant_id and id = d.id;
      if e.event_type = 'dispute.lost' then
        v_left := a.amount_cents - a.refunded_cents;
        if v_left <= 0 then
          perform app.a2_issue(e.tenant_id, e.unit_id, 'refund_exceeds_payment', a.id, null, e.id,
                               'disputa perdida sobre valor já reembolsado por inteiro; nada foi estornado');
          return 'issue';
        end if;
        perform app.a2_refund(a, 'dispute:' || d.external_id, least(d.amount_cents, v_left), 'chargeback',
                              e.provider_account_id::text || ':' || e.provider_event_id);
      end if;
      return 'applied';
    else
      return 'stale';
  end case;
end $$;

-- ───────────────────────── aplicar um evento (fiscal) ─────────────────────────
create function app.a2_apply_fiscal(e public.payment_events) returns text
language plpgsql security definer set search_path = '' as
$$
declare
  d public.fiscal_documents; v_to text; v_sub uuid; v_detail text := left(e.payload ->> 'message', 2000);
begin
  select * into d from public.fiscal_documents x where x.tenant_id = e.tenant_id and x.unit_id = e.unit_id
    and x.provider_account_id = e.provider_account_id and x.external_id = e.payload ->> 'document' for update;
  if not found then return 'deferred'; end if;
  -- o estado só avança por caminhos permitidos; o que chega atrasado é guardado e ignorado
  v_to := case e.event_type
    when 'fiscal.processing' then case when d.status = 'queued' then 'processing' end
    when 'fiscal.contingency' then case when d.status in ('queued', 'processing') then 'contingency' end
    when 'fiscal.authorized' then case when d.status in ('queued', 'processing', 'contingency') then 'authorized' end
    when 'fiscal.rejected' then case when d.status in ('queued', 'processing', 'contingency') then 'rejected' end
    when 'fiscal.cancelled' then case when d.status in ('authorized', 'cancel_requested') then 'cancelled' end
    when 'fiscal.cancel_rejected' then case when d.status = 'cancel_requested' then 'authorized' end
    when 'fiscal.substituted' then case when d.status = 'authorized' then 'substituted' end
  end;
  if v_to is null then return 'stale'; end if;
  if v_to = 'authorized' and d.status <> 'cancel_requested' and (e.payload ->> 'number') is null then
    raise exception 'authorization without number' using errcode = '22023';
  end if;
  if v_to = 'rejected' and (e.payload ->> 'code') is null then
    raise exception 'rejection without code' using errcode = '22023';
  end if;
  if e.event_type = 'fiscal.substituted' and e.payload ->> 'replaced_by' is not null then
    select x.id into v_sub from public.fiscal_documents x where x.tenant_id = d.tenant_id and x.unit_id = d.unit_id
      and x.provider_account_id = d.provider_account_id and x.external_id = e.payload ->> 'replaced_by';
    if v_sub is null then return 'deferred'; end if;
  end if;
  update public.fiscal_documents set
    status = v_to,
    number = case when v_to = 'authorized' and d.status <> 'cancel_requested' then e.payload ->> 'number' else number end,
    series = case when v_to = 'authorized' and d.status <> 'cancel_requested' then e.payload ->> 'series' else series end,
    access_key = case when v_to = 'authorized' and d.status <> 'cancel_requested' then e.payload ->> 'access_key' else access_key end,
    authorized_at = case when v_to = 'authorized' and d.status <> 'cancel_requested' then clock_timestamp() else authorized_at end,
    reject_code = case when v_to = 'rejected' then left(e.payload ->> 'code', 40) else reject_code end,
    reject_message = case when v_to = 'rejected' then left(v_detail, 500) else reject_message end,
    cancel_reason = case when v_to = 'authorized' then null
                         when v_to = 'cancelled' then coalesce(cancel_reason, 'cancelamento registrado pelo provedor') else cancel_reason end,
    replaced_by = coalesce(v_sub, replaced_by),
    lease_token = null, locked_until = null, last_error = case when v_to = 'authorized' and d.status = 'cancel_requested' then v_detail else null end
  where tenant_id = d.tenant_id and id = d.id;
  insert into public.fiscal_events (tenant_id, unit_id, document_id, kind, from_status, to_status, detail)
  values (d.tenant_id, d.unit_id, d.id, substr(e.event_type, 8), d.status, v_to, v_detail);
  perform app.audit(d.tenant_id, 'fiscal_' || v_to, 'fiscal_documents', d.id::text, null, null, 'evento fiscal');
  return 'applied';
end $$;

create function app.a2_apply_event(e public.payment_events) returns text
language plpgsql security definer set search_path = '' as
$$
begin
  return case when e.event_type like 'fiscal.%' then app.a2_apply_fiscal(e) else app.a2_apply_payment(e) end;
end $$;
revoke all on function app.guard_receivable_a2(), app.a2_method(text), app.a2_issue(uuid, uuid, text, uuid, uuid, uuid, text),
  app.a2_pay(public.payment_attempts, bigint, date, text), app.a2_refund(public.payment_attempts, text, bigint, text, text),
  app.a2_apply_payment(public.payment_events), app.a2_apply_fiscal(public.payment_events), app.a2_apply_event(public.payment_events)
  from public, anon, authenticated, bortys_worker;

-- ───────────────────────── operação pela empresa (autenticada) ─────────────────────────
create function public.register_provider_account(p_tenant uuid, p_unit uuid, p_provider text, p_channel text, p_mode text,
                                                 p_secret_ref text, p_fingerprint text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_entity uuid; v_id uuid := gen_random_uuid();
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  -- sem produção até haver decisão comercial e credencial: o modo 'live' não existe
  if p_mode is null or p_mode not in ('simulator', 'sandbox') then
    raise exception 'only simulator and sandbox accounts are allowed in this stage' using errcode = '22023';
  end if;
  select u.legal_entity_id into v_entity from public.units u where u.tenant_id = p_tenant and u.id = p_unit;
  if v_entity is null or p_channel is null or p_channel not in ('payments', 'fiscal') then
    raise exception 'invalid provider account' using errcode = '22023';
  end if;
  begin
    insert into public.provider_accounts (tenant_id, unit_id, id, legal_entity_id, provider, channel, mode, secret_ref, secret_fingerprint, created_by)
    values (p_tenant, p_unit, v_id, v_entity, p_provider, p_channel, p_mode, p_secret_ref, p_fingerprint, app.uid());
  exception when unique_violation then
    raise exception 'this provider account already exists' using errcode = '23514';
  end;
  perform app.audit(p_tenant, 'provider_account_registered', 'provider_accounts', v_id::text, null, null, p_channel || ' ' || p_mode);
  return v_id;
end $$;

create function public.disable_provider_account(p_tenant uuid, p_unit uuid, p_account uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  update public.provider_accounts set status = 'disabled' where tenant_id = p_tenant and unit_id = p_unit and id = p_account;
  if not found then raise exception 'unknown provider account' using errcode = '22023'; end if;
  perform app.audit(p_tenant, 'provider_account_disabled', 'provider_accounts', p_account::text, null, null, null);
end $$;

create function public.create_payment_attempt(p_tenant uuid, p_unit uuid, p_receivable uuid, p_account uuid, p_method text,
                                              p_key text, p_amount bigint default null, p_expires_at timestamptz default null)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare r public.receivables; acc public.provider_accounts; a public.payment_attempts; v_id uuid := gen_random_uuid(); v_amount bigint;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or p_method is null or p_method not in ('pix', 'boleto', 'card', 'link')
     or (p_expires_at is not null and (p_expires_at <= now() or p_expires_at > now() + interval '90 days')) then
    raise exception 'invalid payment attempt' using errcode = '22023';
  end if;
  select * into a from public.payment_attempts x where x.tenant_id = p_tenant and x.idempotency_key = p_key;
  if found then
    if a.unit_id <> p_unit or a.receivable_id <> p_receivable or a.method <> p_method or a.provider_account_id <> p_account then
      raise exception 'idempotency key reused for another attempt' using errcode = '22023';
    end if;
    return jsonb_build_object('attempt', a.id, 'status', a.status, 'replayed', true);
  end if;
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_receivable for update;
  if not found then raise exception 'unknown receivable' using errcode = '22023'; end if;
  select * into acc from public.provider_accounts x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_account;
  if not found or acc.channel <> 'payments' or acc.status <> 'active' then
    raise exception 'unknown or inactive provider account' using errcode = '22023';
  end if;
  if r.status not in ('open', 'partial') then raise exception 'receivable is closed' using errcode = '23514'; end if;
  v_amount := coalesce(p_amount, r.total_cents - r.paid_cents);
  if v_amount < 1 or v_amount > r.total_cents - r.paid_cents then
    raise exception 'amount exceeds the balance' using errcode = '23514';
  end if;
  begin
    insert into public.payment_attempts (tenant_id, unit_id, id, legal_entity_id, receivable_id, provider_account_id, method,
                                         amount_cents, currency, idempotency_key, expires_at, created_by)
    values (p_tenant, p_unit, v_id, r.legal_entity_id, r.id, acc.id, p_method, v_amount, r.currency, p_key, p_expires_at, app.uid());
  exception when unique_violation then
    raise exception 'a live attempt already exists for this installment and method' using errcode = '23514';
  end;
  perform app.audit(p_tenant, 'payment_attempt_created', 'payment_attempts', v_id::text, null, null, p_method);
  return jsonb_build_object('attempt', v_id, 'status', 'created', 'amount_cents', v_amount, 'replayed', false);
end $$;

create function public.cancel_payment_attempt(p_tenant uuid, p_unit uuid, p_attempt uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare a public.payment_attempts;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  select * into a from public.payment_attempts x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_attempt for update;
  if not found then raise exception 'unknown attempt' using errcode = '22023'; end if;
  if a.status = 'cancelled' then return; end if;
  if a.status not in ('created', 'pending') then raise exception 'only a live attempt can be cancelled' using errcode = '23514'; end if;
  update public.payment_attempts set status = 'cancelled' where tenant_id = p_tenant and id = p_attempt;
  perform app.audit(p_tenant, 'payment_attempt_cancelled', 'payment_attempts', p_attempt::text, null, null, null);
end $$;

create function public.payment_attempts_list(p_tenant uuid, p_unit uuid, p_receivable uuid default null) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  return coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from (
    select a.id, a.receivable_id, a.method, a.amount_cents, a.currency, a.status, a.fee_cents, a.refunded_cents,
           (a.amount_cents - a.fee_cents - a.refunded_cents) as net_cents, a.expires_at, a.confirmed_at, a.settled_at, a.created_at,
           (select coalesce(jsonb_agg(jsonb_build_object('external', d.external_id, 'status', d.status, 'amount_cents', d.amount_cents)), '[]'::jsonb)
              from public.payment_disputes d where d.tenant_id = a.tenant_id and d.attempt_id = a.id) as disputes
    from public.payment_attempts a
    where a.tenant_id = p_tenant and a.unit_id = p_unit and (p_receivable is null or a.receivable_id = p_receivable)
    order by a.created_at desc limit 200) x), '[]'::jsonb);
end $$;

create function public.provider_accounts_list(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  return coalesce((select jsonb_agg(jsonb_build_object('id', a.id, 'provider', a.provider, 'channel', a.channel, 'mode', a.mode,
                                                       'status', a.status) order by a.created_at)
                   from public.provider_accounts a where a.tenant_id = p_tenant and a.unit_id = p_unit), '[]'::jsonb);
end $$;

-- conciliação: o que não bateu, para a empresa decidir; nada se ajusta sozinho
create function public.payments_reconciliation(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'confirmed_unsettled_cents', (select coalesce(sum(a.amount_cents - a.refunded_cents), 0) from public.payment_attempts a
       where a.tenant_id = p_tenant and a.unit_id = p_unit and a.status = 'confirmed'),
    'settled_net_cents', (select coalesce(sum(s.net_cents), 0) from public.provider_settlements s
       where s.tenant_id = p_tenant and s.unit_id = p_unit),
    'dead_events', (select count(*) from public.payment_events e where e.tenant_id = p_tenant and e.unit_id = p_unit and e.status = 'dead'),
    'open_issues', coalesce((select jsonb_agg(jsonb_build_object('id', i.id, 'kind', i.kind, 'attempt', i.attempt_id,
                       'settlement', i.settlement_id, 'detail', i.detail, 'created_at', i.created_at) order by i.created_at)
       from public.reconciliation_issues i where i.tenant_id = p_tenant and i.unit_id = p_unit and i.status = 'open'), '[]'::jsonb));
end $$;

create function public.resolve_reconciliation_issue(p_tenant uuid, p_unit uuid, p_issue uuid, p_resolution text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_resolution is null or length(btrim(p_resolution)) not between 3 and 2000 then
    raise exception 'a resolution is required' using errcode = '22023';
  end if;
  update public.reconciliation_issues set status = 'resolved', resolution = btrim(p_resolution), resolved_at = now(), resolved_by = app.uid()
  where tenant_id = p_tenant and unit_id = p_unit and id = p_issue and status = 'open';
  if not found then raise exception 'unknown or already resolved issue' using errcode = '22023'; end if;
  perform app.audit(p_tenant, 'reconciliation_issue_resolved', 'reconciliation_issues', p_issue::text, null, null, null);
end $$;

-- fiscal
create function public.request_fiscal_document(p_tenant uuid, p_unit uuid, p_receivable uuid, p_account uuid, p_kind text, p_key text)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare r public.receivables; acc public.provider_accounts; d public.fiscal_documents; v_id uuid := gen_random_uuid();
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or p_kind is null or p_kind not in ('nfse', 'nfe', 'nfce') then
    raise exception 'invalid fiscal request' using errcode = '22023';
  end if;
  select * into d from public.fiscal_documents x where x.tenant_id = p_tenant and x.idempotency_key = p_key;
  if found then
    if d.unit_id <> p_unit or d.receivable_id <> p_receivable or d.kind <> p_kind then
      raise exception 'idempotency key reused for another document' using errcode = '22023';
    end if;
    return jsonb_build_object('document', d.id, 'status', d.status, 'replayed', true);
  end if;
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_receivable for update;
  if not found then raise exception 'unknown receivable' using errcode = '22023'; end if;
  if r.status = 'cancelled' then raise exception 'receivable is cancelled' using errcode = '23514'; end if;
  select * into acc from public.provider_accounts x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_account;
  if not found or acc.channel <> 'fiscal' or acc.status <> 'active' then
    raise exception 'unknown or inactive provider account' using errcode = '22023';
  end if;
  begin
    insert into public.fiscal_documents (tenant_id, unit_id, id, legal_entity_id, receivable_id, provider_account_id, kind, idempotency_key, created_by)
    values (p_tenant, p_unit, v_id, r.legal_entity_id, r.id, acc.id, p_kind, p_key, app.uid());
  exception when unique_violation then
    raise exception 'a live fiscal document already exists for this receivable' using errcode = '23514';
  end;
  insert into public.fiscal_events (tenant_id, unit_id, document_id, kind, from_status, to_status, created_by)
  values (p_tenant, p_unit, v_id, 'requested', null, 'queued', app.uid());
  perform app.audit(p_tenant, 'fiscal_requested', 'fiscal_documents', v_id::text, null, null, p_kind);
  return jsonb_build_object('document', v_id, 'status', 'queued', 'replayed', false);
end $$;

create function public.request_fiscal_cancellation(p_tenant uuid, p_unit uuid, p_document uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare d public.fiscal_documents;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  -- a justificativa fiscal exige pelo menos 15 caracteres
  if p_reason is null or length(btrim(p_reason)) not between 15 and 2000 then
    raise exception 'a fiscal cancellation needs a reason of at least 15 characters' using errcode = '22023';
  end if;
  select * into d from public.fiscal_documents x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_document for update;
  if not found then raise exception 'unknown document' using errcode = '22023'; end if;
  if d.status = 'cancel_requested' then return; end if;
  if d.status <> 'authorized' then raise exception 'only an authorized document can be cancelled' using errcode = '23514'; end if;
  update public.fiscal_documents set status = 'cancel_requested', cancel_reason = btrim(p_reason), attempts = 0, next_attempt_at = now(),
         lease_token = null, locked_until = null, last_error = null
  where tenant_id = p_tenant and id = d.id;
  insert into public.fiscal_events (tenant_id, unit_id, document_id, kind, from_status, to_status, detail, created_by)
  values (p_tenant, p_unit, d.id, 'cancel_requested', d.status, 'cancel_requested', btrim(p_reason), app.uid());
  perform app.audit(p_tenant, 'fiscal_cancel_requested', 'fiscal_documents', d.id::text, null, null, 'cancelamento solicitado');
end $$;

create function public.fiscal_documents_list(p_tenant uuid, p_unit uuid, p_receivable uuid default null) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  return coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from (
    select d.id, d.receivable_id, d.kind, d.status, d.number, d.series, d.access_key, d.reject_code, d.reject_message,
           d.authorized_at, d.created_at,
           (select coalesce(jsonb_agg(jsonb_build_object('kind', e.kind, 'to', e.to_status, 'at', e.created_at) order by e.created_at), '[]'::jsonb)
              from public.fiscal_events e where e.tenant_id = d.tenant_id and e.document_id = d.id) as history
    from public.fiscal_documents d
    where d.tenant_id = p_tenant and d.unit_id = p_unit and (p_receivable is null or d.receivable_id = p_receivable)
    order by d.created_at desc limit 200) x), '[]'::jsonb);
end $$;

revoke all on function public.register_provider_account(uuid, uuid, text, text, text, text, text),
  public.disable_provider_account(uuid, uuid, uuid),
  public.create_payment_attempt(uuid, uuid, uuid, uuid, text, text, bigint, timestamptz),
  public.cancel_payment_attempt(uuid, uuid, uuid),
  public.payment_attempts_list(uuid, uuid, uuid),
  public.provider_accounts_list(uuid, uuid),
  public.payments_reconciliation(uuid, uuid),
  public.resolve_reconciliation_issue(uuid, uuid, uuid, text),
  public.request_fiscal_document(uuid, uuid, uuid, uuid, text, text),
  public.request_fiscal_cancellation(uuid, uuid, uuid, text),
  public.fiscal_documents_list(uuid, uuid, uuid) from public, anon, authenticated;
grant execute on function public.register_provider_account(uuid, uuid, text, text, text, text, text),
  public.disable_provider_account(uuid, uuid, uuid),
  public.create_payment_attempt(uuid, uuid, uuid, uuid, text, text, bigint, timestamptz),
  public.cancel_payment_attempt(uuid, uuid, uuid),
  public.payment_attempts_list(uuid, uuid, uuid),
  public.provider_accounts_list(uuid, uuid),
  public.payments_reconciliation(uuid, uuid),
  public.resolve_reconciliation_issue(uuid, uuid, uuid, text),
  public.request_fiscal_document(uuid, uuid, uuid, uuid, text, text),
  public.request_fiscal_cancellation(uuid, uuid, uuid, text),
  public.fiscal_documents_list(uuid, uuid, uuid) to authenticated;

-- ───────────────────────── trabalhador (serviço): cria cobrança, recebe evento, processa, concilia ─────────────────────────
-- A conta do provedor é quem identifica a empresa: o trabalhador nunca informa o inquilino.
create function public.worker_payments_claim(p_limit int, p_lease_seconds int default 120)
returns table (id uuid, tenant_id uuid, unit_id uuid, account_id uuid, provider text, mode text, secret_ref text, method text,
               amount_cents bigint, currency text, expires_at timestamptz, lease_token uuid)
language plpgsql security definer set search_path = '' as
$$
begin
  update public.payment_attempts set status = 'failed', last_error = coalesce(last_error, 'lease expired'), lease_token = null, locked_until = null
  where status = 'created' and external_id is null and locked_until < now() and attempts >= 6;
  return query
  update public.payment_attempts a
  set attempts = a.attempts + 1, lease_token = gen_random_uuid(),
      locked_until = now() + make_interval(secs => least(greatest(p_lease_seconds, 1), 3600))
  where (a.tenant_id, a.id) in (
    select c.tenant_id, c.id from public.payment_attempts c
    where c.status = 'created' and c.external_id is null and c.next_attempt_at <= now() and (c.locked_until is null or c.locked_until < now())
    order by c.created_at, c.id limit least(greatest(p_limit, 0), 100) for update skip locked)
  returning a.id, a.tenant_id, a.unit_id, a.provider_account_id,
            (select x.provider from public.provider_accounts x where x.tenant_id = a.tenant_id and x.id = a.provider_account_id),
            (select x.mode from public.provider_accounts x where x.tenant_id = a.tenant_id and x.id = a.provider_account_id),
            (select x.secret_ref from public.provider_accounts x where x.tenant_id = a.tenant_id and x.id = a.provider_account_id),
            a.method, a.amount_cents, a.currency, a.expires_at, a.lease_token;
end $$;

create function public.worker_payments_created(p_id uuid, p_lease uuid, p_external text, p_expires_at timestamptz default null) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  if p_external is null or length(p_external) not between 1 and 200 then raise exception 'invalid external id' using errcode = '22023'; end if;
  update public.payment_attempts set external_id = p_external, status = 'pending', expires_at = coalesce(p_expires_at, expires_at),
         lease_token = null, locked_until = null, last_error = null
  where id = p_id and status = 'created' and lease_token = p_lease;
  return found;
end $$;

create function public.worker_payments_failed(p_id uuid, p_lease uuid, p_error text default null) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  update public.payment_attempts
  set status = case when attempts >= 6 then 'failed' else status end,
      next_attempt_at = now() + make_interval(secs => least(power(2, attempts)::int * 30, 3600)),
      lease_token = null, locked_until = null, last_error = left(coalesce(p_error, 'error'), 500)
  where id = p_id and status = 'created' and lease_token = p_lease;
  return found;
end $$;

-- recebe e guarda; a assinatura já foi conferida pelo adaptador. Repetição devolve duplicate e não grava de novo.
create function public.worker_payments_ingest(p_account uuid, p_event_id text, p_type text, p_occurred_at timestamptz, p_payload jsonb,
                                              p_signature_ok boolean) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare acc public.provider_accounts; v_id uuid;
begin
  if p_signature_ok is not true then
    return jsonb_build_object('accepted', false, 'reason', 'signature');
  end if;
  select * into acc from public.provider_accounts x where x.id = p_account and x.status = 'active';
  if not found then return jsonb_build_object('accepted', false, 'reason', 'account'); end if;
  if p_event_id is null or length(p_event_id) not between 1 and 200 or p_occurred_at is null or p_payload is null
     or (acc.channel = 'payments' and p_type like 'fiscal.%') or (acc.channel = 'fiscal' and p_type not like 'fiscal.%') then
    return jsonb_build_object('accepted', false, 'reason', 'invalid');
  end if;
  begin
    insert into public.payment_events (tenant_id, unit_id, provider_account_id, provider_event_id, event_type, occurred_at, payload)
    values (acc.tenant_id, acc.unit_id, acc.id, p_event_id, p_type, p_occurred_at, p_payload) returning id into v_id;
  exception
    when unique_violation then return jsonb_build_object('accepted', true, 'duplicate', true);
    when check_violation then return jsonb_build_object('accepted', false, 'reason', 'invalid');
  end;
  return jsonb_build_object('accepted', true, 'duplicate', false, 'event', v_id);
end $$;

-- processa os eventos vencidos; cada um em seu próprio bloco, para uma falha não derrubar os outros
create function public.worker_payments_process(p_limit int default 50, p_lease_seconds int default 120) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  e public.payment_events; v_result text; v_applied int := 0; v_stale int := 0; v_issue int := 0; v_retry int := 0; v_dead int := 0;
  v_err text;
begin
  for e in
    select c.* from public.payment_events c
    where c.status = 'received' and c.next_attempt_at <= now() and (c.locked_until is null or c.locked_until < now())
    order by c.occurred_at, c.received_at, c.id limit least(greatest(p_limit, 0), 200) for update skip locked
  loop
    update public.payment_events set attempts = attempts + 1, locked_until = now() + make_interval(secs => least(greatest(p_lease_seconds, 1), 3600))
     where tenant_id = e.tenant_id and id = e.id;
    v_result := null; v_err := null;
    begin
      v_result := app.a2_apply_event(e);
    exception when others then
      v_err := left(sqlstate || ': ' || sqlerrm, 500);
    end;
    if v_result in ('applied', 'stale', 'issue') then
      update public.payment_events set status = v_result, processed_at = clock_timestamp(), locked_until = null, last_error = null,
             outcome = v_result where tenant_id = e.tenant_id and id = e.id;
      if v_result = 'applied' then v_applied := v_applied + 1; elsif v_result = 'stale' then v_stale := v_stale + 1; else v_issue := v_issue + 1; end if;
    elsif e.attempts + 1 >= 8 then
      update public.payment_events set status = 'dead', processed_at = clock_timestamp(), locked_until = null,
             last_error = coalesce(v_err, 'depends on an event that never arrived'), outcome = 'dead' where tenant_id = e.tenant_id and id = e.id;
      perform app.a2_issue(e.tenant_id, e.unit_id, 'dead_event', null, null, e.id, 'evento sem desfecho após as tentativas: ' || e.event_type);
      v_dead := v_dead + 1;
    else
      update public.payment_events set next_attempt_at = now() + make_interval(secs => least(power(2, e.attempts + 1)::int * 15, 3600)),
             locked_until = null, last_error = coalesce(v_err, 'waiting for a dependent event') where tenant_id = e.tenant_id and id = e.id;
      v_retry := v_retry + 1;
    end if;
  end loop;
  return jsonb_build_object('applied', v_applied, 'stale', v_stale, 'issue', v_issue, 'retry', v_retry, 'dead', v_dead);
end $$;

-- repasse do provedor × tentativas. O que não casa vira pendência; nada é ajustado em silêncio.
create function public.worker_payments_settlement(p_account uuid, p_external text, p_paid_on date, p_gross bigint, p_fee bigint, p_items jsonb)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  acc public.provider_accounts; s public.provider_settlements; v_id uuid := gen_random_uuid(); it jsonb; a public.payment_attempts;
  v_sum_g bigint := 0; v_sum_f bigint := 0; v_issues int := 0; v_n int; v_amount bigint; v_fee bigint;
begin
  select * into acc from public.provider_accounts x where x.id = p_account and x.status = 'active' and x.channel = 'payments';
  if not found then raise exception 'unknown or inactive provider account' using errcode = '22023'; end if;
  if p_external is null or length(p_external) not between 1 and 200 or p_paid_on is null or p_gross is null or p_fee is null
     or p_gross < 0 or p_fee < 0 or p_fee > p_gross or p_items is null or jsonb_typeof(p_items) <> 'array' then
    raise exception 'invalid settlement' using errcode = '22023';
  end if;
  v_n := jsonb_array_length(p_items);
  if v_n > 5000 then raise exception 'too many items' using errcode = '22023'; end if;
  select * into s from public.provider_settlements x where x.tenant_id = acc.tenant_id and x.provider_account_id = acc.id and x.external_id = p_external;
  if found then
    return jsonb_build_object('settlement', s.id, 'replayed', true,
      'issues', (select count(*) from public.reconciliation_issues i where i.tenant_id = s.tenant_id and i.settlement_id = s.id));
  end if;
  for it in select * from jsonb_array_elements(p_items) loop
    v_sum_g := v_sum_g + coalesce((it ->> 'amount_cents')::bigint, 0);
    v_sum_f := v_sum_f + coalesce((it ->> 'fee_cents')::bigint, 0);
  end loop;
  -- o total do lote tem de ser a soma das linhas: quem monta o lote errado não grava dinheiro incerto
  if v_sum_g <> p_gross or v_sum_f <> p_fee then raise exception 'settlement totals do not match its items' using errcode = '22023'; end if;
  insert into public.provider_settlements (tenant_id, unit_id, id, provider_account_id, external_id, paid_on, gross_cents, fee_cents, net_cents, items)
  values (acc.tenant_id, acc.unit_id, v_id, acc.id, p_external, p_paid_on, p_gross, p_fee, p_gross - p_fee, v_n);
  for it in select * from jsonb_array_elements(p_items) loop
    v_amount := coalesce((it ->> 'amount_cents')::bigint, 0); v_fee := coalesce((it ->> 'fee_cents')::bigint, 0);
    select * into a from public.payment_attempts x where x.tenant_id = acc.tenant_id and x.provider_account_id = acc.id
      and x.external_id = it ->> 'attempt' for update;
    if not found then
      perform app.a2_issue(acc.tenant_id, acc.unit_id, 'settlement_unmatched', null, v_id, null, 'linha de repasse sem tentativa correspondente');
      v_issues := v_issues + 1;
    elsif a.status <> 'confirmed' then
      perform app.a2_issue(acc.tenant_id, acc.unit_id, 'settlement_unmatched', a.id, v_id, null,
                           'repasse de tentativa que não está confirmada (' || a.status || ')');
      v_issues := v_issues + 1;
    elsif v_amount <> a.amount_cents then
      perform app.a2_issue(acc.tenant_id, acc.unit_id, 'settlement_amount', a.id, v_id, null, 'valor do repasse diferente do valor da tentativa');
      v_issues := v_issues + 1;
    else
      if v_fee <> a.fee_cents then
        perform app.a2_issue(acc.tenant_id, acc.unit_id, 'settlement_fee', a.id, v_id, null, 'taxa do repasse diferente da taxa confirmada');
        v_issues := v_issues + 1;
      end if;
      update public.payment_attempts set status = 'settled', settled_at = clock_timestamp() where tenant_id = a.tenant_id and id = a.id;
    end if;
  end loop;
  return jsonb_build_object('settlement', v_id, 'issues', v_issues, 'replayed', false);
end $$;

-- confirmada há dias e sem repasse: a pendência aparece, não some
create function public.worker_payments_scan(p_days int default 5) returns int
language plpgsql security definer set search_path = '' as
$$
declare a public.payment_attempts; v_n int := 0;
begin
  for a in select * from public.payment_attempts x where x.status = 'confirmed'
           and x.confirmed_at < now() - make_interval(days => least(greatest(p_days, 1), 90)) loop
    perform app.a2_issue(a.tenant_id, a.unit_id, 'settlement_missing', a.id, null, null, 'pagamento confirmado sem repasse do provedor');
    v_n := v_n + 1;
  end loop;
  return v_n;
end $$;

-- fiscal: pega o que está na fila (emissão ou cancelamento), devolve o resultado como evento
create function public.worker_fiscal_claim(p_limit int, p_lease_seconds int default 120)
returns table (id uuid, tenant_id uuid, unit_id uuid, account_id uuid, provider text, mode text, secret_ref text, kind text,
               action text, receivable_id uuid, external_id text, cancel_reason text, lease_token uuid)
language plpgsql security definer set search_path = '' as
$$
begin
  with u as (
    update public.fiscal_documents f set status = case when f.status = 'queued' then 'rejected' else 'authorized' end,
           reject_code = case when f.status = 'queued' then 'ADAPTER' else f.reject_code end,
           reject_message = case when f.status = 'queued' then 'provider adapter kept failing' else f.reject_message end,
           cancel_reason = case when f.status = 'queued' then f.cancel_reason else null end,
           lease_token = null, locked_until = null
    where f.status in ('queued', 'cancel_requested') and f.attempts >= 6 and f.locked_until < now()
    returning f.tenant_id as t, f.unit_id as u_, f.id as i, f.status as s)
  insert into public.fiscal_events (tenant_id, unit_id, document_id, kind, from_status, to_status, detail)
  select u.t, u.u_, u.i, 'adapter_gave_up', case when u.s = 'rejected' then 'queued' else 'cancel_requested' end,
         u.s, 'o adaptador do provedor falhou em todas as tentativas' from u;
  return query
  update public.fiscal_documents d
  set attempts = d.attempts + 1, lease_token = gen_random_uuid(),
      locked_until = now() + make_interval(secs => least(greatest(p_lease_seconds, 1), 3600))
  where (d.tenant_id, d.id) in (
    select c.tenant_id, c.id from public.fiscal_documents c
    where c.status in ('queued', 'cancel_requested') and c.next_attempt_at <= now() and (c.locked_until is null or c.locked_until < now())
    order by c.created_at, c.id limit least(greatest(p_limit, 0), 100) for update skip locked)
  returning d.id, d.tenant_id, d.unit_id, d.provider_account_id,
            (select x.provider from public.provider_accounts x where x.tenant_id = d.tenant_id and x.id = d.provider_account_id),
            (select x.mode from public.provider_accounts x where x.tenant_id = d.tenant_id and x.id = d.provider_account_id),
            (select x.secret_ref from public.provider_accounts x where x.tenant_id = d.tenant_id and x.id = d.provider_account_id),
            d.kind, case when d.status = 'queued' then 'emit' else 'cancel' end, d.receivable_id, d.external_id, d.cancel_reason, d.lease_token;
end $$;

-- o provedor aceitou o pedido de emissão: guarda o id dele; o resultado vem por evento
create function public.worker_fiscal_submitted(p_id uuid, p_lease uuid, p_external text) returns boolean
language plpgsql security definer set search_path = '' as
$$
declare d public.fiscal_documents;
begin
  if p_external is null or length(p_external) not between 1 and 200 then raise exception 'invalid external id' using errcode = '22023'; end if;
  select * into d from public.fiscal_documents where id = p_id and lease_token = p_lease and status in ('queued', 'cancel_requested') for update;
  if not found then return false; end if;
  if d.status = 'queued' then
    insert into public.fiscal_events (tenant_id, unit_id, document_id, kind, from_status, to_status, detail)
    values (d.tenant_id, d.unit_id, d.id, 'submitted', 'queued', 'processing', 'enviado ao provedor');
  end if;
  update public.fiscal_documents set external_id = coalesce(external_id, p_external),
         status = case when status = 'queued' then 'processing' else status end, lease_token = null, locked_until = null, last_error = null
  where id = p_id and lease_token = p_lease and status in ('queued', 'cancel_requested');
  return found;
end $$;

create function public.worker_fiscal_failed(p_id uuid, p_lease uuid, p_error text default null) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  update public.fiscal_documents
  set next_attempt_at = now() + make_interval(secs => least(power(2, attempts)::int * 30, 3600)),
      lease_token = null, locked_until = null, last_error = left(coalesce(p_error, 'error'), 500)
  where id = p_id and lease_token = p_lease and status in ('queued', 'cancel_requested');
  return found;
end $$;

revoke all on function public.worker_payments_claim(int, int), public.worker_payments_created(uuid, uuid, text, timestamptz),
  public.worker_payments_failed(uuid, uuid, text), public.worker_payments_ingest(uuid, text, text, timestamptz, jsonb, boolean),
  public.worker_payments_process(int, int), public.worker_payments_settlement(uuid, text, date, bigint, bigint, jsonb),
  public.worker_payments_scan(int), public.worker_fiscal_claim(int, int), public.worker_fiscal_submitted(uuid, uuid, text),
  public.worker_fiscal_failed(uuid, uuid, text) from public, anon, authenticated;
grant execute on function public.worker_payments_claim(int, int), public.worker_payments_created(uuid, uuid, text, timestamptz),
  public.worker_payments_failed(uuid, uuid, text), public.worker_payments_ingest(uuid, text, text, timestamptz, jsonb, boolean),
  public.worker_payments_process(int, int), public.worker_payments_settlement(uuid, text, date, bigint, bigint, jsonb),
  public.worker_payments_scan(int), public.worker_fiscal_claim(int, int), public.worker_fiscal_submitted(uuid, uuid, text),
  public.worker_fiscal_failed(uuid, uuid, text) to bortys_worker;


-- a rota que recebe o evento descobre só o que precisa para conferir a assinatura: qual adaptador e qual segredo (por referência)
create function public.worker_payments_account(p_account uuid) returns table (provider text, channel text, mode text, secret_ref text)
language sql stable security definer set search_path = '' as
$$
  select a.provider, a.channel, a.mode, a.secret_ref from public.provider_accounts a where a.id = p_account and a.status = 'active'
$$;
revoke all on function public.worker_payments_account(uuid) from public, anon, authenticated;
grant execute on function public.worker_payments_account(uuid) to bortys_worker;

-- ───────────────────────── a cópia da empresa leva o A2 (sem segredos) ─────────────────────────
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
