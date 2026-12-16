-- Fechamento, sinal pelo Link de Aceite: o cliente paga o sinal pelo mesmo link da proposta, sobre o que já existe.
--  * Nada novo no financeiro: o sinal é o recebível `kind = deposit` do orçamento (A1) e a cobrança é uma tentativa de pagamento
--    (A2, método `link`) criada na conta de provedor ativa da unidade. Baixa, taxa, conciliação e reembolso seguem o núcleo A2.
--  * O navegador do cliente NUNCA prova pagamento: a página só mostra o estado do recebível, que só muda por evento do provedor
--    (assinatura conferida, idempotente, valor e conta conferidos) processado pelo núcleo A2.
--  * O valor nunca vem do cliente: é o saldo do recebível do orçamento deste link. O cliente só pede "quero pagar o sinal".
--  * Sem conta de provedor ativa (nenhuma existe ainda fora do simulador) o estado é `no_provider`: a página diz que o pagamento
--    online ainda não está disponível. Nada é simulado nem fingido.
--  * `payment_attempts.checkout_url`: onde o provedor recebe o pagamento (https, só gravada pelo trabalhador com a concessão viva).
--
-- risco: aditiva. Uma coluna nova em `payment_attempts` (fora da lista de colunas imutáveis), uma função do trabalhador
-- (`worker_payments_checkout`), duas funções para `anon` (`acceptance_deposit`, leitura; `acceptance_request_payment`, escrita com
-- limites e resposta uniforme) e um tipo de evento a mais em `closing_events`. Nenhuma função existente muda de assinatura.
-- Para desfazer: supabase/rollbacks/20261216150000_closing_deposit_link.down.sql.

alter table public.payment_attempts
  add column checkout_url text check (checkout_url is null or (length(checkout_url) <= 500 and checkout_url ~ '^https://[^\s\x00-\x1f\x7f]+$'));

alter table public.closing_events drop constraint closing_events_kind_check;
alter table public.closing_events add constraint closing_events_kind_check check (kind in (
  'proposal_issued', 'proposal_superseded', 'proposal_withdrawn', 'link_created', 'link_revoked', 'link_opened', 'link_shared',
  'link_unavailable', 'change_requested', 'accepted', 'formalized', 'effectuated', 'order_created', 'payment_requested'));

-- ───────────────────────── trabalhador: onde o cliente paga ─────────────────────────

create function public.worker_payments_checkout(p_id uuid, p_lease uuid, p_url text) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  if p_url is null or length(p_url) > 500 or p_url !~ '^https://[^\s\x00-\x1f\x7f]+$' then
    raise exception 'invalid checkout address' using errcode = '22023';
  end if;
  update public.payment_attempts set checkout_url = p_url
  where id = p_id and status = 'created' and lease_token = p_lease;
  return found;
end $$;
revoke all on function public.worker_payments_checkout(uuid, uuid, text) from public, anon, authenticated;

-- ───────────────────────── o que o link mostra do sinal ─────────────────────────

create function app.closing_link_context(p_token text)
returns table (link_id uuid, tenant_id uuid, unit_id uuid, proposal_id uuid, quote_id uuid, expires_at timestamptz, ok boolean)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.acceptance_links; p public.quote_proposals;
begin
  select * into l from public.acceptance_links where token_hash = app.closing_text_hash(p_token);
  if not found then return; end if;
  select * into p from public.quote_proposals x where x.tenant_id = l.tenant_id and x.id = l.proposal_id;
  return query select l.id, l.tenant_id, l.unit_id, p.id, p.quote_id, l.expires_at,
    (l.state = 'active' and l.expires_at > now() and p.state = 'current'
     and exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
     and exists (select 1 from public.units u where u.tenant_id = l.tenant_id and u.id = l.unit_id and u.state = 'active' and not u.account_blocked)
     and app.feature_effective(l.tenant_id, 'sales.acceptance_link'));
end $$;
revoke all on function app.closing_link_context(text) from public, anon, authenticated;

create function public.acceptance_deposit(p_token text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; r public.receivables; a public.payment_attempts; v_provider boolean;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_read_guard('acceptance_deposit:all', 3000);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' then
    perform app.public_read_guard('acceptance_deposit:unknown', 60);
    return v_unavailable;
  end if;
  select * into c from app.closing_link_context(p_token);
  perform app.public_read_guard(case when c.link_id is not null then 'acceptance_deposit:' || c.link_id::text else 'acceptance_deposit:unknown' end,
                                case when c.link_id is not null then 120 else 60 end);
  if c.link_id is null or not c.ok then return v_unavailable; end if;
  select * into r from public.receivables x
   where x.tenant_id = c.tenant_id and x.unit_id = c.unit_id and x.source_type = 'quote' and x.source_id = c.quote_id
     and x.kind = 'deposit' and x.status <> 'cancelled';
  if not found then return pg_catalog.jsonb_build_object('ok', true, 'state', 'none'); end if;
  select * into a from public.payment_attempts x
   where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id and x.receivable_id = r.id
   order by x.created_at desc, x.id desc limit 1;
  select exists (select 1 from public.provider_accounts x where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id
                  and x.channel = 'payments' and x.status = 'active' and x.mode in ('simulator', 'sandbox')) into v_provider;
  return pg_catalog.jsonb_build_object('ok', true,
    'state', r.status, 'amount_cents', r.total_cents - r.paid_cents, 'total_cents', r.total_cents, 'currency', r.currency,
    'due_on', r.due_on, 'provider', case when v_provider then 'ready' else 'missing' end,
    'attempt', case when a.id is null then null else pg_catalog.jsonb_build_object(
      'status', a.status,
      'live', a.status in ('created', 'pending') and (a.expires_at is null or a.expires_at > now()),
      'checkout_url', case when a.status = 'pending' and (a.expires_at is null or a.expires_at > now()) then a.checkout_url end,
      'expires_at', a.expires_at) end);
end $$;
revoke all on function public.acceptance_deposit(text) from public, authenticated;
grant execute on function public.acceptance_deposit(text) to anon;

-- ───────────────────────── o cliente pede para pagar o sinal ─────────────────────────

create function public.acceptance_request_payment(p_token text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  c record; r public.receivables; acc public.provider_accounts; a public.payment_attempts;
  v_key text; v_id uuid := gen_random_uuid();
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
     and x.kind = 'deposit' and x.status <> 'cancelled' for update;
  if not found then return pg_catalog.jsonb_build_object('ok', false, 'error', 'no_deposit'); end if;
  if r.status = 'paid' then return pg_catalog.jsonb_build_object('ok', false, 'error', 'paid'); end if;
  -- a chave do cliente vira chave da tentativa só por este link: dois links nunca colidem e a chave não é adivinhável
  v_key := app.closing_text_hash(c.link_id::text || ':' || p_key);
  select * into a from public.payment_attempts x where x.tenant_id = r.tenant_id and x.idempotency_key = v_key;
  if found then return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_requested', 'attempt_status', a.status); end if;
  -- já existe uma tentativa viva (a equipe criou, ou outra aba do cliente): o cliente a acompanha, não cria outra
  select * into a from public.payment_attempts x where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id and x.receivable_id = r.id
     and x.method = 'link' and x.status in ('created', 'pending');
  if found then return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_requested', 'attempt_status', a.status); end if;
  select * into acc from public.provider_accounts x
   where x.tenant_id = r.tenant_id and x.unit_id = r.unit_id and x.channel = 'payments' and x.status = 'active'
     and x.mode in ('simulator', 'sandbox') order by x.created_at, x.id limit 1;
  if not found then return pg_catalog.jsonb_build_object('ok', false, 'error', 'no_provider'); end if;
  insert into public.payment_attempts (tenant_id, unit_id, id, legal_entity_id, receivable_id, provider_account_id, method,
                                       amount_cents, currency, idempotency_key, expires_at)
  values (r.tenant_id, r.unit_id, v_id, r.legal_entity_id, r.id, acc.id, 'link', r.total_cents - r.paid_cents, r.currency, v_key,
          least(c.expires_at, now() + interval '3 days'));
  perform app.closing_event(r.tenant_id, r.unit_id, c.quote_id, c.proposal_id, 'payment_requested', 'customer',
    pg_catalog.jsonb_build_object('attempt', v_id, 'amount_cents', r.total_cents - r.paid_cents));
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'requested', 'attempt_status', 'created');
end $$;
revoke all on function public.acceptance_request_payment(text, text) from public, authenticated;
grant execute on function public.acceptance_request_payment(text, text) to anon;

-- o trabalhador (papel de serviço) é o único que grava o endereço de pagamento
grant execute on function public.worker_payments_checkout(uuid, uuid, text) to bortys_worker;
