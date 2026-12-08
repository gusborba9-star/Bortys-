-- Bloco A1 da paridade competitiva — contas a receber, sinal, baixa parcial e estorno.
--
-- Problema: a guarda do ledger só aceitava UM recebimento integral de ordem concluída ("sinal ou parcela usam outra origem").
-- Sem recebível com baixas parciais e estorno não há base para comissão, pacotes, sinal de agenda nem fiscal.
--
-- Esta migração acrescenta:
--  * receivables: o que a empresa tem a receber (de orçamento aprovado, de ordem sem orçamento ou avulso), com vencimento,
--    tipo (cobrança ou sinal) e estado aberto/parcial/pago/cancelado. "Atrasado" é derivado do vencimento, não gravado.
--  * receivable_payments: baixas (parciais) e estornos, imutáveis, com chave de repetição. Cada baixa/estorno grava UM
--    lançamento no ledger (origem receivable_payment / receivable_reversal), que só as funções abaixo conseguem gravar.
--  * Um orçamento aprovado nunca é cobrado acima do seu total (soma dos recebíveis ativos <= total) e a ordem concluída não
--    é recebida duas vezes (pelo caminho antigo e por recebível).
--  * Sem gateway: a baixa é registrada pela equipe; payment_references segue como o ponto de ligação futuro (A2).
--
-- risco: aditiva, exceto: app.guard_ledger e app.guard_ledger_source recriadas (mesma assinatura) e app.export_sections.
-- Para desfazer: remover as funções e tabelas novas e restaurar as funções anteriores (só sem baixas gravadas).

-- ───────────────────────── Tabelas (só por função) ─────────────────────────
create table public.receivables (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  customer_id     uuid,
  source_type     text not null check (source_type in ('quote', 'work_order', 'manual')),
  source_id       uuid,
  kind            text not null default 'charge' check (kind in ('charge', 'deposit')),
  title           text not null check (length(btrim(title)) between 2 and 120),
  total_cents     bigint not null check (total_cents between 1 and 1000000000000),
  currency        text not null default 'BRL' check (currency ~ '^[A-Z]{3}$'),
  due_on          date not null,
  paid_cents      bigint not null default 0 check (paid_cents >= 0),
  status          text not null default 'open' check (status in ('open', 'partial', 'paid', 'cancelled')),
  cancelled_at    timestamptz,
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  check (paid_cents <= total_cents),
  check ((source_type = 'manual') = (source_id is null)),
  check ((status = 'paid') = (paid_cents = total_cents)),
  check ((status = 'cancelled') = (cancelled_at is not null)),
  foreign key (tenant_id, legal_entity_id, unit_id) references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, legal_entity_id, customer_id) references public.customers (tenant_id, legal_entity_id, id)
);
create index receivables_unit_fk on public.receivables (tenant_id, legal_entity_id, unit_id);
create index receivables_customer_fk on public.receivables (tenant_id, legal_entity_id, customer_id);
create index receivables_list on public.receivables (tenant_id, unit_id, status, due_on);
-- uma cobrança e um sinal ativos por origem
create unique index receivables_one_per_source on public.receivables (tenant_id, unit_id, source_type, source_id, kind)
  where source_id is not null and status <> 'cancelled';

create table public.receivable_payments (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null,
  receivable_id   uuid not null,
  kind            text not null check (kind in ('payment', 'reversal')),
  amount_cents    bigint not null check (amount_cents between 1 and 1000000000000),
  method          text not null check (method in ('cash', 'pix', 'card', 'transfer', 'other')),
  received_on     date not null,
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
  foreign key (tenant_id, unit_id, receivable_id) references public.receivables (tenant_id, unit_id, id),
  foreign key (tenant_id, unit_id, ledger_entry_id) references public.ledger_entries (tenant_id, unit_id, id),
  foreign key (tenant_id, reverses_id) references public.receivable_payments (tenant_id, id)
);
create index receivable_payments_receivable_fk on public.receivable_payments (tenant_id, unit_id, receivable_id);

alter table public.receivables enable row level security;
alter table public.receivable_payments enable row level security;
revoke all on public.receivables, public.receivable_payments from public, anon, authenticated;

create function app.guard_receivable_payment() returns trigger
language plpgsql set search_path = '' as
$$
begin
  raise exception 'receivable payments are append-only' using errcode = '23514';
end $$;
create trigger a_append_only before update on public.receivable_payments
  for each row execute function app.guard_receivable_payment();

do $$
declare t text;
begin
  foreach t in array array['receivables', 'receivable_payments'] loop
    execute format('create trigger q_unit_state after insert or update or delete on public.%I
                    for each row execute function app.guard_unit_state()', t);
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
  end loop;
end $$;

create trigger b_guard_erased before insert or update or delete on public.receivables
  for each row execute function app.guard_erased();
create trigger no_truncate before truncate on public.receivables
  for each statement execute function app.forbid_change();
create trigger no_truncate before truncate on public.receivable_payments
  for each statement execute function app.forbid_change();

-- ───────────────────────── Ledger: origens reservadas e sem recebimento em dobro ─────────────────────────
create or replace function app.guard_ledger() returns trigger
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

create or replace function app.guard_ledger_source() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  -- recebimento de ordem: ordem concluída desta unidade e, havendo orçamento, o valor aprovado.
  -- Sinal ou parcela usam recebível. Quem já tem recebível (da ordem ou do orçamento dela) não recebe pelo caminho antigo.
  if new.source_type = 'work_order' and (new.reverses_id is not null or new.direction <> 'in' or not exists (
       select 1 from public.work_orders w
       where w.tenant_id = new.tenant_id and w.unit_id = new.unit_id and w.id::text = new.source_id
         and w.status = 'done' and (w.quote_id is null or exists (
           select 1 from public.quotes q
           where q.tenant_id = w.tenant_id and q.unit_id = w.unit_id and q.id = w.quote_id
             and q.status = 'approved' and q.total_cents = new.amount_cents and q.currency = new.currency)))) then
    raise exception 'receipt must match a finished work order of this unit' using errcode = '23514';
  end if;
  if new.source_type = 'work_order' and exists (
       select 1 from public.receivables r
       join public.work_orders w on w.tenant_id = r.tenant_id and w.unit_id = r.unit_id
       where r.tenant_id = new.tenant_id and r.unit_id = new.unit_id and r.status <> 'cancelled'
         and w.id::text = new.source_id
         and ((r.source_type = 'work_order' and r.source_id = w.id)
           or (r.source_type = 'quote' and r.source_id = w.quote_id))) then
    raise exception 'this order is already being received through a receivable' using errcode = '23514';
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

-- ───────────────────────── Funções ─────────────────────────
create function app.finance_gate(p_tenant uuid, p_unit uuid, p_code text) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_write(p_tenant, p_code, p_unit);
  if p_unit is null or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'finance module is not enabled' using errcode = '42501';
  end if;
end $$;
revoke all on function app.finance_gate(uuid, uuid, text) from public, anon, authenticated;

create function app.tenant_today(p_tenant uuid) returns date
language sql stable security definer set search_path = '' as
$$
  select (now() at time zone coalesce((select t.timezone from public.tenants t where t.id = p_tenant), 'America/Sao_Paulo'))::date
$$;
revoke all on function app.tenant_today(uuid) from public, anon, authenticated;

-- Abre um recebível. Orçamento aprovado: o total vem do orçamento (cobrança = o que ainda não foi cobrado; sinal = valor dado).
-- Ordem sem orçamento ou avulso: total informado. Ordem com orçamento cobra-se pelo orçamento.
create function public.open_receivable(p_tenant uuid, p_unit uuid, p_source_type text, p_source uuid, p_kind text,
                                       p_title text, p_total bigint, p_due date, p_customer uuid default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_entity uuid; v_id uuid := gen_random_uuid(); v_total bigint := p_total; v_customer uuid := p_customer;
  v_currency text := 'BRL'; q public.quotes; w public.work_orders; v_billed bigint; v_today date := app.tenant_today(p_tenant);
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_source_type is null or p_source_type not in ('quote', 'work_order', 'manual') or p_kind is null
     or p_kind not in ('charge', 'deposit') or p_title is null or length(btrim(p_title)) not between 2 and 120
     or p_due is null or p_due < v_today - 366 or p_due > v_today + 3650
     or (p_source_type = 'manual') <> (p_source is null) or (p_total is not null and p_total not between 1 and 1000000000000) then
    raise exception 'invalid receivable' using errcode = '22023';
  end if;
  select u.legal_entity_id into v_entity from public.units u where u.tenant_id = p_tenant and u.id = p_unit;
  if v_entity is null then raise exception 'unknown unit' using errcode = '22023'; end if;
  perform pg_advisory_xact_lock(hashtextextended(coalesce(p_source::text, p_tenant::text), 5));

  if p_source_type = 'quote' then
    select * into q from public.quotes x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_source for share;
    if not found or q.status <> 'approved' then
      raise exception 'only an approved quote of this unit can be billed' using errcode = '22023';
    end if;
    v_customer := q.customer_id; v_currency := q.currency;
    select coalesce(sum(r.total_cents), 0) into v_billed from public.receivables r
     where r.tenant_id = p_tenant and r.unit_id = p_unit and r.source_type = 'quote' and r.source_id = p_source
       and r.status <> 'cancelled';
    if p_kind = 'charge' and p_total is null then v_total := q.total_cents - v_billed; end if;
    if v_total is null or v_total < 1 or v_billed + v_total > q.total_cents then
      raise exception 'the quote total would be exceeded' using errcode = '23514';
    end if;
    -- o caminho antigo de recebimento da ordem do orçamento já recebeu: não se cobra duas vezes
    if exists (select 1 from public.ledger_entries l join public.work_orders o
                 on o.tenant_id = l.tenant_id and o.unit_id = l.unit_id and o.id::text = l.source_id
               where l.tenant_id = p_tenant and l.unit_id = p_unit and l.source_type = 'work_order'
                 and o.quote_id = p_source) then
      raise exception 'this quote was already received through its work order' using errcode = '23514';
    end if;
  elsif p_source_type = 'work_order' then
    select * into w from public.work_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_source;
    if not found or w.status = 'cancelled' then
      raise exception 'unknown or cancelled work order' using errcode = '22023';
    end if;
    if w.quote_id is not null then
      raise exception 'bill the quote of this work order' using errcode = '22023';
    end if;
    if v_total is null then raise exception 'total is required' using errcode = '22023'; end if;
    v_customer := w.customer_id;
    if exists (select 1 from public.ledger_entries l where l.tenant_id = p_tenant and l.unit_id = p_unit
               and l.source_type = 'work_order' and l.source_id = p_source::text) then
      raise exception 'this order was already received' using errcode = '23514';
    end if;
  else
    if v_total is null then raise exception 'total is required' using errcode = '22023'; end if;
    if v_customer is not null and not exists (select 1 from public.customers c
         where c.tenant_id = p_tenant and c.legal_entity_id = v_entity and c.id = v_customer) then
      raise exception 'unknown customer' using errcode = '22023';
    end if;
  end if;

  insert into public.receivables (tenant_id, unit_id, id, legal_entity_id, customer_id, source_type, source_id, kind, title,
                                  total_cents, currency, due_on, created_by)
  values (p_tenant, p_unit, v_id, v_entity, v_customer, p_source_type, p_source, p_kind, btrim(p_title),
          v_total, v_currency, p_due, app.uid());
  perform app.audit(p_tenant, 'receivable_opened', 'receivables', v_id::text, null, null, 'recebível aberto');
  return v_id;
end $$;

-- Baixa (parcial ou total). Idempotente pela chave; o saldo é conferido com o recebível travado.
create function public.receive_receivable(p_tenant uuid, p_unit uuid, p_receivable uuid, p_amount bigint, p_method text,
                                          p_received_on date, p_key text, p_note text default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  r public.receivables; v_old public.receivable_payments; v_id uuid := gen_random_uuid(); v_paid bigint; v_status text;
  v_today date := app.tenant_today(p_tenant);
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_amount is null or p_amount not between 1 and 1000000000000 or p_method is null
     or p_method not in ('cash', 'pix', 'card', 'transfer', 'other') or p_key is null
     or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or p_received_on is null
     or p_received_on > v_today or p_received_on < v_today - 1830 or (p_note is not null and length(p_note) > 200) then
    raise exception 'invalid payment' using errcode = '22023';
  end if;
  select * into v_old from public.receivable_payments p where p.tenant_id = p_tenant and p.idempotency_key = p_key;
  if found then
    if v_old.unit_id <> p_unit or v_old.receivable_id <> p_receivable or v_old.kind <> 'payment' or v_old.amount_cents <> p_amount then
      raise exception 'idempotency key reused for another payment' using errcode = '22023';
    end if;
    select * into r from public.receivables x where x.tenant_id = p_tenant and x.id = p_receivable;
    return jsonb_build_object('payment', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_receivable for update;
  if not found then raise exception 'unknown receivable' using errcode = '22023'; end if;
  -- outra chamada com a mesma chave pode ter vencido a espera pelo travamento
  select * into v_old from public.receivable_payments p where p.tenant_id = p_tenant and p.idempotency_key = p_key;
  if found then
    return jsonb_build_object('payment', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  if r.status in ('cancelled', 'paid') then
    raise exception 'receivable is closed' using errcode = '23514';
  end if;
  if p_amount > r.total_cents - r.paid_cents then
    raise exception 'amount exceeds the balance' using errcode = '23514';
  end if;
  perform app.grant_write('ledger_entries', v_id, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, legal_entity_id, direction, amount_cents, currency, source_type, source_id)
  values (p_tenant, p_unit, v_id, r.legal_entity_id, 'in', p_amount, r.currency, 'receivable_payment', v_id::text);
  perform app.consume_grant('ledger_entries', v_id, 'insert');
  insert into public.receivable_payments (tenant_id, unit_id, id, receivable_id, kind, amount_cents, method, received_on,
                                          idempotency_key, ledger_entry_id, note, created_by)
  values (p_tenant, p_unit, v_id, r.id, 'payment', p_amount, p_method, p_received_on, p_key, v_id, p_note, app.uid());
  v_paid := r.paid_cents + p_amount;
  v_status := case when v_paid = r.total_cents then 'paid' else 'partial' end;
  update public.receivables set paid_cents = v_paid, status = v_status where tenant_id = p_tenant and id = r.id;
  perform app.audit(p_tenant, 'receivable_paid', 'receivables', r.id::text, null, null, 'baixa registrada');
  return jsonb_build_object('payment', v_id, 'status', v_status, 'paid_cents', v_paid, 'replayed', false);
end $$;

-- Estorno de uma baixa: lançamento espelhado no ledger e saldo do recebível devolvido.
create function public.reverse_receivable_payment(p_tenant uuid, p_unit uuid, p_payment uuid, p_key text,
                                                  p_note text default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  p public.receivable_payments; r public.receivables; v_old public.receivable_payments; v_id uuid := gen_random_uuid();
  v_paid bigint; v_status text;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  if p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or (p_note is not null and length(p_note) > 200) then
    raise exception 'invalid reversal' using errcode = '22023';
  end if;
  select * into v_old from public.receivable_payments x where x.tenant_id = p_tenant and x.idempotency_key = p_key;
  if found then
    if v_old.kind <> 'reversal' or v_old.reverses_id <> p_payment or v_old.unit_id <> p_unit then
      raise exception 'idempotency key reused for another reversal' using errcode = '22023';
    end if;
    select * into r from public.receivables x where x.tenant_id = p_tenant and x.id = v_old.receivable_id;
    return jsonb_build_object('reversal', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  select * into p from public.receivable_payments x
   where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_payment and x.kind = 'payment';
  if not found then raise exception 'unknown payment' using errcode = '22023'; end if;
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p.receivable_id for update;
  if exists (select 1 from public.receivable_payments x where x.tenant_id = p_tenant and x.reverses_id = p.id) then
    raise exception 'payment already reversed' using errcode = '23514';
  end if;
  perform app.grant_write('ledger_entries', v_id, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, legal_entity_id, direction, amount_cents, currency, source_type,
                                     source_id, reverses_id)
  values (p_tenant, p_unit, v_id, r.legal_entity_id, 'out', p.amount_cents, r.currency, 'receivable_reversal', v_id::text,
          p.ledger_entry_id);
  perform app.consume_grant('ledger_entries', v_id, 'insert');
  insert into public.receivable_payments (tenant_id, unit_id, id, receivable_id, kind, amount_cents, method, received_on,
                                          idempotency_key, ledger_entry_id, reverses_id, note, created_by)
  values (p_tenant, p_unit, v_id, r.id, 'reversal', p.amount_cents, p.method, app.tenant_today(p_tenant), p_key, v_id,
          p.id, p_note, app.uid());
  v_paid := r.paid_cents - p.amount_cents;
  v_status := case when r.status = 'cancelled' then 'cancelled' when v_paid = 0 then 'open' else 'partial' end;
  update public.receivables set paid_cents = v_paid, status = v_status where tenant_id = p_tenant and id = r.id;
  perform app.audit(p_tenant, 'receivable_reversed', 'receivables', r.id::text, null, null, 'baixa estornada');
  return jsonb_build_object('reversal', v_id, 'status', v_status, 'paid_cents', v_paid, 'replayed', false);
end $$;

create function public.cancel_receivable(p_tenant uuid, p_unit uuid, p_receivable uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare r public.receivables;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_receivable for update;
  if not found then raise exception 'unknown receivable' using errcode = '22023'; end if;
  if r.status = 'cancelled' then return; end if;
  if r.paid_cents > 0 then
    raise exception 'reverse the payments before cancelling' using errcode = '23514';
  end if;
  update public.receivables set status = 'cancelled', cancelled_at = now() where tenant_id = p_tenant and id = r.id;
  perform app.audit(p_tenant, 'receivable_cancelled', 'receivables', r.id::text, null, null, 'recebível cancelado');
end $$;

-- Leitura (sem expor cadastro de cliente: só o identificador, que o app resolve pelas regras de carteira).
create function public.receivables_overview(p_tenant uuid, p_unit uuid, p_status text default null, p_limit int default 100)
returns jsonb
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
        'to_receive_cents', coalesce(sum(r.total_cents - r.paid_cents) filter (where r.status in ('open', 'partial')), 0),
        'overdue_cents', coalesce(sum(r.total_cents - r.paid_cents) filter (where r.status in ('open', 'partial') and r.due_on < v_today), 0),
        'received_cents', coalesce(sum(r.paid_cents) filter (where r.status <> 'cancelled'), 0))
      from public.receivables r where r.tenant_id = p_tenant and r.unit_id = p_unit),
    'items', coalesce((select jsonb_agg(to_jsonb(x) order by x.due_on, x.created_at) from (
        select r.id, r.source_type, r.source_id, r.kind, r.title, r.customer_id, r.total_cents, r.paid_cents, r.currency,
               r.due_on, r.status, (r.status in ('open', 'partial') and r.due_on < v_today) as overdue, r.created_at
        from public.receivables r
        where r.tenant_id = p_tenant and r.unit_id = p_unit
          and (p_status is null or (p_status = 'overdue' and r.status in ('open', 'partial') and r.due_on < v_today)
               or r.status = p_status)
        order by r.due_on, r.created_at limit least(greatest(coalesce(p_limit, 100), 1), 500)) x), '[]'::jsonb));
end $$;

create function public.receivable_payments_list(p_tenant uuid, p_unit uuid, p_receivable uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  return coalesce((select jsonb_agg(jsonb_build_object('id', p.id, 'kind', p.kind, 'amount_cents', p.amount_cents,
           'method', p.method, 'received_on', p.received_on, 'reverses_id', p.reverses_id, 'note', p.note, 'created_at', p.created_at)
           order by p.created_at, p.id)
         from public.receivable_payments p
         where p.tenant_id = p_tenant and p.unit_id = p_unit and p.receivable_id = p_receivable), '[]'::jsonb);
end $$;

revoke all on function public.open_receivable(uuid, uuid, text, uuid, text, text, bigint, date, uuid),
  public.receive_receivable(uuid, uuid, uuid, bigint, text, date, text, text),
  public.reverse_receivable_payment(uuid, uuid, uuid, text, text),
  public.cancel_receivable(uuid, uuid, uuid),
  public.receivables_overview(uuid, uuid, text, int),
  public.receivable_payments_list(uuid, uuid, uuid) from public, anon, authenticated;
grant execute on function public.open_receivable(uuid, uuid, text, uuid, text, text, bigint, date, uuid),
  public.receive_receivable(uuid, uuid, uuid, bigint, text, date, text, text),
  public.reverse_receivable_payment(uuid, uuid, uuid, text, text),
  public.cancel_receivable(uuid, uuid, uuid),
  public.receivables_overview(uuid, uuid, text, int),
  public.receivable_payments_list(uuid, uuid, uuid) to authenticated;

-- A cópia da empresa leva também recebíveis e baixas.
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
    ('incident_notices', 'uuid', '{}'),
    ('ledger_entries', 'uuid', '{}'),
    ('legal_entities', 'uuid', '{}'),
    ('memberships', 'uuid', '{}'),
    ('messages', 'uuid', '{}'),
    ('payment_references', 'uuid', '{}'),
    ('public_booking_policy', 'row', '{}'),
    ('public_booking_services', 'row', '{}'),
    ('public_contact_requests', 'uuid', '{contact_key}'),
    ('public_profile_services', 'row', '{}'),
    ('public_profiles', 'row', '{}'),
    ('quote_cancellations', 'uuid', '{}'),
    ('quote_lines', 'uuid', '{}'),
    ('quotes', 'uuid', '{}'),
    ('receivable_payments', 'uuid', '{idempotency_key}'),
    ('receivables', 'uuid', '{}'),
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
