-- Carteira do cliente (crédito, vale, sinal e pacote pré-pago) sobre o financeiro existente.
--
-- Instrumentos (wallet_instruments) e livro de movimentações imutável (wallet_entries). O saldo NUNCA é gravado:
-- é derivado das movimentações (grant, revoke, hold, release, consume, reverse, expire), sob trava da linha do
-- instrumento. Dinheiro de verdade continua só no livro-razão (ledger_entries) e nos recebíveis: comprar crédito é
-- receber um recebível; usar crédito quita outro recebível por uma baixa de origem 'wallet', SEM novo lançamento de
-- caixa (o caixa já entrou na compra). Adiantamento não é receita realizada: continua passivo do cliente até o uso.
--
-- Risco da migration: aditiva, exceto (1) receivable_payments (aceita method/origin 'wallet' e ledger_entry_id nulo
-- só para essa origem; check recriado), (2) cash_report e customer_finance recriadas SEM alterar o que já devolvem
-- (baixa de carteira fica fora do caixa; chave nova wallet_applied_cents), (3) gatilho novo em receivables e em
-- bookings. Compatível com o app já implantado: nada muda enquanto não houver instrumento.

-- ───────────────────────── receivable_payments: baixa pela carteira ─────────────────────────
-- risco: recria as regras de meio e origem das baixas para aceitar a carteira e torna o lançamento de caixa opcional; a volta é estornar as baixas pela carteira, restaurar a regra antiga e a obrigatoriedade.
alter table public.receivable_payments drop constraint receivable_payments_method_check;
alter table public.receivable_payments drop constraint receivable_payments_origin_check;
alter table public.receivable_payments
  alter column ledger_entry_id drop not null,
  add column wallet_entry_id uuid,
  add constraint receivable_payments_method_check check (method in ('cash', 'pix', 'card', 'transfer', 'other', 'wallet')),
  add constraint receivable_payments_origin_check check (origin in ('manual', 'external', 'wallet')),
  -- baixa pela carteira não move caixa: sem lançamento, com a movimentação da carteira; todas as outras têm lançamento
  add constraint receivable_payments_wallet_shape check (
    (origin = 'wallet') = (method = 'wallet') and (origin = 'wallet') = (wallet_entry_id is not null)
    and (origin = 'wallet') = (ledger_entry_id is null));

-- ───────────────────────── instrumentos ─────────────────────────
create table public.wallet_instruments (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  legal_entity_id uuid not null,
  customer_id     uuid not null,
  kind            text not null check (kind in ('credit', 'voucher', 'deposit', 'package')),
  measure         text not null check (measure in ('money', 'units')),
  title           text not null check (length(btrim(title)) between 2 and 120),
  initial_amount  bigint not null check (initial_amount between 1 and 1000000000000),
  currency        text not null default 'BRL' check (currency ~ '^[A-Z]{3}$'),
  origin          text not null check (origin in ('purchase', 'refund', 'courtesy')),
  status          text not null default 'pending' check (status in ('pending', 'active', 'cancelled')),
  receivable_id   uuid,
  restricted_to   text check (restricted_to in ('service', 'product')),
  catalog_item_id uuid,
  source_type     text check (source_type in ('quote', 'work_order')),
  source_id       uuid,
  valid_until     date,
  reason          text check (reason is null or length(reason) between 3 and 2000),
  idempotency_key text not null check (idempotency_key ~ '^[A-Za-z0-9_-]{22,64}$'),
  cancel_reason   text check (cancel_reason is null or length(cancel_reason) between 3 and 200),
  cancelled_at    timestamptz,
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, idempotency_key),
  check ((kind = 'package') = (measure = 'units')),
  check (measure = 'money' or initial_amount <= 100000),
  check ((kind = 'voucher') = (restricted_to is not null)),
  check ((kind = 'package') = (catalog_item_id is not null)),
  check ((kind = 'deposit') = (source_id is not null) and (source_type is null) = (source_id is null)),
  check (kind <> 'deposit' or origin = 'purchase'),
  check ((origin = 'purchase') = (receivable_id is not null)),
  check (origin = 'purchase' or reason is not null),
  check ((status = 'cancelled') = (cancelled_at is not null)),
  check ((status = 'cancelled') = (cancel_reason is not null)),
  foreign key (tenant_id, legal_entity_id, unit_id) references public.units (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, legal_entity_id, customer_id) references public.customers (tenant_id, legal_entity_id, id),
  foreign key (tenant_id, unit_id, receivable_id) references public.receivables (tenant_id, unit_id, id),
  foreign key (tenant_id, catalog_item_id) references public.catalog_items (tenant_id, id)
);
create index wallet_instruments_customer_fk on public.wallet_instruments (tenant_id, legal_entity_id, customer_id);
create index wallet_instruments_unit_fk on public.wallet_instruments (tenant_id, legal_entity_id, unit_id);
create index wallet_instruments_receivable_fk on public.wallet_instruments (tenant_id, unit_id, receivable_id);
create index wallet_instruments_catalog_fk on public.wallet_instruments (tenant_id, catalog_item_id);
create index wallet_instruments_list on public.wallet_instruments (tenant_id, unit_id, status, valid_until);
-- cada recebível de compra gera no máximo um instrumento ativo ou pendente
create unique index wallet_instruments_one_per_receivable on public.wallet_instruments (tenant_id, receivable_id)
  where receivable_id is not null and status <> 'cancelled';

-- ───────────────────────── livro de movimentações (imutável) ─────────────────────────
create table public.wallet_entries (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  instrument_id   uuid not null,
  kind            text not null check (kind in ('grant', 'revoke', 'hold', 'release', 'consume', 'reverse', 'expire')),
  amount          bigint not null check (amount between 1 and 1000000000000),
  hold_id         uuid,
  reverses_id     uuid,
  ref_type        text check (ref_type in ('booking', 'receivable', 'manual')),
  ref_id          uuid,
  reason          text check (reason is null or length(reason) between 3 and 2000),
  idempotency_key text check (idempotency_key is null or length(idempotency_key) between 8 and 90),
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, idempotency_key),
  check ((kind = 'release') = (hold_id is not null) or kind = 'consume'),
  check ((kind = 'reverse') = (reverses_id is not null)),
  check ((ref_type is null) = (ref_id is null) or ref_type = 'manual'),
  foreign key (tenant_id, unit_id, instrument_id) references public.wallet_instruments (tenant_id, unit_id, id),
  foreign key (tenant_id, hold_id) references public.wallet_entries (tenant_id, id),
  foreign key (tenant_id, reverses_id) references public.wallet_entries (tenant_id, id)
);
create index wallet_entries_instrument_fk on public.wallet_entries (tenant_id, unit_id, instrument_id, created_at);
create index wallet_entries_hold_fk on public.wallet_entries (tenant_id, hold_id);
create index wallet_entries_reverses_fk on public.wallet_entries (tenant_id, reverses_id);
create index wallet_entries_ref on public.wallet_entries (tenant_id, ref_type, ref_id) where ref_id is not null;
-- uma reserva se encerra uma vez (liberada OU consumida); uma baixa pela carteira se estorna uma vez
create unique index wallet_entries_one_closure on public.wallet_entries (tenant_id, hold_id) where hold_id is not null;
create unique index wallet_entries_one_reversal on public.wallet_entries (tenant_id, reverses_id) where reverses_id is not null;

alter table public.receivable_payments
  add foreign key (tenant_id, wallet_entry_id) references public.wallet_entries (tenant_id, id);
create index receivable_payments_wallet_fk on public.receivable_payments (tenant_id, wallet_entry_id);

alter table public.wallet_instruments enable row level security;
alter table public.wallet_entries enable row level security;
revoke all on public.wallet_instruments, public.wallet_entries from public, anon, authenticated;

do $$
declare t text;
begin
  foreach t in array array['wallet_instruments', 'wallet_entries'] loop
    execute format('create trigger q_unit_state after insert or update or delete on public.%I
                    for each row execute function app.guard_unit_state()', t);
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
    execute format('create trigger no_truncate before truncate on public.%I
                    for each statement execute function app.forbid_change()', t);
  end loop;
end $$;
create trigger b_guard_erased before insert or update or delete on public.wallet_instruments
  for each row execute function app.guard_erased();

-- o livro nunca é alterado nem apagado; o instrumento só muda de situação, e só para frente
create function app.guard_wallet_append_only() returns trigger
language plpgsql set search_path = '' as
$$
begin
  raise exception 'wallet entries are append-only' using errcode = '23514';
end $$;
create trigger a_append_only before update or delete on public.wallet_entries
  for each row execute function app.guard_wallet_append_only();

create function app.guard_wallet_instrument() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'DELETE' then raise exception 'wallet instruments are never deleted' using errcode = '23514'; end if;
  if tg_op = 'UPDATE' then
    if (new.tenant_id, new.unit_id, new.id, new.legal_entity_id, new.customer_id, new.kind, new.measure, new.title,
        new.initial_amount, new.currency, new.origin, new.receivable_id, new.restricted_to, new.catalog_item_id,
        new.source_type, new.source_id, new.valid_until, new.reason, new.idempotency_key, new.created_at, new.created_by)
       is distinct from
       (old.tenant_id, old.unit_id, old.id, old.legal_entity_id, old.customer_id, old.kind, old.measure, old.title,
        old.initial_amount, old.currency, old.origin, old.receivable_id, old.restricted_to, old.catalog_item_id,
        old.source_type, old.source_id, old.valid_until, old.reason, old.idempotency_key, old.created_at, old.created_by) then
      raise exception 'only the status of a wallet instrument changes' using errcode = '23514';
    end if;
    if not ((old.status = 'pending' and new.status in ('active', 'cancelled'))
            or (old.status = 'active' and new.status in ('active', 'cancelled'))
            or (old.status = new.status and old.status = 'cancelled' and new.cancelled_at = old.cancelled_at)) then
      raise exception 'invalid wallet instrument transition' using errcode = '23514';
    end if;
  end if;
  return new;
end $$;
create trigger a_guard before update or delete on public.wallet_instruments
  for each row execute function app.guard_wallet_instrument();

-- ───────────────────────── saldo derivado ─────────────────────────
create function app.wallet_state(p_tenant uuid, p_instrument uuid) returns table (balance bigint, held bigint)
language sql stable security definer set search_path = '' as
$$
  select coalesce(sum(case e.kind when 'grant' then e.amount when 'reverse' then e.amount
                                  when 'revoke' then -e.amount when 'consume' then -e.amount when 'expire' then -e.amount
                                  else 0 end), 0)::bigint,
         coalesce(sum(case when e.kind = 'hold' then e.amount
                           when e.kind = 'release' then -e.amount
                           when e.kind = 'consume' and e.hold_id is not null then -e.amount
                           else 0 end), 0)::bigint
    from public.wallet_entries e where e.tenant_id = p_tenant and e.instrument_id = p_instrument
$$;
revoke all on function app.wallet_state(uuid, uuid) from public, anon, authenticated;

-- Defesa em profundidade: qualquer caminho que grave no livro respeita as invariantes (saldo e reserva nunca negativos,
-- reserva nunca acima do saldo, encerramento e estorno casados com a movimentação original).
create function app.guard_wallet_entry() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare
  i public.wallet_instruments; s record; h public.wallet_entries; o public.wallet_entries;
  v_balance bigint; v_held bigint;
begin
  select * into i from public.wallet_instruments w
   where w.tenant_id = new.tenant_id and w.unit_id = new.unit_id and w.id = new.instrument_id for update;
  if not found then raise exception 'unknown wallet instrument' using errcode = '23514'; end if;
  if i.status = 'cancelled' and new.kind <> 'revoke' then
    raise exception 'wallet instrument is cancelled' using errcode = '23514';
  end if;
  if i.status = 'pending' and new.kind <> 'grant' then
    raise exception 'wallet instrument is not active yet' using errcode = '23514';
  end if;
  if new.kind in ('release', 'consume') and new.hold_id is not null then
    select * into h from public.wallet_entries x where x.tenant_id = new.tenant_id and x.id = new.hold_id;
    if not found or h.kind <> 'hold' or h.instrument_id <> new.instrument_id or h.amount <> new.amount then
      raise exception 'closure must match its hold' using errcode = '23514';
    end if;
  elsif new.hold_id is not null then
    raise exception 'only release or consume closes a hold' using errcode = '23514';
  end if;
  if new.kind = 'reverse' then
    select * into o from public.wallet_entries x where x.tenant_id = new.tenant_id and x.id = new.reverses_id;
    if not found or o.kind <> 'consume' or o.instrument_id <> new.instrument_id or o.amount <> new.amount then
      raise exception 'reversal must mirror a consumption' using errcode = '23514';
    end if;
  end if;
  if new.kind = 'grant' and exists (select 1 from public.wallet_entries x
                                     where x.tenant_id = new.tenant_id and x.instrument_id = new.instrument_id and x.kind = 'grant') then
    raise exception 'an instrument is granted once' using errcode = '23514';
  end if;
  select * into s from app.wallet_state(new.tenant_id, new.instrument_id);
  v_balance := s.balance + case new.kind when 'grant' then new.amount when 'reverse' then new.amount
                                          when 'revoke' then -new.amount when 'consume' then -new.amount
                                          when 'expire' then -new.amount else 0 end;
  v_held := s.held + case when new.kind = 'hold' then new.amount when new.kind = 'release' then -new.amount
                          when new.kind = 'consume' and new.hold_id is not null then -new.amount else 0 end;
  if v_balance < 0 or v_held < 0 or v_held > v_balance then
    raise exception 'insufficient wallet balance' using errcode = '23514';
  end if;
  new.created_by := app.uid();
  new.created_at := clock_timestamp();
  return new;
end $$;
create trigger b_guard before insert on public.wallet_entries
  for each row execute function app.guard_wallet_entry();

-- ───────────────────────── funções internas ─────────────────────────
-- mesmo titular: o próprio cadastro ou um cadastro unido a ele (a carteira acompanha a unificação)
create function app.wallet_same_customer(p_tenant uuid, p_a uuid, p_b uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select p_a = p_b or exists (select 1 from public.customers c
                               where c.tenant_id = p_tenant and ((c.id = p_a and c.merged_into = p_b) or (c.id = p_b and c.merged_into = p_a)))
$$;
revoke all on function app.wallet_same_customer(uuid, uuid, uuid) from public, anon, authenticated;

create function app.wallet_entry(p_tenant uuid, p_unit uuid, p_instrument uuid, p_kind text, p_amount bigint,
                                 p_hold uuid default null, p_reverses uuid default null, p_ref_type text default null,
                                 p_ref uuid default null, p_reason text default null, p_key text default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid := gen_random_uuid();
begin
  insert into public.wallet_entries (tenant_id, unit_id, id, instrument_id, kind, amount, hold_id, reverses_id, ref_type, ref_id, reason, idempotency_key)
  values (p_tenant, p_unit, v_id, p_instrument, p_kind, p_amount, p_hold, p_reverses, p_ref_type, p_ref, p_reason, p_key);
  return v_id;
end $$;
revoke all on function app.wallet_entry(uuid, uuid, uuid, text, bigint, uuid, uuid, text, uuid, text, text) from public, anon, authenticated;

-- instrumento utilizável hoje (ativo e dentro da validade)
create function app.wallet_usable(i public.wallet_instruments, p_today date) returns boolean
language sql immutable set search_path = '' as
$$ select i.status = 'active' and (i.valid_until is null or i.valid_until >= p_today) $$;
revoke all on function app.wallet_usable(public.wallet_instruments, date) from public, anon, authenticated;

-- ───────────────────────── criar instrumento ─────────────────────────
create function public.create_wallet_instrument(
  p_tenant uuid, p_unit uuid, p_customer uuid, p_kind text, p_title text, p_amount bigint, p_origin text, p_key text,
  p_receivable uuid default null, p_valid_until date default null, p_restricted_to text default null,
  p_catalog_item uuid default null, p_source_type text default null, p_source uuid default null, p_reason text default null)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  v_today date := app.tenant_today(p_tenant); v_entity uuid; v_id uuid := gen_random_uuid(); v_old public.wallet_instruments;
  r public.receivables; c public.customers; v_status text := 'active'; v_measure text;
  v_max bigint := case when p_kind = 'package' then 100000 else 1000000000000 end;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_origin in ('refund', 'courtesy') then perform app.finance_gate(p_tenant, p_unit, 'finance.reverse'); end if;
  if p_kind is null or p_kind not in ('credit', 'voucher', 'deposit', 'package') or p_origin is null
     or p_origin not in ('purchase', 'refund', 'courtesy') or p_title is null or length(btrim(p_title)) not between 2 and 120
     or p_amount is null or p_amount < 1 or p_amount > v_max
     or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$'
     or (p_valid_until is not null and (p_valid_until < v_today or p_valid_until > v_today + 3650))
     or (p_reason is not null and length(p_reason) > 200)
     or (p_origin <> 'purchase' and (p_reason is null or length(btrim(p_reason)) < 3))
     or (p_origin = 'purchase') <> (p_receivable is not null)
     or (p_kind = 'deposit' and (p_origin <> 'purchase' or p_source is null or p_source_type is null or p_source_type not in ('quote', 'work_order')))
     or (p_kind <> 'deposit' and (p_source is not null or p_source_type is not null))
     or (p_kind = 'voucher') <> (p_restricted_to is not null) or (p_restricted_to is not null and p_restricted_to not in ('service', 'product'))
     or (p_kind = 'package') <> (p_catalog_item is not null) then
    raise exception 'invalid wallet instrument' using errcode = '22023';
  end if;
  v_measure := case when p_kind = 'package' then 'units' else 'money' end;
  select * into v_old from public.wallet_instruments w where w.tenant_id = p_tenant and w.idempotency_key = p_key;
  if found then
    if v_old.unit_id <> p_unit or v_old.customer_id <> p_customer or v_old.kind <> p_kind or v_old.initial_amount <> p_amount
       or v_old.origin <> p_origin or v_old.receivable_id is distinct from p_receivable then
      raise exception 'idempotency key reused for another instrument' using errcode = '22023';
    end if;
    return jsonb_build_object('instrument', v_old.id, 'status', v_old.status, 'replayed', true);
  end if;
  select u.legal_entity_id into v_entity from public.units u where u.tenant_id = p_tenant and u.id = p_unit;
  select * into c from public.customers x where x.tenant_id = p_tenant and x.id = p_customer;
  if v_entity is null or c.id is null or c.legal_entity_id <> v_entity or c.merged_into is not null or c.erased_at is not null then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if p_kind = 'package' and not exists (select 1 from public.catalog_items ci where ci.tenant_id = p_tenant and ci.id = p_catalog_item
                                          and ci.kind = 'service' and ci.active) then
    raise exception 'a package needs an active service' using errcode = '22023';
  end if;
  if p_kind = 'deposit' and not exists (
       select 1 from public.quotes q where p_source_type = 'quote' and q.tenant_id = p_tenant and q.unit_id = p_unit and q.id = p_source
          and app.wallet_same_customer(p_tenant, q.customer_id, p_customer)
       union all
       select 1 from public.work_orders w where p_source_type = 'work_order' and w.tenant_id = p_tenant and w.unit_id = p_unit and w.id = p_source
          and app.wallet_same_customer(p_tenant, w.customer_id, p_customer)) then
    raise exception 'unknown source for the deposit' using errcode = '22023';
  end if;
  if p_receivable is not null then
    select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_receivable for update;
    if not found or r.status = 'cancelled' or r.customer_id is null or not app.wallet_same_customer(p_tenant, r.customer_id, p_customer) then
      raise exception 'unknown receivable' using errcode = '22023';
    end if;
    if p_kind = 'deposit' then
      if r.kind <> 'deposit' or r.source_type is distinct from p_source_type or r.source_id is distinct from p_source or r.total_cents <> p_amount then
        raise exception 'the receivable does not match the deposit' using errcode = '23514';
      end if;
    elsif r.kind <> 'charge' or r.source_type <> 'manual' or (v_measure = 'money' and r.total_cents <> p_amount) then
      raise exception 'the receivable does not match the purchase' using errcode = '23514';
    end if;
    v_status := case when r.status = 'paid' then 'active' else 'pending' end;
  end if;
  insert into public.wallet_instruments (tenant_id, unit_id, id, legal_entity_id, customer_id, kind, measure, title, initial_amount, origin,
                                         status, receivable_id, restricted_to, catalog_item_id, source_type, source_id, valid_until, reason,
                                         idempotency_key, created_by)
  values (p_tenant, p_unit, v_id, v_entity, p_customer, p_kind, v_measure, btrim(p_title), p_amount, p_origin, 'pending', p_receivable,
          p_restricted_to, p_catalog_item, p_source_type, p_source, p_valid_until, btrim(p_reason), p_key, app.uid());
  if v_status = 'active' then
    perform app.wallet_entry(p_tenant, p_unit, v_id, 'grant', p_amount, p_key => 'g-' || v_id::text);
    update public.wallet_instruments set status = 'active' where tenant_id = p_tenant and id = v_id;
  end if;
  perform app.audit(p_tenant, 'wallet_instrument_created', 'wallet_instruments', v_id::text, null,
                    jsonb_build_object('kind', p_kind, 'origin', p_origin, 'amount', p_amount, 'status', v_status), 'instrumento da carteira criado');
  return jsonb_build_object('instrument', v_id, 'status', v_status, 'replayed', false);
end $$;

-- ───────────────────────── ativação e revogação pelo recebível da compra ─────────────────────────
create function app.wallet_on_receivable_change() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare i public.wallet_instruments; s record;
begin
  select * into i from public.wallet_instruments w
   where w.tenant_id = new.tenant_id and w.receivable_id = new.id and w.status in ('pending', 'active') for update;
  if not found then return null; end if;
  if i.status = 'pending' and new.status = 'paid' then
    perform app.wallet_entry(i.tenant_id, i.unit_id, i.id, 'grant', i.initial_amount, p_key => 'g-' || i.id::text);
    update public.wallet_instruments set status = 'active' where tenant_id = i.tenant_id and id = i.id;
    perform app.audit(i.tenant_id, 'wallet_instrument_activated', 'wallet_instruments', i.id::text, null, null, 'compra paga: saldo disponível');
  elsif i.status = 'pending' and new.status = 'cancelled' then
    update public.wallet_instruments set status = 'cancelled', cancelled_at = clock_timestamp(), cancel_reason = 'compra cancelada'
     where tenant_id = i.tenant_id and id = i.id;
  elsif i.status = 'active' and (new.paid_cents < old.paid_cents or new.status = 'cancelled') then
    -- o dinheiro da compra voltou: só se o saldo ainda não foi tocado
    select * into s from app.wallet_state(i.tenant_id, i.id);
    if s.balance <> i.initial_amount or s.held <> 0 then
      raise exception 'the wallet balance of this purchase was already used; undo its use first' using errcode = '23514';
    end if;
    perform app.wallet_entry(i.tenant_id, i.unit_id, i.id, 'revoke', i.initial_amount, p_reason => 'compra estornada', p_key => 'r-' || i.id::text);
    update public.wallet_instruments set status = 'cancelled', cancelled_at = clock_timestamp(), cancel_reason = 'compra estornada'
     where tenant_id = i.tenant_id and id = i.id;
    perform app.audit(i.tenant_id, 'wallet_instrument_revoked', 'wallet_instruments', i.id::text, null, null, 'compra estornada: saldo retirado');
  end if;
  return null;
end $$;
create trigger z_wallet after update of paid_cents, status on public.receivables
  for each row when (old.paid_cents is distinct from new.paid_cents or old.status is distinct from new.status)
  execute function app.wallet_on_receivable_change();

-- ───────────────────────── reservar, liberar e consumir (pacote de unidades) ─────────────────────────
create function public.wallet_hold(p_tenant uuid, p_unit uuid, p_instrument uuid, p_amount bigint, p_ref_type text, p_ref uuid, p_key text)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare i public.wallet_instruments; s record; v_old public.wallet_entries; v_id uuid; v_today date := app.tenant_today(p_tenant);
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_amount is null or p_amount < 1 or p_ref_type is null or p_ref_type not in ('booking', 'manual') or (p_ref_type = 'booking') <> (p_ref is not null)
     or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    raise exception 'invalid hold' using errcode = '22023';
  end if;
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'h-' || p_key;
  if found then
    if v_old.kind <> 'hold' or v_old.instrument_id <> p_instrument or v_old.amount <> p_amount or v_old.ref_id is distinct from p_ref then
      raise exception 'idempotency key reused for another hold' using errcode = '22023';
    end if;
    return jsonb_build_object('hold', v_old.id, 'replayed', true);
  end if;
  select * into i from public.wallet_instruments w where w.tenant_id = p_tenant and w.unit_id = p_unit and w.id = p_instrument for update;
  if not found then raise exception 'unknown wallet instrument' using errcode = '22023'; end if;
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'h-' || p_key;
  if found then return jsonb_build_object('hold', v_old.id, 'replayed', true); end if;
  if i.kind <> 'package' or not app.wallet_usable(i, v_today) then
    raise exception 'only a usable package is reserved' using errcode = '23514';
  end if;
  if p_ref_type = 'booking' and not exists (
       select 1 from public.bookings b where b.tenant_id = p_tenant and b.unit_id = p_unit and b.id = p_ref
          and b.status in ('held', 'confirmed', 'in_progress') and app.wallet_same_customer(p_tenant, b.customer_id, i.customer_id)) then
    raise exception 'unknown or closed booking for this customer' using errcode = '23514';
  end if;
  if p_ref is not null and exists (
       select 1 from public.wallet_entries h where h.tenant_id = p_tenant and h.instrument_id = i.id and h.kind = 'hold'
          and h.ref_type = p_ref_type and h.ref_id = p_ref
          and not exists (select 1 from public.wallet_entries z where z.tenant_id = h.tenant_id and z.hold_id = h.id)) then
    raise exception 'this booking already holds the package' using errcode = '23514';
  end if;
  select * into s from app.wallet_state(p_tenant, i.id);
  if p_amount > s.balance - s.held then raise exception 'insufficient wallet balance' using errcode = '23514'; end if;
  v_id := app.wallet_entry(p_tenant, p_unit, i.id, 'hold', p_amount, p_ref_type => p_ref_type, p_ref => p_ref, p_key => 'h-' || p_key);
  perform app.audit(p_tenant, 'wallet_hold', 'wallet_instruments', i.id::text, null, jsonb_build_object('amount', p_amount, 'ref', p_ref), 'reserva na carteira');
  return jsonb_build_object('hold', v_id, 'replayed', false);
end $$;

create function public.wallet_release(p_tenant uuid, p_unit uuid, p_hold uuid, p_reason text, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare h public.wallet_entries; v_old public.wallet_entries; v_id uuid;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_reason is null or length(btrim(p_reason)) not between 3 and 200 or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    raise exception 'invalid release' using errcode = '22023';
  end if;
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'l-' || p_key;
  if found then
    if v_old.kind <> 'release' or v_old.hold_id <> p_hold then raise exception 'idempotency key reused for another release' using errcode = '22023'; end if;
    return jsonb_build_object('release', v_old.id, 'replayed', true);
  end if;
  select * into h from public.wallet_entries e where e.tenant_id = p_tenant and e.unit_id = p_unit and e.id = p_hold and e.kind = 'hold';
  if not found then raise exception 'unknown hold' using errcode = '22023'; end if;
  perform 1 from public.wallet_instruments w where w.tenant_id = p_tenant and w.id = h.instrument_id for update;
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'l-' || p_key;
  if found then return jsonb_build_object('release', v_old.id, 'replayed', true); end if;
  if exists (select 1 from public.wallet_entries z where z.tenant_id = p_tenant and z.hold_id = h.id) then
    raise exception 'hold already closed' using errcode = '23514';
  end if;
  v_id := app.wallet_entry(p_tenant, p_unit, h.instrument_id, 'release', h.amount, p_hold => h.id, p_ref_type => h.ref_type, p_ref => h.ref_id,
                           p_reason => btrim(p_reason), p_key => 'l-' || p_key);
  perform app.audit(p_tenant, 'wallet_release', 'wallet_instruments', h.instrument_id::text, null, jsonb_build_object('amount', h.amount), 'reserva liberada');
  return jsonb_build_object('release', v_id, 'replayed', false);
end $$;

-- consumo direto de unidades de pacote (com ou sem reserva); dinheiro só se consome quitando um recebível
create function public.wallet_consume(p_tenant uuid, p_unit uuid, p_instrument uuid, p_amount bigint, p_hold uuid, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare i public.wallet_instruments; s record; h public.wallet_entries; v_old public.wallet_entries; v_id uuid; v_amount bigint := p_amount;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or (p_hold is null and (p_amount is null or p_amount < 1)) then
    raise exception 'invalid consumption' using errcode = '22023';
  end if;
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'c-' || p_key;
  if found then
    if v_old.kind <> 'consume' or v_old.instrument_id <> p_instrument or v_old.hold_id is distinct from p_hold
       or (p_amount is not null and v_old.amount <> p_amount) then
      raise exception 'idempotency key reused for another consumption' using errcode = '22023';
    end if;
    return jsonb_build_object('consumption', v_old.id, 'replayed', true);
  end if;
  select * into i from public.wallet_instruments w where w.tenant_id = p_tenant and w.unit_id = p_unit and w.id = p_instrument for update;
  if not found then raise exception 'unknown wallet instrument' using errcode = '22023'; end if;
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'c-' || p_key;
  if found then return jsonb_build_object('consumption', v_old.id, 'replayed', true); end if;
  if i.kind <> 'package' then raise exception 'money is consumed by paying a receivable' using errcode = '23514'; end if;
  if p_hold is not null then
    -- reserva feita antes da validade é honrada; o saldo reservado já está separado
    select * into h from public.wallet_entries e where e.tenant_id = p_tenant and e.id = p_hold and e.kind = 'hold' and e.instrument_id = i.id;
    if not found then raise exception 'unknown hold' using errcode = '22023'; end if;
    if p_amount is not null and p_amount <> h.amount then raise exception 'a hold is consumed whole' using errcode = '23514'; end if;
    if exists (select 1 from public.wallet_entries z where z.tenant_id = p_tenant and z.hold_id = h.id) then
      raise exception 'hold already closed' using errcode = '23514';
    end if;
    v_amount := h.amount;
  else
    if not app.wallet_usable(i, app.tenant_today(p_tenant)) then raise exception 'wallet instrument is not usable' using errcode = '23514'; end if;
    select * into s from app.wallet_state(p_tenant, i.id);
    if v_amount > s.balance - s.held then raise exception 'insufficient wallet balance' using errcode = '23514'; end if;
  end if;
  v_id := app.wallet_entry(p_tenant, p_unit, i.id, 'consume', v_amount, p_hold => p_hold, p_ref_type => h.ref_type, p_ref => h.ref_id, p_key => 'c-' || p_key);
  perform app.audit(p_tenant, 'wallet_consume', 'wallet_instruments', i.id::text, null, jsonb_build_object('amount', v_amount), 'unidades consumidas');
  return jsonb_build_object('consumption', v_id, 'amount', v_amount, 'replayed', false);
end $$;

-- estorno de consumo de unidades (a baixa de recebível tem estorno próprio)
create function public.wallet_reverse(p_tenant uuid, p_unit uuid, p_entry uuid, p_reason text, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare o public.wallet_entries; v_old public.wallet_entries; v_id uuid;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  if p_reason is null or length(btrim(p_reason)) not between 3 and 200 or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    raise exception 'invalid reversal' using errcode = '22023';
  end if;
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'v-' || p_key;
  if found then
    if v_old.kind <> 'reverse' or v_old.reverses_id <> p_entry then raise exception 'idempotency key reused for another reversal' using errcode = '22023'; end if;
    return jsonb_build_object('reversal', v_old.id, 'replayed', true);
  end if;
  select * into o from public.wallet_entries e where e.tenant_id = p_tenant and e.unit_id = p_unit and e.id = p_entry and e.kind = 'consume';
  if not found then raise exception 'unknown consumption' using errcode = '22023'; end if;
  perform 1 from public.wallet_instruments w where w.tenant_id = p_tenant and w.id = o.instrument_id for update;
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'v-' || p_key;
  if found then return jsonb_build_object('reversal', v_old.id, 'replayed', true); end if;
  if o.ref_type = 'receivable' or exists (select 1 from public.receivable_payments p where p.tenant_id = p_tenant and p.wallet_entry_id = o.id) then
    raise exception 'a payment made with the wallet is reversed through its receivable' using errcode = '23514';
  end if;
  if exists (select 1 from public.wallet_entries z where z.tenant_id = p_tenant and z.reverses_id = o.id) then
    raise exception 'consumption already reversed' using errcode = '23514';
  end if;
  v_id := app.wallet_entry(p_tenant, p_unit, o.instrument_id, 'reverse', o.amount, p_reverses => o.id, p_reason => btrim(p_reason), p_key => 'v-' || p_key);
  perform app.audit(p_tenant, 'wallet_reverse', 'wallet_instruments', o.instrument_id::text, null, jsonb_build_object('amount', o.amount), 'consumo estornado');
  return jsonb_build_object('reversal', v_id, 'replayed', false);
end $$;

-- ───────────────────────── quitar um recebível com o saldo da carteira ─────────────────────────
-- Teto de um vale restrito: soma das linhas do orçamento do tipo permitido, menos o que outros vales do mesmo tipo já abateram.
create function app.wallet_voucher_cap(p_tenant uuid, p_unit uuid, p_receivable public.receivables, p_restricted_to text) returns bigint
language plpgsql stable security definer set search_path = '' as
$$
declare v_quote uuid; v_lines bigint; v_used bigint;
begin
  if p_receivable.source_type = 'quote' then v_quote := p_receivable.source_id;
  elsif p_receivable.source_type = 'work_order' then
    select w.quote_id into v_quote from public.work_orders w where w.tenant_id = p_tenant and w.unit_id = p_unit and w.id = p_receivable.source_id;
  end if;
  if v_quote is null then return 0; end if;
  select coalesce(sum(round(l.quantity * l.unit_price_cents)), 0)::bigint into v_lines
    from public.quote_lines l join public.catalog_items ci on ci.tenant_id = l.tenant_id and ci.id = l.catalog_item_id
   where l.tenant_id = p_tenant and l.quote_id = v_quote and ci.kind = p_restricted_to;
  select coalesce(sum(case when e.kind = 'consume' then e.amount else -e.amount end), 0)::bigint into v_used
    from public.wallet_entries e
    join public.wallet_instruments w on w.tenant_id = e.tenant_id and w.id = e.instrument_id and w.kind = 'voucher' and w.restricted_to = p_restricted_to
    join public.receivables r on r.tenant_id = e.tenant_id and r.id = e.ref_id
   where e.tenant_id = p_tenant and e.ref_type = 'receivable' and e.kind in ('consume', 'reverse')
     and ((r.source_type = 'quote' and r.source_id = v_quote)
          or (r.source_type = 'work_order' and r.source_id in (select x.id from public.work_orders x where x.tenant_id = p_tenant and x.quote_id = v_quote)));
  return greatest(v_lines - v_used, 0);
end $$;
revoke all on function app.wallet_voucher_cap(uuid, uuid, public.receivables, text) from public, anon, authenticated;

create function public.apply_wallet_to_receivable(p_tenant uuid, p_unit uuid, p_instrument uuid, p_receivable uuid, p_amount bigint, p_key text)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  i public.wallet_instruments; r public.receivables; s record; v_old public.receivable_payments; v_entry uuid; v_pay uuid := gen_random_uuid();
  v_today date := app.tenant_today(p_tenant); v_paid bigint; v_status text; v_cap bigint;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_amount is null or p_amount < 1 or p_amount > 1000000000000 or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    raise exception 'invalid application' using errcode = '22023';
  end if;
  select * into v_old from public.receivable_payments p where p.tenant_id = p_tenant and p.idempotency_key = p_key;
  if found then
    if v_old.unit_id <> p_unit or v_old.receivable_id <> p_receivable or v_old.kind <> 'payment' or v_old.amount_cents <> p_amount or v_old.origin <> 'wallet' then
      raise exception 'idempotency key reused for another payment' using errcode = '22023';
    end if;
    select * into r from public.receivables x where x.tenant_id = p_tenant and x.id = p_receivable;
    return jsonb_build_object('payment', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  -- ordem de trava fixa: instrumento, depois recebível
  select * into i from public.wallet_instruments w where w.tenant_id = p_tenant and w.unit_id = p_unit and w.id = p_instrument for update;
  if not found then raise exception 'unknown wallet instrument' using errcode = '22023'; end if;
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_receivable for update;
  if not found then raise exception 'unknown receivable' using errcode = '22023'; end if;
  select * into v_old from public.receivable_payments p where p.tenant_id = p_tenant and p.idempotency_key = p_key;
  if found then
    return jsonb_build_object('payment', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  if i.measure <> 'money' then raise exception 'a package is consumed in units, not money' using errcode = '23514'; end if;
  if not app.wallet_usable(i, v_today) then raise exception 'wallet instrument is not usable' using errcode = '23514'; end if;
  if r.status in ('cancelled', 'paid') then raise exception 'receivable is closed' using errcode = '23514'; end if;
  if r.kind <> 'charge' or r.currency <> i.currency then raise exception 'the wallet pays charges in the same currency' using errcode = '23514'; end if;
  if r.customer_id is null or not app.wallet_same_customer(p_tenant, r.customer_id, i.customer_id) then
    raise exception 'the receivable belongs to another customer' using errcode = '23514';
  end if;
  if i.kind = 'deposit' and (r.source_type is distinct from i.source_type or r.source_id is distinct from i.source_id) then
    raise exception 'a deposit pays only the operation it was received for' using errcode = '23514';
  end if;
  if p_amount > r.total_cents - r.paid_cents then raise exception 'amount exceeds the balance' using errcode = '23514'; end if;
  if i.kind = 'voucher' then
    v_cap := app.wallet_voucher_cap(p_tenant, p_unit, r, i.restricted_to);
    if p_amount > v_cap then raise exception 'the voucher does not cover this amount' using errcode = '23514'; end if;
  end if;
  select * into s from app.wallet_state(p_tenant, i.id);
  if p_amount > s.balance - s.held then raise exception 'insufficient wallet balance' using errcode = '23514'; end if;
  v_entry := app.wallet_entry(p_tenant, p_unit, i.id, 'consume', p_amount, p_ref_type => 'receivable', p_ref => r.id, p_key => 'c-' || p_key);
  insert into public.receivable_payments (tenant_id, unit_id, id, receivable_id, kind, amount_cents, method, received_on, idempotency_key,
                                          ledger_entry_id, origin, wallet_entry_id, note, created_by)
  values (p_tenant, p_unit, v_pay, r.id, 'payment', p_amount, 'wallet', v_today, p_key, null, 'wallet', v_entry, null, app.uid());
  v_paid := r.paid_cents + p_amount;
  v_status := case when v_paid = r.total_cents then 'paid' else 'partial' end;
  update public.receivables set paid_cents = v_paid, status = v_status where tenant_id = p_tenant and id = r.id;
  perform app.receivable_event(p_tenant, p_unit, r.id, 'paid', p_amount, null, null, v_pay, 'saldo da carteira');
  perform app.audit(p_tenant, 'wallet_applied', 'receivables', r.id::text, null, jsonb_build_object('instrument', i.id, 'amount', p_amount), 'recebível quitado com a carteira');
  return jsonb_build_object('payment', v_pay, 'status', v_status, 'paid_cents', v_paid, 'replayed', false);
end $$;

create function public.reverse_wallet_application(p_tenant uuid, p_unit uuid, p_payment uuid, p_reason text, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  p public.receivable_payments; r public.receivables; v_old public.receivable_payments; o public.wallet_entries; v_entry uuid;
  v_id uuid := gen_random_uuid(); v_paid bigint; v_status text;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  if p_reason is null or length(btrim(p_reason)) not between 3 and 200 or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    raise exception 'invalid reversal' using errcode = '22023';
  end if;
  select * into v_old from public.receivable_payments x where x.tenant_id = p_tenant and x.idempotency_key = p_key;
  if found then
    if v_old.kind <> 'reversal' or v_old.reverses_id <> p_payment or v_old.unit_id <> p_unit or v_old.origin <> 'wallet' then
      raise exception 'idempotency key reused for another reversal' using errcode = '22023';
    end if;
    select * into r from public.receivables x where x.tenant_id = p_tenant and x.id = v_old.receivable_id;
    return jsonb_build_object('reversal', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  select * into p from public.receivable_payments x
   where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_payment and x.kind = 'payment' and x.origin = 'wallet';
  if not found then raise exception 'unknown wallet payment' using errcode = '22023'; end if;
  select * into o from public.wallet_entries e where e.tenant_id = p_tenant and e.id = p.wallet_entry_id;
  perform 1 from public.wallet_instruments w where w.tenant_id = p_tenant and w.id = o.instrument_id for update;
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p.receivable_id for update;
  select * into v_old from public.receivable_payments x where x.tenant_id = p_tenant and x.idempotency_key = p_key;
  if found then
    return jsonb_build_object('reversal', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  if exists (select 1 from public.receivable_payments x where x.tenant_id = p_tenant and x.reverses_id = p.id) then
    raise exception 'payment already reversed' using errcode = '23514';
  end if;
  v_entry := app.wallet_entry(p_tenant, p_unit, o.instrument_id, 'reverse', o.amount, p_reverses => o.id, p_ref_type => 'receivable', p_ref => r.id,
                              p_reason => btrim(p_reason), p_key => 'v-' || p_key);
  insert into public.receivable_payments (tenant_id, unit_id, id, receivable_id, kind, amount_cents, method, received_on, idempotency_key,
                                          ledger_entry_id, origin, wallet_entry_id, reverses_id, note, created_by)
  values (p_tenant, p_unit, v_id, r.id, 'reversal', p.amount_cents, 'wallet', app.tenant_today(p_tenant), p_key, null, 'wallet', v_entry, p.id,
          btrim(p_reason), app.uid());
  v_paid := r.paid_cents - p.amount_cents;
  v_status := case when r.status = 'cancelled' then 'cancelled' when v_paid = 0 then 'open' else 'partial' end;
  update public.receivables set paid_cents = v_paid, status = v_status where tenant_id = p_tenant and id = r.id;
  perform app.receivable_event(p_tenant, p_unit, r.id, 'payment_reversed', p.amount_cents, null, null, v_id, btrim(p_reason));
  perform app.audit(p_tenant, 'wallet_application_reversed', 'receivables', r.id::text, null, null, 'baixa pela carteira estornada');
  return jsonb_build_object('reversal', v_id, 'status', v_status, 'paid_cents', v_paid, 'replayed', false);
end $$;

-- ───────────────────────── cancelar e vencer ─────────────────────────
create function public.cancel_wallet_instrument(p_tenant uuid, p_unit uuid, p_instrument uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare i public.wallet_instruments; s record;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  if p_reason is null or length(btrim(p_reason)) not between 3 and 200 then raise exception 'invalid reason' using errcode = '22023'; end if;
  select * into i from public.wallet_instruments w where w.tenant_id = p_tenant and w.unit_id = p_unit and w.id = p_instrument for update;
  if not found then raise exception 'unknown wallet instrument' using errcode = '22023'; end if;
  if i.status = 'cancelled' then raise exception 'already cancelled' using errcode = '23514'; end if;
  if i.origin = 'purchase' and i.status = 'active' then
    raise exception 'a paid purchase is undone by reversing its payment' using errcode = '23514';
  end if;
  select * into s from app.wallet_state(p_tenant, i.id);
  if i.status = 'active' and (s.balance <> i.initial_amount or s.held <> 0) then
    raise exception 'an instrument already used cannot be cancelled' using errcode = '23514';
  end if;
  if i.status = 'active' then
    perform app.wallet_entry(p_tenant, p_unit, i.id, 'revoke', i.initial_amount, p_reason => btrim(p_reason), p_key => 'r-' || i.id::text);
  end if;
  update public.wallet_instruments set status = 'cancelled', cancelled_at = clock_timestamp(), cancel_reason = btrim(p_reason)
   where tenant_id = p_tenant and id = i.id;
  perform app.audit(p_tenant, 'wallet_instrument_cancelled', 'wallet_instruments', i.id::text, null, null, btrim(p_reason));
end $$;

-- zera o saldo livre dos instrumentos vencidos (a reserva já feita continua honrada); idempotente por instrumento e dia
create function public.expire_wallet_instruments(p_tenant uuid, p_unit uuid) returns int
language plpgsql security definer set search_path = '' as
$$
declare i public.wallet_instruments; s record; v_today date := app.tenant_today(p_tenant); v_n int := 0;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  for i in select * from public.wallet_instruments w
            where w.tenant_id = p_tenant and w.unit_id = p_unit and w.status = 'active' and w.valid_until < v_today
            order by w.valid_until, w.id limit 500 loop
    perform 1 from public.wallet_instruments w where w.tenant_id = p_tenant and w.id = i.id for update;
    select * into s from app.wallet_state(p_tenant, i.id);
    if s.balance - s.held > 0 then
      perform app.wallet_entry(p_tenant, p_unit, i.id, 'expire', s.balance - s.held, p_reason => 'validade vencida',
                               p_key => 'x-' || i.id::text || '-' || (select count(*) from public.wallet_entries e where e.tenant_id = p_tenant and e.instrument_id = i.id and e.kind = 'expire')::text);
      perform app.audit(p_tenant, 'wallet_expired', 'wallet_instruments', i.id::text, null, jsonb_build_object('amount', s.balance - s.held), 'saldo vencido');
      v_n := v_n + 1;
    end if;
  end loop;
  return v_n;
end $$;

-- ───────────────────────── agenda: a conclusão consome e o cancelamento libera ─────────────────────────
-- Cancelamento, expiração e ausência liberam a reserva (a política de cobrança por ausência é decisão comercial pendente).
create function app.wallet_on_booking_status() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare h public.wallet_entries;
begin
  for h in select e.* from public.wallet_entries e
            where e.tenant_id = new.tenant_id and e.kind = 'hold' and e.ref_type = 'booking' and e.ref_id = new.id
              and not exists (select 1 from public.wallet_entries z where z.tenant_id = e.tenant_id and z.hold_id = e.id)
            order by e.created_at, e.id loop
    perform 1 from public.wallet_instruments w where w.tenant_id = h.tenant_id and w.id = h.instrument_id for update;
    if exists (select 1 from public.wallet_entries z where z.tenant_id = h.tenant_id and z.hold_id = h.id) then continue; end if;
    if new.status = 'completed' then
      perform app.wallet_entry(h.tenant_id, h.unit_id, h.instrument_id, 'consume', h.amount, p_hold => h.id, p_ref_type => 'booking', p_ref => new.id,
                               p_key => 'auto-c-' || h.id::text);
    else
      perform app.wallet_entry(h.tenant_id, h.unit_id, h.instrument_id, 'release', h.amount, p_hold => h.id, p_ref_type => 'booking', p_ref => new.id,
                               p_reason => 'agendamento ' || new.status, p_key => 'auto-l-' || h.id::text);
    end if;
  end loop;
  return null;
end $$;
create trigger z_wallet after update of status on public.bookings
  for each row when (new.status in ('completed', 'cancelled', 'expired', 'no_show') and old.status is distinct from new.status)
  execute function app.wallet_on_booking_status();

-- ───────────────────────── leitura ─────────────────────────
create function public.customer_wallet(p_tenant uuid, p_unit uuid, p_customer uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_today date; v_group uuid[];
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  select coalesce(array_agg(c.id), '{}') into v_group from public.customers c
   where c.tenant_id = p_tenant and (c.id = p_customer or c.merged_into = p_customer);
  if not (p_customer = any (v_group)) then raise exception 'customer not found' using errcode = '22023'; end if;
  v_today := app.tenant_today(p_tenant);
  return jsonb_build_object(
    'today', v_today,
    'instruments', coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc, x.id) from (
        select w.id, w.kind, w.measure, w.title, w.origin, w.status, w.initial_amount, w.currency, w.valid_until, w.restricted_to,
               w.catalog_item_id, (select ci.name from public.catalog_items ci where ci.tenant_id = w.tenant_id and ci.id = w.catalog_item_id) as service_name,
               w.source_type, w.source_id, w.receivable_id, w.created_at, s.balance, s.held, s.balance - s.held as available,
               case when w.status <> 'active' then w.status
                    when w.valid_until < v_today then 'expired'
                    when s.balance = 0 then 'exhausted'
                    else 'active' end as situation
          from public.wallet_instruments w
          cross join lateral app.wallet_state(w.tenant_id, w.id) s
         where w.tenant_id = p_tenant and w.unit_id = p_unit and w.customer_id = any (v_group)
         order by w.created_at desc, w.id limit 100) x), '[]'::jsonb),
    'entries', coalesce((select jsonb_agg(to_jsonb(y) order by y.created_at desc, y.id) from (
        select e.id, e.instrument_id, e.kind, e.amount, e.ref_type, e.ref_id, e.reason, e.created_at
          from public.wallet_entries e join public.wallet_instruments w on w.tenant_id = e.tenant_id and w.id = e.instrument_id
         where e.tenant_id = p_tenant and e.unit_id = p_unit and w.customer_id = any (v_group)
         order by e.created_at desc, e.id limit 100) y), '[]'::jsonb),
    'totals', (select jsonb_build_object(
        'money_available_cents', coalesce(sum(s.balance - s.held) filter (where w.measure = 'money'), 0),
        'units_available', coalesce(sum(s.balance - s.held) filter (where w.measure = 'units'), 0))
      from public.wallet_instruments w cross join lateral app.wallet_state(w.tenant_id, w.id) s
     where w.tenant_id = p_tenant and w.unit_id = p_unit and w.customer_id = any (v_group)
       and w.status = 'active' and (w.valid_until is null or w.valid_until >= v_today)));
end $$;

-- Sinais para a equipe (vencimento próximo, saldo baixo, saldo parado). Só lê; automações e avisos ao cliente vêm depois.
create function public.wallet_alerts(p_tenant uuid, p_unit uuid, p_days int default 30) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_today date;
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  if p_days is null or p_days not between 1 and 365 then raise exception 'invalid period' using errcode = '22023'; end if;
  v_today := app.tenant_today(p_tenant);
  return (with base as (
      select w.id, w.customer_id, w.kind, w.measure, w.title, w.initial_amount, w.valid_until, s.balance - s.held as available,
             (select max(e.created_at) from public.wallet_entries e where e.tenant_id = w.tenant_id and e.instrument_id = w.id) as last_movement
        from public.wallet_instruments w cross join lateral app.wallet_state(w.tenant_id, w.id) s
       where w.tenant_id = p_tenant and w.unit_id = p_unit and w.status = 'active' and (w.valid_until is null or w.valid_until >= v_today))
    select jsonb_build_object(
      'expiring', coalesce((select jsonb_agg(to_jsonb(b) order by b.valid_until, b.id) from (
          select id, customer_id, kind, title, available, valid_until from base
           where available > 0 and valid_until is not null and valid_until <= v_today + p_days order by valid_until, id limit 100) b), '[]'::jsonb),
      'low_balance', coalesce((select jsonb_agg(to_jsonb(b) order by b.available, b.id) from (
          select id, customer_id, kind, title, available, initial_amount from base
           where available > 0 and available * 5 <= initial_amount order by available, id limit 100) b), '[]'::jsonb),
      'idle', coalesce((select jsonb_agg(to_jsonb(b) order by b.last_movement, b.id) from (
          select id, customer_id, kind, title, available, last_movement from base
           where available > 0 and last_movement < clock_timestamp() - interval '90 days' order by last_movement, id limit 100) b), '[]'::jsonb)));
end $$;

-- Conferência: o livro fecha com os instrumentos e com as baixas de recebível.
create function public.wallet_integrity(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_bad jsonb; v_pay jsonb;
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  select coalesce(jsonb_agg(x.id), '[]'::jsonb) into v_bad from (
    select w.id from public.wallet_instruments w cross join lateral app.wallet_state(w.tenant_id, w.id) s
     where w.tenant_id = p_tenant and w.unit_id = p_unit
       and (s.balance < 0 or s.held < 0 or s.held > s.balance
            or (w.status = 'active' and not exists (select 1 from public.wallet_entries e where e.tenant_id = w.tenant_id and e.instrument_id = w.id and e.kind = 'grant'))
            or (w.status = 'pending' and exists (select 1 from public.wallet_entries e where e.tenant_id = w.tenant_id and e.instrument_id = w.id))
            or (w.status = 'cancelled' and s.balance <> 0))) x;
  select coalesce(jsonb_agg(x.id), '[]'::jsonb) into v_pay from (
    select p.id from public.receivable_payments p
      left join public.wallet_entries e on e.tenant_id = p.tenant_id and e.id = p.wallet_entry_id
     where p.tenant_id = p_tenant and p.unit_id = p_unit and p.origin = 'wallet'
       and (e.id is null or e.amount <> p.amount_cents or e.unit_id <> p.unit_id
            or e.kind <> case when p.kind = 'payment' then 'consume' else 'reverse' end)) x;
  return jsonb_build_object('checked', (select count(*) from public.wallet_instruments w where w.tenant_id = p_tenant and w.unit_id = p_unit),
                            'inconsistent', v_bad, 'payments_inconsistent', v_pay);
end $$;

revoke all on function public.create_wallet_instrument(uuid, uuid, uuid, text, text, bigint, text, text, uuid, date, text, uuid, text, uuid, text),
  public.wallet_hold(uuid, uuid, uuid, bigint, text, uuid, text),
  public.wallet_release(uuid, uuid, uuid, text, text),
  public.wallet_consume(uuid, uuid, uuid, bigint, uuid, text),
  public.wallet_reverse(uuid, uuid, uuid, text, text),
  public.apply_wallet_to_receivable(uuid, uuid, uuid, uuid, bigint, text),
  public.reverse_wallet_application(uuid, uuid, uuid, text, text),
  public.cancel_wallet_instrument(uuid, uuid, uuid, text),
  public.expire_wallet_instruments(uuid, uuid),
  public.customer_wallet(uuid, uuid, uuid),
  public.wallet_alerts(uuid, uuid, int),
  public.wallet_integrity(uuid, uuid) from public, anon, authenticated;
grant execute on function public.create_wallet_instrument(uuid, uuid, uuid, text, text, bigint, text, text, uuid, date, text, uuid, text, uuid, text),
  public.wallet_hold(uuid, uuid, uuid, bigint, text, uuid, text),
  public.wallet_release(uuid, uuid, uuid, text, text),
  public.wallet_consume(uuid, uuid, uuid, bigint, uuid, text),
  public.wallet_reverse(uuid, uuid, uuid, text, text),
  public.apply_wallet_to_receivable(uuid, uuid, uuid, uuid, bigint, text),
  public.reverse_wallet_application(uuid, uuid, uuid, text, text),
  public.cancel_wallet_instrument(uuid, uuid, uuid, text),
  public.expire_wallet_instruments(uuid, uuid),
  public.customer_wallet(uuid, uuid, uuid),
  public.wallet_alerts(uuid, uuid, int),
  public.wallet_integrity(uuid, uuid) to authenticated;
revoke all on function app.guard_wallet_entry(), app.guard_wallet_instrument(), app.guard_wallet_append_only(),
  app.wallet_on_receivable_change(), app.wallet_on_booking_status() from public, anon, authenticated;

-- ───────────────────────── relatórios existentes: baixa pela carteira não é caixa ─────────────────────────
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
    from public.receivable_payments p where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to and p.origin <> 'wallet';
  select coalesce(sum(p.amount_cents) filter (where p.kind = 'payment'), 0), coalesce(sum(p.amount_cents) filter (where p.kind = 'reversal'), 0)
    into v_paid, v_paid_rev
    from public.payable_payments p where p.tenant_id = p_tenant and p.unit_id = p_unit and p.paid_on between v_from and v_to;
  return jsonb_build_object(
    'period', jsonb_build_object('from', v_from, 'to', v_to), 'today', v_today,
    'received_cents', v_received, 'reversed_cents', v_reversed,
    'paid_cents', v_paid, 'paid_reversed_cents', v_paid_rev,
    'net_cents', v_received - v_reversed - v_paid + v_paid_rev,
    'wallet_applied_cents', (select coalesce(sum(case when p.kind = 'payment' then p.amount_cents else -p.amount_cents end), 0)
                               from public.receivable_payments p where p.tenant_id = p_tenant and p.unit_id = p_unit
                                and p.origin = 'wallet' and p.received_on between v_from and v_to),
    'fees_cents', (select coalesce(sum(a.fee_cents), 0) from public.payment_attempts a
                    where a.tenant_id = p_tenant and a.unit_id = p_unit and a.status in ('confirmed', 'settled')
                      and (a.confirmed_at at time zone v_tz)::date between v_from and v_to),
    'by_day', coalesce((select jsonb_agg(to_jsonb(d) order by d.day) from (
        select p.received_on as day,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'payment'), 0) as received_cents,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'reversal'), 0) as reversed_cents
          from public.receivable_payments p
         where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to and p.origin <> 'wallet'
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
         where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to and p.origin <> 'wallet'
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
grant execute on function public.cash_report(uuid, uuid, date, date) to authenticated;

create or replace function public.customer_finance(p_tenant uuid, p_unit uuid, p_customer uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_today date; v_group uuid[];
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  select coalesce(array_agg(c.id), '{}') into v_group from public.customers c
    where c.tenant_id = p_tenant and (c.id = p_customer or c.merged_into = p_customer);
  if not (p_customer = any (v_group)) then raise exception 'customer not found' using errcode = '22023'; end if;
  v_today := app.tenant_today(p_tenant);
  return jsonb_build_object(
    'today', v_today,
    'summary', (select jsonb_build_object(
        'to_receive_cents', coalesce(sum(r.total_cents - r.paid_cents) filter (where r.status in ('open', 'partial')), 0),
        'overdue_cents', coalesce(sum(r.total_cents - r.paid_cents) filter (where r.status in ('open', 'partial') and r.due_on < v_today), 0),
        'paid_cents', coalesce(sum(r.paid_cents) filter (where r.status <> 'cancelled'), 0),
        'last_payment_on', (select max(p.received_on) from public.receivable_payments p
                              join public.receivables q on q.tenant_id = p.tenant_id and q.id = p.receivable_id
                             where p.tenant_id = p_tenant and p.unit_id = p_unit and p.kind = 'payment' and p.origin <> 'wallet' and q.customer_id = any (v_group)))
      from public.receivables r where r.tenant_id = p_tenant and r.unit_id = p_unit and r.customer_id = any (v_group)),
    'items', coalesce((select jsonb_agg(to_jsonb(x) order by x.due_on desc, x.installment_no) from (
        select r.id, r.title, r.installment_no, r.installments, r.total_cents, r.paid_cents, r.due_on, r.status,
               (r.status in ('open', 'partial') and r.due_on < v_today) as overdue
          from public.receivables r
         where r.tenant_id = p_tenant and r.unit_id = p_unit and r.customer_id = any (v_group)
         order by r.due_on desc, r.installment_no limit 50) x), '[]'::jsonb),
    'attempts', coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from (
        select a.id, a.receivable_id, a.method, a.status, a.amount_cents, a.refunded_cents, a.created_at
          from public.payment_attempts a join public.receivables r on r.tenant_id = a.tenant_id and r.id = a.receivable_id
         where a.tenant_id = p_tenant and a.unit_id = p_unit and r.customer_id = any (v_group)
         order by a.created_at desc limit 20) x), '[]'::jsonb),
    'documents', coalesce((select jsonb_agg(to_jsonb(x) order by x.created_at desc) from (
        select d.id, d.receivable_id, d.kind, d.status, d.number, d.series, d.created_at
          from public.fiscal_documents d join public.receivables r on r.tenant_id = d.tenant_id and r.id = d.receivable_id
         where d.tenant_id = p_tenant and d.unit_id = p_unit and r.customer_id = any (v_group)
         order by d.created_at desc limit 20) x), '[]'::jsonb));
end $$;

-- Cópia da empresa: a carteira (instrumentos e livro) entra na exportação.
create or replace function app.export_sections() returns table (section text, kind text, omit text[])
language sql immutable set search_path = '' as
$$
  select * from (values
    ('activity_preset_items', 'row', '{}'),
    ('activity_preset_recipes', 'row', '{}'),
    ('agenda_absences', 'uuid', '{}'),
    ('agenda_hours', 'uuid', '{}'),
    ('applied_activity_presets', 'row', '{}'),
    ('attachments', 'uuid', '{storage_key}'),
    ('audit_events', 'bigint', '{}'::text[]),
    ('automation_notifications', 'uuid', '{}'),
    ('automation_rules', 'uuid', '{}'),
    ('automation_runs', 'uuid', '{}'),
    ('automation_tasks', 'uuid', '{}'),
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
    ('field_definitions', 'uuid', '{}'),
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
    ('wallet_entries', 'uuid', '{idempotency_key}'),
    ('wallet_instruments', 'uuid', '{idempotency_key}'),
    ('work_order_materials', 'uuid', '{}'),
    ('work_order_recipe_snapshots', 'row', '{}'),
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;
