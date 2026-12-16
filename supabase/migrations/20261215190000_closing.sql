-- Fechamento: da oportunidade à operação efetivada. Proposta, Aceite, Formalização, Pagamento, Efetivação e Conclusão são
-- etapas separadas e sem ordem obrigatória; quais são exigidas é política da empresa. Nada aqui duplica o que existe:
--  * proposta = orçamento (`quotes`, congelado ao sair de rascunho); aqui só o retrato imutável e com hash do que foi apresentado;
--  * pagamento = `receivables` (só leitura); efetivação = orçamento aprovado e, a pedido, a ordem de serviço já existente;
--  * conclusão/resultado = leitura sobre ordem, recebíveis e custeio já validados.
-- O estado do Fechamento é derivado das tabelas de cada etapa (`closing_status`): não é guardado, então não diverge.
--
-- risco: única mudança em código já validado é `app.enforce_state` (transição sent → approved de orçamento sem usuário, só
-- quando uma função do Fechamento já registrou o aceite e marcou a transação, pelo mesmo mecanismo de gravação nomeada do A2);
-- sem a marca, o comportamento é idêntico ao anterior. Para desfazer: restaurar a definição anterior de `app.enforce_state`
-- (20261209100000_payments_a2.sql) e remover o que está em supabase/rollbacks/20261215190000_closing.down.sql.

-- ───────────────────────── recurso (liga/desliga por empresa) ─────────────────────────

insert into public.features (key, module_key, name, description, default_on) values
  ('sales.acceptance_link', 'sales', 'Link de Aceite',
   'Enviar a proposta por um link para o cliente ver e aceitar, com registro de qual versão foi aceita', true);

-- ───────────────────────── modelos de termos e política ─────────────────────────

create table public.closing_terms (
  tenant_id  uuid not null references public.tenants (id),
  id         uuid not null default gen_random_uuid(),
  version    int not null check (version >= 1),
  title      text not null check (length(btrim(title)) between 2 and 120),
  body       text not null check (length(btrim(body)) between 10 and 20000),
  body_hash  text not null check (body_hash ~ '^[0-9a-f]{64}$'),
  active     boolean not null default true,
  created_by uuid,
  created_at timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, version)
);

create table public.closing_policies (
  tenant_id             uuid primary key references public.tenants (id),
  require_acceptance    boolean not null default true,
  require_formalization boolean not null default false,
  require_deposit       boolean not null default false,
  auto_effectuate       boolean not null default false,
  link_days             int not null default 7 check (link_days between 1 and 30),
  changed_by            uuid,
  changed_at            timestamptz not null default now()
);

-- ───────────────────────── proposta, link, aceite, formalização ─────────────────────────

create table public.quote_proposals (
  tenant_id    uuid not null,
  unit_id      uuid not null,
  id           uuid not null default gen_random_uuid(),
  quote_id     uuid not null,
  version      int not null check (version >= 1),
  state        text not null default 'current' check (state in ('current', 'superseded', 'withdrawn')),
  terms_id     uuid,
  terms_hash   text check (terms_hash ~ '^[0-9a-f]{64}$'),
  content      jsonb not null check (pg_column_size(content) <= 200000),
  content_hash text not null check (content_hash ~ '^[0-9a-f]{64}$'),
  created_by   uuid,
  created_at   timestamptz not null default now(),
  closed_at    timestamptz,
  primary key (tenant_id, id),
  unique (tenant_id, unit_id, id),
  unique (tenant_id, quote_id, version),
  check ((terms_id is null) = (terms_hash is null)),
  check ((state = 'current') = (closed_at is null)),
  foreign key (tenant_id, unit_id, quote_id) references public.quotes (tenant_id, unit_id, id),
  foreign key (tenant_id, terms_id) references public.closing_terms (tenant_id, id)
);
create unique index quote_proposals_one_current on public.quote_proposals (tenant_id, quote_id) where state = 'current';
create index quote_proposals_quote_idx on public.quote_proposals (tenant_id, unit_id, quote_id);
create index quote_proposals_terms_idx on public.quote_proposals (tenant_id, terms_id);

create table public.acceptance_links (
  tenant_id      uuid not null,
  unit_id        uuid not null,
  id             uuid not null default gen_random_uuid(),
  proposal_id    uuid not null,
  token_hash     text not null unique check (token_hash ~ '^[0-9a-f]{64}$'),
  state          text not null default 'active' check (state in ('active', 'revoked')),
  expires_at     timestamptz not null,
  opened_at      timestamptz,
  view_count     int not null default 0 check (view_count >= 0),
  revoked_at     timestamptz,
  revoked_reason text check (length(revoked_reason) <= 300),
  created_by     uuid,
  created_at     timestamptz not null default now(),
  primary key (tenant_id, id),
  check ((state = 'revoked') = (revoked_at is not null)),
  foreign key (tenant_id, unit_id, proposal_id) references public.quote_proposals (tenant_id, unit_id, id)
);
create index acceptance_links_proposal_idx on public.acceptance_links (tenant_id, unit_id, proposal_id);

create table public.acceptances (
  tenant_id       uuid not null,
  unit_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  proposal_id     uuid not null,
  link_id         uuid,
  channel         text not null check (channel in ('link', 'assisted')),
  signer_name     text not null check (length(btrim(signer_name)) between 2 and 80),
  proposal_hash   text not null check (proposal_hash ~ '^[0-9a-f]{64}$'),
  terms_hash      text check (terms_hash ~ '^[0-9a-f]{64}$'),
  evidence        jsonb not null default '{}'::jsonb check (pg_column_size(evidence) <= 4000),
  idempotency_key text check (length(idempotency_key) between 22 and 64),
  accepted_by     uuid,
  accepted_at     timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, proposal_id),
  unique (tenant_id, idempotency_key),
  check ((channel = 'link') = (link_id is not null)),
  foreign key (tenant_id, unit_id, proposal_id) references public.quote_proposals (tenant_id, unit_id, id),
  foreign key (tenant_id, link_id) references public.acceptance_links (tenant_id, id)
);
create index acceptances_proposal_idx on public.acceptances (tenant_id, unit_id, proposal_id);
create index acceptances_link_idx on public.acceptances (tenant_id, link_id);

create table public.formalizations (
  tenant_id     uuid not null,
  unit_id       uuid not null,
  id            uuid not null default gen_random_uuid(),
  proposal_id   uuid not null,
  acceptance_id uuid,
  terms_id      uuid,
  terms_hash    text check (terms_hash ~ '^[0-9a-f]{64}$'),
  source        text not null check (source in ('acceptance', 'assisted')),
  note          text check (length(note) <= 500),
  recorded_by   uuid,
  recorded_at   timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, proposal_id),
  check ((terms_id is null) = (terms_hash is null)),
  foreign key (tenant_id, unit_id, proposal_id) references public.quote_proposals (tenant_id, unit_id, id),
  foreign key (tenant_id, acceptance_id) references public.acceptances (tenant_id, id),
  foreign key (tenant_id, terms_id) references public.closing_terms (tenant_id, id)
);
create index formalizations_proposal_idx on public.formalizations (tenant_id, unit_id, proposal_id);
create index formalizations_acceptance_idx on public.formalizations (tenant_id, acceptance_id);
create index formalizations_terms_idx on public.formalizations (tenant_id, terms_id);

create table public.closing_events (
  id          uuid primary key default gen_random_uuid(),
  seq         bigint generated always as identity,
  tenant_id   uuid not null,
  unit_id     uuid not null,
  quote_id    uuid not null,
  proposal_id uuid,
  kind        text not null check (kind in ('proposal_issued', 'proposal_superseded', 'proposal_withdrawn', 'link_created',
                'link_revoked', 'link_opened', 'accepted', 'formalized', 'effectuated', 'order_created')),
  actor_kind  text not null check (actor_kind in ('staff', 'customer', 'system')),
  actor_user  uuid,
  data        jsonb not null default '{}'::jsonb check (pg_column_size(data) <= 4000),
  at          timestamptz not null default now(),
  foreign key (tenant_id, unit_id, quote_id) references public.quotes (tenant_id, unit_id, id),
  foreign key (tenant_id, proposal_id) references public.quote_proposals (tenant_id, id)
);
create index closing_events_quote_idx on public.closing_events (tenant_id, unit_id, quote_id, at);
create index closing_events_proposal_idx on public.closing_events (tenant_id, proposal_id);

alter table public.closing_terms enable row level security;
alter table public.closing_policies enable row level security;
alter table public.quote_proposals enable row level security;
alter table public.acceptance_links enable row level security;
alter table public.acceptances enable row level security;
alter table public.formalizations enable row level security;
alter table public.closing_events enable row level security;
revoke all on public.closing_terms, public.closing_policies, public.quote_proposals, public.acceptance_links,
  public.acceptances, public.formalizations, public.closing_events from public, anon, authenticated, bortys_worker;

-- somente inclusão: só as colunas listadas podem mudar, nada se apaga nem se esvazia
create function app.guard_closing_row() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'DELETE' or (to_jsonb(new) - tg_argv) is distinct from (to_jsonb(old) - tg_argv) then
    raise exception '% is append-only', tg_table_name using errcode = '42501';
  end if;
  return new;
end $$;
create trigger a_guard before update or delete on public.closing_terms
  for each row execute function app.guard_closing_row('active');
create trigger a_guard before update or delete on public.quote_proposals
  for each row execute function app.guard_closing_row('state', 'closed_at');
create trigger a_guard before update or delete on public.acceptance_links
  for each row execute function app.guard_closing_row('state', 'opened_at', 'view_count', 'revoked_at', 'revoked_reason');
create trigger a_guard before update or delete on public.acceptances
  for each row execute function app.guard_closing_row('__none__');
create trigger a_guard before update or delete on public.formalizations
  for each row execute function app.guard_closing_row('__none__');
create trigger a_guard before update or delete on public.closing_events
  for each row execute function app.guard_closing_row('__none__');
create trigger a_no_truncate before truncate on public.closing_terms for each statement execute function app.forbid_change();
create trigger a_no_truncate before truncate on public.quote_proposals for each statement execute function app.forbid_change();
create trigger a_no_truncate before truncate on public.acceptance_links for each statement execute function app.forbid_change();
create trigger a_no_truncate before truncate on public.acceptances for each statement execute function app.forbid_change();
create trigger a_no_truncate before truncate on public.formalizations for each statement execute function app.forbid_change();
create trigger a_no_truncate before truncate on public.closing_events for each statement execute function app.forbid_change();

-- unidade encerrada ou conta bloqueada não recebe proposta, aceite nem evento novo (mesma regra das demais tabelas com unidade)
do $$
declare t text;
begin
  foreach t in array array['quote_proposals', 'acceptance_links', 'acceptances', 'formalizations', 'closing_events'] loop
    execute format('create trigger q_unit_state after insert or update or delete on public.%I
                    for each row execute function app.guard_unit_state()', t);
  end loop;
  foreach t in array array['quote_proposals', 'acceptance_links', 'acceptances', 'formalizations', 'closing_events'] loop
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
  end loop;
end $$;

-- ───────────────────────── a única exceção na máquina de estados ─────────────────────────

-- Marca da transação + gravação nomeada da linha: só uma função do Fechamento, depois de registrar o aceite, as cria.
create function app.closing_system_write(p_quote uuid) returns boolean
language sql stable security definer set search_path = '' as
$$ select coalesce(pg_catalog.current_setting('app.closing_system', true), '') = 'on'
     and exists (select 1 from app.write_grants g where g.xid = pg_current_xact_id() and g.table_name = 'quotes'
                 and g.row_id = p_quote and g.operation = 'accept') $$;
revoke all on function app.closing_system_write(uuid) from public, anon, authenticated;

create or replace function app.enforce_state() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare
  v_perm text;
  v_unit uuid := nullif(to_jsonb(new) ->> 'unit_id', '')::uuid;
  v_ok boolean;
  v_closing boolean := false;
begin
  if app.uid() is null and not app.is_db_admin()
     and not (app.public_booking_op() and tg_table_name = 'bookings')
     and not (tg_table_name = 'payment_references' and app.a2_system_write('payment_references', new.id)) then
    -- aceite registrado: só a aprovação de um orçamento enviado, e só enquanto a marca da transação e a gravação nomeada existem
    if tg_op = 'UPDATE' and tg_table_name = 'quotes' and old.status = 'sent' and new.status = 'approved'
       and app.closing_system_write(new.id) then
      v_closing := true;
    else
      raise exception 'authentication required' using errcode = '42501';
    end if;
  end if;
  if tg_op = 'INSERT' then
    if not exists (select 1 from app.state_initial where machine = tg_table_name and state = new.status) then
      raise exception '% cannot start as %', tg_table_name, new.status using errcode = '23514';
    end if;
    return new;
  end if;
  if new.status = old.status then return new; end if;
  select permission into v_perm from app.state_transitions
  where machine = tg_table_name and from_state = old.status and to_state = new.status;
  -- única exceção às transições declaradas: a função que cancela orçamento aprovado deixa a autorização
  if v_perm is null and tg_table_name = 'quotes' and old.status = 'approved' and new.status = 'cancelled' then
    if app.consume_grant('quotes', new.id, 'cancel_approved') then v_perm := 'quotes.approve'; end if;
  end if;
  if v_perm is null then
    raise exception '% cannot go from % to %', tg_table_name, old.status, new.status using errcode = '23514';
  end if;
  if v_closing then
    perform app.consume_grant('quotes', new.id, 'accept');
  end if;
  if app.uid() is not null then
    v_ok := case when tg_table_name = 'customers'
                 then app.has_perm_entity(new.tenant_id, v_perm, (to_jsonb(new) ->> 'legal_entity_id')::uuid)
                 else app.has_perm(new.tenant_id, v_perm, v_unit) end;
    if not v_ok then
      raise exception 'permission % required', v_perm using errcode = '42501';
    end if;
  end if;
  perform app.emit_event(new.tenant_id, tg_table_name || '.status_changed', tg_table_name, new.id,
    jsonb_build_object('from', old.status, 'to', new.status, 'unit_id', v_unit));
  return new;
end $$;

-- ───────────────────────── regras internas ─────────────────────────

create function app.closing_hash(p_value jsonb) returns text
language sql immutable set search_path = '' as
$$ select encode(pg_catalog.sha256(pg_catalog.convert_to(p_value::text, 'UTF8')), 'hex') $$;
revoke all on function app.closing_hash(jsonb) from public, anon, authenticated;

create function app.closing_text_hash(p_value text) returns text
language sql immutable set search_path = '' as
$$ select encode(pg_catalog.sha256(pg_catalog.convert_to(p_value, 'UTF8')), 'hex') $$;
revoke all on function app.closing_text_hash(text) from public, anon, authenticated;

-- política da empresa, com os padrões quando ainda não foi definida
create function app.closing_policy(p_tenant uuid) returns public.closing_policies
language sql stable security definer set search_path = '' as
$$
  select coalesce(
    (select p from public.closing_policies p where p.tenant_id = p_tenant),
    row(p_tenant, true, false, false, false, 7, null, now())::public.closing_policies)
$$;
revoke all on function app.closing_policy(uuid) from public, anon, authenticated;

-- Evidência técnica sem dado pessoal: só hashes, ligados à empresa.
create function app.closing_evidence(p_tenant uuid) returns jsonb
language plpgsql stable set search_path = '' as
$$
declare h jsonb; ip text; ua text;
begin
  begin
    h := nullif(pg_catalog.current_setting('request.headers', true), '')::jsonb;
  exception when others then
    h := null;
  end;
  ip := nullif(btrim(split_part(coalesce(h ->> 'cf-connecting-ip', h ->> 'x-forwarded-for', ''), ',', 1)), '');  -- o cabeçalho da borda vem antes: o outro o cliente pode preencher
  ua := nullif(btrim(left(coalesce(h ->> 'user-agent', ''), 300)), '');
  return pg_catalog.jsonb_build_object(
    'ip_hash', case when ip is null then null else app.closing_text_hash(ip || ':' || p_tenant::text) end,
    'ua_hash', case when ua is null then null else app.closing_text_hash(ua || ':' || p_tenant::text) end);
end $$;
revoke all on function app.closing_evidence(uuid) from public, anon, authenticated;

create function app.closing_event(p_tenant uuid, p_unit uuid, p_quote uuid, p_proposal uuid, p_kind text,
                                  p_actor text, p_data jsonb default '{}'::jsonb) returns void
language sql security definer set search_path = '' as
$$
  insert into public.closing_events (tenant_id, unit_id, quote_id, proposal_id, kind, actor_kind, actor_user, data)
  values (p_tenant, p_unit, p_quote, p_proposal, p_kind, p_actor, app.uid(), coalesce(p_data, '{}'::jsonb))
$$;
revoke all on function app.closing_event(uuid, uuid, uuid, uuid, text, text, jsonb) from public, anon, authenticated;

-- O que a política exige e o que já foi cumprido. Pagamento só lê os recebíveis (`kind = deposit`, origem = orçamento).
create function app.closing_requirements(p_tenant uuid, p_quote uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare
  pol public.closing_policies := app.closing_policy(p_tenant);
  v_prop uuid;
  v_acc boolean := false; v_form boolean := false; v_dep boolean := false;
  v_unmet text[] := '{}'; v_unmet_order text[] := '{}';
begin
  select id into v_prop from public.quote_proposals where tenant_id = p_tenant and quote_id = p_quote and state = 'current';
  if v_prop is not null then
    v_acc := exists (select 1 from public.acceptances where tenant_id = p_tenant and proposal_id = v_prop);
    v_form := exists (select 1 from public.formalizations where tenant_id = p_tenant and proposal_id = v_prop);
  end if;
  v_dep := exists (select 1 from public.receivables r where r.tenant_id = p_tenant and r.source_type = 'quote'
                   and r.source_id = p_quote and r.kind = 'deposit' and r.status = 'paid');
  if pol.require_acceptance and not v_acc then v_unmet := array_append(v_unmet, 'acceptance'); end if;
  if pol.require_formalization and not v_form then v_unmet := array_append(v_unmet, 'formalization'); end if;
  -- o sinal só pode ser cobrado depois que o orçamento é aprovado (regra dos recebíveis); por isso ele condiciona a abertura
  -- da ordem de serviço, não a aprovação
  if pol.require_deposit and not v_dep then v_unmet_order := array_append(v_unmet_order, 'deposit'); end if;
  return pg_catalog.jsonb_build_object(
    'required', pg_catalog.jsonb_build_object('acceptance', pol.require_acceptance, 'formalization', pol.require_formalization,
                                              'deposit', pol.require_deposit),
    'met', pg_catalog.jsonb_build_object('acceptance', v_acc, 'formalization', v_form, 'deposit', v_dep),
    'unmet', to_jsonb(v_unmet), 'ready', cardinality(v_unmet) = 0,
    'unmet_for_order', to_jsonb(v_unmet_order), 'ready_for_order', cardinality(v_unmet_order) = 0);
end $$;
revoke all on function app.closing_requirements(uuid, uuid) from public, anon, authenticated;

-- Portão das funções da equipe: módulo ligado e permissão na unidade.
create function app.closing_gate(p_tenant uuid, p_unit uuid, p_perm text) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_unit is null or not app.module_enabled(p_tenant, 'sales') or not app.has_perm(p_tenant, p_perm, p_unit) then
    raise exception 'permission % required', p_perm using errcode = '42501';
  end if;
end $$;
revoke all on function app.closing_gate(uuid, uuid, text) from public, anon, authenticated;

-- ───────────────────────── termos e política (equipe) ─────────────────────────

create function public.save_closing_terms(p_tenant uuid, p_title text, p_body text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid; v_version int;
begin
  if not app.module_enabled(p_tenant, 'sales') or not app.has_perm(p_tenant, 'quotes.approve') then
    raise exception 'permission quotes.approve required' using errcode = '42501';
  end if;
  if p_title is null or length(btrim(p_title)) not between 2 and 120 or p_body is null or length(btrim(p_body)) not between 10 and 20000 then
    raise exception 'invalid terms' using errcode = '22023';
  end if;
  perform app.lock_tenant(p_tenant);
  select coalesce(max(version), 0) + 1 into v_version from public.closing_terms where tenant_id = p_tenant;
  insert into public.closing_terms (tenant_id, version, title, body, body_hash, created_by)
  values (p_tenant, v_version, btrim(p_title), btrim(p_body), app.closing_text_hash(btrim(p_body)), app.uid())
  returning id into v_id;
  perform app.audit(p_tenant, 'closing_terms', 'closing_terms', v_id::text, null, jsonb_build_object('version', v_version), 'novo modelo de termos');
  return v_id;
end $$;

create function public.retire_closing_terms(p_tenant uuid, p_terms uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if not app.module_enabled(p_tenant, 'sales') or not app.has_perm(p_tenant, 'quotes.approve') then
    raise exception 'permission quotes.approve required' using errcode = '42501';
  end if;
  update public.closing_terms set active = false where tenant_id = p_tenant and id = p_terms and active;
  if not found then raise exception 'unknown or already retired terms' using errcode = '22023'; end if;
  perform app.audit(p_tenant, 'closing_terms_retire', 'closing_terms', p_terms::text, null, null, 'modelo aposentado');
end $$;

create function public.set_closing_policy(p_tenant uuid, p_require_acceptance boolean, p_require_formalization boolean,
  p_require_deposit boolean, p_auto_effectuate boolean, p_link_days int) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  if not app.module_enabled(p_tenant, 'sales') or not app.has_perm(p_tenant, 'quotes.approve') then
    raise exception 'permission quotes.approve required' using errcode = '42501';
  end if;
  if p_require_acceptance is null or p_require_formalization is null or p_require_deposit is null or p_auto_effectuate is null
     or p_link_days is null or p_link_days not between 1 and 30 then
    raise exception 'invalid policy' using errcode = '22023';
  end if;
  -- efetivar sozinho sem exigir o aceite nem a formalização aprovaria qualquer orçamento sem confirmação
  if p_auto_effectuate and not (p_require_acceptance or p_require_formalization) then
    raise exception 'automatic effectuation needs acceptance or formalization' using errcode = '22023';
  end if;
  perform app.lock_tenant(p_tenant);
  insert into public.closing_policies (tenant_id, require_acceptance, require_formalization, require_deposit, auto_effectuate,
                                       link_days, changed_by)
  values (p_tenant, p_require_acceptance, p_require_formalization, p_require_deposit, p_auto_effectuate, p_link_days, app.uid())
  on conflict (tenant_id) do update set require_acceptance = excluded.require_acceptance,
    require_formalization = excluded.require_formalization, require_deposit = excluded.require_deposit,
    auto_effectuate = excluded.auto_effectuate, link_days = excluded.link_days, changed_by = excluded.changed_by, changed_at = now();
  perform app.audit(p_tenant, 'closing_policy', 'closing_policies', p_tenant::text, null,
    jsonb_build_object('acceptance', p_require_acceptance, 'formalization', p_require_formalization, 'deposit', p_require_deposit,
                       'auto', p_auto_effectuate, 'days', p_link_days), 'política de fechamento');
end $$;

-- ───────────────────────── proposta e link (equipe) ─────────────────────────

create function public.issue_proposal(p_tenant uuid, p_unit uuid, p_quote uuid, p_terms uuid default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  q public.quotes; t public.closing_terms; cur public.quote_proposals;
  v_content jsonb; v_hash text; v_version int; v_id uuid; v_cust text;
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.write');
  perform app.lock_tenant(p_tenant);
  select * into q from public.quotes where tenant_id = p_tenant and unit_id = p_unit and id = p_quote for update;
  if not found then raise exception 'unknown quote' using errcode = '22023'; end if;
  if q.status <> 'sent' or q.valid_until is null or q.valid_until <= now() then
    raise exception 'only a sent quote within its validity can be proposed' using errcode = '55000';
  end if;
  if p_terms is not null then
    select * into t from public.closing_terms where tenant_id = p_tenant and id = p_terms and active;
    if not found then raise exception 'unknown or retired terms' using errcode = '22023'; end if;
  end if;
  select split_part(btrim(c.name), ' ', 1) || case when position(' ' in btrim(c.name)) > 0
           then ' ' || upper(left(btrim(substr(btrim(c.name), position(' ' in btrim(c.name)) + 1)), 1)) || '.' else '' end
    into v_cust from public.customers c where c.tenant_id = p_tenant and c.id = q.customer_id;
  v_content := pg_catalog.jsonb_build_object(
    'company', (select name from public.tenants where id = p_tenant),
    'unit', (select name from public.units where tenant_id = p_tenant and id = p_unit),
    'customer', v_cust, 'currency', q.currency, 'total_cents', q.total_cents, 'valid_until', q.valid_until,
    'lines', coalesce((select jsonb_agg(pg_catalog.jsonb_build_object('description', l.description, 'quantity', l.quantity,
        'unit_price_cents', l.unit_price_cents, 'subtotal_cents', round(l.quantity * l.unit_price_cents)::bigint)
        order by l.description, l.id)
      from public.quote_lines l where l.tenant_id = p_tenant and l.quote_id = q.id), '[]'::jsonb),
    'terms', case when t.id is null then null else pg_catalog.jsonb_build_object('version', t.version, 'title', t.title,
        'body', t.body, 'hash', t.body_hash) end);
  v_hash := app.closing_hash(v_content);
  select * into cur from public.quote_proposals where tenant_id = p_tenant and quote_id = p_quote and state = 'current';
  if found then
    if cur.content_hash = v_hash then
      return pg_catalog.jsonb_build_object('proposal_id', cur.id, 'version', cur.version, 'hash', cur.content_hash, 'reused', true);
    end if;
    if exists (select 1 from public.acceptances where tenant_id = p_tenant and proposal_id = cur.id) then
      raise exception 'an accepted proposal cannot be replaced' using errcode = '55000';
    end if;
    update public.quote_proposals set state = 'superseded', closed_at = now() where tenant_id = p_tenant and id = cur.id;
    update public.acceptance_links set state = 'revoked', revoked_at = now(), revoked_reason = 'proposta substituída'
      where tenant_id = p_tenant and proposal_id = cur.id and state = 'active';
    perform app.closing_event(p_tenant, p_unit, p_quote, cur.id, 'proposal_superseded', 'staff');
  end if;
  select coalesce(max(version), 0) + 1 into v_version from public.quote_proposals where tenant_id = p_tenant and quote_id = p_quote;
  insert into public.quote_proposals (tenant_id, unit_id, quote_id, version, terms_id, terms_hash, content, content_hash, created_by)
  values (p_tenant, p_unit, p_quote, v_version, t.id, t.body_hash, v_content, v_hash, app.uid()) returning id into v_id;
  perform app.closing_event(p_tenant, p_unit, p_quote, v_id, 'proposal_issued', 'staff',
    pg_catalog.jsonb_build_object('version', v_version, 'hash', v_hash));
  return pg_catalog.jsonb_build_object('proposal_id', v_id, 'version', v_version, 'hash', v_hash, 'reused', false);
end $$;

create function public.withdraw_proposal(p_tenant uuid, p_unit uuid, p_proposal uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare p public.quote_proposals;
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.write');
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  select * into p from public.quote_proposals where tenant_id = p_tenant and unit_id = p_unit and id = p_proposal for update;
  if not found or p.state <> 'current' then raise exception 'unknown or closed proposal' using errcode = '22023'; end if;
  if exists (select 1 from public.acceptances where tenant_id = p_tenant and proposal_id = p.id) then
    raise exception 'an accepted proposal cannot be withdrawn' using errcode = '55000';
  end if;
  update public.quote_proposals set state = 'withdrawn', closed_at = now() where tenant_id = p_tenant and id = p.id;
  update public.acceptance_links set state = 'revoked', revoked_at = now(), revoked_reason = left(btrim(p_reason), 300)
    where tenant_id = p_tenant and proposal_id = p.id and state = 'active';
  perform app.closing_event(p_tenant, p_unit, p.quote_id, p.id, 'proposal_withdrawn', 'staff');
  perform app.audit(p_tenant, 'proposal_withdraw', 'quote_proposals', p.id::text, null, null, p_reason);
end $$;

-- O código do link só aparece aqui, uma vez; o banco guarda apenas o hash.
create function public.create_acceptance_link(p_tenant uuid, p_unit uuid, p_proposal uuid, p_days int default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  p public.quote_proposals; q public.quotes; pol public.closing_policies := app.closing_policy(p_tenant);
  v_days int; v_token text; v_id uuid; v_exp timestamptz;
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.write');
  perform app.require_feature(p_tenant, 'sales.acceptance_link');
  perform app.lock_tenant(p_tenant);
  v_days := coalesce(p_days, pol.link_days);
  if v_days not between 1 and 30 then raise exception 'invalid validity' using errcode = '22023'; end if;
  select * into p from public.quote_proposals where tenant_id = p_tenant and unit_id = p_unit and id = p_proposal;
  if not found then raise exception 'unknown or closed proposal' using errcode = '22023'; end if;
  -- ordem de trava única em todo o Fechamento: orçamento, depois proposta
  select * into q from public.quotes where tenant_id = p_tenant and unit_id = p_unit and id = p.quote_id for update;
  select * into p from public.quote_proposals where tenant_id = p_tenant and unit_id = p_unit and id = p_proposal for update;
  if p.state <> 'current' then raise exception 'unknown or closed proposal' using errcode = '22023'; end if;
  if q.status <> 'sent' or q.valid_until <= now() then
    raise exception 'the quote is no longer open' using errcode = '55000';
  end if;
  if exists (select 1 from public.acceptances where tenant_id = p_tenant and proposal_id = p.id) then
    raise exception 'the proposal was already accepted' using errcode = '55000';
  end if;
  if (select count(*) from public.acceptance_links where tenant_id = p_tenant and proposal_id = p.id and state = 'active'
        and expires_at > now()) >= 5 then
    raise exception 'too many active links for this proposal' using errcode = '53400';
  end if;
  v_token := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
  v_exp := least(now() + make_interval(days => v_days), q.valid_until);
  insert into public.acceptance_links (tenant_id, unit_id, proposal_id, token_hash, expires_at, created_by)
  values (p_tenant, p_unit, p.id, app.closing_text_hash(v_token), v_exp, app.uid()) returning id into v_id;
  perform app.closing_event(p_tenant, p_unit, p.quote_id, p.id, 'link_created', 'staff',
    pg_catalog.jsonb_build_object('link', v_id, 'expires_at', v_exp));
  return pg_catalog.jsonb_build_object('link_id', v_id, 'token', v_token, 'expires_at', v_exp);
end $$;

create function public.revoke_acceptance_link(p_tenant uuid, p_unit uuid, p_link uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.acceptance_links; v_quote uuid;
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.write');
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  select * into l from public.acceptance_links where tenant_id = p_tenant and unit_id = p_unit and id = p_link for update;
  if not found or l.state <> 'active' then raise exception 'unknown or revoked link' using errcode = '22023'; end if;
  update public.acceptance_links set state = 'revoked', revoked_at = now(), revoked_reason = left(btrim(p_reason), 300)
    where tenant_id = p_tenant and id = l.id;
  select quote_id into v_quote from public.quote_proposals where tenant_id = p_tenant and id = l.proposal_id;
  perform app.closing_event(p_tenant, p_unit, v_quote, l.proposal_id, 'link_revoked', 'staff', pg_catalog.jsonb_build_object('link', l.id));
  perform app.audit(p_tenant, 'link_revoke', 'acceptance_links', l.id::text, null, null, p_reason);
end $$;

-- ───────────────────────── aceite e formalização assistidos (equipe) ─────────────────────────

create function public.record_assisted_acceptance(p_tenant uuid, p_unit uuid, p_proposal uuid, p_signer text, p_via text,
  p_note text default null, p_terms_acknowledged boolean default true) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare p public.quote_proposals; q public.quotes; v_acc uuid; v_name text := btrim(coalesce(p_signer, ''));
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.approve');
  if length(v_name) not between 2 and 80 or v_name ~ '[[:cntrl:]]' or p_via not in ('presencial', 'telefone', 'mensagem', 'documento')
     or length(coalesce(p_note, '')) > 500 then
    raise exception 'invalid acceptance' using errcode = '22023';
  end if;
  perform app.lock_tenant(p_tenant);
  select * into p from public.quote_proposals where tenant_id = p_tenant and unit_id = p_unit and id = p_proposal;
  if not found then raise exception 'unknown or closed proposal' using errcode = '22023'; end if;
  select * into q from public.quotes where tenant_id = p_tenant and unit_id = p_unit and id = p.quote_id for update;
  select * into p from public.quote_proposals where tenant_id = p_tenant and unit_id = p_unit and id = p_proposal for update;
  if p.state <> 'current' then raise exception 'unknown or closed proposal' using errcode = '22023'; end if;
  if q.status <> 'sent' or q.valid_until <= now() then raise exception 'the quote is no longer open' using errcode = '55000'; end if;
  if exists (select 1 from public.acceptances where tenant_id = p_tenant and proposal_id = p.id) then
    raise exception 'the proposal was already accepted' using errcode = '55000';
  end if;
  insert into public.acceptances (tenant_id, unit_id, proposal_id, channel, signer_name, proposal_hash, terms_hash, evidence, accepted_by)
  values (p_tenant, p_unit, p.id, 'assisted', v_name, p.content_hash, p.terms_hash,
          pg_catalog.jsonb_build_object('via', p_via, 'note', left(btrim(coalesce(p_note, '')), 500)), app.uid())
  returning id into v_acc;
  perform app.closing_event(p_tenant, p_unit, p.quote_id, p.id, 'accepted', 'staff', pg_catalog.jsonb_build_object('channel', 'assisted', 'via', p_via));
  if p.terms_id is not null and coalesce(p_terms_acknowledged, true) then
    insert into public.formalizations (tenant_id, unit_id, proposal_id, acceptance_id, terms_id, terms_hash, source, recorded_by)
    values (p_tenant, p_unit, p.id, v_acc, p.terms_id, p.terms_hash, 'acceptance', app.uid());
    perform app.closing_event(p_tenant, p_unit, p.quote_id, p.id, 'formalized', 'staff');
  end if;
  perform app.audit(p_tenant, 'assisted_acceptance', 'acceptances', v_acc::text, null, pg_catalog.jsonb_build_object('via', p_via), 'aceite registrado pela equipe');
  return pg_catalog.jsonb_build_object('acceptance_id', v_acc, 'requirements', app.closing_requirements(p_tenant, p.quote_id));
end $$;

create function public.record_formalization(p_tenant uuid, p_unit uuid, p_proposal uuid, p_note text default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare p public.quote_proposals; v_id uuid;
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.approve');
  if length(coalesce(p_note, '')) > 500 then raise exception 'note too long' using errcode = '22023'; end if;
  perform app.lock_tenant(p_tenant);
  select * into p from public.quote_proposals where tenant_id = p_tenant and unit_id = p_unit and id = p_proposal for update;
  if not found or p.state <> 'current' then raise exception 'unknown or closed proposal' using errcode = '22023'; end if;
  select id into v_id from public.formalizations where tenant_id = p_tenant and proposal_id = p.id;
  if found then return v_id; end if;
  insert into public.formalizations (tenant_id, unit_id, proposal_id, terms_id, terms_hash, source, note, recorded_by)
  values (p_tenant, p_unit, p.id, p.terms_id, p.terms_hash, 'assisted', nullif(btrim(coalesce(p_note, '')), ''), app.uid())
  returning id into v_id;
  perform app.closing_event(p_tenant, p_unit, p.quote_id, p.id, 'formalized', 'staff', pg_catalog.jsonb_build_object('source', 'assisted'));
  perform app.audit(p_tenant, 'formalization', 'formalizations', v_id::text, null, null, 'formalização registrada pela equipe');
  return v_id;
end $$;

-- ───────────────────────── efetivação (equipe) ─────────────────────────

-- Aprova o orçamento e, a pedido, abre a ordem de serviço (a mesma regra e a mesma trava únicas de sempre).
-- Exigência da política não cumprida só passa com motivo, e o motivo fica na linha do tempo.
create function public.effectuate_closing(p_tenant uuid, p_unit uuid, p_quote uuid, p_create_order boolean default false,
  p_override_reason text default null) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  q public.quotes; v_req jsonb; v_order uuid; v_new boolean := false; v_override boolean := false; v_was text;
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.approve');
  if coalesce(p_create_order, false) and not app.has_perm(p_tenant, 'workorders.write', p_unit) then
    raise exception 'permission workorders.write required' using errcode = '42501';
  end if;
  perform app.lock_tenant(p_tenant);
  select * into q from public.quotes where tenant_id = p_tenant and unit_id = p_unit and id = p_quote for update;
  if not found then raise exception 'unknown quote' using errcode = '22023'; end if;
  v_was := q.status;
  if q.status not in ('sent', 'approved') then
    raise exception 'quote is % and cannot be effectuated', q.status using errcode = '55000';
  end if;
  v_req := app.closing_requirements(p_tenant, p_quote);
  if q.status = 'sent' then
    if not (v_req ->> 'ready')::boolean then
      if p_override_reason is null or length(btrim(p_override_reason)) < 5 then
        raise exception 'requirements not met: %', v_req ->> 'unmet' using errcode = '55000';
      end if;
      v_override := true;
    end if;
    update public.quotes set status = 'approved' where tenant_id = p_tenant and unit_id = p_unit and id = p_quote;
    perform app.closing_event(p_tenant, p_unit, p_quote, (select id from public.quote_proposals
        where tenant_id = p_tenant and quote_id = p_quote and state = 'current'), 'effectuated', 'staff',
      pg_catalog.jsonb_build_object('override', v_override, 'unmet', case when v_override then v_req -> 'unmet' end,
        'reason', case when v_override then left(btrim(p_override_reason), 300) end));
    if v_override then
      perform app.audit(p_tenant, 'closing_override', 'quotes', p_quote::text, null, v_req -> 'unmet', p_override_reason);
    end if;
  end if;
  if coalesce(p_create_order, false) then
    select id into v_order from public.work_orders where tenant_id = p_tenant and quote_id = p_quote and status <> 'cancelled';
    if v_order is null then
      if not (v_req ->> 'ready_for_order')::boolean then
        if p_override_reason is null or length(btrim(p_override_reason)) < 5 then
          raise exception 'requirements not met for the order: %', v_req ->> 'unmet_for_order' using errcode = '55000';
        end if;
        v_override := true;
        perform app.audit(p_tenant, 'closing_override', 'quotes', p_quote::text, null, v_req -> 'unmet_for_order', p_override_reason);
      end if;
      insert into public.work_orders (tenant_id, unit_id, legal_entity_id, customer_id, quote_id)
      values (p_tenant, p_unit, q.legal_entity_id, q.customer_id, p_quote) returning id into v_order;
      v_new := true;
      perform app.closing_event(p_tenant, p_unit, p_quote, null, 'order_created', 'staff',
        pg_catalog.jsonb_build_object('work_order', v_order, 'override', not (v_req ->> 'ready_for_order')::boolean));
    end if;
  end if;
  return pg_catalog.jsonb_build_object('quote_status', 'approved', 'was', v_was, 'work_order_id', v_order,
                                       'order_created', v_new, 'override', v_override);
end $$;

-- ───────────────────────── leitura da equipe ─────────────────────────

create function public.closing_status(p_tenant uuid, p_unit uuid, p_quote uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare q public.quotes; p public.quote_proposals; a public.acceptances; f public.formalizations; w public.work_orders;
        l public.acceptance_links; v_dep jsonb;
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.read');
  select * into q from public.quotes where tenant_id = p_tenant and unit_id = p_unit and id = p_quote;
  if not found then raise exception 'unknown quote' using errcode = '22023'; end if;
  select * into p from public.quote_proposals where tenant_id = p_tenant and quote_id = p_quote and state = 'current';
  if found then
    select * into a from public.acceptances where tenant_id = p_tenant and proposal_id = p.id;
    select * into f from public.formalizations where tenant_id = p_tenant and proposal_id = p.id;
    select * into l from public.acceptance_links where tenant_id = p_tenant and proposal_id = p.id and state = 'active'
      and expires_at > now() order by created_at desc limit 1;
  end if;
  select * into w from public.work_orders where tenant_id = p_tenant and quote_id = p_quote and status <> 'cancelled';
  select pg_catalog.jsonb_build_object('total_cents', coalesce(sum(total_cents), 0), 'paid_cents', coalesce(sum(paid_cents), 0),
         'requested', count(*) > 0) into v_dep
    from public.receivables where tenant_id = p_tenant and source_type = 'quote' and source_id = p_quote
     and kind = 'deposit' and status <> 'cancelled';
  return pg_catalog.jsonb_build_object(
    'proposal', pg_catalog.jsonb_build_object('state', case when p.id is null then 'none' else p.state end, 'id', p.id,
      'version', p.version, 'hash', p.content_hash, 'issued_at', p.created_at,
      'quote_status', q.status, 'total_cents', q.total_cents, 'valid_until', q.valid_until),
    'link', pg_catalog.jsonb_build_object('active', l.id is not null, 'expires_at', l.expires_at, 'opened_at', l.opened_at, 'views', l.view_count),
    'acceptance', pg_catalog.jsonb_build_object('done', a.id is not null, 'at', a.accepted_at, 'channel', a.channel, 'signer', a.signer_name),
    'formalization', pg_catalog.jsonb_build_object('done', f.id is not null, 'at', f.recorded_at, 'source', f.source),
    'payment', v_dep,
    'effectuation', pg_catalog.jsonb_build_object('done', q.status = 'approved', 'at', q.approved_at,
      'work_order_id', w.id, 'work_order_status', w.status),
    'conclusion', pg_catalog.jsonb_build_object('done', coalesce(w.status = 'done', false)),
    'requirements', app.closing_requirements(p_tenant, p_quote));
end $$;

create function public.closing_timeline(p_tenant uuid, p_unit uuid, p_quote uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.read');
  return coalesce((select jsonb_agg(pg_catalog.jsonb_build_object('at', e.at, 'kind', e.kind, 'actor', e.actor_kind, 'data', e.data)
                                    order by e.at, e.seq)
    from public.closing_events e where e.tenant_id = p_tenant and e.unit_id = p_unit and e.quote_id = p_quote), '[]'::jsonb);
end $$;

-- Painel: o que está em aberto, etapa por etapa.
create function public.closing_board(p_tenant uuid, p_unit uuid, p_limit int default 100) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_limit int := least(greatest(coalesce(p_limit, 100), 1), 200);
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.read');
  return coalesce((
    select jsonb_agg(row_to_json(x)::jsonb order by x.created_at desc) from (
      select q.id as quote_id, q.status, q.total_cents, q.valid_until, q.created_at,
             (pr.id is not null) as proposed, (a.id is not null) as accepted, (f.id is not null) as formalized,
             (q.status = 'approved') as effectuated, (w.id is not null) as has_order,
             coalesce(w.status = 'done', false) as concluded
      from public.quotes q
      left join public.quote_proposals pr on pr.tenant_id = q.tenant_id and pr.quote_id = q.id and pr.state = 'current'
      left join public.acceptances a on a.tenant_id = pr.tenant_id and a.proposal_id = pr.id
      left join public.formalizations f on f.tenant_id = pr.tenant_id and f.proposal_id = pr.id
      left join public.work_orders w on w.tenant_id = q.tenant_id and w.quote_id = q.id and w.status <> 'cancelled'
      where q.tenant_id = p_tenant and q.unit_id = p_unit and q.status in ('sent', 'approved')
        and not coalesce(w.status = 'done', false)
      order by q.created_at desc limit v_limit) x), '[]'::jsonb);
end $$;

-- Conclusão: o resultado consolidado com o que já existe (cobrado, recebido e, quando o estoque está ligado, o custo).
create function public.closing_result(p_tenant uuid, p_unit uuid, p_quote uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare q public.quotes; w public.work_orders; v_billed bigint; v_paid bigint; v_cost jsonb; v_fin boolean;
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.read');
  v_fin := app.has_perm(p_tenant, 'finance.read', p_unit) and app.module_enabled(p_tenant, 'finance');
  if not v_fin then raise exception 'permission finance.read required' using errcode = '42501'; end if;
  select * into q from public.quotes where tenant_id = p_tenant and unit_id = p_unit and id = p_quote;
  if not found then raise exception 'unknown quote' using errcode = '22023'; end if;
  select * into w from public.work_orders where tenant_id = p_tenant and quote_id = p_quote and status <> 'cancelled';
  select coalesce(sum(total_cents), 0), coalesce(sum(paid_cents), 0) into v_billed, v_paid from public.receivables
   where tenant_id = p_tenant and unit_id = p_unit and status <> 'cancelled'
     and ((source_type = 'quote' and source_id = p_quote) or (w.id is not null and source_type = 'work_order' and source_id = w.id));
  if w.id is not null and app.module_enabled(p_tenant, 'inventory') and app.has_perm(p_tenant, 'stock.read', p_unit) then
    v_cost := public.work_order_costing(p_tenant, p_unit, w.id);
  end if;
  return pg_catalog.jsonb_build_object(
    'quote_status', q.status, 'order_status', w.status, 'concluded', coalesce(w.status = 'done', false),
    'revenue_cents', q.total_cents, 'billed_cents', v_billed, 'paid_cents', v_paid, 'open_cents', greatest(v_billed - v_paid, 0),
    'cost_cents', (v_cost ->> 'materials_cost_cents')::bigint,
    'margin_cents', (v_cost -> 'finance' ->> 'margin_cents')::bigint,
    'margin_pct', (v_cost -> 'finance' ->> 'margin_pct')::numeric);
end $$;

-- ───────────────────────── Link de Aceite: o que o cliente vê e faz (sem login) ─────────────────────────

-- Efetiva sozinha (só quando a política manda e todas as exigências estão cumpridas): aprova o orçamento enviado. Não abre ordem.
create function app.closing_try_auto(p_tenant uuid, p_unit uuid, p_quote uuid, p_proposal uuid) returns boolean
language plpgsql security definer set search_path = '' as
$$
declare pol public.closing_policies := app.closing_policy(p_tenant);
begin
  if not pol.auto_effectuate or not (app.closing_requirements(p_tenant, p_quote) ->> 'ready')::boolean then return false; end if;
  if not exists (select 1 from public.quotes where tenant_id = p_tenant and unit_id = p_unit and id = p_quote
                 and status = 'sent' and valid_until > now()) then
    return false;
  end if;
  perform pg_catalog.set_config('app.closing_system', 'on', true);
  perform app.grant_write('quotes', p_quote, 'accept');
  update public.quotes set status = 'approved' where tenant_id = p_tenant and unit_id = p_unit and id = p_quote and status = 'sent';
  perform pg_catalog.set_config('app.closing_system', 'off', true);
  perform app.require_grant_used('quotes', p_quote, 'accept');
  perform app.closing_event(p_tenant, p_unit, p_quote, p_proposal, 'effectuated', 'system', pg_catalog.jsonb_build_object('automatic', true));
  return true;
end $$;
revoke all on function app.closing_try_auto(uuid, uuid, uuid, uuid) from public, anon, authenticated;

create function public.acceptance_view(p_token text) returns jsonb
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
    return v_unavailable;
  end if;
  update public.acceptance_links set view_count = view_count + 1, opened_at = coalesce(opened_at, now()) where tenant_id = l.tenant_id and id = l.id;
  if l.opened_at is null then
    perform app.closing_event(l.tenant_id, l.unit_id, p.quote_id, p.id, 'link_opened', 'customer');
  end if;
  return pg_catalog.jsonb_build_object('ok', true,
    'can_accept', v_acc.id is null and q.status = 'sent' and q.valid_until > now(),
    'accepted', v_acc.id is not null, 'accepted_at', v_acc.accepted_at,
    'expires_at', l.expires_at, 'proposal_hash', p.content_hash, 'terms_hash', p.terms_hash, 'proposal', p.content);
end $$;

create function public.acceptance_accept(p_token text, p_name text, p_proposal_hash text, p_terms_hash text,
  p_consent boolean, p_key text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  l public.acceptance_links; p public.quote_proposals; q public.quotes; v_acc public.acceptances; v_id uuid;
  v_name text := btrim(coalesce(p_name, '')); v_auto boolean;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_write_guard('acceptance_accept:all', 600);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' or length(v_name) not between 2 and 80 or v_name ~ '[[:cntrl:]]'
     or p_proposal_hash is null or p_proposal_hash !~ '^[0-9a-f]{64}$'
     or (p_terms_hash is not null and p_terms_hash !~ '^[0-9a-f]{64}$')
     or p_key is null or p_key !~ '^[A-Za-z0-9_-]{22,64}$' or coalesce(p_consent, false) is not true then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'invalid');
  end if;
  select * into l from public.acceptance_links where token_hash = app.closing_text_hash(p_token);
  if not found then
    perform app.public_write_guard('acceptance_accept:unknown', 60);
    return v_unavailable;
  end if;
  perform app.public_write_guard('acceptance_accept:' || l.id::text, 30);
  perform app.lock_tenant(l.tenant_id);
  select * into p from public.quote_proposals where tenant_id = l.tenant_id and id = l.proposal_id;
  -- ordem de trava única em todo o Fechamento: orçamento, depois proposta
  select * into q from public.quotes where tenant_id = p.tenant_id and unit_id = p.unit_id and id = p.quote_id for update;
  select * into p from public.quote_proposals where tenant_id = l.tenant_id and id = l.proposal_id for update;
  -- a mesma chave de volta (duplo clique, rede ruim) devolve o que já existe, nunca um segundo aceite
  select * into v_acc from public.acceptances where tenant_id = l.tenant_id and idempotency_key = p_key;
  if found then
    if v_acc.proposal_id <> p.id then return v_unavailable; end if;
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_accepted', 'accepted_at', v_acc.accepted_at,
      'reference', left(v_acc.id::text, 8));
  end if;
  if l.state <> 'active' or l.expires_at <= now() or p.state <> 'current'
     or not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
     or not exists (select 1 from public.units u where u.tenant_id = l.tenant_id and u.id = l.unit_id and u.state = 'active' and not u.account_blocked)
     or not app.feature_effective(l.tenant_id, 'sales.acceptance_link') then
    return v_unavailable;
  end if;
  select * into v_acc from public.acceptances where tenant_id = p.tenant_id and proposal_id = p.id;
  if found then
    return pg_catalog.jsonb_build_object('ok', true, 'state', 'already_accepted', 'accepted_at', v_acc.accepted_at,
      'reference', left(v_acc.id::text, 8));
  end if;
  if q.status <> 'sent' then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'closed');
  end if;
  if q.valid_until <= now() then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'expired');
  end if;
  -- só vale o que o cliente viu: outra versão da proposta ou dos termos não é aceita por engano
  if p_proposal_hash <> p.content_hash or p_terms_hash is distinct from p.terms_hash then
    return pg_catalog.jsonb_build_object('ok', false, 'error', 'changed');
  end if;
  insert into public.acceptances (tenant_id, unit_id, proposal_id, link_id, channel, signer_name, proposal_hash, terms_hash,
                                  evidence, idempotency_key)
  values (p.tenant_id, p.unit_id, p.id, l.id, 'link', v_name, p.content_hash, p.terms_hash, app.closing_evidence(p.tenant_id), p_key)
  returning id into v_id;
  perform app.closing_event(p.tenant_id, p.unit_id, p.quote_id, p.id, 'accepted', 'customer', pg_catalog.jsonb_build_object('channel', 'link'));
  if p.terms_id is not null then
    insert into public.formalizations (tenant_id, unit_id, proposal_id, acceptance_id, terms_id, terms_hash, source)
    values (p.tenant_id, p.unit_id, p.id, v_id, p.terms_id, p.terms_hash, 'acceptance');
    perform app.closing_event(p.tenant_id, p.unit_id, p.quote_id, p.id, 'formalized', 'customer');
  end if;
  v_auto := app.closing_try_auto(p.tenant_id, p.unit_id, p.quote_id, p.id);
  return pg_catalog.jsonb_build_object('ok', true, 'state', 'accepted', 'accepted_at', (select accepted_at from public.acceptances where id = v_id),
    'reference', left(v_id::text, 8), 'effectuated', v_auto);
end $$;

-- ───────────────────────── privilégios ─────────────────────────

revoke all on function
  public.save_closing_terms(uuid, text, text), public.retire_closing_terms(uuid, uuid),
  public.set_closing_policy(uuid, boolean, boolean, boolean, boolean, int),
  public.issue_proposal(uuid, uuid, uuid, uuid), public.withdraw_proposal(uuid, uuid, uuid, text),
  public.create_acceptance_link(uuid, uuid, uuid, int), public.revoke_acceptance_link(uuid, uuid, uuid, text),
  public.record_assisted_acceptance(uuid, uuid, uuid, text, text, text, boolean), public.record_formalization(uuid, uuid, uuid, text),
  public.effectuate_closing(uuid, uuid, uuid, boolean, text), public.closing_status(uuid, uuid, uuid),
  public.closing_timeline(uuid, uuid, uuid), public.closing_board(uuid, uuid, int), public.closing_result(uuid, uuid, uuid),
  public.acceptance_view(text), public.acceptance_accept(text, text, text, text, boolean, text) from public, anon;
grant execute on function
  public.save_closing_terms(uuid, text, text), public.retire_closing_terms(uuid, uuid),
  public.set_closing_policy(uuid, boolean, boolean, boolean, boolean, int),
  public.issue_proposal(uuid, uuid, uuid, uuid), public.withdraw_proposal(uuid, uuid, uuid, text),
  public.create_acceptance_link(uuid, uuid, uuid, int), public.revoke_acceptance_link(uuid, uuid, uuid, text),
  public.record_assisted_acceptance(uuid, uuid, uuid, text, text, text, boolean), public.record_formalization(uuid, uuid, uuid, text),
  public.effectuate_closing(uuid, uuid, uuid, boolean, text), public.closing_status(uuid, uuid, uuid),
  public.closing_timeline(uuid, uuid, uuid), public.closing_board(uuid, uuid, int), public.closing_result(uuid, uuid, uuid)
  to authenticated;
-- única superfície sem login, só para o papel anônimo (a chamada do Link de Aceite vai pela chave pública); declarada em contracts/schema-registry.json (anonymousFunctions)
grant execute on function public.acceptance_view(text), public.acceptance_accept(text, text, text, text, boolean, text) to anon;
