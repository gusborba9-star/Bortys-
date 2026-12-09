-- Bloco A1b — consolidação das contas a receber (antes de qualquer integração externa, A2).
--
-- Acrescenta ao A1: parcelas por operação com vencimentos próprios, histórico de eventos append-only, reagendamento,
-- cancelamento com motivo (e em bloco, por plano), relatório de recebíveis com envelhecimento e inadimplência, conferência
-- interna recebível × baixas × ledger, cancelamento do orçamento aprovado levando junto as cobranças sem baixa, e a ESTRUTURA
-- que o A2 vai usar sem reconstrução (origem da baixa, taxa e vínculo com a referência de pagamento).
--
-- Conceitos separados, de propósito:
--   recebível           o que a empresa tem a receber (esta migração)
--   baixa/estorno       o recebimento interno aplicado a um recebível (receivable_payments)
--   referência externa  payment_references: a transação no provedor. Ainda não integrada: o A2 liga baixa e referência
--   liquidação          repasse do provedor à empresa: A2 (não existe aqui)
--   documento fiscal    A2/fiscal (não existe aqui)
--
-- risco: troca a assinatura de public.cancel_receivable (agora exige motivo) e troca o
-- índice único receivables_one_per_source por um que inclui o número da parcela. Os dados do A1 continuam válidos (cada
-- recebível existente vira a parcela 1 de 1). Para desfazer: recriar o índice antigo (só sem planos com mais de uma parcela
-- ativa por origem) e a função de três argumentos.

-- ───────────────────────── receivables: parcelas e cancelamento com motivo ─────────────────────────
alter table public.receivables
  add column plan_id uuid,
  add column installment_no int not null default 1,
  add column installments int not null default 1,
  add column cancel_reason text;
update public.receivables set plan_id = id where plan_id is null;
update public.receivables set cancel_reason = 'cancelado antes do motivo obrigatório' where status = 'cancelled' and cancel_reason is null;
alter table public.receivables
  alter column plan_id set not null,
  alter column plan_id set default gen_random_uuid(),
  add check (installments between 1 and 60),
  add check (installment_no between 1 and installments),
  add check ((status = 'cancelled') = (cancel_reason is not null)),
  add check (cancel_reason is null or length(btrim(cancel_reason)) between 3 and 200);
create index receivables_plan on public.receivables (tenant_id, unit_id, plan_id, installment_no);
drop index public.receivables_one_per_source;
-- uma parcela e um sinal ativos por origem e posição
create unique index receivables_one_per_source on public.receivables
  (tenant_id, unit_id, source_type, source_id, kind, installment_no) where source_id is not null and status <> 'cancelled';
create unique index receivables_plan_slot on public.receivables (tenant_id, plan_id, installment_no);

create function app.guard_receivable_change() returns trigger
language plpgsql set search_path = '' as
$$
begin
  -- só vencimento, valor recebido, situação e cancelamento mudam; o resto do recebível é o que foi aberto
  if (new.tenant_id, new.unit_id, new.id, new.legal_entity_id, new.customer_id, new.source_type, new.source_id, new.kind,
      new.title, new.total_cents, new.currency, new.plan_id, new.installment_no, new.installments, new.created_at, new.created_by)
     is distinct from
     (old.tenant_id, old.unit_id, old.id, old.legal_entity_id, old.customer_id, old.source_type, old.source_id, old.kind,
      old.title, old.total_cents, old.currency, old.plan_id, old.installment_no, old.installments, old.created_at, old.created_by) then
    raise exception 'a receivable keeps what it was opened with' using errcode = '23514';
  end if;
  if old.status = 'cancelled' and (new.status <> 'cancelled' or new.paid_cents <> old.paid_cents or new.due_on <> old.due_on) then
    raise exception 'a cancelled receivable is final' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger a_immutable before update on public.receivables
  for each row execute function app.guard_receivable_change();

-- ───────────────────────── receivable_payments: estrutura para o A2 (sem integração) ─────────────────────────
alter table public.receivable_payments
  add column origin text not null default 'manual' check (origin in ('manual', 'external')),
  add column fee_cents bigint not null default 0 check (fee_cents >= 0),
  add column payment_reference_id uuid,
  add check (fee_cents <= amount_cents),
  -- a baixa manual não tem taxa nem referência; a externa sempre aponta a transação que a originou
  add check ((origin = 'external') = (payment_reference_id is not null)),
  add check (origin = 'external' or fee_cents = 0),
  add foreign key (tenant_id, payment_reference_id) references public.payment_references (tenant_id, id);
create index receivable_payments_reference_fk on public.receivable_payments (tenant_id, payment_reference_id);

-- ───────────────────────── histórico append-only ─────────────────────────
create table public.receivable_events (
  tenant_id      uuid not null,
  unit_id        uuid not null,
  id             uuid not null default gen_random_uuid(),
  receivable_id  uuid not null,
  kind           text not null check (kind in ('opened', 'paid', 'payment_reversed', 'rescheduled', 'cancelled')),
  amount_cents   bigint check (amount_cents is null or amount_cents >= 0),
  due_before     date,
  due_after      date,
  payment_id     uuid,
  reason         text check (reason is null or length(reason) <= 2000),
  created_at     timestamptz not null default clock_timestamp(),
  created_by     uuid,
  primary key (tenant_id, id),
  foreign key (tenant_id, unit_id, receivable_id) references public.receivables (tenant_id, unit_id, id),
  foreign key (tenant_id, payment_id) references public.receivable_payments (tenant_id, id)
);
create index receivable_events_receivable_fk on public.receivable_events (tenant_id, unit_id, receivable_id, created_at);
create index receivable_events_payment_fk on public.receivable_events (tenant_id, payment_id);
alter table public.receivable_events enable row level security;
revoke all on public.receivable_events from public, anon, authenticated;
create trigger a_append_only before update on public.receivable_events
  for each row execute function app.guard_receivable_payment();
create trigger no_truncate before truncate on public.receivable_events
  for each statement execute function app.forbid_change();
create trigger q_unit_state after insert or update or delete on public.receivable_events
  for each row execute function app.guard_unit_state();
create trigger a0_account_gate before insert or update or delete on public.receivable_events
  for each row execute function app.gate_account_writes();
-- eventos antigos do A1 não existem: o histórico passa a valer daqui; os recebíveis e baixas já gravados ganham o evento de abertura
insert into public.receivable_events (tenant_id, unit_id, receivable_id, kind, amount_cents, due_after, created_at, created_by)
select r.tenant_id, r.unit_id, r.id, 'opened', r.total_cents, r.due_on, r.created_at, r.created_by from public.receivables r;

-- p_granted: gravação nomeada de uma operação que já é permitida por outra regra (cancelamento do orçamento aprovado,
-- que roda em unidade em encerramento); nas demais, o evento segue o estado da unidade como qualquer outra gravação
create function app.receivable_event(p_tenant uuid, p_unit uuid, p_receivable uuid, p_kind text, p_amount bigint,
                                     p_before date, p_after date, p_payment uuid, p_reason text,
                                     p_granted boolean default false) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid := gen_random_uuid();
begin
  if p_granted then perform app.grant_write('receivable_events', v_id, 'insert'); end if;
  insert into public.receivable_events (tenant_id, unit_id, id, receivable_id, kind, amount_cents, due_before, due_after, payment_id, reason, created_by)
  values (p_tenant, p_unit, v_id, p_receivable, p_kind, p_amount, p_before, p_after, p_payment, p_reason, app.uid());
end $$;
revoke all on function app.receivable_event(uuid, uuid, uuid, text, bigint, date, date, uuid, text, boolean) from public, anon, authenticated;

-- ───────────────────────── abrir plano de parcelas ─────────────────────────
-- Uma operação (orçamento aprovado, ordem sem orçamento ou avulso) vira 1 a 60 parcelas, cada uma com o seu vencimento.
-- Sem valores informados, o total se divide em partes iguais e a sobra vai para a última. Tudo ou nada.
create function public.open_receivable_plan(p_tenant uuid, p_unit uuid, p_source_type text, p_source uuid, p_kind text,
                                            p_title text, p_total bigint, p_dues date[], p_amounts bigint[] default null,
                                            p_customer uuid default null) returns uuid[]
language plpgsql security definer set search_path = '' as
$$
declare
  v_entity uuid; v_plan uuid := gen_random_uuid(); v_total bigint := p_total; v_customer uuid := p_customer;
  v_currency text := 'BRL'; q public.quotes; w public.work_orders; v_billed bigint; v_today date := app.tenant_today(p_tenant);
  v_n int := coalesce(cardinality(p_dues), 0); v_i int; v_amount bigint; v_ids uuid[] := '{}'; v_id uuid;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_source_type is null or p_source_type not in ('quote', 'work_order', 'manual') or p_kind is null
     or p_kind not in ('charge', 'deposit') or p_title is null or length(btrim(p_title)) not between 2 and 120
     or v_n not between 1 and 60 or array_position(p_dues, null) is not null
     or (p_source_type = 'manual') <> (p_source is null) or (p_total is not null and p_total not between 1 and 1000000000000)
     or (p_amounts is not null and (cardinality(p_amounts) <> v_n or array_position(p_amounts, null) is not null)) then
    raise exception 'invalid receivable' using errcode = '22023';
  end if;
  for v_i in 1..v_n loop
    if p_dues[v_i] < v_today - 366 or p_dues[v_i] > v_today + 3650 then
      raise exception 'invalid receivable' using errcode = '22023';
    end if;
  end loop;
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
    if p_kind = 'charge' and v_total is null and p_amounts is null then v_total := q.total_cents - v_billed; end if;
    if p_amounts is not null then v_total := (select sum(a) from unnest(p_amounts) a); end if;
    if v_total is null or v_total < 1 or v_billed + v_total > q.total_cents then
      raise exception 'the quote total would be exceeded' using errcode = '23514';
    end if;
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
    if p_amounts is not null then v_total := (select sum(a) from unnest(p_amounts) a); end if;
    if v_total is null then raise exception 'total is required' using errcode = '22023'; end if;
    v_customer := w.customer_id;
    if exists (select 1 from public.ledger_entries l where l.tenant_id = p_tenant and l.unit_id = p_unit
               and l.source_type = 'work_order' and l.source_id = p_source::text) then
      raise exception 'this order was already received' using errcode = '23514';
    end if;
  else
    if p_amounts is not null then v_total := (select sum(a) from unnest(p_amounts) a); end if;
    if v_total is null then raise exception 'total is required' using errcode = '22023'; end if;
    if v_customer is not null and not exists (select 1 from public.customers c
         where c.tenant_id = p_tenant and c.legal_entity_id = v_entity and c.id = v_customer) then
      raise exception 'unknown customer' using errcode = '22023';
    end if;
  end if;
  if v_total < 1 or v_total < v_n then raise exception 'invalid receivable' using errcode = '22023'; end if;
  if p_amounts is not null and exists (select 1 from unnest(p_amounts) a where a < 1 or a > 1000000000000) then
    raise exception 'invalid receivable' using errcode = '22023';
  end if;
  if p_amounts is not null and p_total is not null and v_total <> p_total then
    raise exception 'installments do not add up to the total' using errcode = '22023';
  end if;

  for v_i in 1..v_n loop
    v_amount := case when p_amounts is not null then p_amounts[v_i]
                     when v_i < v_n then v_total / v_n else v_total - (v_total / v_n) * (v_n - 1) end;
    v_id := gen_random_uuid();
    insert into public.receivables (tenant_id, unit_id, id, legal_entity_id, customer_id, source_type, source_id, kind, title,
                                    total_cents, currency, due_on, plan_id, installment_no, installments, created_by)
    values (p_tenant, p_unit, v_id, v_entity, v_customer, p_source_type, p_source, p_kind, btrim(p_title),
            v_amount, v_currency, p_dues[v_i], v_plan, v_i, v_n, app.uid());
    perform app.receivable_event(p_tenant, p_unit, v_id, 'opened', v_amount, null, p_dues[v_i], null, null);
    v_ids := v_ids || v_id;
  end loop;
  perform app.audit(p_tenant, 'receivable_opened', 'receivables', v_plan::text, null, null, 'plano de recebíveis aberto');
  return v_ids;
end $$;

-- uma parcela só: o caso do A1, agora como um plano de uma parcela
create or replace function public.open_receivable(p_tenant uuid, p_unit uuid, p_source_type text, p_source uuid, p_kind text,
                                                  p_title text, p_total bigint, p_due date, p_customer uuid default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_due is null then raise exception 'invalid receivable' using errcode = '22023'; end if;
  return (public.open_receivable_plan(p_tenant, p_unit, p_source_type, p_source, p_kind, p_title, p_total,
                                      array[p_due], null, p_customer))[1];
end $$;

-- ───────────────────────── baixa e estorno, agora com histórico ─────────────────────────
create or replace function public.receive_receivable(p_tenant uuid, p_unit uuid, p_receivable uuid, p_amount bigint, p_method text,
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
  perform app.receivable_event(p_tenant, p_unit, r.id, 'paid', p_amount, null, null, v_id, p_note);
  perform app.audit(p_tenant, 'receivable_paid', 'receivables', r.id::text, null, null, 'baixa registrada');
  return jsonb_build_object('payment', v_id, 'status', v_status, 'paid_cents', v_paid, 'replayed', false);
end $$;

create or replace function public.reverse_receivable_payment(p_tenant uuid, p_unit uuid, p_payment uuid, p_key text,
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
  -- baixa que veio do provedor se estorna junto ao provedor (A2), não por aqui
  if p.origin <> 'manual' then
    raise exception 'an external payment is reversed through its provider' using errcode = '23514';
  end if;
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
  perform app.receivable_event(p_tenant, p_unit, r.id, 'payment_reversed', p.amount_cents, null, null, v_id, p_note);
  perform app.audit(p_tenant, 'receivable_reversed', 'receivables', r.id::text, null, null, 'baixa estornada');
  return jsonb_build_object('reversal', v_id, 'status', v_status, 'paid_cents', v_paid, 'replayed', false);
end $$;

-- ───────────────────────── cancelar e reagendar ─────────────────────────
drop function public.cancel_receivable(uuid, uuid, uuid);
create function public.cancel_receivable(p_tenant uuid, p_unit uuid, p_receivable uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare r public.receivables;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_reason is null or length(btrim(p_reason)) not between 3 and 200 then
    raise exception 'a reason is required' using errcode = '22023';
  end if;
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_receivable for update;
  if not found then raise exception 'unknown receivable' using errcode = '22023'; end if;
  if r.status = 'cancelled' then return; end if;
  if r.paid_cents > 0 then
    raise exception 'reverse the payments before cancelling' using errcode = '23514';
  end if;
  update public.receivables set status = 'cancelled', cancelled_at = now(), cancel_reason = btrim(p_reason)
   where tenant_id = p_tenant and id = r.id;
  perform app.receivable_event(p_tenant, p_unit, r.id, 'cancelled', r.total_cents, null, null, null, btrim(p_reason));
  perform app.audit(p_tenant, 'receivable_cancelled', 'receivables', r.id::text, null, null, 'recebível cancelado');
end $$;

-- cancela todas as parcelas do plano; recusa se alguma já recebeu (estorne antes)
create function public.cancel_receivable_plan(p_tenant uuid, p_unit uuid, p_plan uuid, p_reason text) returns int
language plpgsql security definer set search_path = '' as
$$
declare r public.receivables; v_n int := 0;
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_reason is null or length(btrim(p_reason)) not between 3 and 200 then
    raise exception 'a reason is required' using errcode = '22023';
  end if;
  if not exists (select 1 from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.plan_id = p_plan) then
    raise exception 'unknown plan' using errcode = '22023';
  end if;
  for r in select * from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.plan_id = p_plan
           order by x.installment_no for update loop
    if r.status = 'cancelled' then continue; end if;
    if r.paid_cents > 0 then
      raise exception 'reverse the payments before cancelling' using errcode = '23514';
    end if;
    update public.receivables set status = 'cancelled', cancelled_at = now(), cancel_reason = btrim(p_reason)
     where tenant_id = p_tenant and id = r.id;
    perform app.receivable_event(p_tenant, p_unit, r.id, 'cancelled', r.total_cents, null, null, null, btrim(p_reason));
    v_n := v_n + 1;
  end loop;
  perform app.audit(p_tenant, 'receivable_plan_cancelled', 'receivables', p_plan::text, null, null, 'plano cancelado');
  return v_n;
end $$;

create function public.reschedule_receivable(p_tenant uuid, p_unit uuid, p_receivable uuid, p_due date, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare r public.receivables; v_today date := app.tenant_today(p_tenant);
begin
  perform app.finance_gate(p_tenant, p_unit, 'finance.write');
  if p_due is null or p_due < v_today - 366 or p_due > v_today + 3650 or p_reason is null
     or length(btrim(p_reason)) not between 3 and 200 then
    raise exception 'invalid reschedule' using errcode = '22023';
  end if;
  select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_receivable for update;
  if not found then raise exception 'unknown receivable' using errcode = '22023'; end if;
  if r.status not in ('open', 'partial') then
    raise exception 'only an open receivable is rescheduled' using errcode = '23514';
  end if;
  if r.due_on = p_due then return; end if;
  update public.receivables set due_on = p_due where tenant_id = p_tenant and id = r.id;
  perform app.receivable_event(p_tenant, p_unit, r.id, 'rescheduled', null, r.due_on, p_due, null, btrim(p_reason));
  perform app.audit(p_tenant, 'receivable_rescheduled', 'receivables', r.id::text, null, null, 'vencimento alterado');
end $$;

-- orçamento aprovado cancelado: sem baixa, as cobranças dele caem juntas; com baixa, o cancelamento é recusado
create function app.guard_quote_receivables() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare r public.receivables;
begin
  if new.status = 'cancelled' and old.status = 'approved' then
    if exists (select 1 from public.receivables x where x.tenant_id = new.tenant_id and x.unit_id = new.unit_id
               and x.source_type = 'quote' and x.source_id = new.id and x.status <> 'cancelled' and x.paid_cents > 0) then
      raise exception 'reverse the payments of this quote before cancelling it' using errcode = '23514';
    end if;
    for r in select * from public.receivables x where x.tenant_id = new.tenant_id and x.unit_id = new.unit_id
             and x.source_type = 'quote' and x.source_id = new.id and x.status <> 'cancelled' for update loop
      perform app.grant_write('receivables', r.id, 'update');
      update public.receivables set status = 'cancelled', cancelled_at = now(), cancel_reason = 'orçamento cancelado'
       where tenant_id = r.tenant_id and id = r.id;
      perform app.require_grant_used('receivables', r.id, 'update');
      perform app.receivable_event(r.tenant_id, r.unit_id, r.id, 'cancelled', r.total_cents, null, null, null, 'orçamento cancelado', true);
    end loop;
  end if;
  return new;
end $$;
revoke all on function app.guard_quote_receivables() from public, anon, authenticated;
create trigger r_receivables after update on public.quotes
  for each row when (new.status = 'cancelled' and old.status = 'approved') execute function app.guard_quote_receivables();

-- ───────────────────────── leitura: visão, histórico, relatório e conferência ─────────────────────────
create or replace function public.receivables_overview(p_tenant uuid, p_unit uuid, p_status text default null, p_limit int default 100)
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
    'items', coalesce((select jsonb_agg(to_jsonb(x) order by x.due_on, x.created_at, x.installment_no) from (
        select r.id, r.plan_id, r.installment_no, r.installments, r.source_type, r.source_id, r.kind, r.title, r.customer_id,
               r.total_cents, r.paid_cents, r.currency, r.due_on, r.status, r.cancel_reason,
               (r.status in ('open', 'partial') and r.due_on < v_today) as overdue, r.created_at
        from public.receivables r
        where r.tenant_id = p_tenant and r.unit_id = p_unit
          and (p_status is null or (p_status = 'overdue' and r.status in ('open', 'partial') and r.due_on < v_today)
               or r.status = p_status)
        order by r.due_on, r.created_at, r.installment_no limit least(greatest(coalesce(p_limit, 100), 1), 500)) x), '[]'::jsonb));
end $$;

create function public.receivable_history(p_tenant uuid, p_unit uuid, p_receivable uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  return coalesce((select jsonb_agg(jsonb_build_object('kind', e.kind, 'amount_cents', e.amount_cents, 'due_before', e.due_before,
           'due_after', e.due_after, 'payment_id', e.payment_id, 'reason', e.reason, 'created_at', e.created_at, 'created_by', e.created_by)
           order by e.created_at, e.id)
         from public.receivable_events e
         where e.tenant_id = p_tenant and e.unit_id = p_unit and e.receivable_id = p_receivable), '[]'::jsonb);
end $$;

-- Relatório: envelhecimento do que está em aberto, inadimplência, recebido por meio e previsto no período.
create function public.receivables_report(p_tenant uuid, p_unit uuid, p_from date default null, p_to date default null) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_today date := app.tenant_today(p_tenant); v_from date := coalesce(p_from, v_today - 29); v_to date := coalesce(p_to, v_today);
  v_open bigint; v_over bigint;
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  if v_from > v_to or v_to - v_from > 1830 then raise exception 'invalid period' using errcode = '22023'; end if;
  select coalesce(sum(r.total_cents - r.paid_cents), 0),
         coalesce(sum(r.total_cents - r.paid_cents) filter (where r.due_on < v_today), 0)
    into v_open, v_over
    from public.receivables r where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status in ('open', 'partial');
  return jsonb_build_object(
    'period', jsonb_build_object('from', v_from, 'to', v_to), 'today', v_today,
    'open_cents', v_open, 'overdue_cents', v_over,
    -- inadimplência em pontos-base sobre o que está em aberto
    'overdue_bps', case when v_open = 0 then 0 else (v_over * 10000 / v_open)::int end,
    'aging', (select jsonb_build_object(
        'current', coalesce(sum(r.total_cents - r.paid_cents) filter (where r.due_on >= v_today), 0),
        'd1_30', coalesce(sum(r.total_cents - r.paid_cents) filter (where v_today - r.due_on between 1 and 30), 0),
        'd31_60', coalesce(sum(r.total_cents - r.paid_cents) filter (where v_today - r.due_on between 31 and 60), 0),
        'd61_90', coalesce(sum(r.total_cents - r.paid_cents) filter (where v_today - r.due_on between 61 and 90), 0),
        'd90_plus', coalesce(sum(r.total_cents - r.paid_cents) filter (where v_today - r.due_on > 90), 0))
      from public.receivables r where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status in ('open', 'partial')),
    'due_in_period_cents', (select coalesce(sum(r.total_cents - r.paid_cents), 0) from public.receivables r
        where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status in ('open', 'partial') and r.due_on between v_from and v_to),
    'received_by_method', coalesce((select jsonb_object_agg(m.method, m.net) from (
        select p.method, sum(case when p.kind = 'payment' then p.amount_cents else -p.amount_cents end) as net
        from public.receivable_payments p
        where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to group by p.method) m), '{}'::jsonb),
    'received_cents', (select coalesce(sum(case when p.kind = 'payment' then p.amount_cents else -p.amount_cents end), 0)
        from public.receivable_payments p
        where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to),
    'top_overdue', coalesce((select jsonb_agg(to_jsonb(t) order by t.cents desc, t.customer_id) from (
        select r.customer_id, sum(r.total_cents - r.paid_cents) as cents, count(*) as installments
        from public.receivables r
        where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status in ('open', 'partial') and r.due_on < v_today
          and r.customer_id is not null
        group by r.customer_id order by sum(r.total_cents - r.paid_cents) desc, r.customer_id limit 10) t), '[]'::jsonb));
end $$;

-- Conferência interna: valor recebido do recebível = baixas - estornos, e cada baixa tem o lançamento certo no ledger.
create function public.receivables_integrity(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_bad jsonb;
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  select coalesce(jsonb_agg(x.id), '[]'::jsonb) into v_bad from (
    select r.id from public.receivables r
    where r.tenant_id = p_tenant and r.unit_id = p_unit
      and (r.paid_cents <> coalesce((select sum(case when p.kind = 'payment' then p.amount_cents else -p.amount_cents end)
                                     from public.receivable_payments p
                                     where p.tenant_id = r.tenant_id and p.receivable_id = r.id), 0)
           or exists (select 1 from public.receivable_payments p join public.ledger_entries l
                        on l.tenant_id = p.tenant_id and l.unit_id = p.unit_id and l.id = p.ledger_entry_id
                      where p.tenant_id = r.tenant_id and p.receivable_id = r.id
                        and (l.amount_cents <> p.amount_cents or l.currency <> r.currency
                             or l.direction <> case when p.kind = 'payment' then 'in' else 'out' end)))) x;
  return jsonb_build_object('checked', (select count(*) from public.receivables r where r.tenant_id = p_tenant and r.unit_id = p_unit),
                            'inconsistent', v_bad);
end $$;

revoke all on function public.open_receivable_plan(uuid, uuid, text, uuid, text, text, bigint, date[], bigint[], uuid),
  public.cancel_receivable(uuid, uuid, uuid, text),
  public.cancel_receivable_plan(uuid, uuid, uuid, text),
  public.reschedule_receivable(uuid, uuid, uuid, date, text),
  public.receivable_history(uuid, uuid, uuid),
  public.receivables_report(uuid, uuid, date, date),
  public.receivables_integrity(uuid, uuid) from public, anon, authenticated;
grant execute on function public.open_receivable_plan(uuid, uuid, text, uuid, text, text, bigint, date[], bigint[], uuid),
  public.cancel_receivable(uuid, uuid, uuid, text),
  public.cancel_receivable_plan(uuid, uuid, uuid, text),
  public.reschedule_receivable(uuid, uuid, uuid, date, text),
  public.receivable_history(uuid, uuid, uuid),
  public.receivables_report(uuid, uuid, date, date),
  public.receivables_integrity(uuid, uuid) to authenticated;

-- A cópia da empresa leva também o histórico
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
    ('receivable_events', 'uuid', '{}'),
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
