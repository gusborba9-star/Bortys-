-- Canal operacional do cliente por link: o cliente acompanha e participa da operação sem entrar no ambiente administrativo.
--
-- Sobre a Central de Links (20261216200000), que já dá o contrato comum (código de 256 bits, só o resumo guardado, poder
-- declarado por tipo, vencimento, revogação, resposta uniforme, limites, histórico imutável), esta migration acrescenta:
--   1. Andamento da ordem: atualizações publicadas pela equipe (status, nota, conclusão), documentos COMPARTILHADOS (só os
--      metadados de anexos já limpos; os bytes dependem do armazenamento privado, ver docs), linha do tempo única para o cliente.
--   2. Pedidos ao cliente: informação ou aprovação. Cada pedido nasce com o PRÓPRIO link de resposta (poder `respond`, assunto =
--      aquele pedido): o link de acompanhamento só lê; quem responde usa um link que só responde àquele pedido, uma vez.
--   3. Agendamento por link (`booking_change`, poder `manage`): ver, remarcar e cancelar a própria reserva, sobre a MESMA agenda
--      (app.slot_fits, restrição de conflito da reserva); nada de segunda agenda. Regras de antecedência e de remarcações por unidade.
--   4. Comunicação independente de provedor: fila de mensagens (e-mail, WhatsApp, SMS) com tentativas, recuo, reprocessamento,
--      relato de entrega e opt-out por canal. "Gerar/copiar link" nunca vira "enviado": só o relato do provedor muda o estado.
--      Esta migration NÃO envia nada: não existe provedor, credencial nem contrato; o trabalhador reivindica e relata.
--
-- risco: aditiva (tabelas e funções novas, três features). Recria app.guard_booking só para aceitar o sinal do próprio link
-- (remarcar/cancelar uma reserva confirmada, sem mudar mais nada). Substitui o guarda do histórico de eventos do link para permitir a
-- limpeza do texto do cliente na exclusão do titular. Funções novas para `anon`: link_answer, link_booking_slots,
-- link_booking_change, link_booking_cancel (as leituras entram em link_view, já exposto). Para desfazer:
-- supabase/rollbacks/20261217100000_customer_channel_links.down.sql.

insert into public.features (key, module_key, name, description, default_on) values
  ('service.order_channel', 'service', 'Canal da ordem com o cliente',
   'Publicar andamento, pedir informação ou aprovação ao cliente e compartilhar documentos pela ordem, por links com poderes separados', true),
  ('service.booking_link', 'scheduling', 'Remarcar e cancelar pelo cliente',
   'Dar ao cliente um link para ver, remarcar ou cancelar o próprio horário, dentro das regras da empresa', true),
  ('service.customer_messages', 'service', 'Mensagens transacionais ao cliente',
   'Fila de mensagens ao cliente por e-mail, WhatsApp ou SMS, com tentativas, relato de entrega e opt-out', true);

-- ── Ajustes na Central de Links (migração 20261216200000, já integrada e por isso não editada) ──
-- O canal do cliente acrescenta tipos de link, poderes, assuntos e eventos; as funções abaixo ganham os ramos novos.
do $$
declare c record;
begin
  for c in select conname from pg_catalog.pg_constraint
            where conrelid = 'public.document_links'::regclass and contype = 'c'
              and (pg_get_constraintdef(oid) like '%order_tracking%' or pg_get_constraintdef(oid) like '%receivable%'
                   or pg_get_constraintdef(oid) like '%''pay''%' or pg_get_constraintdef(oid) like '%charge_payment%'
                   or pg_get_constraintdef(oid) like '%amount_cents%') loop
    execute format('alter table public.document_links drop constraint %I', c.conname);
  end loop;
end $$;
alter table public.document_links
  add constraint document_links_kind_check check (kind in ('charge_payment', 'order_tracking', 'order_response', 'booking_change')),
  add constraint document_links_power_check check (power in ('view', 'pay', 'respond', 'manage')),
  add constraint document_links_subject_type_check check (subject_type in ('receivable', 'work_order', 'order_request', 'booking')),
  add constraint document_links_kind_power_subject_check check ((kind = 'charge_payment' and power = 'pay' and subject_type = 'receivable')
      or (kind = 'order_tracking' and power = 'view' and subject_type = 'work_order')
      or (kind = 'order_response' and power = 'respond' and subject_type = 'order_request')
      or (kind = 'booking_change' and power = 'manage' and subject_type = 'booking')),
  add constraint document_links_amount_kind_check check (amount_cents is null or kind = 'charge_payment');
do $$
declare c record;
begin
  for c in select conname from pg_catalog.pg_constraint
            where conrelid = 'public.document_link_events'::regclass and contype = 'c' and pg_get_constraintdef(oid) like '%link_created%' loop
    execute format('alter table public.document_link_events drop constraint %I', c.conname);
  end loop;
end $$;
alter table public.document_link_events add constraint document_link_events_kind_check check (kind in ('link_created', 'link_opened', 'link_shared',
  'link_revoked', 'link_unavailable', 'payment_requested', 'customer_message', 'request_answered', 'booking_rescheduled', 'message_queued', 'booking_cancelled'));

-- Pontos de extensão do canal do cliente (a migration seguinte os redefine). Aqui nascem inertes: um tipo que ainda não tem
-- leitura devolve "indisponível" e a ordem não ganha seção extra.
create function app.link_view_ext(p_link uuid, p_tenant uuid, p_unit uuid, p_kind text, p_subject uuid, p_expires timestamptz, p_company text)
returns jsonb language sql stable security definer set search_path = '' as
$$ select pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable') $$;
revoke all on function app.link_view_ext(uuid, uuid, uuid, text, uuid, timestamptz, text) from public, anon, authenticated;
create function app.link_order_channel(p_link uuid, p_tenant uuid, p_unit uuid, p_order uuid) returns jsonb
language sql stable security definer set search_path = '' as
$$ select '{}'::jsonb $$;
revoke all on function app.link_order_channel(uuid, uuid, uuid, uuid) from public, anon, authenticated;

create or replace function app.document_gate(p_tenant uuid, p_unit uuid, p_kind text, p_write boolean) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null then raise exception 'unit required' using errcode = '42501'; end if;
  if p_kind = 'charge_payment' then
    perform app.finance_gate(p_tenant, p_unit, case when p_write then 'finance.write' else 'finance.read' end);
  elsif p_kind = 'order_tracking' then
    if not app.module_enabled(p_tenant, 'service')
       or not app.has_perm(p_tenant, case when p_write then 'workorders.write' else 'workorders.read' end, p_unit) then
      raise exception 'permission workorders required' using errcode = '42501';
    end if;
  elsif p_kind = 'order_response' then
    if not app.module_enabled(p_tenant, 'service')
       or not app.has_perm(p_tenant, case when p_write then 'workorders.write' else 'workorders.read' end, p_unit) then
      raise exception 'permission workorders required' using errcode = '42501';
    end if;
  elsif p_kind = 'booking_change' then
    if not app.module_enabled(p_tenant, 'scheduling')
       or not app.has_perm(p_tenant, case when p_write then 'schedule.write' else 'schedule.read' end, p_unit) then
      raise exception 'permission schedule required' using errcode = '42501';
    end if;
  else
    raise exception 'unknown link kind' using errcode = '22023';
  end if;
end $$;

revoke all on function app.document_gate(uuid, uuid, text, boolean) from public, anon, authenticated;

create or replace function app.document_link_context(p_token text)
returns table (link_id uuid, tenant_id uuid, unit_id uuid, kind text, power text, subject_id uuid, amount_cents bigint,
               expires_at timestamptz, ok boolean, why text)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.document_links; v_why text;
begin
  select * into l from public.document_links where token_hash = app.closing_text_hash(p_token);
  if not found then return; end if;
  v_why := case
    when l.state <> 'active' then 'revoked'
    when l.expires_at <= now() then 'expired'
    when not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active') then 'unavailable'
    when not exists (select 1 from public.units u where u.tenant_id = l.tenant_id and u.id = l.unit_id and u.state = 'active' and not u.account_blocked) then 'unavailable'
    when not app.feature_effective(l.tenant_id, case l.kind when 'charge_payment' then 'finance.charge_link' when 'order_tracking' then 'service.order_tracking'
                                                         when 'order_response' then 'service.order_channel' when 'booking_change' then 'service.booking_link' else 'none.unknown' end) then 'unavailable'
    else null end;
  return query select l.id, l.tenant_id, l.unit_id, l.kind, l.power, l.subject_id, l.amount_cents, l.expires_at, v_why is null, v_why;
end $$;

revoke all on function app.document_link_context(text) from public, anon, authenticated;

create or replace function public.acceptance_request_payment(p_token text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; r public.receivables; v jsonb;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_write_guard('acceptance_pay:all', 300);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select * into c from app.closing_link_context(p_token);
  if c.link_id is null then
    perform app.public_write_guard('acceptance_pay:unknown', 60);
    return v_unavailable;
  end if;
  perform app.public_write_guard('acceptance_pay:' || c.link_id::text, 10);
  if not c.ok then return v_unavailable; end if;
  perform app.lock_tenant(c.tenant_id);
  select * into r from public.receivables x
   where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.source_type = 'quote' and x.source_id = c.quote_id
     and x.kind = 'deposit' for update;
  if not found then return pg_catalog.jsonb_build_object('ok', false, 'error', 'no_deposit'); end if;
  v := app.link_payment_attempt(r, c.link_id::text, p_key, null, least(c.expires_at, now() + interval '3 days'));
  if v ->> 'state' = 'requested' then
    perform app.closing_event(r.tenant_id, r.unit_id, c.quote_id, c.proposal_id, 'payment_requested', 'customer',
      pg_catalog.jsonb_build_object('attempt', v ->> 'attempt', 'amount_cents', (v ->> 'amount_cents')::bigint));
  end if;
  return v - 'attempt' - 'amount_cents';
end $$;


create or replace function public.create_document_link(p_tenant uuid, p_unit uuid, p_kind text, p_subject uuid, p_days int default null,
                                            p_amount bigint default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  v_days int; v_token text; v_id uuid; v_exp timestamptz; r public.receivables; w public.work_orders;
begin
  if p_kind is null or p_kind not in ('charge_payment', 'order_tracking') then
    raise exception 'this kind is created by its own function' using errcode = '22023';
  end if;
  perform app.document_gate(p_tenant, p_unit, p_kind, true);
  perform app.require_feature(p_tenant, case p_kind when 'charge_payment' then 'finance.charge_link' else 'service.order_tracking' end);
  perform app.lock_tenant(p_tenant);
  v_days := coalesce(p_days, case p_kind when 'charge_payment' then 7 else 30 end);
  if v_days not between 1 and 90 or (p_kind = 'order_tracking' and p_amount is not null)
     or (p_amount is not null and p_amount not between 1 and 1000000000000) then
    raise exception 'invalid link' using errcode = '22023';
  end if;
  if p_kind = 'charge_payment' then
    select * into r from public.receivables x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_subject for update;
    if not found then raise exception 'unknown receivable' using errcode = '22023'; end if;
    if r.status not in ('open', 'partial') then raise exception 'receivable is closed' using errcode = '55000'; end if;
    if p_amount is not null and p_amount > r.total_cents - r.paid_cents then
      raise exception 'amount exceeds the balance' using errcode = '23514';
    end if;
  else
    select * into w from public.work_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_subject for update;
    if not found or w.status = 'cancelled' then raise exception 'unknown or cancelled work order' using errcode = '22023'; end if;
  end if;
  if (select count(*) from public.document_links x where x.tenant_id = p_tenant and x.subject_id = p_subject and x.state = 'active'
        and x.expires_at > now()) >= 5 then
    raise exception 'too many active links for this subject' using errcode = '53400';
  end if;
  v_token := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
  v_exp := now() + make_interval(days => v_days);
  insert into public.document_links (tenant_id, unit_id, kind, power, subject_type, subject_id, token_hash, expires_at, amount_cents, created_by)
  values (p_tenant, p_unit, p_kind, case p_kind when 'charge_payment' then 'pay' else 'view' end,
          case p_kind when 'charge_payment' then 'receivable' else 'work_order' end, p_subject,
          app.closing_text_hash(v_token), v_exp, p_amount, app.uid()) returning id into v_id;
  perform app.document_event(p_tenant, v_id, 'link_created', 'staff', pg_catalog.jsonb_build_object('expires_at', v_exp, 'amount_cents', p_amount));
  return pg_catalog.jsonb_build_object('link_id', v_id, 'token', v_token, 'expires_at', v_exp, 'kind', p_kind);
end $$;


create or replace function public.document_links_list(p_tenant uuid, p_unit uuid, p_kind text default null, p_subject uuid default null)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_kinds text[]; k text;
begin
  v_kinds := '{}';
  foreach k in array array['charge_payment', 'order_tracking', 'order_response', 'booking_change'] loop
    if p_kind is null or p_kind = k then
      begin
        perform app.document_gate(p_tenant, p_unit, k, false);
        v_kinds := array_append(v_kinds, k);
      exception when insufficient_privilege then
        if p_kind = k then raise; end if;
      end;
    end if;
  end loop;
  if cardinality(v_kinds) = 0 then raise exception 'permission required' using errcode = '42501'; end if;
  return coalesce((
    select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object(
      'id', l.id, 'kind', l.kind, 'power', l.power, 'subject', l.subject_id, 'amount_cents', l.amount_cents,
      'state', case when l.state = 'revoked' then 'revoked' when l.expires_at <= now() then 'expired' else 'active' end,
      'created_at', l.created_at, 'expires_at', l.expires_at, 'views', l.view_count, 'opened_at', l.opened_at,
      'blocked_count', l.blocked_count, 'shares', l.share_count, 'last_shared_how', l.last_shared_how, 'last_shared_at', l.last_shared_at,
      'revoked_reason', l.revoked_reason,
      'messages', (select count(*) from public.document_link_events e where e.tenant_id = l.tenant_id and e.link_id = l.id and e.kind = 'customer_message'),
      'payment_requests', (select count(*) from public.document_link_events e where e.tenant_id = l.tenant_id and e.link_id = l.id and e.kind = 'payment_requested'))
      order by l.created_at desc, l.id)
    from public.document_links l
    where l.tenant_id = p_tenant and l.unit_id = p_unit and l.kind = any (v_kinds) and (p_subject is null or l.subject_id = p_subject)), '[]'::jsonb);
end $$;


create or replace function public.links_overview(p_tenant uuid, p_unit uuid, p_limit int default 100) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_acc boolean; v_chg boolean; v_ord boolean; v_bk boolean; v_lim int := least(greatest(coalesce(p_limit, 100), 1), 200);
begin
  v_acc := p_unit is not null and app.module_enabled(p_tenant, 'sales') and app.has_perm(p_tenant, 'quotes.read', p_unit);
  v_chg := p_unit is not null and app.module_enabled(p_tenant, 'finance') and app.has_perm(p_tenant, 'finance.read', p_unit);
  v_ord := p_unit is not null and app.module_enabled(p_tenant, 'service') and app.has_perm(p_tenant, 'workorders.read', p_unit);
  v_bk := p_unit is not null and app.module_enabled(p_tenant, 'scheduling') and app.has_perm(p_tenant, 'schedule.read', p_unit);
  if not (v_acc or v_chg or v_ord or v_bk) then raise exception 'permission required' using errcode = '42501'; end if;
  return coalesce((select pg_catalog.jsonb_agg(row_to_json(u)::jsonb order by u.created_at desc, u.id) from (
    select * from (
      select l.id, 'acceptance'::text as kind, 'accept'::text as power, p.quote_id as subject, null::bigint as amount_cents,
             case when l.state = 'revoked' then 'revoked' when exists (select 1 from public.acceptances a where a.tenant_id = l.tenant_id and a.proposal_id = l.proposal_id) then 'used'
                  when p.state <> 'current' then 'closed' when l.expires_at <= now() then 'expired' else 'active' end as state,
             l.created_at, l.expires_at, l.view_count as views, l.blocked_count,
             (select count(*) from public.closing_events e where e.tenant_id = l.tenant_id and e.proposal_id = l.proposal_id and e.kind = 'link_shared')::int as shares
        from public.acceptance_links l join public.quote_proposals p on p.tenant_id = l.tenant_id and p.id = l.proposal_id
       where v_acc and l.tenant_id = p_tenant and l.unit_id = p_unit
      union all
      select d.id, d.kind, d.power, d.subject_id, d.amount_cents,
             case when d.state = 'revoked' then 'revoked' when d.expires_at <= now() then 'expired' else 'active' end,
             d.created_at, d.expires_at, d.view_count, d.blocked_count, d.share_count
        from public.document_links d
       where d.tenant_id = p_tenant and d.unit_id = p_unit
         and ((d.kind = 'charge_payment' and v_chg) or (d.kind in ('order_tracking', 'order_response') and v_ord) or (d.kind = 'booking_change' and v_bk))
    ) x order by created_at desc, id limit v_lim) u), '[]'::jsonb);
end $$;


create or replace function public.link_view(p_token text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; r public.receivables; w public.work_orders; a public.payment_attempts; v_company text; v_provider boolean; v_lines jsonb;
  v_start timestamptz; v_end timestamptz; v_hired_by text; v_hired_at timestamptz; v_quote public.quotes; v_total bigint; v_paid bigint; v_open_links int;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_read_guard('link:all', 3000);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' then
    perform app.public_read_guard('link:unknown', 60);
    return v_unavailable;
  end if;
  select * into c from app.document_link_context(p_token);
  perform app.public_read_guard(case when c.link_id is not null then 'link:' || c.link_id::text else 'link:unknown' end,
                                case when c.link_id is not null then 120 else 60 end);
  if c.link_id is null then return v_unavailable; end if;
  if not c.ok then
    perform app.document_link_blocked(c.tenant_id, c.link_id, c.why);
    return v_unavailable;
  end if;
  update public.document_links set view_count = view_count + 1, opened_at = coalesce(opened_at, now()) where tenant_id = c.tenant_id and id = c.link_id;
  if (select opened_at is not null and view_count = 1 from public.document_links where tenant_id = c.tenant_id and id = c.link_id) then
    perform app.document_event(c.tenant_id, c.link_id, 'link_opened', 'customer');
  end if;
  select t.name into v_company from public.tenants t where t.id = c.tenant_id;

  if c.kind = 'charge_payment' then
    select * into r from public.receivables x where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.id = c.subject_id;
    if not found or r.status = 'cancelled' then return v_unavailable; end if;
    select * into a from public.payment_attempts x where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id and x.receivable_id = r.id
     order by x.created_at desc, x.id desc limit 1;
    select exists (select 1 from public.provider_accounts x where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id
                    and x.channel = 'payments' and x.status = 'active' and x.mode in ('simulator', 'sandbox')) into v_provider;
    return pg_catalog.jsonb_build_object('ok', true, 'kind', 'charge_payment', 'company', v_company, 'expires_at', c.expires_at,
      'title', r.title, 'state', r.status, 'currency', r.currency, 'due_on', r.due_on, 'total_cents', r.total_cents, 'paid_cents', r.paid_cents,
      'balance_cents', r.total_cents - r.paid_cents,
      'pay_cents', case when r.status = 'paid' then 0 when c.amount_cents is null then r.total_cents - r.paid_cents else least(c.amount_cents, r.total_cents - r.paid_cents) end,
      'partial', c.amount_cents is not null and c.amount_cents < r.total_cents - r.paid_cents,
      'provider', case when v_provider then 'ready' else 'missing' end,
      'attempt', case when a.id is null then null else pg_catalog.jsonb_build_object(
        'status', a.status, 'live', a.status in ('created', 'pending') and (a.expires_at is null or a.expires_at > now()),
        'checkout_url', case when a.status = 'pending' and (a.expires_at is null or a.expires_at > now()) then a.checkout_url end,
        'expires_at', a.expires_at) end);
  end if;

  if c.kind <> 'order_tracking' then
    return app.link_view_ext(c.link_id, c.tenant_id, c.unit_id, c.kind, c.subject_id, c.expires_at, v_company);
  end if;
  -- order_tracking: só o que o cliente já conhece ou precisa saber; nada de custo, margem, equipe, notas internas ou outros clientes
  select * into w from public.work_orders x where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.id = c.subject_id;
  if not found then return v_unavailable; end if;
  if w.quote_id is not null then
    select * into v_quote from public.quotes where tenant_id = w.tenant_id and unit_id = w.unit_id and id = w.quote_id;
    select pr.content -> 'lines' into v_lines from public.quote_proposals pr where pr.tenant_id = w.tenant_id and pr.quote_id = w.quote_id
      and pr.state in ('current', 'superseded') order by pr.version desc limit 1;
    select a2.signer_name, a2.accepted_at into v_hired_by, v_hired_at from public.acceptances a2 join public.quote_proposals pr on pr.tenant_id = a2.tenant_id and pr.id = a2.proposal_id
     where pr.tenant_id = w.tenant_id and pr.quote_id = w.quote_id order by a2.accepted_at desc limit 1;
  end if;
  if w.booking_id is not null then
    select b.starts_at, b.ends_at into v_start, v_end from public.bookings b where b.tenant_id = w.tenant_id and b.id = w.booking_id;
  end if;
  select coalesce(sum(x.total_cents), 0), coalesce(sum(x.paid_cents), 0) into v_total, v_paid from public.receivables x
   where x.tenant_id = w.tenant_id and x.unit_id = w.unit_id and x.status <> 'cancelled'
     and ((x.source_type = 'work_order' and x.source_id = w.id) or (w.quote_id is not null and x.source_type = 'quote' and x.source_id = w.quote_id));
  return pg_catalog.jsonb_build_object('ok', true, 'kind', 'order_tracking', 'company', v_company, 'expires_at', c.expires_at,
    'status', w.status, 'created_at', w.created_at,
    'hired', case when v_hired_at is null then null else pg_catalog.jsonb_build_object('by', v_hired_by, 'at', v_hired_at) end,
    'lines', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('description', e ->> 'description', 'quantity', e -> 'quantity'))
                       from pg_catalog.jsonb_array_elements(coalesce(v_lines, '[]'::jsonb)) e), '[]'::jsonb),
    'schedule', case when v_start is null then null else pg_catalog.jsonb_build_object('starts_at', v_start, 'ends_at', v_end) end,
    'finance', case when v_total = 0 then null else pg_catalog.jsonb_build_object('total_cents', v_total, 'paid_cents', v_paid, 'open_cents', greatest(v_total - v_paid, 0)) end,
    'messages', (select count(*) from public.document_link_events e where e.tenant_id = c.tenant_id and e.link_id = c.link_id and e.kind = 'customer_message'))
    || app.link_order_channel(c.link_id, w.tenant_id, w.unit_id, w.id);
end $$;



-- ───────────────────────── andamento da ordem ─────────────────────────

create table public.order_updates (
  tenant_id  uuid not null,
  unit_id    uuid not null,
  id         uuid not null default gen_random_uuid(),
  seq        bigint generated always as identity,
  order_id   uuid not null,
  kind       text not null check (kind in ('status', 'note', 'completion')),
  body       text not null check (length(btrim(body)) between 3 and 1000),
  status_to  text check (status_to is null or status_to ~ '^[a-z_]{2,30}$'),
  created_by uuid,
  created_at timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, order_id) references public.work_orders (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);
create index order_updates_order_idx on public.order_updates (tenant_id, order_id, seq);
create index order_updates_unit_idx on public.order_updates (tenant_id, unit_id);

create table public.order_requests (
  tenant_id    uuid not null,
  unit_id      uuid not null,
  id           uuid not null default gen_random_uuid(),
  order_id     uuid not null,
  link_id      uuid not null,
  kind         text not null check (kind in ('information', 'approval')),
  title        text not null check (length(btrim(title)) between 3 and 120),
  body         text not null check (length(btrim(body)) between 3 and 1500),
  amount_cents bigint check (amount_cents is null or amount_cents between 1 and 1000000000000),
  state        text not null default 'open' check (state in ('open', 'answered', 'approved', 'declined', 'cancelled')),
  expires_at   timestamptz not null,
  answer_text  text check (answer_text is null or length(answer_text) between 3 and 1000),
  answer_key   text check (answer_key is null or answer_key ~ '^[A-Za-z0-9_-]{22,64}$'),
  answered_at  timestamptz,
  cancel_reason text check (cancel_reason is null or length(cancel_reason) between 3 and 300),
  cancelled_at timestamptz,
  created_by   uuid,
  created_at   timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, link_id),
  foreign key (tenant_id, order_id) references public.work_orders (tenant_id, id),
  foreign key (tenant_id, link_id) references public.document_links (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  check (kind = 'approval' or amount_cents is null),
  check (state <> 'answered' or (kind = 'information' and answered_at is not null and answer_text is not null)),
  check (state not in ('approved', 'declined') or (kind = 'approval' and answered_at is not null)),
  check ((state = 'cancelled') = (cancelled_at is not null))
);
create index order_requests_order_idx on public.order_requests (tenant_id, order_id, created_at desc);
create index order_requests_unit_idx on public.order_requests (tenant_id, unit_id);

create table public.order_shared_items (
  tenant_id     uuid not null,
  unit_id       uuid not null,
  id            uuid not null default gen_random_uuid(),
  order_id      uuid not null,
  attachment_id uuid not null,
  shared_by     uuid,
  shared_at     timestamptz not null default now(),
  unshared_at   timestamptz,
  unshared_by   uuid,
  unshared_reason text check (unshared_reason is null or length(unshared_reason) between 3 and 300),
  primary key (tenant_id, id),
  foreign key (tenant_id, order_id) references public.work_orders (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  check ((unshared_at is null) = (unshared_reason is null))
);
create unique index order_shared_items_active on public.order_shared_items (tenant_id, order_id, attachment_id) where unshared_at is null;
create index order_shared_items_order_idx on public.order_shared_items (tenant_id, order_id);
create index order_shared_items_unit_idx on public.order_shared_items (tenant_id, unit_id);

-- ───────────────────────── agendamento por link ─────────────────────────

create table public.booking_change_policy (
  tenant_id        uuid not null,
  unit_id          uuid not null,
  notice_min       integer not null default 0 check (notice_min between 0 and 20160),
  max_reschedules  integer not null default 3 check (max_reschedules between 0 and 20),
  allow_cancel     boolean not null default true,
  updated_at       timestamptz not null default now(),
  primary key (tenant_id, unit_id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);

create table public.booking_changes (
  tenant_id  uuid not null,
  unit_id    uuid not null,
  id         uuid not null default gen_random_uuid(),
  seq        bigint generated always as identity,
  booking_id uuid not null,
  kind       text not null check (kind in ('rescheduled', 'cancelled')),
  actor_kind text not null check (actor_kind in ('customer', 'staff')),
  link_id    uuid,
  from_start timestamptz not null,
  from_end   timestamptz not null,
  to_start   timestamptz,
  to_end     timestamptz,
  reason     text check (reason is null or (length(reason) >= 3 and length(reason) <= 2000)),
  at         timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, booking_id) references public.bookings (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, link_id) references public.document_links (tenant_id, id),
  check ((kind = 'rescheduled') = (to_start is not null and to_end is not null))
);
create index booking_changes_booking_idx on public.booking_changes (tenant_id, booking_id, seq);
create index booking_changes_unit_idx on public.booking_changes (tenant_id, unit_id);
create index booking_changes_link_idx on public.booking_changes (tenant_id, link_id);

-- ───────────────────────── fila de mensagens ─────────────────────────

create table public.outbound_messages (
  tenant_id    uuid not null,
  unit_id      uuid not null,
  id           uuid not null default gen_random_uuid(),
  customer_id  uuid not null,
  channel      text not null check (channel in ('email', 'whatsapp', 'sms')),
  purpose      text not null default 'transactional' check (purpose = 'transactional'),
  template     text not null check (template in ('link_charge', 'link_tracking', 'link_approval', 'link_booking',
                                                 'order_update', 'booking_changed', 'receipt')),
  subject      text check (subject is null or length(btrim(subject)) between 3 and 120),
  body         text check (body is null or length(body) between 3 and 1000),
  link_id      uuid,
  status       text not null default 'queued' check (status in ('queued', 'sending', 'sent', 'delivered', 'bounced', 'dead', 'cancelled', 'blocked')),
  attempts     int not null default 0 check (attempts between 0 and 20),
  max_attempts int not null default 5 check (max_attempts between 1 and 10),
  next_attempt_at timestamptz not null default now(),
  lease_token  uuid,
  lease_until  timestamptz,
  provider_ref text check (provider_ref is null or length(provider_ref) between 1 and 200),
  last_error   text check (last_error is null or last_error ~ '^[a-z0-9_.:-]{1,60}$'),
  dedupe_key   text not null check (dedupe_key ~ '^[A-Za-z0-9:_-]{8,80}$'),
  created_by   uuid,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  sent_at      timestamptz,
  delivered_at timestamptz,
  primary key (tenant_id, id),
  unique (tenant_id, dedupe_key),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, link_id) references public.document_links (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  -- o corpo pode levar o código do link: só existe enquanto a mensagem ainda vai sair
  check ((status in ('queued', 'sending')) = (body is not null)),
  check ((status = 'sending') = (lease_token is not null)),
  check (status not in ('sent', 'delivered', 'bounced') or provider_ref is not null),
  check ((status = 'delivered') = (delivered_at is not null))
);
create index outbound_messages_queue_idx on public.outbound_messages (next_attempt_at, created_at) where status in ('queued', 'sending');
create index outbound_messages_customer_idx on public.outbound_messages (tenant_id, customer_id, created_at desc);
create index outbound_messages_link_idx on public.outbound_messages (tenant_id, link_id);
create index outbound_messages_unit_idx on public.outbound_messages (tenant_id, unit_id, created_at desc);

create table public.outbound_message_events (
  tenant_id  uuid not null,
  unit_id    uuid not null,
  message_id uuid not null,
  seq        bigint generated always as identity,
  kind       text not null check (kind in ('queued', 'claimed', 'sent', 'retry', 'dead', 'delivered', 'bounced', 'cancelled', 'blocked', 'requeued')),
  data       jsonb not null default '{}'::jsonb,
  at         timestamptz not null default now(),
  primary key (tenant_id, seq),
  foreign key (tenant_id, message_id) references public.outbound_messages (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);
create index outbound_message_events_msg_idx on public.outbound_message_events (tenant_id, message_id, seq);
create index outbound_message_events_unit_idx on public.outbound_message_events (tenant_id, unit_id);

-- ───────────────────────── guardas, gatilhos e acesso ─────────────────────────

-- Pedido: depois de respondido, cancelado ou vencido ele não muda mais; só sai de `open` uma vez.
create function app.guard_order_request() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'DELETE' then raise exception 'order_requests is append-only' using errcode = '42501'; end if;
  if (to_jsonb(new) - array['state', 'answer_text', 'answer_key', 'answered_at', 'cancel_reason', 'cancelled_at'])
     is distinct from (to_jsonb(old) - array['state', 'answer_text', 'answer_key', 'answered_at', 'cancel_reason', 'cancelled_at'])
     and coalesce(pg_catalog.current_setting('app.order_scrub', true), '') <> 'on' then
    raise exception 'order_requests is append-only' using errcode = '42501';
  end if;
  if old.state <> 'open' and coalesce(pg_catalog.current_setting('app.order_scrub', true), '') <> 'on' then
    raise exception 'a closed request does not change' using errcode = '55000';
  end if;
  return new;
end $$;
revoke all on function app.guard_order_request() from public, anon, authenticated;
create trigger a_guard before update or delete on public.order_requests for each row execute function app.guard_order_request();

create trigger a_guard before update or delete on public.order_updates for each row execute function app.guard_closing_row('__none__');
create trigger a_guard before update or delete on public.order_shared_items
  for each row execute function app.guard_closing_row('unshared_at', 'unshared_by', 'unshared_reason');
create trigger a_guard before update or delete on public.booking_changes for each row execute function app.guard_closing_row('__none__');
create trigger a_guard before update or delete on public.outbound_message_events for each row execute function app.guard_closing_row('__none__');

-- Mensagem: transições declaradas, identidade imutável, corpo some quando a mensagem sai da fila, nunca apaga.
create function app.guard_outbound() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'DELETE' then raise exception 'outbound_messages is append-only' using errcode = '42501'; end if;
  if (new.tenant_id, new.unit_id, new.id, new.customer_id, new.channel, new.purpose, new.template, new.link_id,
      new.dedupe_key, new.created_by, new.created_at)
     is distinct from
     (old.tenant_id, old.unit_id, old.id, old.customer_id, old.channel, old.purpose, old.template, old.link_id,
      old.dedupe_key, old.created_by, old.created_at) then
    raise exception 'outbound message identity is immutable' using errcode = '42501';
  end if;
  if new.status is distinct from old.status and not (
       (old.status = 'queued' and new.status in ('sending', 'cancelled', 'blocked'))
    or (old.status = 'sending' and new.status in ('sent', 'queued', 'dead', 'cancelled', 'blocked'))
    or (old.status = 'sent' and new.status in ('delivered', 'bounced'))
    or (old.status = 'dead' and new.status = 'queued')) then
    raise exception 'invalid message transition % -> %', old.status, new.status using errcode = '55000';
  end if;
  if new.status not in ('queued', 'sending') then new.body := null; end if;
  new.updated_at := now();
  return new;
end $$;
revoke all on function app.guard_outbound() from public, anon, authenticated;
create trigger a_guard before update or delete on public.outbound_messages for each row execute function app.guard_outbound();
-- quem foi apagado não recebe linhas novas nem muda as antigas fora da exclusão (a mesma trava das demais tabelas com cliente)
create trigger b_guard_erased before insert or update or delete on public.outbound_messages for each row execute function app.guard_erased();

do $$
declare t text;
begin
  foreach t in array array['order_updates', 'order_requests', 'order_shared_items', 'booking_change_policy', 'booking_changes',
                           'outbound_messages', 'outbound_message_events'] loop
    execute format('create trigger a_no_truncate before truncate on public.%I for each statement execute function app.forbid_change()', t);
    execute format('create trigger q_unit_state after insert or update or delete on public.%I for each row execute function app.guard_unit_state()', t);
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I for each row execute function app.gate_account_writes()', t);
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated, bortys_worker', t);
  end loop;
end $$;

-- O histórico do link guarda o recado do cliente. Ao apagar o titular só o texto sai (nada mais muda).
create function app.guard_link_event() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'UPDATE' and coalesce(pg_catalog.current_setting('app.link_scrub', true), '') = 'on'
     and (to_jsonb(new) - 'data') is not distinct from (to_jsonb(old) - 'data') and new.kind = 'customer_message' then
    return new;
  end if;
  raise exception '% is append-only', tg_table_name using errcode = '42501';
end $$;
revoke all on function app.guard_link_event() from public, anon, authenticated;
drop trigger a_guard on public.document_link_events;
create trigger a_guard before update or delete on public.document_link_events for each row execute function app.guard_link_event();

-- Titular apagado: o texto que ele escreveu (resposta, recado) é apagado; a mensagem na fila sai de circulação.
create function app.scrub_order_channel() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  perform pg_catalog.set_config('app.order_scrub', 'on', true);
  update public.order_requests r set answer_text = case when r.answer_text is null then null else '[apagado]' end
   where r.tenant_id = new.tenant_id and r.answer_text is not null
     and exists (select 1 from public.work_orders w where w.tenant_id = r.tenant_id and w.id = r.order_id and w.customer_id = new.id);
  perform pg_catalog.set_config('app.order_scrub', 'off', true);
  perform pg_catalog.set_config('app.link_scrub', 'on', true);
  update public.document_link_events e set data = pg_catalog.jsonb_build_object('message', '[apagado]')
   where e.tenant_id = new.tenant_id and e.kind = 'customer_message'
     and exists (select 1 from public.document_links l join public.work_orders w on w.tenant_id = l.tenant_id and w.id = l.subject_id
                  where l.tenant_id = e.tenant_id and l.id = e.link_id and w.customer_id = new.id);
  perform pg_catalog.set_config('app.link_scrub', 'off', true);
  -- nada fica na fila nem em voo para quem foi apagado, e o assunto (que pode trazer o nome) deixa de existir
  update public.outbound_messages set status = case when status in ('queued', 'sending') then 'cancelled' else status end,
         lease_token = null, lease_until = null, subject = case when subject is null then null else '[apagado]' end
   where tenant_id = new.tenant_id and customer_id = new.id;
  return null;
end $$;
revoke all on function app.scrub_order_channel() from public, anon, authenticated;
create trigger scrub_order_channel after update of erased_at on public.customers
  for each row when (old.erased_at is null and new.erased_at is not null) execute function app.scrub_order_channel();

-- ───────────────────────── ajudantes ─────────────────────────

-- Quem mexe em mensagens ao cliente: quem opera ordem, cobrança ou agenda da unidade (cada um já tem seu direito).
create function app.outbox_gate(p_tenant uuid, p_unit uuid, p_write boolean) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null then raise exception 'unit required' using errcode = '42501'; end if;
  if not ((app.module_enabled(p_tenant, 'service') and app.has_perm(p_tenant, case when p_write then 'workorders.write' else 'workorders.read' end, p_unit))
       or (app.module_enabled(p_tenant, 'finance') and app.has_perm(p_tenant, case when p_write then 'finance.write' else 'finance.read' end, p_unit))
       or (app.module_enabled(p_tenant, 'scheduling') and app.has_perm(p_tenant, case when p_write then 'schedule.write' else 'schedule.read' end, p_unit))) then
    raise exception 'permission required' using errcode = '42501';
  end if;
end $$;
revoke all on function app.outbox_gate(uuid, uuid, boolean) from public, anon, authenticated;

-- O estado de um pedido para quem lê: aberto vencido é "expired" (nada precisa rodar para isso).
create function app.request_state(r public.order_requests) returns text
language sql stable set search_path = '' as
$$ select case when r.state = 'open' and r.expires_at <= now() then 'expired' else r.state end $$;
revoke all on function app.request_state(public.order_requests) from public, anon, authenticated;

-- Quem é o cliente de um link (para a mensagem só sair para ele).
create function app.link_customer(p_tenant uuid, p_link uuid) returns uuid
language sql stable security definer set search_path = '' as
$$
  select case l.kind
    when 'charge_payment' then (select x.customer_id from public.receivables x where x.tenant_id = l.tenant_id and x.id = l.subject_id)
    when 'order_tracking' then (select w.customer_id from public.work_orders w where w.tenant_id = l.tenant_id and w.id = l.subject_id)
    when 'order_response' then (select w.customer_id from public.order_requests r join public.work_orders w on w.tenant_id = r.tenant_id and w.id = r.order_id
                                 where r.tenant_id = l.tenant_id and r.id = l.subject_id)
    when 'booking_change' then (select b.customer_id from public.bookings b where b.tenant_id = l.tenant_id and b.id = l.subject_id)
  end from public.document_links l where l.tenant_id = p_tenant and l.id = p_link
$$;
revoke all on function app.link_customer(uuid, uuid) from public, anon, authenticated;

-- ───────────────────────── equipe: andamento, pedidos, documentos ─────────────────────────

create function public.publish_order_update(p_tenant uuid, p_unit uuid, p_order uuid, p_kind text, p_body text, p_status_to text default null)
returns uuid
language plpgsql security definer set search_path = '' as
$$
declare w public.work_orders; v_id uuid; v_body text := btrim(coalesce(p_body, ''));
begin
  perform app.document_gate(p_tenant, p_unit, 'order_tracking', true);
  perform app.require_feature(p_tenant, 'service.order_channel');
  if p_kind is null or p_kind not in ('status', 'note', 'completion') or length(v_body) not between 3 and 1000
     or v_body ~ '[\x01-\x08\x0b-\x1f\x7f]' or (p_status_to is not null and p_status_to !~ '^[a-z_]{2,30}$') then
    raise exception 'invalid update' using errcode = '22023';
  end if;
  perform app.lock_tenant(p_tenant);
  select * into w from public.work_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order for update;
  if not found or w.status = 'cancelled' then raise exception 'unknown or cancelled work order' using errcode = '22023'; end if;
  if p_kind = 'completion' and w.status <> 'done' then raise exception 'the order is not completed' using errcode = '55000'; end if;
  insert into public.order_updates (tenant_id, unit_id, order_id, kind, body, status_to, created_by)
  values (p_tenant, p_unit, p_order, p_kind, v_body, p_status_to, app.uid()) returning id into v_id;
  return v_id;
end $$;

-- Um pedido nasce com o PRÓPRIO link de resposta: poder `respond`, assunto = aquele pedido, uma resposta só.
create function public.create_order_request(p_tenant uuid, p_unit uuid, p_order uuid, p_kind text, p_title text, p_body text,
                                            p_amount bigint default null, p_days int default 7) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  w public.work_orders; v_link uuid := gen_random_uuid(); v_req uuid := gen_random_uuid(); v_token text; v_exp timestamptz;
  v_title text := btrim(coalesce(p_title, '')); v_body text := btrim(coalesce(p_body, ''));
begin
  perform app.document_gate(p_tenant, p_unit, 'order_response', true);
  perform app.require_feature(p_tenant, 'service.order_channel');
  if p_kind is null or p_kind not in ('information', 'approval') or length(v_title) not between 3 and 120 or length(v_body) not between 3 and 1500
     or v_title ~ '[\x01-\x1f\x7f]' or v_body ~ '[\x01-\x08\x0b-\x1f\x7f]'
     or (p_amount is not null and (p_kind <> 'approval' or p_amount not between 1 and 1000000000000))
     or coalesce(p_days, 7) not between 1 and 30 then
    raise exception 'invalid request' using errcode = '22023';
  end if;
  perform app.lock_tenant(p_tenant);
  select * into w from public.work_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order for update;
  if not found or w.status = 'cancelled' then raise exception 'unknown or cancelled work order' using errcode = '22023'; end if;
  if (select count(*) from public.order_requests r where r.tenant_id = p_tenant and r.order_id = p_order and r.state = 'open' and r.expires_at > now()) >= 5 then
    raise exception 'too many open requests for this order' using errcode = '53400';
  end if;
  v_token := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
  v_exp := now() + make_interval(days => coalesce(p_days, 7));
  insert into public.document_links (tenant_id, unit_id, id, kind, power, subject_type, subject_id, token_hash, expires_at, created_by)
  values (p_tenant, p_unit, v_link, 'order_response', 'respond', 'order_request', v_req, app.closing_text_hash(v_token), v_exp, app.uid());
  insert into public.order_requests (tenant_id, unit_id, id, order_id, link_id, kind, title, body, amount_cents, expires_at, created_by)
  values (p_tenant, p_unit, v_req, p_order, v_link, p_kind, v_title, v_body, p_amount, v_exp, app.uid());
  perform app.document_event(p_tenant, v_link, 'link_created', 'staff', pg_catalog.jsonb_build_object('expires_at', v_exp, 'request', v_req));
  return pg_catalog.jsonb_build_object('request_id', v_req, 'link_id', v_link, 'token', v_token, 'expires_at', v_exp);
end $$;

create function public.cancel_order_request(p_tenant uuid, p_unit uuid, p_request uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare r public.order_requests;
begin
  perform app.require_reason(p_reason);
  perform app.document_gate(p_tenant, p_unit, 'order_response', true);
  select * into r from public.order_requests x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_request for update;
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  if r.state = 'cancelled' then return; end if;
  if r.state <> 'open' then raise exception 'the request was already answered' using errcode = '55000'; end if;
  update public.order_requests set state = 'cancelled', cancelled_at = now(), cancel_reason = left(btrim(p_reason), 300)
   where tenant_id = p_tenant and id = p_request;
  update public.document_links set state = 'revoked', revoked_at = now(), revoked_reason = 'pedido cancelado'
   where tenant_id = p_tenant and id = r.link_id and state = 'active';
  perform app.document_event(p_tenant, r.link_id, 'link_revoked', 'staff', pg_catalog.jsonb_build_object('reason', 'pedido cancelado'));
end $$;

-- Documento da ordem visível ao cliente: só anexo LIMPO e do MESMO cliente da ordem. Só os metadados chegam ao cliente.
create function public.share_order_item(p_tenant uuid, p_unit uuid, p_order uuid, p_attachment uuid) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare w public.work_orders; v_id uuid;
begin
  perform app.document_gate(p_tenant, p_unit, 'order_tracking', true);
  perform app.require_feature(p_tenant, 'service.order_channel');
  perform app.lock_tenant(p_tenant);
  select * into w from public.work_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order for update;
  if not found or w.status = 'cancelled' then raise exception 'unknown or cancelled work order' using errcode = '22023'; end if;
  if not exists (select 1 from public.attachments a where a.tenant_id = p_tenant and a.id = p_attachment and a.customer_id = w.customer_id and a.status = 'clean') then
    raise exception 'the document is not available to share' using errcode = '22023';
  end if;
  select id into v_id from public.order_shared_items s where s.tenant_id = p_tenant and s.order_id = p_order and s.attachment_id = p_attachment and s.unshared_at is null;
  if found then return v_id; end if;
  insert into public.order_shared_items (tenant_id, unit_id, order_id, attachment_id, shared_by) values (p_tenant, p_unit, p_order, p_attachment, app.uid())
  returning id into v_id;
  return v_id;
end $$;

create function public.unshare_order_item(p_tenant uuid, p_unit uuid, p_item uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_reason(p_reason);
  perform app.document_gate(p_tenant, p_unit, 'order_tracking', true);
  update public.order_shared_items set unshared_at = now(), unshared_by = app.uid(), unshared_reason = left(btrim(p_reason), 300)
   where tenant_id = p_tenant and unit_id = p_unit and id = p_item and unshared_at is null;
  if not found and not exists (select 1 from public.order_shared_items s where s.tenant_id = p_tenant and s.unit_id = p_unit and s.id = p_item) then
    raise exception 'unknown item' using errcode = '22023';
  end if;
end $$;

-- Tudo que a equipe vê do canal de UMA ordem: o que o cliente vê, o que ele respondeu e o que foi enviado.
create function public.order_channel(p_tenant uuid, p_unit uuid, p_order uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare w public.work_orders;
begin
  perform app.document_gate(p_tenant, p_unit, 'order_tracking', false);
  select * into w from public.work_orders x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_order;
  if not found then raise exception 'unknown work order' using errcode = '22023'; end if;
  return pg_catalog.jsonb_build_object(
    'updates', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('id', u.id, 'kind', u.kind, 'body', u.body, 'status_to', u.status_to, 'at', u.created_at) order by u.seq desc)
                         from public.order_updates u where u.tenant_id = p_tenant and u.order_id = p_order), '[]'::jsonb),
    'requests', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('id', r.id, 'kind', r.kind, 'title', r.title, 'body', r.body,
                           'amount_cents', r.amount_cents, 'state', app.request_state(r), 'expires_at', r.expires_at, 'answer', r.answer_text,
                           'answered_at', r.answered_at, 'link_id', r.link_id, 'created_at', r.created_at) order by r.created_at desc, r.id)
                          from public.order_requests r where r.tenant_id = p_tenant and r.order_id = p_order), '[]'::jsonb),
    'items', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('id', s.id, 'attachment', s.attachment_id, 'name', a.file_name, 'kind', a.kind,
                           'shared_at', s.shared_at, 'unshared_at', s.unshared_at) order by s.shared_at desc, s.id)
                        from public.order_shared_items s join public.attachments a on a.tenant_id = s.tenant_id and a.id = s.attachment_id
                       where s.tenant_id = p_tenant and s.order_id = p_order), '[]'::jsonb),
    'messages', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('at', e.at, 'text', e.data ->> 'message') order by e.seq desc)
                          from public.document_link_events e join public.document_links l on l.tenant_id = e.tenant_id and l.id = e.link_id
                         where e.tenant_id = p_tenant and e.kind = 'customer_message' and l.kind = 'order_tracking' and l.subject_id = p_order), '[]'::jsonb));
end $$;

-- ───────────────────────── o que o cliente vê ─────────────────────────

-- Regras de remarcação e cancelamento da unidade; sem linha, valem os padrões operacionais (sem antecedência mínima).
create function app.booking_policy(p_tenant uuid, p_unit uuid) returns table (notice_min int, max_reschedules int, allow_cancel boolean)
language sql stable security definer set search_path = '' as
$$
  select coalesce(p.notice_min, 0), coalesce(p.max_reschedules, 3), coalesce(p.allow_cancel, true)
    from (select 1) d left join public.booking_change_policy p on p.tenant_id = p_tenant and p.unit_id = p_unit
$$;
revoke all on function app.booking_policy(uuid, uuid) from public, anon, authenticated;

-- O serviço da reserva, quando é um só (o último evento de cada serviço decide se ele está na reserva).
create function app.booking_item(p_tenant uuid, p_booking uuid) returns uuid
language sql stable security definer set search_path = '' as
$$
  select case when count(*) = 1 then min(x.catalog_item_id::text)::uuid end
    from (select distinct on (e.catalog_item_id) e.catalog_item_id, e.action
            from public.booking_service_events e where e.tenant_id = p_tenant and e.booking_id = p_booking
           order by e.catalog_item_id, e.seq desc) x where x.action = 'add'
$$;
revoke all on function app.booking_item(uuid, uuid) from public, anon, authenticated;

-- A linha do tempo do cliente: só o que a equipe publicou ou o que ele mesmo fez. Nada interno.
create or replace function app.link_order_channel(p_link uuid, p_tenant uuid, p_unit uuid, p_order uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare v_booking uuid;
begin
  select w.booking_id into v_booking from public.work_orders w where w.tenant_id = p_tenant and w.id = p_order;
  return pg_catalog.jsonb_build_object(
    'timeline', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('at', t.at, 'kind', t.kind, 'text', t.text, 'detail', t.detail) order by t.at desc, t.ord desc)
      from (
        select u.created_at as at, u.seq as ord, u.kind, u.body as text, u.status_to as detail
          from public.order_updates u where u.tenant_id = p_tenant and u.order_id = p_order
        union all
        select r.created_at, 0, 'request', r.title, r.kind from public.order_requests r where r.tenant_id = p_tenant and r.order_id = p_order
        union all
        select r.answered_at, 0, 'answer', r.title, r.state from public.order_requests r
         where r.tenant_id = p_tenant and r.order_id = p_order and r.answered_at is not null
        union all
        select c.at, c.seq, 'schedule_' || c.kind, null, null from public.booking_changes c
         where v_booking is not null and c.tenant_id = p_tenant and c.booking_id = v_booking
        union all
        select s.shared_at, 0, 'document', a.file_name, a.kind from public.order_shared_items s
          join public.attachments a on a.tenant_id = s.tenant_id and a.id = s.attachment_id
         where s.tenant_id = p_tenant and s.order_id = p_order and s.unshared_at is null and a.status = 'clean'
        order by 1 desc limit 100) t), '[]'::jsonb),
    'requests', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('title', r.title, 'kind', r.kind, 'state', app.request_state(r),
                                                       'amount_cents', r.amount_cents, 'expires_at', r.expires_at) order by r.created_at desc, r.id)
                           from public.order_requests r where r.tenant_id = p_tenant and r.order_id = p_order), '[]'::jsonb),
    'documents', coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('name', a.file_name, 'kind', a.kind, 'shared_at', s.shared_at, 'download', false) order by s.shared_at desc, s.id)
                           from public.order_shared_items s join public.attachments a on a.tenant_id = s.tenant_id and a.id = s.attachment_id
                          where s.tenant_id = p_tenant and s.order_id = p_order and s.unshared_at is null and a.status = 'clean'), '[]'::jsonb));
end $$;

create or replace function app.link_view_ext(p_link uuid, p_tenant uuid, p_unit uuid, p_kind text, p_subject uuid, p_expires timestamptz, p_company text)
returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare
  r public.order_requests; w public.work_orders; b public.bookings; p record; v_done int; v_item uuid; v_ok boolean; v_when boolean;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  if p_kind = 'order_response' then
    select * into r from public.order_requests x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_subject and x.link_id = p_link;
    if not found then return v_unavailable; end if;
    select * into w from public.work_orders x where x.tenant_id = r.tenant_id and x.id = r.order_id;
    if not found or w.status = 'cancelled' then return v_unavailable; end if;
    return pg_catalog.jsonb_build_object('ok', true, 'kind', 'order_response', 'company', p_company, 'expires_at', p_expires,
      'request', pg_catalog.jsonb_build_object('kind', r.kind, 'title', r.title, 'body', r.body, 'amount_cents', r.amount_cents,
        'state', app.request_state(r), 'answered_at', r.answered_at, 'answer', r.answer_text));
  elsif p_kind = 'booking_change' then
    select * into b from public.bookings x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_subject;
    if not found then return v_unavailable; end if;
    select * into p from app.booking_policy(p_tenant, p_unit);
    select count(*) into v_done from public.booking_changes c where c.tenant_id = p_tenant and c.booking_id = b.id and c.kind = 'rescheduled';
    v_item := app.booking_item(p_tenant, b.id);
    v_when := b.status = 'confirmed' and now() <= b.starts_at - make_interval(mins => p.notice_min);
    return pg_catalog.jsonb_build_object('ok', true, 'kind', 'booking_change', 'company', p_company, 'expires_at', p_expires,
      'booking', pg_catalog.jsonb_build_object('starts_at', b.starts_at, 'ends_at', b.ends_at, 'state', b.status,
        'service', (select i.name from public.catalog_items i where i.tenant_id = p_tenant and i.id = v_item),
        'resource', (select nullif(pg_catalog.btrim(x.public_label), '') from public.resources x where x.tenant_id = b.tenant_id and x.id = b.resource_id)),
      'policy', pg_catalog.jsonb_build_object('notice_min', p.notice_min, 'reschedules_left', greatest(p.max_reschedules - v_done, 0),
        'can_reschedule', v_when and v_item is not null and v_done < p.max_reschedules,
        'can_cancel', v_when and p.allow_cancel));
  end if;
  return v_unavailable;
end $$;

-- ───────────────────────── o cliente responde ─────────────────────────

create function public.link_answer(p_token text, p_decision text, p_text text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; r public.order_requests; w public.work_orders; v_text text := btrim(coalesce(p_text, '')); v_state text;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_write_guard('link_ans:all', 300);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$'
     or p_decision is null or p_decision not in ('approve', 'decline', 'reply') or length(v_text) > 1000 or v_text ~ '[\x01-\x08\x0b-\x1f\x7f]' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select * into c from app.document_link_context(p_token);
  if c.link_id is null then
    perform app.public_write_guard('link_ans:unknown', 60);
    return v_unavailable;
  end if;
  perform app.public_write_guard('link_ans:' || c.link_id::text, 20);
  if not c.ok or c.kind <> 'order_response' or c.power <> 'respond' then return v_unavailable; end if;
  perform app.lock_tenant(c.tenant_id);
  select * into r from public.order_requests x where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.id = c.subject_id and x.link_id = c.link_id for update;
  if not found then return v_unavailable; end if;
  select * into w from public.work_orders x where x.tenant_id = r.tenant_id and x.id = r.order_id;
  if not found or w.status = 'cancelled' then return v_unavailable; end if;
  -- repetição do mesmo envio (mesma chave) não vira segunda resposta nem erro
  if r.answer_key = p_key then return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_answered', 'request_state', r.state); end if;
  if r.state <> 'open' then return pg_catalog.jsonb_build_object('ok', false, 'error', 'already_answered'); end if;
  if r.expires_at <= now() then return v_unavailable; end if;
  if r.kind = 'approval' and p_decision = 'reply' or r.kind = 'information' and p_decision <> 'reply' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  if r.kind = 'information' and length(v_text) < 3 then return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid'); end if;
  if v_text <> '' and length(v_text) < 3 then return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid'); end if;
  v_state := case p_decision when 'approve' then 'approved' when 'decline' then 'declined' else 'answered' end;
  update public.order_requests set state = v_state, answer_text = nullif(v_text, ''), answer_key = p_key, answered_at = now()
   where tenant_id = r.tenant_id and id = r.id;
  perform app.document_event(c.tenant_id, c.link_id, 'request_answered', 'customer', pg_catalog.jsonb_build_object('request', r.id, 'state', v_state));
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'recorded', 'request_state', v_state);
end $$;
revoke all on function public.link_answer(text, text, text, text) from public, authenticated;
grant execute on function public.link_answer(text, text, text, text) to anon;

-- ───────────────────────── agendamento por link ─────────────────────────

create function app.booking_link_op() returns boolean
language sql stable set search_path = '' as
$$ select coalesce(pg_catalog.current_setting('app.booking_link', true), '') = 'on' $$;
revoke all on function app.booking_link_op() from public, anon, authenticated;

-- A reserva só deixa o link mexer no horário (confirmada → confirmada) ou cancelar (confirmada → cancelada). O resto continua
-- exigindo a permissão de agenda, como antes (corpo igual ao de 20261207160000, com o ramo novo).
create or replace function app.guard_booking() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  if app.booking_link_op() and tg_op = 'UPDATE' and old.status = 'confirmed' and new.status in ('confirmed', 'cancelled')
     and (new.tenant_id, new.unit_id, new.id, new.legal_entity_id, new.resource_id, new.customer_id, new.asset_id, new.buffer_before,
          new.buffer_after, new.source_channel, new.created_at)
         is not distinct from
         (old.tenant_id, old.unit_id, old.id, old.legal_entity_id, old.resource_id, old.customer_id, old.asset_id, old.buffer_before,
          old.buffer_after, old.source_channel, old.created_at)
     and (new.status = 'confirmed' or (new.starts_at, new.ends_at) is not distinct from (old.starts_at, old.ends_at)) then
    null;
  -- a reserva pública anônima só pode nascer provisória e sem cliente, ou vencer; o resto exige permissão de agenda
  elsif app.public_booking_op() and (
       (tg_op = 'INSERT' and new.status = 'held' and new.customer_id is null and new.source_channel = 'public_profile')
    or (tg_op = 'UPDATE' and old.status = 'held' and old.source_channel = 'public_profile' and new.status = 'expired'
        and (new.starts_at, new.ends_at, new.resource_id, new.customer_id)
            is not distinct from (old.starts_at, old.ends_at, old.resource_id, old.customer_id))) then
    null;
  else
    perform app.require_write(new.tenant_id, 'schedule.write', new.unit_id);
  end if;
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

-- Os horários que o cliente pode escolher para REMARCAR: a mesma definição de "horário disponível" da agenda (app.slot_fits),
-- sobre a grade da escala do MESMO profissional, ignorando a própria reserva. Nada de segunda agenda.
create function app.booking_link_slots(p_tenant uuid, p_unit uuid, p_booking uuid, p_from date, p_days int)
returns table (slot_start timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare
  b public.bookings; v_item uuid; v_tz text; v_dur int; v_step int; v_adv int; v_notice int; v_day date; v_w record; v_s timestamp; v_ts timestamptz; v_today date;
begin
  select * into b from public.bookings x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_booking;
  v_item := app.booking_item(p_tenant, p_booking);
  select t.timezone into v_tz from public.tenants t where t.id = p_tenant;
  select i.duration_min into v_dur from public.catalog_items i where i.tenant_id = p_tenant and i.id = v_item and i.active and i.kind = 'service';
  if b.id is null or v_item is null or v_tz is null or v_dur is null then return; end if;
  select coalesce(max(p.slot_step_min), 30), coalesce(max(p.max_advance_days), 60) into v_step, v_adv
    from public.public_booking_policy p where p.tenant_id = p_tenant and p.unit_id = p_unit;
  select coalesce(max(notice_min), 0) into v_notice from app.booking_policy(p_tenant, p_unit);
  v_today := (now() at time zone v_tz)::date;
  for v_day in select d::date from generate_series(greatest(p_from, v_today)::timestamp,
                 least((p_from + (least(greatest(p_days, 1), 14) - 1))::timestamp, (v_today + v_adv)::timestamp), interval '1 day') d loop
    for v_w in select h.opens, h.closes from public.agenda_hours h
                where h.tenant_id = p_tenant and h.unit_id = p_unit and h.resource_id = b.resource_id and h.weekday = extract(dow from v_day)::smallint loop
      for v_s in select g from generate_series(v_day + v_w.opens, v_day + v_w.closes - make_interval(mins => v_dur), make_interval(mins => v_step)) g loop
        v_ts := v_s at time zone v_tz;
        if v_ts >= now() + make_interval(mins => v_notice) and v_ts <= now() + make_interval(days => v_adv)
           and app.slot_fits(p_tenant, p_unit, v_item, b.resource_id, v_ts, b.id) then
          slot_start := v_ts;
          return next;
        end if;
      end loop;
    end loop;
  end loop;
end $$;
revoke all on function app.booking_link_slots(uuid, uuid, uuid, date, int) from public, anon, authenticated;

create function public.set_booking_change_policy(p_tenant uuid, p_unit uuid, p_notice_min int, p_max_reschedules int, p_allow_cancel boolean) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_write(p_tenant, 'schedule.write', p_unit);
  if not app.module_enabled(p_tenant, 'scheduling') then raise exception 'permission schedule required' using errcode = '42501'; end if;
  if p_notice_min is null or p_notice_min not between 0 and 20160 or p_max_reschedules is null or p_max_reschedules not between 0 and 20 or p_allow_cancel is null then
    raise exception 'invalid policy' using errcode = '22023';
  end if;
  insert into public.booking_change_policy (tenant_id, unit_id, notice_min, max_reschedules, allow_cancel)
  values (p_tenant, p_unit, p_notice_min, p_max_reschedules, p_allow_cancel)
  on conflict (tenant_id, unit_id) do update set notice_min = excluded.notice_min, max_reschedules = excluded.max_reschedules,
         allow_cancel = excluded.allow_cancel, updated_at = now();
end $$;

create function public.booking_change_policy_get(p_tenant uuid, p_unit uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare p record;
begin
  perform app.document_gate(p_tenant, p_unit, 'booking_change', false);
  select * into p from app.booking_policy(p_tenant, p_unit);
  return pg_catalog.jsonb_build_object('notice_min', p.notice_min, 'max_reschedules', p.max_reschedules, 'allow_cancel', p.allow_cancel);
end $$;

create function public.create_booking_link(p_tenant uuid, p_unit uuid, p_booking uuid, p_days int default 14) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare b public.bookings; v_token text; v_id uuid; v_exp timestamptz;
begin
  perform app.document_gate(p_tenant, p_unit, 'booking_change', true);
  perform app.require_feature(p_tenant, 'service.booking_link');
  if coalesce(p_days, 14) not between 1 and 60 then raise exception 'invalid link' using errcode = '22023'; end if;
  perform app.lock_tenant(p_tenant);
  select * into b from public.bookings x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_booking for update;
  if not found or b.status <> 'confirmed' or b.customer_id is null or b.starts_at <= now() then
    raise exception 'the booking cannot be changed by link' using errcode = '22023';
  end if;
  if (select count(*) from public.document_links x where x.tenant_id = p_tenant and x.subject_id = p_booking and x.state = 'active' and x.expires_at > now()) >= 5 then
    raise exception 'too many active links for this subject' using errcode = '53400';
  end if;
  v_token := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
  -- o link nunca vale depois do horário: o prazo é o menor entre o pedido e o início da reserva
  v_exp := least(now() + make_interval(days => coalesce(p_days, 14)), b.starts_at);
  insert into public.document_links (tenant_id, unit_id, kind, power, subject_type, subject_id, token_hash, expires_at, created_by)
  values (p_tenant, p_unit, 'booking_change', 'manage', 'booking', p_booking, app.closing_text_hash(v_token), v_exp, app.uid()) returning id into v_id;
  perform app.document_event(p_tenant, v_id, 'link_created', 'staff', pg_catalog.jsonb_build_object('expires_at', v_exp));
  return pg_catalog.jsonb_build_object('link_id', v_id, 'token', v_token, 'expires_at', v_exp, 'kind', 'booking_change');
end $$;

create function public.link_booking_slots(p_token text, p_from date default null, p_days int default 7) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; v_tz text; v_from date; v_list jsonb;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_read_guard('link:all', 3000);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' then
    perform app.public_read_guard('link:unknown', 60);
    return v_unavailable;
  end if;
  select * into c from app.document_link_context(p_token);
  perform app.public_read_guard(case when c.link_id is not null then 'link:' || c.link_id::text else 'link:unknown' end, case when c.link_id is not null then 120 else 60 end);
  if c.link_id is null or not c.ok or c.kind <> 'booking_change' then return v_unavailable; end if;
  select t.timezone into v_tz from public.tenants t where t.id = c.tenant_id;
  v_from := coalesce(p_from, (now() at time zone v_tz)::date);
  if v_from > (now() at time zone v_tz)::date + 400 then return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid'); end if;
  if not exists (select 1 from public.bookings b where b.tenant_id = c.tenant_id and b.id = c.subject_id and b.status = 'confirmed') then return v_unavailable; end if;
  select coalesce(pg_catalog.jsonb_agg(s.slot_start order by s.slot_start), '[]'::jsonb) into v_list
    from (select x.slot_start from app.booking_link_slots(c.tenant_id, c.unit_id, c.subject_id, v_from, p_days) x order by x.slot_start limit 120) s;
  return pg_catalog.jsonb_build_object('ok', true, 'slots', v_list);
end $$;
revoke all on function public.link_booking_slots(text, date, int) from public, authenticated;
grant execute on function public.link_booking_slots(text, date, int) to anon;

-- Remarcar: o horário pedido precisa ser um dos oferecidos agora; o conflito é decidido pela restrição da reserva, não por esta função.
create function public.link_booking_change(p_token text, p_new_start timestamptz, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; b public.bookings; p record; v_done int; v_item uuid; v_dur interval; v_old_start timestamptz; v_old_end timestamptz; v_tz text;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_write_guard('link_bk:all', 300);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or p_new_start is null or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select * into c from app.document_link_context(p_token);
  if c.link_id is null then
    perform app.public_write_guard('link_bk:unknown', 60);
    return v_unavailable;
  end if;
  perform app.public_write_guard('link_bk:' || c.link_id::text, 20);
  if not c.ok or c.kind <> 'booking_change' or c.power <> 'manage' then return v_unavailable; end if;
  perform app.lock_tenant(c.tenant_id);
  if exists (select 1 from public.document_link_events e where e.tenant_id = c.tenant_id and e.link_id = c.link_id
               and e.kind = 'booking_rescheduled' and e.data ->> 'key' = p_key) then
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_changed');
  end if;
  select * into b from public.bookings x where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.id = c.subject_id for update;
  if not found or b.status <> 'confirmed' then return v_unavailable; end if;
  select * into p from app.booking_policy(c.tenant_id, c.unit_id);
  select count(*) into v_done from public.booking_changes x where x.tenant_id = c.tenant_id and x.booking_id = b.id and x.kind = 'rescheduled';
  if now() > b.starts_at - make_interval(mins => p.notice_min) then return pg_catalog.jsonb_build_object('ok', false, 'error', 'too_late'); end if;
  if v_done >= p.max_reschedules then return pg_catalog.jsonb_build_object('ok', false, 'error', 'limit'); end if;
  v_item := app.booking_item(c.tenant_id, b.id);
  if v_item is null then return pg_catalog.jsonb_build_object('ok', false, 'error', 'not_supported'); end if;
  if p_new_start = b.starts_at then return pg_catalog.jsonb_build_object('ok', false, 'error', 'same_time'); end if;
  select t.timezone into v_tz from public.tenants t where t.id = c.tenant_id;
  if not exists (select 1 from app.booking_link_slots(c.tenant_id, c.unit_id, b.id, (p_new_start at time zone v_tz)::date, 1) s where s.slot_start = p_new_start) then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'slot_unavailable');
  end if;
  v_dur := b.ends_at - b.starts_at; v_old_start := b.starts_at; v_old_end := b.ends_at;
  begin
    perform pg_catalog.set_config('app.booking_link', 'on', true);
    perform pg_catalog.set_config('app.public_booking', 'on', true);
    update public.bookings set starts_at = p_new_start, ends_at = p_new_start + v_dur where tenant_id = b.tenant_id and id = b.id;
    perform pg_catalog.set_config('app.booking_link', 'off', true);
    perform pg_catalog.set_config('app.public_booking', 'off', true);
  exception when exclusion_violation then
    perform pg_catalog.set_config('app.booking_link', 'off', true);
    perform pg_catalog.set_config('app.public_booking', 'off', true);
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'slot_unavailable');
  end;
  insert into public.booking_changes (tenant_id, unit_id, booking_id, kind, actor_kind, link_id, from_start, from_end, to_start, to_end)
  values (b.tenant_id, b.unit_id, b.id, 'rescheduled', 'customer', c.link_id, v_old_start, v_old_end, p_new_start, p_new_start + v_dur);
  perform app.document_event(c.tenant_id, c.link_id, 'booking_rescheduled', 'customer', pg_catalog.jsonb_build_object('key', p_key, 'to', p_new_start));
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'changed', 'starts_at', p_new_start, 'ends_at', p_new_start + v_dur);
end $$;
revoke all on function public.link_booking_change(text, timestamptz, text) from public, authenticated;
grant execute on function public.link_booking_change(text, timestamptz, text) to anon;

create function public.link_booking_cancel(p_token text, p_key text, p_reason text default null) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; b public.bookings; p record; v_reason text := nullif(btrim(coalesce(p_reason, '')), '');
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_write_guard('link_bk:all', 300);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$'
     or (v_reason is not null and (length(v_reason) not between 3 and 300 or v_reason ~ '[\x01-\x1f\x7f]')) then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select * into c from app.document_link_context(p_token);
  if c.link_id is null then
    perform app.public_write_guard('link_bk:unknown', 60);
    return v_unavailable;
  end if;
  perform app.public_write_guard('link_bk:' || c.link_id::text, 20);
  if not c.ok or c.kind <> 'booking_change' or c.power <> 'manage' then return v_unavailable; end if;
  perform app.lock_tenant(c.tenant_id);
  select * into b from public.bookings x where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.id = c.subject_id for update;
  if not found then return v_unavailable; end if;
  if b.status = 'cancelled' and exists (select 1 from public.booking_changes x where x.tenant_id = b.tenant_id and x.booking_id = b.id and x.kind = 'cancelled' and x.link_id = c.link_id) then
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_cancelled');
  end if;
  if b.status <> 'confirmed' then return v_unavailable; end if;
  select * into p from app.booking_policy(c.tenant_id, c.unit_id);
  if not p.allow_cancel then return pg_catalog.jsonb_build_object('ok', false, 'error', 'not_allowed'); end if;
  if now() > b.starts_at - make_interval(mins => p.notice_min) then return pg_catalog.jsonb_build_object('ok', false, 'error', 'too_late'); end if;
  perform pg_catalog.set_config('app.booking_link', 'on', true);
  perform pg_catalog.set_config('app.public_booking', 'on', true);
  update public.bookings set status = 'cancelled' where tenant_id = b.tenant_id and id = b.id;
  perform pg_catalog.set_config('app.booking_link', 'off', true);
  perform pg_catalog.set_config('app.public_booking', 'off', true);
  insert into public.booking_changes (tenant_id, unit_id, booking_id, kind, actor_kind, link_id, from_start, from_end, reason)
  values (b.tenant_id, b.unit_id, b.id, 'cancelled', 'customer', c.link_id, b.starts_at, b.ends_at, v_reason);
  perform app.document_event(c.tenant_id, c.link_id, 'booking_cancelled', 'customer', pg_catalog.jsonb_build_object('key', p_key));
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'cancelled');
end $$;
revoke all on function public.link_booking_cancel(text, text, text) from public, authenticated;
grant execute on function public.link_booking_cancel(text, text, text) to anon;

-- ───────────────────────── comunicação: fila independente de provedor ─────────────────────────
-- Estados: queued (na fila) → sending (reivindicada, com lease) → sent (o PROVEDOR aceitou) → delivered | bounced (relato do provedor).
-- queued/sending com falha volta para queued com recuo até `max_attempts`, depois `dead`; `dead` só volta por reprocessamento da equipe.
-- Gerar ou copiar um link nunca passa por aqui; só o relato do trabalhador muda o estado.

create function app.outbound_event(p_tenant uuid, p_id uuid, p_kind text, p_data jsonb default '{}'::jsonb) returns void
language sql security definer set search_path = '' as
$$
  insert into public.outbound_message_events (tenant_id, unit_id, message_id, kind, data)
  select m.tenant_id, m.unit_id, m.id, p_kind, coalesce(p_data, '{}'::jsonb) from public.outbound_messages m where m.tenant_id = p_tenant and m.id = p_id
$$;
revoke all on function app.outbound_event(uuid, uuid, text, jsonb) from public, anon, authenticated;

-- O destino sai do cadastro NO MOMENTO do envio (nunca fica copiado na fila): e-mail para a fila de e-mail, telefone (só dígitos) para as demais.
create function app.outbound_address(p_tenant uuid, p_customer uuid, p_channel text) returns text
language sql stable security definer set search_path = '' as
$$
  select case when c.erased_at is not null then null
              when p_channel = 'email' then case when c.email ~ '^[^@\s]{1,64}@[^@\s]{1,255}$' and length(c.email) <= 254 then btrim(c.email) end
              else case when length(regexp_replace(coalesce(c.phone, ''), '\D', '', 'g')) between 8 and 15 then regexp_replace(c.phone, '\D', '', 'g') end end
    from public.customers c where c.tenant_id = p_tenant and c.id = p_customer
$$;
revoke all on function app.outbound_address(uuid, uuid, text) from public, anon, authenticated;

-- Opt-out por canal: a última decisão registrada de "transactional" naquele canal. Sem registro, a mensagem transacional segue.
create function app.outbound_opted_out(p_tenant uuid, p_customer uuid, p_channel text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select coalesce((select not x.granted from public.consent_records x
                    where x.tenant_id = p_tenant and x.customer_id = p_customer and x.purpose = 'transactional' and x.channel = p_channel
                    order by x.recorded_at desc, x.id desc limit 1), false)
$$;
revoke all on function app.outbound_opted_out(uuid, uuid, text) from public, anon, authenticated;

create function public.queue_customer_message(p_tenant uuid, p_unit uuid, p_customer uuid, p_channel text, p_template text, p_subject text,
                                              p_body text, p_link uuid, p_token text, p_key text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  v_body text := btrim(coalesce(p_body, '')); v_subject text := nullif(btrim(coalesce(p_subject, '')), ''); l public.document_links; m public.outbound_messages;
  v_id uuid; v_kind text; v_entity uuid; v_status text := 'queued';
begin
  perform app.outbox_gate(p_tenant, p_unit, true);
  perform app.require_feature(p_tenant, 'service.customer_messages');
  if p_channel is null or p_channel not in ('email', 'whatsapp', 'sms')
     or p_template is null or p_template not in ('link_charge', 'link_tracking', 'link_approval', 'link_booking', 'order_update', 'booking_changed', 'receipt')
     or length(v_body) not between 3 and 1000 or v_body ~ '[\x01-\x08\x0b-\x1f\x7f]'
     or (p_channel = 'email') <> (v_subject is not null) or (v_subject is not null and (length(v_subject) not between 3 and 120 or v_subject ~ '[\x01-\x1f\x7f]'))
     or p_key is null or p_key !~ '^[A-Za-z0-9:_-]{8,80}$' then
    raise exception 'invalid message' using errcode = '22023';
  end if;
  perform app.lock_tenant(p_tenant);
  select * into m from public.outbound_messages x where x.tenant_id = p_tenant and x.dedupe_key = p_key;
  if found then return pg_catalog.jsonb_build_object('ok', true, 'state', 'duplicate', 'id', m.id, 'status', m.status); end if;
  select c.legal_entity_id into v_entity from public.customers c where c.tenant_id = p_tenant and c.id = p_customer and c.erased_at is null;
  if v_entity is null or not exists (select 1 from public.units u where u.tenant_id = p_tenant and u.id = p_unit and u.legal_entity_id = v_entity) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  v_kind := case p_template when 'link_charge' then 'charge_payment' when 'link_tracking' then 'order_tracking'
                            when 'link_approval' then 'order_response' when 'link_booking' then 'booking_change' end;
  if v_kind is null then
    if p_link is not null or p_token is not null then raise exception 'this template carries no link' using errcode = '22023'; end if;
  else
    if p_link is null or p_token is null or p_token !~ '^[0-9a-f]{64}$' then raise exception 'this template needs its link' using errcode = '22023'; end if;
    select * into l from public.document_links x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_link;
    if not found or l.kind <> v_kind or l.token_hash <> app.closing_text_hash(p_token) or l.state <> 'active' or l.expires_at <= now()
       or app.link_customer(p_tenant, p_link) is distinct from p_customer or position(p_token in v_body) = 0 then
      raise exception 'the link does not match this message' using errcode = '22023';
    end if;
    perform app.document_gate(p_tenant, p_unit, v_kind, true);
  end if;
  if app.outbound_address(p_tenant, p_customer, p_channel) is null then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'no_address');
  end if;
  if (select count(*) from public.outbound_messages x where x.tenant_id = p_tenant and x.customer_id = p_customer and x.created_at > now() - interval '24 hours') >= 30 then
    raise exception 'too many messages to this customer today' using errcode = '53400';
  end if;
  if app.outbound_opted_out(p_tenant, p_customer, p_channel) then v_status := 'blocked'; end if;
  insert into public.outbound_messages (tenant_id, unit_id, customer_id, channel, template, subject, body, link_id, status, dedupe_key, created_by)
  values (p_tenant, p_unit, p_customer, p_channel, p_template, v_subject, case when v_status = 'queued' then v_body end, p_link, v_status, p_key, app.uid())
  returning id into v_id;
  perform app.outbound_event(p_tenant, v_id, case when v_status = 'queued' then 'queued' else 'blocked' end,
    pg_catalog.jsonb_build_object('channel', p_channel, 'reason', case when v_status = 'blocked' then 'opt_out' end));
  if p_link is not null and v_status = 'queued' then
    perform app.document_event(p_tenant, p_link, 'message_queued', 'staff', pg_catalog.jsonb_build_object('channel', p_channel, 'delivered', false));
  end if;
  return pg_catalog.jsonb_build_object('ok', true, 'state', case when v_status = 'queued' then 'queued' else 'blocked_opt_out' end, 'id', v_id, 'status', v_status);
end $$;

create function public.outbox_list(p_tenant uuid, p_unit uuid, p_customer uuid default null, p_link uuid default null, p_limit int default 50) returns jsonb
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.outbox_gate(p_tenant, p_unit, false);
  return coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('id', m.id, 'channel', m.channel, 'template', m.template, 'status', m.status,
      'attempts', m.attempts, 'link_id', m.link_id, 'customer_id', m.customer_id, 'created_at', m.created_at, 'sent_at', m.sent_at,
      'delivered_at', m.delivered_at, 'last_error', m.last_error, 'next_attempt_at', case when m.status = 'queued' then m.next_attempt_at end)
      order by m.created_at desc, m.id)
    from (select * from public.outbound_messages x where x.tenant_id = p_tenant and x.unit_id = p_unit
             and (p_customer is null or x.customer_id = p_customer) and (p_link is null or x.link_id = p_link)
           order by x.created_at desc, x.id limit least(greatest(coalesce(p_limit, 50), 1), 200)) m), '[]'::jsonb);
end $$;

create function public.cancel_outbound_message(p_tenant uuid, p_unit uuid, p_id uuid, p_reason text) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_reason(p_reason);
  perform app.outbox_gate(p_tenant, p_unit, true);
  update public.outbound_messages set status = 'cancelled' where tenant_id = p_tenant and unit_id = p_unit and id = p_id and status = 'queued';
  if not found then return false; end if;
  perform app.outbound_event(p_tenant, p_id, 'cancelled', pg_catalog.jsonb_build_object('reason', left(btrim(p_reason), 300)));
  return true;
end $$;

-- Reprocessar: só mensagem `dead`, no máximo três vezes, e o corpo não existe mais — a equipe reenfileira com texto novo (nova chave).
create function public.requeue_outbound_message(p_tenant uuid, p_unit uuid, p_id uuid, p_body text) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare m public.outbound_messages; v_body text := btrim(coalesce(p_body, ''));
begin
  perform app.outbox_gate(p_tenant, p_unit, true);
  if length(v_body) not between 3 and 1000 or v_body ~ '[\x01-\x08\x0b-\x1f\x7f]' then raise exception 'invalid message' using errcode = '22023'; end if;
  perform app.lock_tenant(p_tenant);
  select * into m from public.outbound_messages x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_id for update;
  if not found or m.status <> 'dead' then return pg_catalog.jsonb_build_object('ok', false, 'error', 'not_dead'); end if;
  if (select count(*) from public.outbound_message_events e where e.tenant_id = p_tenant and e.message_id = p_id and e.kind = 'requeued') >= 3 then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'limit');
  end if;
  if m.link_id is not null and not exists (select 1 from public.document_links l where l.tenant_id = p_tenant and l.id = m.link_id and l.state = 'active' and l.expires_at > now()) then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'link_closed');
  end if;
  if m.link_id is not null then
    -- o código do link só é conhecido por quem o gerou: o texto novo precisa trazê-lo, e o resumo confere
    if not exists (select 1 from public.document_links l where l.tenant_id = p_tenant and l.id = m.link_id
                    and l.token_hash = app.closing_text_hash(substring(v_body from '[0-9a-f]{64}'))) then
      return pg_catalog.jsonb_build_object('ok', false, 'error', 'link_mismatch');
    end if;
  end if;
  update public.outbound_messages set status = 'queued', attempts = 0, body = v_body, next_attempt_at = now(), last_error = null, lease_token = null, lease_until = null
   where tenant_id = p_tenant and id = p_id;
  perform app.outbound_event(p_tenant, p_id, 'requeued');
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'queued');
end $$;

-- ───────────────────────── trabalhador ─────────────────────────

create function public.worker_outbox_claim(p_limit int, p_lease_seconds int default 120)
returns table (id uuid, tenant_id uuid, channel text, to_address text, subject text, body text, attempt int, lease_token uuid)
language plpgsql security definer set search_path = '' as
$$
#variable_conflict use_column
declare m public.outbound_messages; v_addr text; v_lease uuid;
begin
  -- lease vencido: quem reivindicou sumiu; a mensagem volta para a fila (ou morre, se as tentativas acabaram)
  update public.outbound_messages x set status = case when x.attempts >= x.max_attempts then 'dead' else 'queued' end,
         lease_token = null, lease_until = null, last_error = 'lease_expired', next_attempt_at = now()
   where x.status = 'sending' and x.lease_until < now();
  for m in select * from public.outbound_messages x where x.status = 'queued' and x.next_attempt_at <= now()
            order by x.next_attempt_at, x.created_at, x.id limit least(greatest(p_limit, 0), 100) for update skip locked loop
    v_addr := app.outbound_address(m.tenant_id, m.customer_id, m.channel);
    if v_addr is null then
      update public.outbound_messages set status = 'blocked', last_error = 'no_address' where tenant_id = m.tenant_id and id = m.id;
      perform app.outbound_event(m.tenant_id, m.id, 'blocked', pg_catalog.jsonb_build_object('reason', 'no_address'));
      continue;
    end if;
    if app.outbound_opted_out(m.tenant_id, m.customer_id, m.channel) then
      update public.outbound_messages set status = 'blocked', last_error = 'opt_out' where tenant_id = m.tenant_id and id = m.id;
      perform app.outbound_event(m.tenant_id, m.id, 'blocked', pg_catalog.jsonb_build_object('reason', 'opt_out'));
      continue;
    end if;
    -- o link da mensagem deixou de valer (revogado, vencido, conta bloqueada): mandar o código morto só confunde o cliente
    if m.link_id is not null and not exists (select 1 from public.document_links l where l.tenant_id = m.tenant_id and l.id = m.link_id and l.state = 'active' and l.expires_at > now()) then
      update public.outbound_messages set status = 'cancelled', last_error = 'link_closed' where tenant_id = m.tenant_id and id = m.id;
      perform app.outbound_event(m.tenant_id, m.id, 'cancelled', pg_catalog.jsonb_build_object('reason', 'link_closed'));
      continue;
    end if;
    v_lease := gen_random_uuid();
    update public.outbound_messages set status = 'sending', attempts = attempts + 1, lease_token = v_lease,
           lease_until = now() + make_interval(secs => least(greatest(p_lease_seconds, 1), 3600))
     where tenant_id = m.tenant_id and id = m.id;
    perform app.outbound_event(m.tenant_id, m.id, 'claimed', pg_catalog.jsonb_build_object('attempt', m.attempts + 1));
    id := m.id; tenant_id := m.tenant_id; channel := m.channel; to_address := v_addr; subject := m.subject; body := m.body;
    attempt := m.attempts + 1; lease_token := v_lease;
    return next;
  end loop;
end $$;

-- Resultado de uma tentativa: sent (o provedor aceitou; sem referência não vale), retry (falha passageira) ou permanent (falha definitiva).
create function public.worker_outbox_report(p_id uuid, p_lease uuid, p_outcome text, p_provider_ref text default null, p_error text default null) returns boolean
language plpgsql security definer set search_path = '' as
$$
declare m public.outbound_messages; v_err text := coalesce(nullif(btrim(p_error), ''), 'unspecified');
begin
  if p_outcome is null or p_outcome not in ('sent', 'retry', 'permanent') or v_err !~ '^[a-z0-9_.:-]{1,60}$'
     or (p_outcome = 'sent' and (p_provider_ref is null or length(p_provider_ref) not between 1 and 200)) then
    raise exception 'invalid report' using errcode = '22023';
  end if;
  select * into m from public.outbound_messages x where x.id = p_id and x.status = 'sending' and x.lease_token = p_lease for update;
  if not found then return false; end if;
  if p_outcome = 'sent' then
    update public.outbound_messages set status = 'sent', provider_ref = p_provider_ref, sent_at = now(), lease_token = null, lease_until = null, last_error = null
     where tenant_id = m.tenant_id and id = m.id;
    perform app.outbound_event(m.tenant_id, m.id, 'sent');
  elsif p_outcome = 'permanent' or m.attempts >= m.max_attempts then
    update public.outbound_messages set status = 'dead', lease_token = null, lease_until = null, last_error = v_err where tenant_id = m.tenant_id and id = m.id;
    perform app.outbound_event(m.tenant_id, m.id, 'dead', pg_catalog.jsonb_build_object('error', v_err, 'attempts', m.attempts));
  else
    update public.outbound_messages set status = 'queued', lease_token = null, lease_until = null, last_error = v_err,
           next_attempt_at = now() + make_interval(mins => m.attempts * m.attempts)
     where tenant_id = m.tenant_id and id = m.id;
    perform app.outbound_event(m.tenant_id, m.id, 'retry', pg_catalog.jsonb_build_object('error', v_err, 'attempts', m.attempts));
  end if;
  return true;
end $$;

-- Relato de entrega do provedor (pode repetir): só vale para mensagem `sent` com a mesma referência; repetir não muda nada.
create function public.worker_outbox_delivery(p_id uuid, p_provider_ref text, p_outcome text) returns boolean
language plpgsql security definer set search_path = '' as
$$
declare m public.outbound_messages;
begin
  if p_outcome is null or p_outcome not in ('delivered', 'bounced') or p_provider_ref is null then raise exception 'invalid report' using errcode = '22023'; end if;
  select * into m from public.outbound_messages x where x.id = p_id and x.provider_ref = p_provider_ref for update;
  if not found then return false; end if;
  if m.status = p_outcome then return true; end if;
  if m.status <> 'sent' then return false; end if;
  if exists (select 1 from public.customers c where c.tenant_id = m.tenant_id and c.id = m.customer_id and c.erased_at is not null) then return false; end if;
  update public.outbound_messages set status = p_outcome, delivered_at = case when p_outcome = 'delivered' then now() end
   where tenant_id = m.tenant_id and id = m.id;
  perform app.outbound_event(m.tenant_id, m.id, p_outcome);
  return true;
end $$;

revoke all on function public.publish_order_update(uuid, uuid, uuid, text, text, text), public.create_order_request(uuid, uuid, uuid, text, text, text, bigint, int),
  public.cancel_order_request(uuid, uuid, uuid, text), public.share_order_item(uuid, uuid, uuid, uuid), public.unshare_order_item(uuid, uuid, uuid, text),
  public.order_channel(uuid, uuid, uuid), public.set_booking_change_policy(uuid, uuid, int, int, boolean), public.booking_change_policy_get(uuid, uuid),
  public.create_booking_link(uuid, uuid, uuid, int), public.queue_customer_message(uuid, uuid, uuid, text, text, text, text, uuid, text, text),
  public.outbox_list(uuid, uuid, uuid, uuid, int), public.cancel_outbound_message(uuid, uuid, uuid, text), public.requeue_outbound_message(uuid, uuid, uuid, text),
  public.worker_outbox_claim(int, int), public.worker_outbox_report(uuid, uuid, text, text, text), public.worker_outbox_delivery(uuid, text, text)
  from public, anon, authenticated;
grant execute on function public.publish_order_update(uuid, uuid, uuid, text, text, text), public.create_order_request(uuid, uuid, uuid, text, text, text, bigint, int),
  public.cancel_order_request(uuid, uuid, uuid, text), public.share_order_item(uuid, uuid, uuid, uuid), public.unshare_order_item(uuid, uuid, uuid, text),
  public.order_channel(uuid, uuid, uuid), public.set_booking_change_policy(uuid, uuid, int, int, boolean), public.booking_change_policy_get(uuid, uuid),
  public.create_booking_link(uuid, uuid, uuid, int), public.queue_customer_message(uuid, uuid, uuid, text, text, text, text, uuid, text, text),
  public.outbox_list(uuid, uuid, uuid, uuid, int), public.cancel_outbound_message(uuid, uuid, uuid, text), public.requeue_outbound_message(uuid, uuid, uuid, text)
  to authenticated;
grant execute on function public.worker_outbox_claim(int, int), public.worker_outbox_report(uuid, uuid, text, text, text), public.worker_outbox_delivery(uuid, text, text) to bortys_worker;

-- Cópia da empresa: o histórico do canal (andamento, pedidos, documentos compartilhados, remarcações, fila de mensagens) entra na exportação.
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
    ('booking_change_policy', 'row', '{}'),
    ('booking_changes', 'uuid', '{}'),
    ('booking_service_events', 'uuid', '{}'),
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
    ('order_requests', 'uuid', '{}'),
    ('order_shared_items', 'uuid', '{}'),
    ('order_updates', 'uuid', '{}'),
    ('outbound_message_events', 'row', '{}'),
    ('outbound_messages', 'uuid', '{}'),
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
