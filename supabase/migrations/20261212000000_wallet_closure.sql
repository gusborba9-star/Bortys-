-- Fechamento da carteira (etapa técnica sobre a carteira já na main; NÃO aplicada no banco hospedado).
-- 1) Concorrência: ordem de travas única (recebível → instrumentos por id → baixa) nas operações que juntam carteira e recebível,
--    mais repetição segura (até 4 tentativas, espera crescente com variação) quando o banco escolhe uma delas como vítima de impasse (40P01).
--    Causa do impasse que existia: o estorno da baixa da compra travava recebível → baixa → (gatilho) instrumento, e o reembolso travava
--    instrumento → baixa: ordens opostas.
-- 2) Compensação entre unidades: cada consumo grava o valor que ele representa (settle_cents), sem tocar em caixa nem receita;
--    wallet_settlement mostra, por unidade e período, o que cada unidade tem a receber/pagar e o saldo ainda não consumido.
-- 3) Serviço no agendamento: histórico append-only de serviços (1..N por agendamento); reservar pacote exige serviço compatível.


-- risco: move quatro funções da carteira para o esquema interno e recria os nomes públicos como envoltórios com repetição de impasse; a volta é devolver as funções internas ao esquema público e remover os envoltórios, sem perda de dados.
-- ───────────────────────── 1. ordem de travas ─────────────────────────
-- Ordem canônica: o recebível; depois os instrumentos ligados (o da operação e o da compra desse recebível) em ordem de id.
create function app.wallet_lock_set(p_tenant uuid, p_receivable uuid, p_instrument uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if p_receivable is not null then
    perform 1 from public.receivables r where r.tenant_id = p_tenant and r.id = p_receivable for update;
  end if;
  perform 1 from public.wallet_instruments w
   where w.tenant_id = p_tenant and (w.id = p_instrument or (p_receivable is not null and w.receivable_id = p_receivable))
   order by w.id for update;
end $$;
revoke all on function app.wallet_lock_set(uuid, uuid, uuid) from public, anon, authenticated;

alter function public.refund_wallet_instrument(uuid, uuid, uuid, bigint, bigint, uuid, text, text) set schema app;

alter function app.refund_wallet_instrument(uuid, uuid, uuid, bigint, bigint, uuid, text, text) rename to refund_wallet_instrument_once;

alter function public.reverse_wallet_refund(uuid, uuid, uuid, text, text) set schema app;

alter function app.reverse_wallet_refund(uuid, uuid, uuid, text, text) rename to reverse_wallet_refund_once;

alter function public.apply_wallet_to_receivable(uuid, uuid, uuid, uuid, bigint, text) set schema app;

alter function app.apply_wallet_to_receivable(uuid, uuid, uuid, uuid, bigint, text) rename to apply_wallet_to_receivable_once;

alter function public.reverse_wallet_application(uuid, uuid, uuid, text, text) set schema app;

alter function app.reverse_wallet_application(uuid, uuid, uuid, text, text) rename to reverse_wallet_application_once;

create or replace function app.refund_wallet_instrument_once(p_tenant uuid, p_unit uuid, p_instrument uuid, p_amount bigint, p_cents bigint, p_payment uuid,
                                                p_reason text, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare i public.wallet_instruments; v_old public.wallet_entries; pay public.receivable_payments; s record; v_ledger uuid := gen_random_uuid(); v_entry uuid; v_cap bigint;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  if p_amount is null or p_amount < 1 or p_cents is null or p_cents < 1 or p_payment is null or p_reason is null
     or length(btrim(p_reason)) not between 3 and 200 or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    raise exception 'invalid refund' using errcode = '22023';
  end if;
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'f-' || p_key;
  if found then
    if v_old.kind <> 'refund' or v_old.instrument_id <> p_instrument or v_old.amount <> p_amount or v_old.payment_id <> p_payment then
      raise exception 'idempotency key reused for another refund' using errcode = '22023';
    end if;
    return jsonb_build_object('refund', v_old.id, 'replayed', true);
  end if;
  perform app.wallet_lock_set(p_tenant, (select w.receivable_id from public.wallet_instruments w where w.tenant_id = p_tenant and w.id = p_instrument), p_instrument);
  i := app.wallet_open(p_tenant, p_unit, p_instrument);
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'f-' || p_key;
  if found then return jsonb_build_object('refund', v_old.id, 'replayed', true); end if;
  if i.origin <> 'purchase' or i.status <> 'active' or i.receivable_id is null then
    raise exception 'only the balance of a paid purchase is refunded' using errcode = '23514';
  end if;
  select * into pay from public.receivable_payments x
   where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_payment and x.receivable_id = i.receivable_id and x.kind = 'payment' and x.origin <> 'wallet' for update;
  if not found or exists (select 1 from public.receivable_payments z where z.tenant_id = p_tenant and z.reverses_id = pay.id) then
    raise exception 'unknown payment for this purchase' using errcode = '22023';
  end if;
  select * into s from app.wallet_state(p_tenant, i.id);
  if p_amount > s.balance - s.held then raise exception 'refund exceeds the available balance' using errcode = '23514'; end if;
  -- dinheiro devolvido nunca passa do valor proporcional ao que sobra do instrumento
  v_cap := (pay.amount_cents * p_amount) / i.initial_amount;
  if i.measure = 'money' then
    if p_cents <> p_amount then raise exception 'a money refund returns the same amount' using errcode = '23514'; end if;
  elsif p_cents > greatest(v_cap, 1) then
    raise exception 'refund exceeds the paid value of the units' using errcode = '23514';
  end if;
  perform app.grant_write('ledger_entries', v_ledger, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, legal_entity_id, direction, amount_cents, currency, source_type, source_id)
  values (p_tenant, p_unit, v_ledger, i.legal_entity_id, 'out', p_cents, i.currency, 'wallet_refund', v_ledger::text);
  perform app.consume_grant('ledger_entries', v_ledger, 'insert');
  v_entry := app.wallet_entry(p_tenant, i.unit_id, i.id, 'refund', p_amount, p_ref_type => 'payment', p_ref => pay.id, p_reason => btrim(p_reason),
                              p_key => 'f-' || p_key, p_operated => p_unit, p_payout => v_ledger, p_payment => pay.id);
  perform app.audit(p_tenant, 'wallet_refund', 'wallet_instruments', i.id::text, null, jsonb_build_object('amount', p_amount, 'cents', p_cents), btrim(p_reason));
  return jsonb_build_object('refund', v_entry, 'ledger_entry', v_ledger, 'replayed', false);
end $$;

revoke all on function app.refund_wallet_instrument_once(uuid, uuid, uuid, bigint, bigint, uuid, text, text) from public, anon, authenticated;

create or replace function app.reverse_wallet_refund_once(p_tenant uuid, p_unit uuid, p_entry uuid, p_reason text, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare o public.wallet_entries; v_old public.wallet_entries; l public.ledger_entries; v_ledger uuid := gen_random_uuid(); v_id uuid;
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
  select * into o from public.wallet_entries e where e.tenant_id = p_tenant and e.id = p_entry and e.kind = 'refund' and e.operated_unit_id = p_unit;
  if not found then raise exception 'unknown refund' using errcode = '22023'; end if;
  perform app.wallet_lock_set(p_tenant, (select w.receivable_id from public.wallet_instruments w where w.tenant_id = p_tenant and w.id = o.instrument_id), o.instrument_id);
  perform app.wallet_open(p_tenant, p_unit, o.instrument_id);
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'v-' || p_key;
  if found then return jsonb_build_object('reversal', v_old.id, 'replayed', true); end if;
  if exists (select 1 from public.wallet_entries z where z.tenant_id = p_tenant and z.reverses_id = o.id) then
    raise exception 'refund already reversed' using errcode = '23514';
  end if;
  select * into l from public.ledger_entries x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = o.payout_ledger_id;
  perform app.grant_write('ledger_entries', v_ledger, 'insert');
  insert into public.ledger_entries (tenant_id, unit_id, id, legal_entity_id, direction, amount_cents, currency, source_type, source_id, reverses_id)
  values (p_tenant, p_unit, v_ledger, l.legal_entity_id, 'in', l.amount_cents, l.currency, 'wallet_refund_reversal', v_ledger::text, l.id);
  perform app.consume_grant('ledger_entries', v_ledger, 'insert');
  v_id := app.wallet_entry(p_tenant, o.unit_id, o.instrument_id, 'reverse', o.amount, p_reverses => o.id, p_reason => btrim(p_reason),
                           p_key => 'v-' || p_key, p_operated => p_unit, p_payout => v_ledger);
  perform app.audit(p_tenant, 'wallet_refund_reversed', 'wallet_instruments', o.instrument_id::text, null, jsonb_build_object('amount', o.amount), btrim(p_reason));
  return jsonb_build_object('reversal', v_id, 'ledger_entry', v_ledger, 'replayed', false);
end $$;

revoke all on function app.reverse_wallet_refund_once(uuid, uuid, uuid, text, text) from public, anon, authenticated;

create or replace function app.apply_wallet_to_receivable_once(p_tenant uuid, p_unit uuid, p_instrument uuid, p_receivable uuid, p_amount bigint, p_key text)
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
  -- ordem de trava fixa: recebível, depois os instrumentos ligados (por id)
  perform app.wallet_lock_set(p_tenant, p_receivable, p_instrument);
  i := app.wallet_open(p_tenant, p_unit, p_instrument);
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
  v_entry := app.wallet_entry(p_tenant, i.unit_id, i.id, 'consume', p_amount, p_ref_type => 'receivable', p_ref => r.id, p_key => 'c-' || p_key,
                              p_operated => p_unit);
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

revoke all on function app.apply_wallet_to_receivable_once(uuid, uuid, uuid, uuid, bigint, text) from public, anon, authenticated;

create or replace function app.reverse_wallet_application_once(p_tenant uuid, p_unit uuid, p_payment uuid, p_reason text, p_key text) returns jsonb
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
  perform app.wallet_lock_set(p_tenant, p.receivable_id, o.instrument_id);
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p.receivable_id for update;
  select * into v_old from public.receivable_payments x where x.tenant_id = p_tenant and x.idempotency_key = p_key;
  if found then
    return jsonb_build_object('reversal', v_old.id, 'status', r.status, 'paid_cents', r.paid_cents, 'replayed', true);
  end if;
  if exists (select 1 from public.receivable_payments x where x.tenant_id = p_tenant and x.reverses_id = p.id) then
    raise exception 'payment already reversed' using errcode = '23514';
  end if;
  v_entry := app.wallet_entry(p_tenant, o.unit_id, o.instrument_id, 'reverse', o.amount, p_reverses => o.id, p_ref_type => 'receivable', p_ref => r.id,
                              p_reason => btrim(p_reason), p_key => 'v-' || p_key, p_operated => p_unit);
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

revoke all on function app.reverse_wallet_application_once(uuid, uuid, uuid, text, text) from public, anon, authenticated;


-- Repetição segura: o impasse derruba só a tentativa (subtransação); a mesma chave de idempotência garante que repetir nunca duplica.

create function public.refund_wallet_instrument(p_tenant uuid, p_unit uuid, p_instrument uuid, p_amount bigint, p_cents bigint, p_payment uuid, p_reason text, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_try int := 0;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  loop
    v_try := v_try + 1;
    begin
      return app.refund_wallet_instrument_once(p_tenant, p_unit, p_instrument, p_amount, p_cents, p_payment, p_reason, p_key);
    exception when deadlock_detected then
      if v_try >= 4 then raise; end if;
      perform pg_sleep(0.05 * power(2, v_try - 1) + random() * 0.05);
    end;
  end loop;
end $$;
revoke all on function public.refund_wallet_instrument(uuid, uuid, uuid, bigint, bigint, uuid, text, text) from public, anon, authenticated;
grant execute on function public.refund_wallet_instrument(uuid, uuid, uuid, bigint, bigint, uuid, text, text) to authenticated;

create function public.reverse_wallet_refund(p_tenant uuid, p_unit uuid, p_entry uuid, p_reason text, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_try int := 0;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  loop
    v_try := v_try + 1;
    begin
      return app.reverse_wallet_refund_once(p_tenant, p_unit, p_entry, p_reason, p_key);
    exception when deadlock_detected then
      if v_try >= 4 then raise; end if;
      perform pg_sleep(0.05 * power(2, v_try - 1) + random() * 0.05);
    end;
  end loop;
end $$;
revoke all on function public.reverse_wallet_refund(uuid, uuid, uuid, text, text) from public, anon, authenticated;
grant execute on function public.reverse_wallet_refund(uuid, uuid, uuid, text, text) to authenticated;

create function public.apply_wallet_to_receivable(p_tenant uuid, p_unit uuid, p_instrument uuid, p_receivable uuid, p_amount bigint, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_try int := 0;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  loop
    v_try := v_try + 1;
    begin
      return app.apply_wallet_to_receivable_once(p_tenant, p_unit, p_instrument, p_receivable, p_amount, p_key);
    exception when deadlock_detected then
      if v_try >= 4 then raise; end if;
      perform pg_sleep(0.05 * power(2, v_try - 1) + random() * 0.05);
    end;
  end loop;
end $$;
revoke all on function public.apply_wallet_to_receivable(uuid, uuid, uuid, uuid, bigint, text) from public, anon, authenticated;
grant execute on function public.apply_wallet_to_receivable(uuid, uuid, uuid, uuid, bigint, text) to authenticated;

create function public.reverse_wallet_application(p_tenant uuid, p_unit uuid, p_payment uuid, p_reason text, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_try int := 0;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.reverse');
  loop
    v_try := v_try + 1;
    begin
      return app.reverse_wallet_application_once(p_tenant, p_unit, p_payment, p_reason, p_key);
    exception when deadlock_detected then
      if v_try >= 4 then raise; end if;
      perform pg_sleep(0.05 * power(2, v_try - 1) + random() * 0.05);
    end;
  end loop;
end $$;
revoke all on function public.reverse_wallet_application(uuid, uuid, uuid, text, text) from public, anon, authenticated;
grant execute on function public.reverse_wallet_application(uuid, uuid, uuid, text, text) to authenticated;


-- ───────────────────────── 2. compensação entre unidades ─────────────────────────
alter table public.wallet_entries add column settle_cents bigint
  check (settle_cents is null or settle_cents between 0 and 1000000000000);
comment on column public.wallet_entries.settle_cents is
  'Consumo e estorno de consumo: valor que a movimentação representa para a unidade que vendeu (gerencial; nunca caixa nem receita).';

-- Reembolso efetivo do instrumento: unidades e dinheiro devolvidos ao cliente, sem os reembolsos já estornados. Não é compensação entre unidades.
create function app.wallet_refunded(p_tenant uuid, p_instrument uuid) returns table (units bigint, cents bigint)
language sql stable security definer set search_path = '' as
$$
  select coalesce(sum(f.amount), 0)::bigint, coalesce(sum(l.amount_cents), 0)::bigint
    from public.wallet_entries f
    join public.ledger_entries l on l.tenant_id = f.tenant_id and l.unit_id = f.operated_unit_id and l.id = f.payout_ledger_id
   where f.tenant_id = p_tenant and f.instrument_id = p_instrument and f.kind = 'refund'
     and not exists (select 1 from public.wallet_entries r where r.tenant_id = f.tenant_id and r.reverses_id = f.id)
$$;
revoke all on function app.wallet_refunded(uuid, uuid) from public, anon, authenticated;

-- Valor de um consumo: o preço pago da compra rateado pelas unidades; a última unidade leva o que sobrar, então o total consumido fecha no preço.
-- O que já foi devolvido ao cliente (reembolso efetivo) sai do que pode ser consumido: consumo + reembolso nunca passa do preço pago.
create function app.wallet_settle_value(p_tenant uuid, p_instrument uuid, p_amount bigint) returns bigint
language plpgsql stable security definer set search_path = '' as
$$
declare i public.wallet_instruments; v_total bigint; v_before bigint; v_settled bigint; v_ref_units bigint; v_ref_cents bigint; v_room bigint;
begin
  select * into i from public.wallet_instruments w where w.tenant_id = p_tenant and w.id = p_instrument;
  if not found or i.origin <> 'purchase' or i.receivable_id is null then return 0; end if;
  select r.total_cents into v_total from public.receivables r where r.tenant_id = p_tenant and r.id = i.receivable_id;
  select coalesce(sum(case e.kind when 'consume' then e.amount else -e.amount end), 0),
         coalesce(sum(case e.kind when 'consume' then e.settle_cents else -e.settle_cents end), 0)
    into v_before, v_settled
    from public.wallet_entries e
    left join public.wallet_entries o on o.tenant_id = e.tenant_id and o.id = e.reverses_id
   where e.tenant_id = p_tenant and e.instrument_id = i.id and (e.kind = 'consume' or (e.kind = 'reverse' and o.kind = 'consume'));
  select f.units, f.cents into v_ref_units, v_ref_cents from app.wallet_refunded(p_tenant, i.id) f;
  v_room := greatest(v_total - v_settled - v_ref_cents, 0);
  if v_before + v_ref_units + p_amount >= i.initial_amount then return v_room; end if;
  return least((v_total / i.initial_amount) * p_amount, v_room);
end $$;
revoke all on function app.wallet_settle_value(uuid, uuid, bigint) from public, anon, authenticated;

create or replace function app.guard_wallet_entry() returns trigger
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
    if not found or o.kind not in ('consume', 'refund') or o.instrument_id <> new.instrument_id or o.amount <> new.amount then
      raise exception 'reversal must mirror a consumption or a refund' using errcode = '23514';
    end if;
    -- estorno de reembolso devolve o caixa (traz o lançamento de entrada); estorno de consumo nunca mexe no caixa
    if (o.kind = 'refund') <> (new.payout_ledger_id is not null) then
      raise exception 'cash movement does not match the reversed entry' using errcode = '23514';
    end if;
    if o.kind = 'refund' and (select l.direction from public.ledger_entries l where l.tenant_id = new.tenant_id and l.unit_id = new.operated_unit_id and l.id = new.payout_ledger_id)
         is distinct from 'in' then
      raise exception 'a refund is reversed by an inflow' using errcode = '23514';
    end if;
  end if;
  if new.kind = 'refund' then
    -- reembolso é dinheiro de compra paga, de instrumento ativo, com saída de caixa própria e dentro do que foi pago naquela baixa
    declare v_paid bigint; v_out bigint; v_this bigint; v_pay public.receivable_payments;
    begin
      select * into v_pay from public.receivable_payments x where x.tenant_id = new.tenant_id and x.id = new.payment_id;
      if i.status <> 'active' or i.origin <> 'purchase' or not found or v_pay.kind <> 'payment' or v_pay.origin = 'wallet'
         or v_pay.receivable_id is distinct from i.receivable_id or v_pay.unit_id is distinct from new.operated_unit_id then
        raise exception 'refund must return the paid money of an active purchase' using errcode = '23514';
      end if;
      select l.amount_cents into v_this from public.ledger_entries l
       where l.tenant_id = new.tenant_id and l.unit_id = new.operated_unit_id and l.id = new.payout_ledger_id and l.direction = 'out' and l.source_type = 'wallet_refund';
      if v_this is null then raise exception 'refund without its cash outflow' using errcode = '23514'; end if;
      select coalesce(sum(l.amount_cents), 0) into v_out
        from public.wallet_entries f join public.ledger_entries l on l.tenant_id = f.tenant_id and l.unit_id = f.operated_unit_id and l.id = f.payout_ledger_id
       where f.tenant_id = new.tenant_id and f.payment_id = new.payment_id and f.kind = 'refund'
         and not exists (select 1 from public.wallet_entries r where r.tenant_id = f.tenant_id and r.reverses_id = f.id);
      if v_out + v_this > v_pay.amount_cents then
        raise exception 'refund exceeds what was paid' using errcode = '23514';
      end if;
    end;
  end if;
  if new.kind = 'grant' and exists (select 1 from public.wallet_entries x
                                     where x.tenant_id = new.tenant_id and x.instrument_id = new.instrument_id and x.kind = 'grant') then
    raise exception 'an instrument is granted once' using errcode = '23514';
  end if;
  select * into s from app.wallet_state(new.tenant_id, new.instrument_id);
  v_balance := s.balance + case new.kind when 'grant' then new.amount when 'reverse' then new.amount
                                          when 'revoke' then -new.amount when 'consume' then -new.amount
                                          when 'expire' then -new.amount when 'refund' then -new.amount else 0 end;
  v_held := s.held + case when new.kind = 'hold' then new.amount when new.kind = 'release' then -new.amount
                          when new.kind = 'consume' and new.hold_id is not null then -new.amount else 0 end;
  if v_balance < 0 or v_held < 0 or v_held > v_balance then
    raise exception 'insufficient wallet balance' using errcode = '23514';
  end if;
  -- valor gerencial do consumo (a unidade que vendeu tem a receber o que a outra consumiu); o estorno repete o do consumo original
  if new.kind = 'consume' then
    new.settle_cents := app.wallet_settle_value(new.tenant_id, new.instrument_id, new.amount);
  elsif new.kind = 'reverse' and o.kind = 'consume' then
    new.settle_cents := o.settle_cents;
  else
    new.settle_cents := null;
  end if;
  new.created_by := app.uid();
  new.created_at := clock_timestamp();
  return new;
end $$;


-- ───────────────────────── 3. serviço no agendamento ─────────────────────────
-- Histórico de serviços do agendamento (1..N), só acrescenta: o conjunto atual é o último evento de cada serviço.
create table public.booking_service_events (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  seq             bigint generated always as identity,
  booking_id      uuid not null,
  catalog_item_id uuid not null,
  action          text not null check (action in ('add', 'remove')),
  reason          text check (reason is null or length(reason) between 3 and 2000),
  created_at      timestamptz not null default now(),
  created_by      uuid,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  foreign key (tenant_id, booking_id) references public.bookings (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, catalog_item_id) references public.catalog_items (tenant_id, id)
);
create index booking_service_events_booking on public.booking_service_events (tenant_id, booking_id, catalog_item_id, seq);
create index booking_service_events_unit_fk on public.booking_service_events (tenant_id, unit_id);
create index booking_service_events_item_fk on public.booking_service_events (tenant_id, catalog_item_id);
alter table public.booking_service_events enable row level security;
revoke all on public.booking_service_events from public, anon, authenticated;
create trigger q_unit_state after insert or update or delete on public.booking_service_events
  for each row execute function app.guard_unit_state();
create trigger a0_account_gate before insert or update or delete on public.booking_service_events
  for each row execute function app.gate_account_writes();
create trigger no_truncate before truncate on public.booking_service_events for each statement execute function app.forbid_change();
create function app.guard_booking_service_events() returns trigger
language plpgsql set search_path = '' as
$$
begin
  raise exception 'booking service history is append-only' using errcode = '23514';
end $$;
create trigger a_append_only before update or delete on public.booking_service_events
  for each row execute function app.guard_booking_service_events();
revoke all on function app.guard_booking_service_events() from public, anon, authenticated;

create function app.booking_service_set(p_tenant uuid, p_booking uuid) returns table (catalog_item_id uuid)
language sql stable security definer set search_path = '' as
$$
  select l.catalog_item_id from (
    select distinct on (e.catalog_item_id) e.catalog_item_id, e.action
      from public.booking_service_events e where e.tenant_id = p_tenant and e.booking_id = p_booking
     order by e.catalog_item_id, e.seq desc) l
   where l.action = 'add'
$$;
revoke all on function app.booking_service_set(uuid, uuid) from public, anon, authenticated;

create function app.booking_service_event(p_tenant uuid, p_unit uuid, p_booking uuid, p_item uuid, p_action text, p_reason text default null) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  insert into public.booking_service_events (tenant_id, unit_id, booking_id, catalog_item_id, action, reason, created_by)
  values (p_tenant, p_unit, p_booking, p_item, p_action, p_reason, app.uid());
end $$;
revoke all on function app.booking_service_event(uuid, uuid, uuid, uuid, text, text) from public, anon, authenticated;

-- Define o conjunto de serviços de um agendamento aberto; só grava a diferença (repetir o mesmo conjunto não grava nada).
create function public.set_booking_services(p_tenant uuid, p_unit uuid, p_booking uuid, p_items uuid[], p_reason text default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare b public.bookings; v_new uuid[]; v_old uuid[]; v_item uuid; v_added int := 0; v_removed int := 0;
begin
  perform app.require_write(p_tenant, 'schedule.write', p_unit);
  if p_items is null or coalesce(cardinality(p_items), 0) not between 1 and 10 or (p_reason is not null and length(btrim(p_reason)) not between 3 and 200) then
    raise exception 'invalid services' using errcode = '22023';
  end if;
  select array_agg(distinct x order by x) into v_new from unnest(p_items) x;
  if exists (select 1 from unnest(v_new) x where x is null) then raise exception 'invalid services' using errcode = '22023'; end if;
  select * into b from public.bookings x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_booking for update;
  if not found then raise exception 'unknown booking' using errcode = '22023'; end if;
  if b.status not in ('held', 'confirmed', 'in_progress') then
    raise exception 'a closed booking keeps its services' using errcode = '23514';
  end if;
  select coalesce(array_agg(s.catalog_item_id order by s.catalog_item_id), '{}') into v_old from app.booking_service_set(p_tenant, p_booking) s;
  for v_item in select x from unnest(v_new) x where x <> all (v_old) loop
    if not exists (select 1 from public.catalog_items c where c.tenant_id = p_tenant and c.id = v_item and c.kind = 'service' and c.active) then
      raise exception 'unknown or inactive service' using errcode = '22023';
    end if;
    perform app.booking_service_event(p_tenant, p_unit, p_booking, v_item, 'add', btrim(p_reason));
    v_added := v_added + 1;
  end loop;
  for v_item in select x from unnest(v_old) x where x <> all (v_new) loop
    -- um pacote reservado para este agendamento precisa do serviço dele
    if exists (select 1 from public.wallet_entries h join public.wallet_instruments w on w.tenant_id = h.tenant_id and w.id = h.instrument_id
                where h.tenant_id = p_tenant and h.kind = 'hold' and h.ref_type = 'booking' and h.ref_id = p_booking and w.catalog_item_id = v_item
                  and not exists (select 1 from public.wallet_entries z where z.tenant_id = h.tenant_id and z.hold_id = h.id)) then
      raise exception 'a package reserved for this booking needs this service' using errcode = '23514';
    end if;
    perform app.booking_service_event(p_tenant, p_unit, p_booking, v_item, 'remove', btrim(p_reason));
    v_removed := v_removed + 1;
  end loop;
  if v_added + v_removed > 0 then
    perform app.audit(p_tenant, 'booking_services_set', 'bookings', p_booking::text, null,
                      jsonb_build_object('added', v_added, 'removed', v_removed), coalesce(btrim(p_reason), 'serviços do agendamento'));
  end if;
  return jsonb_build_object('added', v_added, 'removed', v_removed, 'services', to_jsonb(v_new));
end $$;
revoke all on function public.set_booking_services(uuid, uuid, uuid, uuid[], text) from public, anon, authenticated;
grant execute on function public.set_booking_services(uuid, uuid, uuid, uuid[], text) to authenticated;

-- Serviços atuais de uma lista de agendamentos (a agenda do dia).
create function public.booking_services_of(p_tenant uuid, p_unit uuid, p_bookings uuid[]) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'schedule.read', p_unit) then
    raise exception 'permission schedule.read required' using errcode = '42501';
  end if;
  if p_bookings is null or cardinality(p_bookings) > 500 then raise exception 'invalid list' using errcode = '22023'; end if;
  return coalesce((select jsonb_agg(jsonb_build_object('booking', b.id, 'item', s.catalog_item_id, 'name', c.name) order by b.id, c.name)
                     from public.bookings b
                     cross join lateral app.booking_service_set(p_tenant, b.id) s
                     join public.catalog_items c on c.tenant_id = p_tenant and c.id = s.catalog_item_id
                    where b.tenant_id = p_tenant and b.unit_id = p_unit and b.id = any (p_bookings)), '[]'::jsonb);
end $$;
revoke all on function public.booking_services_of(uuid, uuid, uuid[]) from public, anon, authenticated;
grant execute on function public.booking_services_of(uuid, uuid, uuid[]) to authenticated;


-- agendamentos que já existem: só o que se sabe com certeza (pedido público guardou o serviço); os demais ficam sem serviço e não são alterados
insert into public.booking_service_events (tenant_id, unit_id, booking_id, catalog_item_id, action, reason)
select b.tenant_id, b.unit_id, b.id, r.item_id, 'add', 'serviço do pedido público'
  from public.public_contact_requests r join public.bookings b on b.tenant_id = r.tenant_id and b.id = r.booking_id
 where r.booking_id is not null and r.item_id is not null
   and exists (select 1 from public.catalog_items c where c.tenant_id = r.tenant_id and c.id = r.item_id and c.kind = 'service')
   and not exists (select 1 from public.booking_service_events e where e.tenant_id = b.tenant_id and e.booking_id = b.id);

create or replace function public.wallet_hold(p_tenant uuid, p_unit uuid, p_instrument uuid, p_amount bigint, p_ref_type text, p_ref uuid, p_key text)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare i public.wallet_instruments; s record; b public.bookings; v_old public.wallet_entries; v_id uuid; v_today date := app.tenant_today(p_tenant);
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
  i := app.wallet_open(p_tenant, p_unit, p_instrument);
  select * into v_old from public.wallet_entries e where e.tenant_id = p_tenant and e.idempotency_key = 'h-' || p_key;
  if found then return jsonb_build_object('hold', v_old.id, 'replayed', true); end if;
  if i.kind <> 'package' or not app.wallet_usable(i, v_today) then
    raise exception 'only a usable package is reserved' using errcode = '23514';
  end if;
  if p_ref_type = 'booking' then
    -- o agendamento fica travado em leitura até o fim: o conjunto de serviços não muda debaixo da reserva
    select * into b from public.bookings x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_ref for share;
    if not found or b.status not in ('held', 'confirmed', 'in_progress') or not app.wallet_same_customer(p_tenant, b.customer_id, i.customer_id) then
      raise exception 'unknown or closed booking for this customer' using errcode = '23514';
    end if;
    -- o serviço efetivamente agendado precisa ser o do pacote
    if i.catalog_item_id is not null and not exists (select 1 from app.booking_service_set(p_tenant, b.id) bs where bs.catalog_item_id = i.catalog_item_id) then
      raise exception 'the booking service does not match the package' using errcode = '23514';
    end if;
  end if;
  if p_ref is not null and exists (
       select 1 from public.wallet_entries h where h.tenant_id = p_tenant and h.instrument_id = i.id and h.kind = 'hold'
          and h.ref_type = p_ref_type and h.ref_id = p_ref
          and not exists (select 1 from public.wallet_entries z where z.tenant_id = h.tenant_id and z.hold_id = h.id)) then
    raise exception 'this booking already holds the package' using errcode = '23514';
  end if;
  select * into s from app.wallet_state(p_tenant, i.id);
  if p_amount > s.balance - s.held then raise exception 'insufficient wallet balance' using errcode = '23514'; end if;
  v_id := app.wallet_entry(p_tenant, i.unit_id, i.id, 'hold', p_amount, p_ref_type => p_ref_type, p_ref => p_ref, p_key => 'h-' || p_key, p_operated => p_unit);
  perform app.audit(p_tenant, 'wallet_hold', 'wallet_instruments', i.id::text, null, jsonb_build_object('amount', p_amount, 'ref', p_ref), 'reserva na carteira');
  return jsonb_build_object('hold', v_id, 'replayed', false);
end $$;

revoke all on function public.wallet_hold(uuid, uuid, uuid, bigint, text, uuid, text) from public, anon, authenticated;
grant execute on function public.wallet_hold(uuid, uuid, uuid, bigint, text, uuid, text) to authenticated;

create or replace function public.request_public_booking(p_slug text, p_service integer, p_resource uuid, p_starts_at timestamptz,
  p_name text, p_phone text, p_email text, p_message text, p_consent boolean, p_trap text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  v_name text := btrim(coalesce(p_name, ''));
  v_message text := coalesce(nullif(btrim(coalesce(p_message, '')), ''), 'Reserva pelo perfil público');
  v_phone text := app.digits(p_phone);
  v_email text := nullif(lower(btrim(coalesce(p_email, ''))), '');
  v_tenant uuid;
  v_pol public.public_booking_policy;
  v_item public.catalog_items;
  v_unit public.units;
  v_cand uuid;
  v_booking uuid;
  v_ckey text;
  v_existing public.public_contact_requests;
  v_reason text;
  v_hold timestamptz;
  v_taken boolean := false;
begin
  perform app.public_write_guard('public_booking:all', 600);
  if p_slug is null or p_slug !~ '^[a-z0-9](-?[a-z0-9])*$' or length(p_slug) > 40
     or p_service is null or p_service < 1 or p_service > 30 or p_starts_at is null
     or length(v_name) < 2 or length(v_name) > 80 or length(v_message) < 2 or length(v_message) > 600
     or (v_phone is null and v_email is null)
     or (v_phone is not null and v_phone !~ '^[0-9]{10,15}$')
     or (v_email is not null and (length(v_email) > 254 or v_email !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$'))
     or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$'
     or coalesce(p_consent, false) is not true then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  if btrim(coalesce(p_trap, '')) <> '' then
    perform app.public_write_guard('public_booking:trap', 300);
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'review');
  end if;
  select p.tenant_id into v_tenant
  from public.public_profiles p join public.tenants t on t.id = p.tenant_id
  where p.slug = p_slug and p.published and t.status = 'active'
    and app.feature_effective(p.tenant_id, 'crm.public_profile')
    and app.feature_effective(p.tenant_id, 'crm.public_contact')
    and app.feature_effective(p.tenant_id, 'scheduling.public_booking');
  if v_tenant is null then
    perform app.public_write_guard('public_booking:unknown', 60);
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
  end if;
  perform app.public_write_guard('public_booking:' || v_tenant::text, 30);
  -- a mesma chave de volta (duplo clique, reenvio, rede ruim) devolve o que já existe: nunca uma segunda reserva
  select * into v_existing from public.public_contact_requests x where x.tenant_id = v_tenant and x.idempotency_key = p_key;
  if found then
    return public.public_booking_status(p_slug, p_key);
  end if;
  if (select count(*) from public.public_contact_requests r
      where r.tenant_id = v_tenant and r.created_at > now() - interval '1 hour') >= 60 then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  v_ckey := pg_catalog.md5(coalesce(v_phone, '') || '|' || coalesce(v_email, ''));
  if (select count(*) from public.public_contact_requests r
      where r.tenant_id = v_tenant and r.contact_key = v_ckey and r.booking_id is not null
        and r.created_at > now() - interval '1 day') >= 3 then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  select * into v_pol from public.public_booking_policy where tenant_id = v_tenant;
  select c.* into v_item from public.public_profile_services s
  join public.catalog_items c on c.tenant_id = s.tenant_id and c.id = s.item_id
  where s.tenant_id = v_tenant and s.position = p_service and c.active and c.kind = 'service';
  if v_pol.tenant_id is null or v_item.id is null or app.public_booking_mode(v_tenant, v_item.id) <> 'book' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
  end if;
  -- suspeito (link/campanha): vai para a quarentena SEM reservar horário; a visitante vê "em análise"
  v_reason := app.contact_suspect(v_name, v_message);
  if v_reason is null and exists (select 1 from public.public_contact_requests r
      where r.tenant_id = v_tenant and r.message = v_message and r.contact_key <> v_ckey and r.created_at > now() - interval '1 hour') then
    v_reason := 'repeat';
  end if;
  if v_reason is not null then
    insert into public.public_contact_requests (tenant_id, kind, name, phone, email, message, item_id, status, reason,
        consent_version, contact_key, idempotency_key)
      values (v_tenant, 'booking', v_name, v_phone, v_email, v_message, v_item.id, 'quarantine', v_reason,
        'reserva-v1', v_ckey, p_key);
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'review');
  end if;
  -- contra quem acumula horários: teto de reservas provisórias abertas por empresa
  perform app.expire_public_holds(v_tenant);
  if (select count(*) from public.bookings b where b.tenant_id = v_tenant and b.status = 'held'
      and b.source_channel = 'public_profile' and b.hold_expires_at > now()) >= 50 then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'busy');
  end if;
  -- a hora pedida precisa ser uma das oferecidas (grade, antecedência, escala, ausências e conflitos)
  select * into v_unit from public.units u where u.tenant_id = v_tenant and u.id = v_pol.unit_id;
  for v_cand in
    select s.slot_resource from app.public_slots(v_tenant, v_item.id, p_resource,
        (p_starts_at at time zone (select t.timezone from public.tenants t where t.id = v_tenant))::date, 1) s
    where s.slot_start = p_starts_at
    order by s.slot_resource
  loop
    begin
      perform pg_catalog.set_config('app.public_booking', 'on', true);
      v_hold := now() + make_interval(mins => v_pol.hold_minutes);
      insert into public.bookings (tenant_id, unit_id, legal_entity_id, resource_id, customer_id, starts_at, ends_at,
          buffer_before, buffer_after, status, hold_expires_at, source_channel)
        values (v_tenant, v_unit.id, v_unit.legal_entity_id, v_cand, null, p_starts_at,
          p_starts_at + make_interval(mins => v_item.duration_min), v_item.buffer_before, v_item.buffer_after,
          'held', v_hold, 'public_profile')
        returning id into v_booking;
      perform pg_catalog.set_config('app.public_booking', 'off', true);
      perform app.booking_service_event(v_tenant, v_unit.id, v_booking, v_item.id, 'add', 'serviço escolhido no perfil público');
      exit;
    exception when exclusion_violation then
      perform pg_catalog.set_config('app.public_booking', 'off', true);
      v_booking := null;
      v_taken := true;
    end;
  end loop;
  if v_booking is null then
    return pg_catalog.jsonb_build_object('ok', false, 'error', case when v_taken then 'taken' else 'unavailable' end);
  end if;
  insert into public.public_contact_requests (tenant_id, kind, name, phone, email, message, item_id, status,
      consent_version, contact_key, booking_id, idempotency_key)
    values (v_tenant, 'booking', v_name, v_phone, v_email, v_message, v_item.id, 'new', 'reserva-v1', v_ckey, v_booking, p_key);
  perform app.audit(v_tenant, 'public_booking_held', 'bookings', v_booking::text, null,
    pg_catalog.jsonb_build_object('hold_expires_at', v_hold), 'reserva provisória pelo perfil público');
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'held', 'starts_at', p_starts_at,
    'ends_at', p_starts_at + make_interval(mins => v_item.duration_min), 'hold_expires_at', v_hold);
end $$;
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
    ('booking_service_events', 'uuid', '{}'),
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
    ('wallet_policies', 'uuid', '{}'),
    ('work_order_materials', 'uuid', '{}'),
    ('work_order_recipe_snapshots', 'row', '{}'),
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;

-- ───────────────────────── relatório de compensação ─────────────────────────
-- Gerencial: não grava nada e nunca mexe em caixa nem receita. Para a unidade informada: o que ela vendeu e outra consumiu (a receber),
-- o que consumiu do que outra vendeu (a pagar), por unidade da outra ponta e no período; e o valor ainda não consumido do que ela vendeu.
create function app.wallet_settle_rows(p_tenant uuid, p_unit uuid, p_from date, p_to date, p_tz text)
returns table (id uuid, created_at timestamptz, kind text, instrument_id uuid, ref_type text, ref_id uuid, reverses_id uuid, sold_unit uuid, used_unit uuid, v bigint)
language sql stable security definer set search_path = '' as
$$
  select e.id, e.created_at, e.kind, e.instrument_id, e.ref_type, e.ref_id, e.reverses_id, w.unit_id,
         coalesce(o.operated_unit_id, e.operated_unit_id),
         case e.kind when 'consume' then e.settle_cents else -e.settle_cents end
    from public.wallet_entries e
    join public.wallet_instruments w on w.tenant_id = e.tenant_id and w.id = e.instrument_id
    left join public.wallet_entries o on o.tenant_id = e.tenant_id and o.id = e.reverses_id
   where e.tenant_id = p_tenant and e.settle_cents > 0 and e.kind in ('consume', 'reverse')
     and (e.created_at at time zone p_tz)::date between p_from and p_to
     and coalesce(o.operated_unit_id, e.operated_unit_id) <> w.unit_id
     and (w.unit_id = p_unit or coalesce(o.operated_unit_id, e.operated_unit_id) = p_unit)
$$;
revoke all on function app.wallet_settle_rows(uuid, uuid, date, date, text) from public, anon, authenticated;

create function public.wallet_settlement(p_tenant uuid, p_unit uuid, p_from date default null, p_to date default null) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_today date; v_from date; v_to date; v_tz text := coalesce((select t.timezone from public.tenants t where t.id = p_tenant), 'America/Sao_Paulo');
  v_pairs jsonb; v_entries jsonb; v_open jsonb; v_refunded bigint;
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  v_today := app.tenant_today(p_tenant);
  v_from := coalesce(p_from, v_today - 29);
  v_to := coalesce(p_to, v_today);
  if v_from > v_to or v_to - v_from > 366 then raise exception 'invalid period' using errcode = '22023'; end if;
  select coalesce(jsonb_agg(jsonb_build_object('unit', x.other, 'unit_name', u.name, 'to_receive_cents', x.recv, 'to_pay_cents', x.pay,
                                               'net_cents', x.recv - x.pay, 'entries', x.n) order by u.name, x.other), '[]'::jsonb)
    into v_pairs
    from (select case when r.sold_unit = p_unit then r.used_unit else r.sold_unit end as other,
                 coalesce(sum(r.v) filter (where r.sold_unit = p_unit), 0)::bigint as recv,
                 coalesce(sum(r.v) filter (where r.used_unit = p_unit), 0)::bigint as pay, count(*) as n
            from app.wallet_settle_rows(p_tenant, p_unit, v_from, v_to, v_tz) r group by 1) x
    join public.units u on u.tenant_id = p_tenant and u.id = x.other;
  select coalesce(jsonb_agg(jsonb_build_object('entry', d.id, 'at', d.created_at, 'kind', d.kind, 'instrument', d.instrument_id,
                                               'sold_unit', d.sold_unit, 'used_unit', d.used_unit, 'cents', d.v, 'ref_type', d.ref_type,
                                               'ref', d.ref_id, 'reverses', d.reverses_id) order by d.created_at desc, d.id), '[]'::jsonb)
    into v_entries from (select * from app.wallet_settle_rows(p_tenant, p_unit, v_from, v_to, v_tz) order by created_at desc, id limit 200) d;
  -- do que esta unidade vendeu e ainda não foi consumido: valor já consumido, já devolvido ao cliente (reembolso) e o que resta disponível
  select coalesce(jsonb_agg(jsonb_build_object('instrument', q.id, 'title', q.title, 'units_left', q.balance, 'consumed_cents', q.consumed,
                                               'refunded_cents', q.refunded, 'unconsumed_cents', greatest(q.total - q.consumed - q.refunded, 0)) order by q.id), '[]'::jsonb)
    into v_open
    from (select w.id, w.title, s.balance, r.total_cents as total,
                 coalesce((select sum(case e.kind when 'consume' then e.settle_cents else -e.settle_cents end)
                             from public.wallet_entries e where e.tenant_id = w.tenant_id and e.instrument_id = w.id and e.settle_cents is not null), 0) as consumed,
                 (select f.cents from app.wallet_refunded(w.tenant_id, w.id) f) as refunded
            from public.wallet_instruments w
            join public.receivables r on r.tenant_id = w.tenant_id and r.id = w.receivable_id
            cross join lateral app.wallet_state(w.tenant_id, w.id) s
           where w.tenant_id = p_tenant and w.unit_id = p_unit and w.status = 'active' and w.origin = 'purchase' and s.balance > 0
           order by w.id limit 200) q;
  -- dinheiro devolvido a clientes das compras desta unidade no período (reembolsos não estornados): informativo, fora da compensação
  select coalesce(sum(l.amount_cents), 0)::bigint into v_refunded
    from public.wallet_entries f
    join public.wallet_instruments w on w.tenant_id = f.tenant_id and w.id = f.instrument_id
    join public.ledger_entries l on l.tenant_id = f.tenant_id and l.unit_id = f.operated_unit_id and l.id = f.payout_ledger_id
   where f.tenant_id = p_tenant and f.kind = 'refund' and w.unit_id = p_unit and (f.created_at at time zone v_tz)::date between v_from and v_to
     and not exists (select 1 from public.wallet_entries r where r.tenant_id = f.tenant_id and r.reverses_id = f.id);
  return jsonb_build_object('from', v_from, 'to', v_to, 'unit', p_unit, 'pairs', v_pairs, 'entries', v_entries, 'open', v_open, 'refunded_cents', v_refunded,
    'to_receive_cents', (select coalesce(sum((x->>'to_receive_cents')::bigint), 0) from jsonb_array_elements(v_pairs) x),
    'to_pay_cents', (select coalesce(sum((x->>'to_pay_cents')::bigint), 0) from jsonb_array_elements(v_pairs) x));
end $$;
revoke all on function public.wallet_settlement(uuid, uuid, date, date) from public, anon, authenticated;
grant execute on function public.wallet_settlement(uuid, uuid, date, date) to authenticated;
