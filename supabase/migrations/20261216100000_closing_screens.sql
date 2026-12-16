-- Fechamento, integração às telas: o que as telas precisam para acompanhar o Link de Aceite sem inventar nada.
--  * `closing_links`: todos os links de um orçamento (ativo, vencido, revogado, encerrado, usado), com visualizações,
--    tentativas em link indisponível e compartilhamentos. O código do link nunca volta aqui: só existe na resposta da criação.
--  * `mark_link_shared`: a equipe declara que levou o link ao cliente (copiou, abriu o compartilhamento do aparelho, abriu o
--    aplicativo de mensagens com o texto pronto). É um fato DECLARADO, distinto de "mensagem enviada", que só existiria com um
--    canal configurado (nenhum existe ainda e nada aqui o simula).
--  * indisponibilidade: quando o cliente abre um link vencido, revogado ou encerrado, a equipe passa a saber (contagem e um
--    evento na primeira vez); a resposta pública continua idêntica à de qualquer link inexistente.
--  * `acceptance_request_change`: o cliente pede ajuste pelo próprio link (como no client hub do Jobber e nos comentários do
--    PandaDoc): um texto curto, no histórico, sem alterar a proposta nem o aceite; a equipe vê no painel e reemite se quiser.
--  * evidência de rede: o banco não confia em cabeçalho que o chamador possa preencher. O app não chama o banco pelo navegador:
--    quem chama é o servidor, que conhece o endereço e o navegador do cliente. Passa a valer só o que o servidor DECLARA nos
--    cabeçalhos próprios, e o registro diz isso (`source`). Serve para correlação, nunca para autorizar nem como prova de identidade.
--
-- risco: recria `app.closing_evidence` (deixa de ler `cf-connecting-ip`, `x-forwarded-for` e `user-agent`, que não eram confiáveis
-- nesta arquitetura), `public.acceptance_view` (só acrescenta a contagem de tentativa em link indisponível, dentro de um bloco que
-- nunca altera a resposta) e `public.closing_board` (mais colunas); troca a guarda de colunas mutáveis de `acceptance_links` e amplia
-- a lista de tipos de evento; a superfície sem login ganha uma terceira função (`acceptance_request_change`, só para `anon`, com as
-- mesmas travas de limite e resposta uniforme). Nenhuma permissão é ampliada: as duas funções novas são só para quem entrou e tem `quotes.read`/`quotes.write`.
-- Para desfazer: supabase/rollbacks/20261216100000_closing_screens.down.sql.

-- ───────────────────────── colunas e eventos ─────────────────────────

alter table public.acceptance_links
  add column blocked_count int not null default 0 check (blocked_count >= 0),
  add column blocked_at timestamptz;

drop trigger a_guard on public.acceptance_links;
create trigger a_guard before update or delete on public.acceptance_links
  for each row execute function app.guard_closing_row('state', 'opened_at', 'view_count', 'revoked_at', 'revoked_reason',
                                                      'blocked_count', 'blocked_at');

alter table public.closing_events drop constraint closing_events_kind_check;
alter table public.closing_events add constraint closing_events_kind_check check (kind in (
  'proposal_issued', 'proposal_superseded', 'proposal_withdrawn', 'link_created', 'link_revoked', 'link_opened', 'link_shared',
  'link_unavailable', 'change_requested', 'accepted', 'formalized', 'effectuated', 'order_created'));

-- ───────────────────────── evidência de rede: só o que o servidor do app declara ─────────────────────────

create or replace function app.closing_evidence(p_tenant uuid) returns jsonb
language plpgsql stable set search_path = '' as
$$
declare h jsonb; ip text; ua text;
begin
  begin
    h := nullif(pg_catalog.current_setting('request.headers', true), '')::jsonb;
  exception when others then
    h := null;
  end;
  ip := nullif(btrim(coalesce(h ->> 'x-bortys-client-ip', '')), '');
  if ip is not null and ip !~ '^[0-9a-fA-F:.]{3,45}$' then ip := null; end if;
  ua := nullif(btrim(left(coalesce(h ->> 'x-bortys-client-ua', ''), 300)), '');
  return pg_catalog.jsonb_build_object(
    'ip_hash', case when ip is null then null else app.closing_text_hash(ip || ':' || p_tenant::text) end,
    'ua_hash', case when ua is null then null else app.closing_text_hash(ua || ':' || p_tenant::text) end,
    'source', case when ip is null and ua is null then null else 'declared_by_app' end);
end $$;
revoke all on function app.closing_evidence(uuid) from public, anon, authenticated;

-- ───────────────────────── a página pública passa a registrar a tentativa em link indisponível ─────────────────────────

create or replace function public.acceptance_view(p_token text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare l public.acceptance_links; p public.quote_proposals; q public.quotes; v_known boolean; v_acc public.acceptances;
        v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_read_guard('acceptance:all', 3000);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' then
    perform app.public_read_guard('acceptance:unknown', 60);
    return v_unavailable;
  end if;
  select * into l from public.acceptance_links where token_hash = app.closing_text_hash(p_token);
  v_known := found;
  perform app.public_read_guard(case when v_known then 'acceptance:' || l.id::text else 'acceptance:unknown' end,
                                case when v_known then 120 else 60 end);
  if not v_known then return v_unavailable; end if;
  select * into p from public.quote_proposals where tenant_id = l.tenant_id and id = l.proposal_id;
  select * into q from public.quotes where tenant_id = p.tenant_id and unit_id = p.unit_id and id = p.quote_id;
  select * into v_acc from public.acceptances where tenant_id = p.tenant_id and proposal_id = p.id;
  if l.state <> 'active' or l.expires_at <= now() or p.state <> 'current'
     or not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
     or not exists (select 1 from public.units u where u.tenant_id = l.tenant_id and u.id = l.unit_id and u.state = 'active')
     or not app.feature_effective(l.tenant_id, 'sales.acceptance_link') then
    -- a equipe precisa saber que o cliente tentou: conta e, na primeira vez, um evento. Nada disso muda a resposta: qualquer falha
    -- aqui (conta bloqueada, unidade encerrada) é engolida, e o chamador vê exatamente o que veria com um link inexistente.
    begin
      update public.acceptance_links set blocked_count = blocked_count + 1, blocked_at = coalesce(blocked_at, now())
        where tenant_id = l.tenant_id and id = l.id;
      if l.blocked_at is null then
        perform app.closing_event(l.tenant_id, l.unit_id, p.quote_id, p.id, 'link_unavailable', 'customer',
          pg_catalog.jsonb_build_object('link', l.id, 'why', case
            when l.state <> 'active' then 'revoked' when l.expires_at <= now() then 'expired' when p.state <> 'current' then 'closed'
            else 'unavailable' end));
      end if;
    exception when others then
      null;
    end;
    return v_unavailable;
  end if;
  update public.acceptance_links set view_count = view_count + 1, opened_at = coalesce(opened_at, now()) where tenant_id = l.tenant_id and id = l.id;
  if l.opened_at is null then
    perform app.closing_event(l.tenant_id, l.unit_id, p.quote_id, p.id, 'link_opened', 'customer');
  end if;
  return pg_catalog.jsonb_build_object('ok', true,
    'can_accept', v_acc.id is null and q.status = 'sent' and q.valid_until > now(),
    'accepted', v_acc.id is not null, 'accepted_at', v_acc.accepted_at,
    'signer', v_acc.signer_name, 'reference', case when v_acc.id is null then null else left(v_acc.id::text, 8) end,
    'change_requests', (select count(*) from public.closing_events e where e.tenant_id = p.tenant_id and e.proposal_id = p.id and e.kind = 'change_requested'),
    'expires_at', l.expires_at, 'proposal_hash', p.content_hash, 'terms_hash', p.terms_hash, 'proposal', p.content);
end $$;
revoke all on function public.acceptance_view(text) from public, authenticated;
grant execute on function public.acceptance_view(text) to anon;


-- ───────────────────────── o cliente pede ajuste pelo link ─────────────────────────

create function public.acceptance_request_change(p_token text, p_message text, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  l public.acceptance_links; p public.quote_proposals; q public.quotes;
  v_msg text := btrim(coalesce(p_message, ''));
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_write_guard('acceptance_change:all', 300);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or length(v_msg) not between 3 and 500
     or v_msg ~ '[\x01-\x08\x0b-\x1f\x7f]' or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select * into l from public.acceptance_links where token_hash = app.closing_text_hash(p_token);
  if not found then
    perform app.public_write_guard('acceptance_change:unknown', 60);
    return v_unavailable;
  end if;
  perform app.public_write_guard('acceptance_change:' || l.id::text, 10);
  perform app.lock_tenant(l.tenant_id);
  select * into p from public.quote_proposals where tenant_id = l.tenant_id and id = l.proposal_id;
  -- mesma ordem de trava de todo o Fechamento: orçamento, depois proposta
  select * into q from public.quotes where tenant_id = p.tenant_id and unit_id = p.unit_id and id = p.quote_id for update;
  select * into p from public.quote_proposals where tenant_id = l.tenant_id and id = l.proposal_id for update;
  if l.state <> 'active' or l.expires_at <= now() or p.state <> 'current'
     or not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
     or not exists (select 1 from public.units u where u.tenant_id = l.tenant_id and u.id = l.unit_id and u.state = 'active' and not u.account_blocked)
     or not app.feature_effective(l.tenant_id, 'sales.acceptance_link') then
    return v_unavailable;
  end if;
  -- a mesma chave de volta (duplo clique, rede ruim) não cria um segundo pedido
  if exists (select 1 from public.closing_events e where e.tenant_id = p.tenant_id and e.proposal_id = p.id
               and e.kind = 'change_requested' and e.data ->> 'key' = p_key) then
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_sent');
  end if;
  if exists (select 1 from public.acceptances a where a.tenant_id = p.tenant_id and a.proposal_id = p.id) or q.status <> 'sent' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'closed');
  end if;
  if (select count(*) from public.closing_events e where e.tenant_id = p.tenant_id and e.proposal_id = p.id and e.kind = 'change_requested') >= 5 then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'limit');
  end if;
  perform app.closing_event(p.tenant_id, p.unit_id, p.quote_id, p.id, 'change_requested', 'customer',
    pg_catalog.jsonb_build_object('link', l.id, 'key', p_key, 'message', v_msg));
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'sent');
end $$;

-- ───────────────────────── regras e termos (leitura da equipe) ─────────────────────────

-- As tabelas do Fechamento não são lidas direto: quem tem `quotes.read` vê as regras da empresa e os modelos de termos
-- (os mesmos textos que o cliente lê no link). Sem a permissão ou com o módulo desligado, é recusado.
create function public.closing_settings(p_tenant uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare pol public.closing_policies := app.closing_policy(p_tenant);
begin
  if not app.module_enabled(p_tenant, 'sales') or not app.has_perm(p_tenant, 'quotes.read') then
    raise exception 'permission quotes.read required' using errcode = '42501';
  end if;
  return pg_catalog.jsonb_build_object(
    'policy', pg_catalog.jsonb_build_object('require_acceptance', pol.require_acceptance, 'require_formalization', pol.require_formalization,
      'require_deposit', pol.require_deposit, 'auto_effectuate', pol.auto_effectuate, 'link_days', pol.link_days),
    'can_edit', app.has_perm(p_tenant, 'quotes.approve'),
    'terms', coalesce((select jsonb_agg(pg_catalog.jsonb_build_object('id', t.id, 'version', t.version, 'title', t.title,
        'body', t.body, 'active', t.active, 'created_at', t.created_at) order by t.version desc)
      from (select * from public.closing_terms where tenant_id = p_tenant order by version desc limit 50) t), '[]'::jsonb));
end $$;

-- ───────────────────────── links de um orçamento (equipe) ─────────────────────────

create function public.closing_links(p_tenant uuid, p_unit uuid, p_quote uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.read');
  return coalesce((
    select pg_catalog.jsonb_agg(row_to_json(x)::jsonb order by x.created_at desc) from (
      select l.id, l.proposal_id, p.version, l.created_at, l.expires_at, l.revoked_at, l.revoked_reason,
             l.view_count as views, l.opened_at, l.blocked_count, l.blocked_at,
             case when l.state = 'revoked' then 'revoked'
                  when exists (select 1 from public.acceptances a where a.tenant_id = p.tenant_id and a.proposal_id = p.id) then 'used'
                  when p.state <> 'current' then 'closed'
                  when l.expires_at <= now() then 'expired'
                  else 'active' end as state,
             (select count(*) from public.closing_events e where e.tenant_id = l.tenant_id and e.kind = 'link_shared'
                and e.data ->> 'link' = l.id::text) as shares,
             (select max(e.at) from public.closing_events e where e.tenant_id = l.tenant_id and e.kind = 'link_shared'
                and e.data ->> 'link' = l.id::text) as last_shared_at,
             (select e.data ->> 'how' from public.closing_events e where e.tenant_id = l.tenant_id and e.kind = 'link_shared'
                and e.data ->> 'link' = l.id::text order by e.at desc, e.seq desc limit 1) as last_shared_how
      from public.acceptance_links l
      join public.quote_proposals p on p.tenant_id = l.tenant_id and p.id = l.proposal_id
      where l.tenant_id = p_tenant and l.unit_id = p_unit and p.quote_id = p_quote
      order by l.created_at desc limit 20) x), '[]'::jsonb);
end $$;

-- ───────────────────────── "levei o link ao cliente": fato declarado, nunca mensagem enviada ─────────────────────────

create function public.mark_link_shared(p_tenant uuid, p_unit uuid, p_link uuid, p_how text) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.acceptance_links; p public.quote_proposals;
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.write');
  perform app.require_feature(p_tenant, 'sales.acceptance_link');
  if p_how is null or p_how not in ('copy', 'native_share', 'whatsapp_link', 'email_link', 'sms_link', 'qr', 'other') then
    raise exception 'invalid way of sharing' using errcode = '22023';
  end if;
  select * into l from public.acceptance_links where tenant_id = p_tenant and unit_id = p_unit and id = p_link;
  if not found or l.state <> 'active' or l.expires_at <= now() then
    raise exception 'unknown or closed link' using errcode = '22023';
  end if;
  select * into p from public.quote_proposals where tenant_id = p_tenant and id = l.proposal_id;
  if p.state <> 'current' then raise exception 'unknown or closed link' using errcode = '22023'; end if;
  -- só registra o que a equipe afirma ter feito; o banco não sabe se algo saiu do aparelho dela
  perform app.closing_event(p_tenant, p_unit, p.quote_id, p.id, 'link_shared', 'staff',
    pg_catalog.jsonb_build_object('link', l.id, 'how', p_how, 'declared', true));
end $$;

-- ───────────────────────── painel: onde cada fechamento está parado ─────────────────────────

drop function public.closing_board(uuid, uuid, int);
create function public.closing_board(p_tenant uuid, p_unit uuid, p_limit int default 100) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_limit int := least(greatest(coalesce(p_limit, 100), 1), 200);
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.read');
  return coalesce((
    select jsonb_agg(row_to_json(x)::jsonb order by x.created_at desc) from (
      select q.id as quote_id, q.customer_id, q.status, q.total_cents, q.valid_until, q.created_at,
             (pr.id is not null) as proposed, (a.id is not null) as accepted, a.accepted_at, (f.id is not null) as formalized,
             (q.status = 'approved') as effectuated, (w.id is not null) as has_order,
             coalesce(w.status = 'done', false) as concluded,
             coalesce((select sum(l.view_count) from public.acceptance_links l where l.tenant_id = pr.tenant_id and l.proposal_id = pr.id), 0) as views,
             exists (select 1 from public.acceptance_links l where l.tenant_id = pr.tenant_id and l.proposal_id = pr.id
                       and l.state = 'active' and l.expires_at > now()) as link_active,
             coalesce((select sum(l.blocked_count) from public.acceptance_links l where l.tenant_id = pr.tenant_id and l.proposal_id = pr.id), 0) as blocked_attempts,
             case when pr.id is null then 'proposal'
                  when a.id is null and q.status = 'sent' then 'acceptance'
                  when q.status = 'sent' then 'effectuation'
                  when w.id is null then 'order'
                  else 'execution' end as waiting_on,
             exists (select 1 from public.closing_events e where e.tenant_id = pr.tenant_id and e.proposal_id = pr.id and e.kind = 'change_requested') as change_requested,
             (select min(l.opened_at) from public.acceptance_links l where l.tenant_id = pr.tenant_id and l.proposal_id = pr.id) as opened_at,
             -- o que pede ação, do mais urgente ao menos: ajuste pedido, aceite esperando efetivação, link aberto e parado há 2 dias,
             -- validade acabando, cliente tentando abrir link que já não vale
             case when a.id is null and exists (select 1 from public.closing_events e where e.tenant_id = pr.tenant_id and e.proposal_id = pr.id and e.kind = 'change_requested') then 'change_requested'
                  when a.id is not null and q.status = 'sent' then 'accepted_waiting'
                  when a.id is null and q.status = 'sent' and (select min(l.opened_at) from public.acceptance_links l where l.tenant_id = pr.tenant_id and l.proposal_id = pr.id) < now() - interval '2 days' then 'stalled'
                  when a.id is null and q.status = 'sent' and q.valid_until < now() + interval '2 days' then 'expiring'
                  when a.id is null and q.status = 'sent' and pr.id is not null and not exists (select 1 from public.acceptance_links l where l.tenant_id = pr.tenant_id and l.proposal_id = pr.id and l.state = 'active' and l.expires_at > now())
                       and exists (select 1 from public.acceptance_links l where l.tenant_id = pr.tenant_id and l.proposal_id = pr.id and l.blocked_count > 0) then 'dead_link_visited'
                  else null end as attention
      from public.quotes q
      left join public.quote_proposals pr on pr.tenant_id = q.tenant_id and pr.quote_id = q.id and pr.state = 'current'
      left join public.acceptances a on a.tenant_id = pr.tenant_id and a.proposal_id = pr.id
      left join public.formalizations f on f.tenant_id = pr.tenant_id and f.proposal_id = pr.id
      left join public.work_orders w on w.tenant_id = q.tenant_id and w.quote_id = q.id and w.status <> 'cancelled'
      where q.tenant_id = p_tenant and q.unit_id = p_unit and q.status in ('sent', 'approved')
        and not coalesce(w.status = 'done', false)
      order by q.created_at desc limit v_limit) x), '[]'::jsonb);
end $$;

-- ───────────────────────── privilégios ─────────────────────────

revoke all on function public.closing_links(uuid, uuid, uuid), public.mark_link_shared(uuid, uuid, uuid, text),
  public.closing_board(uuid, uuid, int), public.closing_settings(uuid) from public, anon;
revoke all on function public.acceptance_request_change(text, text, text) from public, authenticated;
grant execute on function public.closing_links(uuid, uuid, uuid), public.mark_link_shared(uuid, uuid, uuid, text),
  public.closing_board(uuid, uuid, int), public.closing_settings(uuid) to authenticated;
-- só o papel anônimo chama o pedido de ajuste (a chamada do Link de Aceite vai pela chave pública); declarado em contracts/schema-registry.json
grant execute on function public.acceptance_request_change(text, text, text) to anon;
