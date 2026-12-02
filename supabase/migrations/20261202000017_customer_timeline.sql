-- Onda 3, fatia 9: ficha única do cliente (linha do tempo).
-- O que o mercado entrega: CRMs mostram a «timeline» do contato, mas só do que o próprio CRM guarda; sistemas de clínica ou
-- de oficina mostram o histórico do atendimento sem as conversas e os orçamentos. Aqui uma só linha do tempo reúne
-- cadastro, responsáveis, consentimentos, pedidos, orçamentos, agendamentos, ordens de serviço e conversas.
-- Roda com o papel de quem consulta (security invoker): cada pessoa só vê o que a carteira e as permissões dela deixam
-- ver, inclusive por unidade. O que ela não pode ler simplesmente não aparece, sem aviso de que existe.

create index service_requests_customer_time_idx on public.service_requests (tenant_id, customer_id, created_at desc);
create index quotes_customer_time_idx on public.quotes (tenant_id, customer_id, created_at desc);
create index bookings_customer_time_idx on public.bookings (tenant_id, customer_id, starts_at desc);
create index work_orders_customer_time_idx on public.work_orders (tenant_id, customer_id, created_at desc);
create index conversations_customer_time_idx on public.conversations (tenant_id, customer_id, created_at desc);
create index consent_records_customer_time_idx on public.consent_records (tenant_id, customer_id, recorded_at desc);

create function public.customer_timeline(p_tenant uuid, p_customer uuid, p_before timestamptz default null, p_limit integer default 50)
returns table (at timestamptz, kind text, ref_id uuid, detail text, status text, amount_cents bigint, unit_id uuid)
language plpgsql stable security invoker set search_path = '' as
$$
declare v_limit integer := least(greatest(coalesce(p_limit, 50), 1), 200);
begin
  if not exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer) then
    return;
  end if;
  return query
  select * from (
    select c.created_at, 'customer'::text, c.id, c.name, c.status, null::bigint, null::uuid
      from public.customers c where c.tenant_id = p_tenant and c.id = p_customer
    union all
    select r.created_at, 'responsible', r.membership_id, null, null, null::bigint, null::uuid
      from public.customer_relationships r where r.tenant_id = p_tenant and r.customer_id = p_customer
    union all
    select k.recorded_at, 'consent', k.id, k.purpose || ' / ' || k.channel, case when k.granted then 'granted' else 'denied' end, null::bigint, null::uuid
      from public.consent_records k where k.tenant_id = p_tenant and k.customer_id = p_customer
    union all
    select s.created_at, 'request', s.id, s.summary, s.status, null::bigint, s.unit_id
      from public.service_requests s where s.tenant_id = p_tenant and s.customer_id = p_customer
    union all
    select q.created_at, 'quote', q.id, q.currency, q.status, q.total_cents, q.unit_id
      from public.quotes q where q.tenant_id = p_tenant and q.customer_id = p_customer
    union all
    select b.starts_at, 'booking', b.id, null, b.status, null::bigint, b.unit_id
      from public.bookings b where b.tenant_id = p_tenant and b.customer_id = p_customer
    union all
    select w.created_at, 'work_order', w.id, null, w.status, null::bigint, w.unit_id
      from public.work_orders w where w.tenant_id = p_tenant and w.customer_id = p_customer
    union all
    select v.created_at, 'conversation', v.id, v.channel, v.status, null::bigint, v.unit_id
      from public.conversations v where v.tenant_id = p_tenant and v.customer_id = p_customer
  ) t (at, kind, ref_id, detail, status, amount_cents, unit_id)
  where p_before is null or t.at < p_before
  order by t.at desc, t.kind, t.ref_id
  limit v_limit;
end $$;

grant execute on function public.customer_timeline(uuid, uuid, timestamptz, integer) to authenticated;
