-- A4: financeiro ligado ao cliente e relatório de caixa.
-- risco: duas funções novas, somente de leitura (stable); não alteram dados nem concedem privilégio de tabela. Exigem leitura do financeiro da unidade.
-- customer_finance: o que o cliente deve, pagou e recebeu de nota, na ficha (inclui cadastros unidos ao cliente).
create function public.customer_finance(p_tenant uuid, p_unit uuid, p_customer uuid) returns jsonb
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
                             where p.tenant_id = p_tenant and p.unit_id = p_unit and p.kind = 'payment' and q.customer_id = any (v_group)))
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
revoke all on function public.customer_finance(uuid, uuid, uuid) from public, anon, authenticated;
grant execute on function public.customer_finance(uuid, uuid, uuid) to authenticated;

-- cash_report: caixa do período (entradas, estornos, taxas do provedor) e previsão de recebimento por semana.
create function public.cash_report(p_tenant uuid, p_unit uuid, p_from date default null, p_to date default null) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_today date; v_from date; v_to date;
  v_tz text := coalesce((select t.timezone from public.tenants t where t.id = p_tenant), 'America/Sao_Paulo');
begin
  if p_unit is null or not app.has_perm(p_tenant, 'finance.read', p_unit) or not app.module_enabled(p_tenant, 'finance') then
    raise exception 'permission finance.read required' using errcode = '42501';
  end if;
  v_today := app.tenant_today(p_tenant);
  v_from := coalesce(p_from, v_today - 29);
  v_to := coalesce(p_to, v_today);
  if v_from > v_to or v_to - v_from > 366 then raise exception 'invalid period' using errcode = '22023'; end if;
  return jsonb_build_object(
    'period', jsonb_build_object('from', v_from, 'to', v_to), 'today', v_today,
    'received_cents', (select coalesce(sum(p.amount_cents) filter (where p.kind = 'payment'), 0)
                         from public.receivable_payments p where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to),
    'reversed_cents', (select coalesce(sum(p.amount_cents) filter (where p.kind = 'reversal'), 0)
                         from public.receivable_payments p where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to),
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
    'by_method', coalesce((select jsonb_agg(to_jsonb(m) order by m.method) from (
        select p.method,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'payment'), 0) as received_cents,
               coalesce(sum(p.amount_cents) filter (where p.kind = 'reversal'), 0) as reversed_cents
          from public.receivable_payments p
         where p.tenant_id = p_tenant and p.unit_id = p_unit and p.received_on between v_from and v_to
         group by p.method) m), '[]'::jsonb),
    'overdue_cents', (select coalesce(sum(r.total_cents - r.paid_cents), 0) from public.receivables r
                       where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status in ('open', 'partial') and r.due_on < v_today),
    'forecast', coalesce((select jsonb_agg(to_jsonb(w) order by w.week_start) from (
        select date_trunc('week', r.due_on::timestamp)::date as week_start, sum(r.total_cents - r.paid_cents) as cents, count(*) as installments
          from public.receivables r
         where r.tenant_id = p_tenant and r.unit_id = p_unit and r.status in ('open', 'partial')
           and r.due_on >= v_today and r.due_on < v_today + 56
         group by 1) w), '[]'::jsonb));
end $$;
revoke all on function public.cash_report(uuid, uuid, date, date) from public, anon, authenticated;
grant execute on function public.cash_report(uuid, uuid, date, date) to authenticated;
