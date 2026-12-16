-- Central de Links e Documentos: a infraestrutura comum dos links do Bortys.
--
-- Contrato único (todo link novo obedece): código aleatório de 256 bits, só o resumo guardado e o código mostrado uma vez;
-- uma CLASSE DE PODER declarada na criação (`view`, `pay`), checada em toda função pública; vencimento obrigatório; revogação com
-- motivo; resposta idêntica para qualquer link que não valha; limites por link, por código desconhecido e global; contagem de
-- aberturas e de tentativas em link morto; compartilhamento DECLARADO (nunca "mensagem enviada"); histórico imutável.
--
-- Tipos desta migration, ambos sobre registros que já existem (nada é duplicado):
--   charge_payment  poder `pay`   um recebível (parcela, cobrança, saldo): o cliente paga o saldo ou o valor parcial fixado
--   order_tracking  poder `view`  uma ordem de serviço: leitura limitada do andamento, sem custo, margem nem dado interno
-- O Link de Aceite (proposta, aceite, sinal) continua na tabela própria, já validada: a Central o LÊ e o REVOGA pela função do
-- dono dele; os tipos novos nascem direto neste contrato. Migrar o aceite para cá é decisão registrada em docs/CENTRAL_DE_LINKS.md.
--
-- O pagamento não ganha motor novo: o link cria uma tentativa de pagamento do núcleo A2 (a mesma do sinal). Só evento
-- autenticado do provedor baixa o recebível. O navegador nunca prova pagamento.
--
-- risco: aditiva (duas tabelas, funções novas, duas features, um tipo de evento do sinal). Recria `acceptance_request_payment`
-- só para usar o mesmo ajudante de pagamento (mesmo comportamento, mesmos testes). Quatro funções novas para `anon`
-- (`link_view`, `link_pay`, `link_message` e a leitura); nenhuma permissão existente é ampliada.
-- Para desfazer: supabase/rollbacks/20261216200000_document_links.down.sql.

insert into public.features (key, module_key, name, description, default_on) values
  ('finance.charge_link', 'finance', 'Link de cobrança',
   'Enviar um link para o cliente pagar uma cobrança ou parcela, no valor do saldo ou num valor parcial definido pela empresa', true),
  ('service.order_tracking', 'service', 'Acompanhamento da ordem pelo cliente',
   'Dar ao cliente um link só de leitura com a situação da ordem de serviço, sem dados internos', true);

-- ───────────────────────── tabelas ─────────────────────────

create table public.document_links (
  tenant_id      uuid not null references public.tenants (id),
  unit_id        uuid not null,
  id             uuid not null default gen_random_uuid(),
  kind           text not null check (kind in ('charge_payment', 'order_tracking', 'order_response', 'booking_change')),
  power          text not null check (power in ('view', 'pay', 'respond', 'manage')),
  subject_type   text not null check (subject_type in ('receivable', 'work_order', 'order_request', 'booking')),
  subject_id     uuid not null,
  token_hash     text not null unique check (token_hash ~ '^[0-9a-f]{64}$'),
  state          text not null default 'active' check (state in ('active', 'revoked')),
  expires_at     timestamptz not null,
  amount_cents   bigint check (amount_cents is null or amount_cents between 1 and 1000000000000),
  opened_at      timestamptz,
  view_count     int not null default 0 check (view_count >= 0),
  blocked_count  int not null default 0 check (blocked_count >= 0),
  blocked_at     timestamptz,
  share_count    int not null default 0 check (share_count >= 0),
  last_shared_how text check (last_shared_how in ('copy', 'native_share', 'whatsapp_link', 'email_link', 'sms_link', 'qr', 'other')),
  last_shared_at timestamptz,
  revoked_at     timestamptz,
  revoked_reason text check (length(revoked_reason) <= 300),
  created_by     uuid,
  created_at     timestamptz not null default now(),
  primary key (tenant_id, id),
  -- o poder e o assunto vêm do tipo e de nenhum outro lugar: um link nunca ganha poder que o tipo não prevê
  -- escrito como OU plano (e não como IN de tuplas): a cópia restaurada precisa reproduzir exatamente a mesma definição
  check ((kind = 'charge_payment' and power = 'pay' and subject_type = 'receivable')
      or (kind = 'order_tracking' and power = 'view' and subject_type = 'work_order')
      or (kind = 'order_response' and power = 'respond' and subject_type = 'order_request')
      or (kind = 'booking_change' and power = 'manage' and subject_type = 'booking')),
  check (amount_cents is null or kind = 'charge_payment'),
  check ((state = 'revoked') = (revoked_at is not null)),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);
create index document_links_subject_idx on public.document_links (tenant_id, unit_id, subject_type, subject_id);
create index document_links_unit_idx on public.document_links (tenant_id, unit_id, created_at desc);

create table public.document_link_events (
  tenant_id  uuid not null,
  unit_id    uuid not null,
  link_id    uuid not null,
  seq        bigint generated always as identity,
  kind       text not null check (kind in ('link_created', 'link_opened', 'link_shared', 'link_revoked', 'link_unavailable',
                                           'payment_requested', 'customer_message', 'request_answered', 'booking_rescheduled', 'message_queued',
                                           'booking_cancelled')),
  actor_kind text not null check (actor_kind in ('staff', 'customer', 'system')),
  actor_user uuid,
  data       jsonb not null default '{}'::jsonb,
  at         timestamptz not null default now(),
  primary key (tenant_id, seq),
  foreign key (tenant_id, link_id) references public.document_links (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id)
);
create index document_link_events_link_idx on public.document_link_events (tenant_id, link_id, seq);
create index document_link_events_unit_idx on public.document_link_events (tenant_id, unit_id);

create trigger a_guard before update or delete on public.document_links
  for each row execute function app.guard_closing_row('state', 'opened_at', 'view_count', 'blocked_count', 'blocked_at', 'share_count',
                                                      'last_shared_how', 'last_shared_at', 'revoked_at', 'revoked_reason');
create trigger a_guard before update or delete on public.document_link_events
  for each row execute function app.guard_closing_row('__none__');
create trigger a_no_truncate before truncate on public.document_links for each statement execute function app.forbid_change();
create trigger a_no_truncate before truncate on public.document_link_events for each statement execute function app.forbid_change();
create trigger q_unit_state after insert or update or delete on public.document_links for each row execute function app.guard_unit_state();
create trigger a0_account_gate before insert or update or delete on public.document_links for each row execute function app.gate_account_writes();
create trigger q_unit_state after insert or update or delete on public.document_link_events for each row execute function app.guard_unit_state();
create trigger a0_account_gate before insert or update or delete on public.document_link_events for each row execute function app.gate_account_writes();

alter table public.document_links enable row level security;
alter table public.document_link_events enable row level security;
revoke all on public.document_links, public.document_link_events from public, anon, authenticated, bortys_worker;

alter table public.closing_events drop constraint closing_events_kind_check;
alter table public.closing_events add constraint closing_events_kind_check check (kind in (
  'proposal_issued', 'proposal_superseded', 'proposal_withdrawn', 'link_created', 'link_revoked', 'link_opened', 'link_shared',
  'link_unavailable', 'change_requested', 'accepted', 'formalized', 'effectuated', 'order_created', 'payment_requested'));

-- ───────────────────────── ajudantes ─────────────────────────

create function app.document_event(p_tenant uuid, p_link uuid, p_kind text, p_actor text, p_data jsonb default '{}'::jsonb) returns void
language sql security definer set search_path = '' as
$$
  insert into public.document_link_events (tenant_id, unit_id, link_id, kind, actor_kind, actor_user, data)
  select l.tenant_id, l.unit_id, l.id, p_kind, p_actor, app.uid(), coalesce(p_data, '{}'::jsonb)
    from public.document_links l where l.tenant_id = p_tenant and l.id = p_link
$$;
revoke all on function app.document_event(uuid, uuid, text, text, jsonb) from public, anon, authenticated;

-- Quem pode o quê, por tipo. O poder do link nunca decide permissão da equipe: aqui só se diz quem cria, vê e revoga cada tipo.
create function app.document_gate(p_tenant uuid, p_unit uuid, p_kind text, p_write boolean) returns void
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

-- O contexto de um código: o link, se está valendo e por quê. Nunca devolve o assunto para quem não pode ver.
create function app.document_link_context(p_token text)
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

-- Link que não vale: a equipe passa a saber (contagem e, na primeira vez, um evento), e a resposta continua idêntica.
create function app.document_link_blocked(p_tenant uuid, p_link uuid, p_why text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_first boolean;
begin
  begin
    update public.document_links set blocked_count = blocked_count + 1, blocked_at = coalesce(blocked_at, now())
     where tenant_id = p_tenant and id = p_link returning blocked_count = 1 into v_first;
    if v_first then perform app.document_event(p_tenant, p_link, 'link_unavailable', 'customer', pg_catalog.jsonb_build_object('why', p_why)); end if;
  exception when others then null;
  end;
end $$;
revoke all on function app.document_link_blocked(uuid, uuid, text) from public, anon, authenticated;

-- A cobrança de um recebível pelo núcleo A2: uma tentativa viva por vez, valor = saldo (ou o parcial fixado, nunca acima do saldo),
-- chave do cliente nunca vira chave da tentativa, conta de provedor ativa da unidade (simulador ou sandbox; `live` não existe).
create function app.link_payment_attempt(r public.receivables, p_scope text, p_key text, p_amount bigint, p_expires timestamptz) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare acc public.provider_accounts; a public.payment_attempts; v_key text; v_id uuid := gen_random_uuid(); v_balance bigint; v_amount bigint;
begin
  if r.status = 'cancelled' then return pg_catalog.jsonb_build_object('ok', false, 'error', 'no_deposit'); end if;
  if r.status = 'paid' then return pg_catalog.jsonb_build_object('ok', false, 'error', 'paid'); end if;
  v_key := app.closing_text_hash(p_scope || ':' || p_key);
  select * into a from public.payment_attempts x where x.tenant_id = r.tenant_id and x.idempotency_key = v_key;
  if found then return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_requested', 'attempt_status', a.status); end if;
  select * into a from public.payment_attempts x where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id and x.receivable_id = r.id
     and x.method = 'link' and x.status in ('created', 'pending');
  if found then return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_requested', 'attempt_status', a.status); end if;
  select * into acc from public.provider_accounts x
   where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id and x.channel = 'payments' and x.status = 'active'
     and x.mode in ('simulator', 'sandbox') order by x.created_at, x.id limit 1;
  if not found then return pg_catalog.jsonb_build_object('ok', false, 'error', 'no_provider'); end if;
  v_balance := r.total_cents - r.paid_cents;
  v_amount := case when p_amount is null then v_balance else least(p_amount, v_balance) end;
  insert into public.payment_attempts (tenant_id, unit_id, id, legal_entity_id, receivable_id, provider_account_id, method,
                                       amount_cents, currency, idempotency_key, expires_at)
  values (r.tenant_id, r.unit_id, v_id, r.legal_entity_id, r.id, acc.id, 'link', v_amount, r.currency, v_key, p_expires);
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'requested', 'attempt_status', 'created', 'attempt', v_id, 'amount_cents', v_amount);
end $$;
revoke all on function app.link_payment_attempt(public.receivables, text, text, bigint, timestamptz) from public, anon, authenticated;

-- O sinal pelo Link de Aceite passa a usar o mesmo ajudante (comportamento idêntico).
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
revoke all on function public.acceptance_request_payment(text, text) from public, authenticated;
grant execute on function public.acceptance_request_payment(text, text) to anon;

-- ───────────────────────── equipe: criar, listar, compartilhar, revogar ─────────────────────────

create function public.create_document_link(p_tenant uuid, p_unit uuid, p_kind text, p_subject uuid, p_days int default null,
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

-- Lista os links de um assunto (ou todos os do tipo), sem nunca devolver código nem resumo dele.
create function public.document_links_list(p_tenant uuid, p_unit uuid, p_kind text default null, p_subject uuid default null)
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

create function public.document_link_timeline(p_tenant uuid, p_unit uuid, p_link uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare l public.document_links;
begin
  select * into l from public.document_links where tenant_id = p_tenant and unit_id = p_unit and id = p_link;
  if not found then raise exception 'unknown link' using errcode = '22023'; end if;
  perform app.document_gate(p_tenant, p_unit, l.kind, false);
  return coalesce((select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object('at', e.at, 'kind', e.kind, 'actor', e.actor_kind, 'data', e.data) order by e.seq)
                   from public.document_link_events e where e.tenant_id = p_tenant and e.link_id = p_link), '[]'::jsonb);
end $$;

create function public.mark_document_link_shared(p_tenant uuid, p_unit uuid, p_link uuid, p_how text) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.document_links;
begin
  if p_how is null or p_how not in ('copy', 'native_share', 'whatsapp_link', 'email_link', 'sms_link', 'qr', 'other') then
    raise exception 'invalid sharing method' using errcode = '22023';
  end if;
  select * into l from public.document_links where tenant_id = p_tenant and unit_id = p_unit and id = p_link for update;
  if not found or l.state <> 'active' or l.expires_at <= now() then raise exception 'unknown or closed link' using errcode = '22023'; end if;
  perform app.document_gate(p_tenant, p_unit, l.kind, true);
  update public.document_links set share_count = share_count + 1, last_shared_how = p_how, last_shared_at = now()
   where tenant_id = p_tenant and id = p_link;
  perform app.document_event(p_tenant, p_link, 'link_shared', 'staff', pg_catalog.jsonb_build_object('how', p_how, 'declared', true));
end $$;

create function public.revoke_document_link(p_tenant uuid, p_unit uuid, p_link uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.document_links;
begin
  perform app.require_reason(p_reason);
  select * into l from public.document_links where tenant_id = p_tenant and unit_id = p_unit and id = p_link for update;
  if not found then raise exception 'unknown link' using errcode = '22023'; end if;
  perform app.document_gate(p_tenant, p_unit, l.kind, true);
  if l.state = 'revoked' then return; end if;
  update public.document_links set state = 'revoked', revoked_at = now(), revoked_reason = left(btrim(p_reason), 300)
   where tenant_id = p_tenant and id = p_link;
  perform app.document_event(p_tenant, p_link, 'link_revoked', 'staff', pg_catalog.jsonb_build_object('reason', left(btrim(p_reason), 300)));
end $$;

-- ───────────────────────── a Central: uma leitura, todos os tipos, cada ação pelo dono do tipo ─────────────────────────
-- Une o Link de Aceite (tabela própria) e os links da Central. Cada linha só aparece para quem pode ler o tipo dela.
create function public.links_overview(p_tenant uuid, p_unit uuid, p_limit int default 100) returns jsonb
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

-- ───────────────────────── o cliente: uma porta de leitura, uma de pagamento, uma de recado ─────────────────────────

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

create function public.link_view(p_token text) returns jsonb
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
revoke all on function public.link_view(text) from public, authenticated;
grant execute on function public.link_view(text) to anon;

create function public.link_pay(p_token text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare c record; r public.receivables; v jsonb;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_write_guard('link_pay:all', 300);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select * into c from app.document_link_context(p_token);
  if c.link_id is null then
    perform app.public_write_guard('link_pay:unknown', 60);
    return v_unavailable;
  end if;
  perform app.public_write_guard('link_pay:' || c.link_id::text, 10);
  -- o poder do link é conferido aqui, não na tela: só `pay` paga; um link de leitura responde como um que não vale
  if not c.ok or c.power <> 'pay' or c.kind <> 'charge_payment' then return v_unavailable; end if;
  perform app.lock_tenant(c.tenant_id);
  select * into r from public.receivables x where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.id = c.subject_id for update;
  if not found then return v_unavailable; end if;
  v := app.link_payment_attempt(r, c.link_id::text, p_key, c.amount_cents, least(c.expires_at, now() + interval '3 days'));
  if v ->> 'state' = 'requested' then
    perform app.document_event(c.tenant_id, c.link_id, 'payment_requested', 'customer',
      pg_catalog.jsonb_build_object('attempt', v ->> 'attempt', 'amount_cents', (v ->> 'amount_cents')::bigint));
  end if;
  return v - 'attempt' - 'amount_cents';
end $$;
revoke all on function public.link_pay(text, text) from public, authenticated;
grant execute on function public.link_pay(text, text) to anon;

-- Recado do cliente pelo link de acompanhamento: texto curto no histórico da empresa, sem alterar a ordem.
create function public.link_message(p_token text, p_message text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare c record; v_msg text := btrim(coalesce(p_message, ''));
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_write_guard('link_msg:all', 300);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or length(v_msg) not between 3 and 500 or v_msg ~ '[\x01-\x08\x0b-\x1f\x7f]'
     or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select * into c from app.document_link_context(p_token);
  if c.link_id is null then
    perform app.public_write_guard('link_msg:unknown', 60);
    return v_unavailable;
  end if;
  perform app.public_write_guard('link_msg:' || c.link_id::text, 20);
  if not c.ok or c.kind <> 'order_tracking' then return v_unavailable; end if;
  perform app.lock_tenant(c.tenant_id);
  if exists (select 1 from public.document_link_events e where e.tenant_id = c.tenant_id and e.link_id = c.link_id
               and e.kind = 'customer_message' and e.data ->> 'key' = p_key) then
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_sent');
  end if;
  if (select count(*) from public.document_link_events e where e.tenant_id = c.tenant_id and e.link_id = c.link_id and e.kind = 'customer_message') >= 10 then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'limit');
  end if;
  perform app.document_event(c.tenant_id, c.link_id, 'customer_message', 'customer', pg_catalog.jsonb_build_object('message', v_msg, 'key', p_key));
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'sent');
end $$;
revoke all on function public.link_message(text, text, text) from public, authenticated;
grant execute on function public.link_message(text, text, text) to anon;

revoke all on function public.create_document_link(uuid, uuid, text, uuid, int, bigint), public.document_links_list(uuid, uuid, text, uuid),
  public.document_link_timeline(uuid, uuid, uuid), public.mark_document_link_shared(uuid, uuid, uuid, text),
  public.revoke_document_link(uuid, uuid, uuid, text), public.links_overview(uuid, uuid, int) from public, anon;
grant execute on function public.create_document_link(uuid, uuid, text, uuid, int, bigint), public.document_links_list(uuid, uuid, text, uuid),
  public.document_link_timeline(uuid, uuid, uuid), public.mark_document_link_shared(uuid, uuid, uuid, text),
  public.revoke_document_link(uuid, uuid, uuid, text), public.links_overview(uuid, uuid, int) to authenticated;
