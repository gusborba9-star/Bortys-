-- Onda 4, J1b: pedidos dos titulares (acesso, correção, exportação, exclusão), prazo de 15 dias com alertas e
-- exclusão que apaga o acessório e tranca o histórico obrigatório (decisões jurídicas de 2026-12-04, docs/onda-4/11).
--
-- Mercado: os sistemas de clínica e de serviços tratam o pedido de exclusão como «apagar o cadastro» (perde prova de
-- defesa e quebra a guarda obrigatória) ou como e-mail para o suporte, sem prazo nem registro. Aqui o pedido entra por
-- dois caminhos (o próprio paciente no canal, ou a empresa registrando o que o titular pediu no balcão), cai numa caixa
-- da empresa com contagem de 15 dias corridos e alertas nos dias 10 e 14, e a execução faz só o que a lei permite: apaga
-- contato e preferências, encerra os acessos, revoga compartilhamentos e consentimentos, e tranca o restante, com a data
-- até quando fica guardado calculada pela tabela de retenção. O paciente acompanha o pedido sem precisar de vínculo
-- ativo, vê a resposta da empresa e, vencido o prazo, tem um status neutro, o contato do encarregado e o botão de reiterar.
--
-- risco: colunas novas em tenants/customers (data de nascimento, contato do encarregado, campos da exclusão) e uma tabela nova sem acesso direto do cliente; nenhuma linha existente é alterada.
-- risco: gatilho BEFORE em todas as tabelas com customer_id (só lê e recusa escrita em cadastro com exclusão atendida; a função de exclusão liga uma chave local à transação).

insert into public.permissions (code, description) values
  ('privacy.manage', 'Atender pedidos dos titulares: registrar, responder, exportar dados e executar exclusões');

alter table public.tenants add column privacy_contact text;
alter table public.tenants add constraint tenants_privacy_contact_check
  check (privacy_contact is null or (length(privacy_contact) <= 254 and privacy_contact ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'));

alter table public.customers
  add column birth_date date,
  add column erased_at timestamptz,
  add column erasure_request uuid,
  add column retain_until timestamptz,
  add constraint customers_birth_date_range check (birth_date is null or birth_date >= date '1900-01-01'),
  add constraint customers_erasure_complete check ((erased_at is null) = (retain_until is null) and (erased_at is null) = (erasure_request is null));

-- Só a função de exclusão mexe nas colunas da exclusão: nem quem edita clientes consegue.
create function app.guard_erasure_columns() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if current_user not in ('authenticated', 'anon', 'bortys_worker') then return new; end if;
  if tg_op = 'INSERT' then
    if new.erased_at is not null or new.erasure_request is not null or new.retain_until is not null then
      raise exception 'erasure columns are managed by execute_erasure' using errcode = '42501';
    end if;
  elsif new.erased_at is distinct from old.erased_at or new.erasure_request is distinct from old.erasure_request
        or new.retain_until is distinct from old.retain_until then
    raise exception 'erasure columns are managed by execute_erasure' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger b_guard_erasure before insert or update on public.customers
  for each row execute function app.guard_erasure_columns();

-- ───────────── pedidos ─────────────
create table public.data_requests (
  tenant_id       uuid not null,
  id              uuid not null default gen_random_uuid(),
  customer_id     uuid not null,
  link_id         uuid,
  kind            text not null,
  source          text not null,
  note            text,
  status          text not null default 'open',
  created_at      timestamptz not null default now(),
  created_by      uuid,
  due_at          timestamptz not null,
  reiterated_at   timestamptz,
  reiterations    int not null default 0,
  resolved_at     timestamptz,
  resolved_by     uuid,
  resolution      text,
  resolution_note text,
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id),
  foreign key (tenant_id, resolved_by) references public.memberships (tenant_id, id),
  constraint data_requests_kind_check check (kind in ('access', 'correction', 'export', 'deletion')),
  constraint data_requests_source_check check (source in ('channel', 'counter')),
  constraint data_requests_status_check check (status in ('open', 'done', 'refused')),
  constraint data_requests_note_len check (note is null or length(btrim(note)) between 1 and 500),
  constraint data_requests_resolution_note_len check (resolution_note is null or length(btrim(resolution_note)) between 1 and 500),
  constraint data_requests_due check (due_at = created_at + interval '15 days'),
  constraint data_requests_channel_link check ((source = 'channel') = (link_id is not null)),
  constraint data_requests_reiterations_range check (reiterations between 0 and 50),
  constraint data_requests_reiterations check ((reiterations = 0) = (reiterated_at is null)),
  constraint data_requests_resolved_matches check ((status = 'open') = (resolved_at is null) and (status = 'open') = (resolved_by is null)),
  constraint data_requests_resolution_check check (
    (status = 'open' and resolution is null)
    or (status = 'done' and resolution in ('answered', 'corrected', 'exported', 'erased'))
    or (status = 'refused' and resolution in ('identity_unconfirmed', 'no_data', 'legal_hold', 'other')))
);
create index data_requests_queue_idx on public.data_requests (tenant_id, status, due_at);
create index data_requests_customer_idx on public.data_requests (tenant_id, customer_id);
create index data_requests_link_idx on public.data_requests (tenant_id, link_id);
create index data_requests_resolver_idx on public.data_requests (tenant_id, resolved_by);
create unique index data_requests_one_open_idx on public.data_requests (tenant_id, customer_id, kind) where status = 'open';
alter table public.data_requests enable row level security;
revoke all on public.data_requests from public, anon, authenticated, bortys_worker;

create trigger zz_rate_guard after insert on public.data_requests for each row execute function app.guard_rate('20');

create function app.require_privacy(p_tenant uuid) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'privacy.manage');
end $$;
revoke all on function app.require_privacy(uuid) from public, anon, authenticated;

-- ───────────── trava do histórico depois da exclusão ─────────────
-- Cadastro com exclusão atendida não recebe mais nenhuma escrita, por nenhum caminho (direto ou por função): só a
-- função de exclusão, que liga a chave local `app.erasing`, e quem administra o banco. O registro de quem consultou
-- a ficha e os próprios pedidos continuam gravando: são a prova da guarda.
create function app.guard_erased() returns trigger
language plpgsql security definer set search_path = '' as
$$
declare
  v_tenant uuid;
  v_customer uuid;
begin
  if coalesce(pg_catalog.current_setting('app.erasing', true), '') = 'on' or app.is_db_admin() then
    return case when tg_op = 'DELETE' then old else new end;
  end if;
  if tg_op = 'DELETE' then
    v_tenant := old.tenant_id; v_customer := old.customer_id;
  else
    v_tenant := new.tenant_id; v_customer := new.customer_id;
  end if;
  if exists (select 1 from public.customers c where c.tenant_id = v_tenant and c.id = v_customer and c.erased_at is not null) then
    raise exception 'customer erased' using errcode = '42501';
  end if;
  return case when tg_op = 'DELETE' then old else new end;
end $$;
revoke all on function app.guard_erased() from public, anon, authenticated;

create function app.guard_erased_customer() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  if old.erased_at is not null and not (coalesce(pg_catalog.current_setting('app.erasing', true), '') = 'on' or app.is_db_admin()) then
    raise exception 'customer erased' using errcode = '42501';
  end if;
  return case when tg_op = 'DELETE' then old else new end;
end $$;
revoke all on function app.guard_erased_customer() from public, anon, authenticated;
create trigger b_guard_erased before update or delete on public.customers
  for each row execute function app.guard_erased_customer();

do $$
declare t text;
begin
  for t in select c.table_name from information_schema.columns c
           join information_schema.tables x on x.table_schema = c.table_schema and x.table_name = c.table_name
           where c.table_schema = 'public' and c.column_name = 'customer_id' and x.table_type = 'BASE TABLE'
             and exists (select 1 from information_schema.columns k where k.table_schema = 'public' and k.table_name = c.table_name and k.column_name = 'tenant_id')
             and c.table_name not in ('customer_accesses', 'customer_share_views', 'data_requests')
           order by c.table_name loop
    execute format('create trigger b_guard_erased before insert or update or delete on public.%I for each row execute function app.guard_erased()', t);
  end loop;
end $$;

-- ───────────── contato do encarregado ─────────────
create function public.set_company_privacy_contact(p_tenant uuid, p_email text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_email text := nullif(lower(btrim(coalesce(p_email, ''))), '');
  v_old text;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'company.legal');
  select privacy_contact into v_old from public.tenants where id = p_tenant for update;
  if not found then raise exception 'unknown company' using errcode = '22023'; end if;
  if v_email is not null and (length(v_email) > 254 or v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$') then
    raise exception 'invalid contact' using errcode = '22023';
  end if;
  if v_old is not distinct from v_email then return; end if;
  update public.tenants set privacy_contact = v_email where id = p_tenant;
  perform app.audit(p_tenant, 'company_privacy_contact_set', 'tenants', p_tenant::text, null,
    jsonb_build_object('set', v_email is not null), 'contato do encarregado definido');
end $$;

-- ───────────── entrada dos pedidos ─────────────
create function public.request_my_data_right(p_link uuid, p_kind text, p_note text default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_note text := nullif(btrim(coalesce(p_note, '')), '');
  v_id uuid;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  if p_kind is null or p_kind not in ('access', 'correction', 'export', 'deletion') or length(coalesce(v_note, '')) > 500 then
    raise exception 'invalid request' using errcode = '22023';
  end if;
  begin
    insert into public.data_requests (tenant_id, customer_id, link_id, kind, source, note, created_by, due_at)
    values (l.tenant_id, l.customer_id, l.id, p_kind, 'channel', v_note, app.uid(), now() + interval '15 days')
    returning id into v_id;
  exception when unique_violation then
    raise exception 'request already open' using errcode = '22023';
  end;
  perform app.audit(l.tenant_id, 'data_request_opened', 'data_requests', v_id::text, null,
    jsonb_build_object('kind', p_kind, 'source', 'channel'), 'pedido do titular');
  return v_id;
end $$;

-- A empresa registra o que o titular pediu no balcão, por telefone ou por escrito.
create function public.register_data_request(p_tenant uuid, p_customer uuid, p_kind text, p_note text default null) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_note text := nullif(btrim(coalesce(p_note, '')), '');
  v_id uuid;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_privacy(p_tenant);
  if p_kind is null or p_kind not in ('access', 'correction', 'export', 'deletion') or length(coalesce(v_note, '')) > 500 then
    raise exception 'invalid request' using errcode = '22023';
  end if;
  if not exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer and c.merged_into is null) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  begin
    insert into public.data_requests (tenant_id, customer_id, kind, source, note, created_by, due_at)
    values (p_tenant, p_customer, p_kind, 'counter', v_note, app.uid(), now() + interval '15 days')
    returning id into v_id;
  exception when unique_violation then
    raise exception 'request already open' using errcode = '22023';
  end;
  perform app.audit(p_tenant, 'data_request_opened', 'data_requests', v_id::text, null,
    jsonb_build_object('kind', p_kind, 'source', 'counter'), 'pedido do titular registrado pela empresa');
  return v_id;
end $$;

-- ───────────── caixa da empresa ─────────────
-- Alertas lidos na hora: «soon» a partir do 10º dia, «urgent» a partir do 14º, «overdue» depois do prazo de 15 dias.
create function public.data_requests_list(p_tenant uuid, p_scope text default 'open')
returns table (request_id uuid, customer_id uuid, customer_name text, kind text, source text, note text, status text,
  created_at timestamptz, due_at timestamptz, alert text, reiterations int, reiterated_at timestamptz,
  resolution text, resolution_note text, resolved_at timestamptz, erased boolean)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_privacy(p_tenant);
  if p_scope is null or p_scope not in ('open', 'all') then
    raise exception 'invalid scope' using errcode = '22023';
  end if;
  return query
  select r.id, r.customer_id, c.name, r.kind, r.source, r.note, r.status, r.created_at, r.due_at,
         case when r.status <> 'open' then null
              when now() > r.due_at then 'overdue'
              when now() >= r.created_at + interval '14 days' then 'urgent'
              when now() >= r.created_at + interval '10 days' then 'soon'
              else 'ok' end,
         r.reiterations, r.reiterated_at, r.resolution, r.resolution_note, r.resolved_at, c.erased_at is not null
  from public.data_requests r
  join public.customers c on c.tenant_id = r.tenant_id and c.id = r.customer_id
  where r.tenant_id = p_tenant and (p_scope = 'all' or r.status = 'open')
  order by (r.status = 'open') desc, r.reiterated_at desc nulls last, r.due_at, r.id
  limit 200;
end $$;

create function public.resolve_data_request(p_tenant uuid, p_request uuid, p_outcome text, p_reason text, p_note text default null) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  r public.data_requests;
  v_note text := nullif(btrim(coalesce(p_note, '')), '');
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_privacy(p_tenant);
  select * into r from public.data_requests where tenant_id = p_tenant and id = p_request and status = 'open' for update;
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  if p_outcome is null or p_outcome not in ('done', 'refused') or length(coalesce(v_note, '')) > 500
     or (p_outcome = 'done' and (p_reason is null or p_reason not in ('answered', 'corrected', 'exported')))
     or (p_outcome = 'refused' and (p_reason is null or p_reason not in ('identity_unconfirmed', 'no_data', 'legal_hold', 'other')))
     -- recusa precisa de explicação para o titular
     or (p_outcome = 'refused' and v_note is null) then
    raise exception 'invalid resolution' using errcode = '22023';
  end if;
  -- a exclusão atendida só pela função própria, que apaga e tranca de verdade
  if r.kind = 'deletion' and p_outcome = 'done' then
    raise exception 'deletion is resolved by execute_erasure' using errcode = '22023';
  end if;
  update public.data_requests set status = p_outcome, resolution = p_reason, resolution_note = v_note,
         resolved_at = now(), resolved_by = app.my_membership(p_tenant)
  where tenant_id = p_tenant and id = p_request;
  perform app.audit(p_tenant, 'data_request_resolved', 'data_requests', p_request::text, null,
    jsonb_build_object('kind', r.kind, 'outcome', p_outcome, 'reason', p_reason), 'pedido do titular respondido');
end $$;

-- Cópia dos dados do titular para atender acesso e exportação. Só conteúdo dele; nada da equipe.
create function public.customer_data_export(p_tenant uuid, p_customer uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v jsonb;
begin
  perform app.require_privacy(p_tenant);
  if not exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  select jsonb_build_object(
    'customer', (select jsonb_build_object('name', c.name, 'phone', c.phone, 'email', c.email, 'birth_date', c.birth_date, 'status', c.status, 'created_at', c.created_at)
                 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer),
    'assets', coalesce((select jsonb_agg(jsonb_build_object('kind', a.kind, 'label', a.label, 'attributes', a.attributes) order by a.label, a.id)
                        from public.customer_assets a where a.tenant_id = p_tenant and a.customer_id = p_customer), '[]'::jsonb),
    'consents', coalesce((select jsonb_agg(jsonb_build_object('purpose', k.purpose, 'channel', k.channel, 'granted', k.granted, 'recorded_at', k.recorded_at, 'origin', k.origin) order by k.recorded_at, k.id)
                          from public.consent_records k where k.tenant_id = p_tenant and k.customer_id = p_customer), '[]'::jsonb),
    'reports', coalesce((select jsonb_agg(jsonb_build_object('kind', x.kind, 'body', x.body, 'created_at', x.created_at) order by x.created_at, x.id)
                         from public.customer_reports x where x.tenant_id = p_tenant and x.customer_id = p_customer), '[]'::jsonb),
    'replies', coalesce((select jsonb_agg(jsonb_build_object('body', y.body, 'created_at', y.created_at) order by y.created_at, y.id)
                         from public.channel_replies y where y.tenant_id = p_tenant and y.customer_id = p_customer), '[]'::jsonb),
    'checkins', coalesce((select jsonb_agg(jsonb_build_object('purpose', z.purpose, 'note', z.note, 'asked_at', z.asked_at, 'answer', z.answer, 'answer_note', z.answer_note, 'answered_at', z.answered_at) order by z.asked_at, z.id)
                          from public.channel_checkins z where z.tenant_id = p_tenant and z.customer_id = p_customer), '[]'::jsonb),
    'plans', coalesce((select jsonb_agg(jsonb_build_object('title', p.title, 'status', p.status, 'started_on', p.started_on) order by p.created_at, p.id)
                       from public.care_plans p where p.tenant_id = p_tenant and p.customer_id = p_customer), '[]'::jsonb),
    'tasks', coalesce((select jsonb_agg(jsonb_build_object('title', t.title, 'kind', t.kind, 'status', t.status, 'outcome', t.outcome, 'due_on', t.due_on, 'done_at', t.done_at, 'note', t.note) order by t.created_at, t.id)
                       from public.care_tasks t where t.tenant_id = p_tenant and t.customer_id = p_customer), '[]'::jsonb),
    'closures', coalesce((select jsonb_agg(jsonb_build_object('reason', q.reason, 'continuity', q.continuity, 'announced_at', q.announced_at, 'notice_until', q.notice_until, 'status', q.status) order by q.announced_at, q.id)
                          from public.care_closures q where q.tenant_id = p_tenant and q.customer_id = p_customer), '[]'::jsonb))
  into v;
  perform app.audit(p_tenant, 'customer_data_exported', 'customers', p_customer::text, null,
    jsonb_build_object('sections', (select count(*) from jsonb_object_keys(v))), 'cópia dos dados do titular gerada');
  return v;
end $$;

-- ───────────── execução da exclusão ─────────────
-- Apaga o acessório, encerra os acessos, revoga o que estava ativo e tranca o resto até o fim da guarda. Recusa se a
-- empresa ainda tem compromisso em aberto com a pessoa: primeiro se encerra o que está em curso.
create function public.execute_erasure(p_tenant uuid, p_request uuid) returns timestamptz
language plpgsql security definer set search_path = '' as
$$
declare
  r public.data_requests;
  c public.customers;
  v_sector text;
  v_years int;
  v_base timestamptz;
  v_until timestamptz;
  v_links int;
  v_shares int;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_privacy(p_tenant);
  select * into r from public.data_requests where tenant_id = p_tenant and id = p_request and kind = 'deletion' and status = 'open' for update;
  if not found then raise exception 'unknown request' using errcode = '22023'; end if;
  select * into c from public.customers where tenant_id = p_tenant and id = r.customer_id for update;
  if c.erased_at is not null then raise exception 'already erased' using errcode = '22023'; end if;
  if exists (select 1 from public.bookings b where b.tenant_id = p_tenant and b.customer_id = c.id and b.status in ('held', 'confirmed', 'in_progress'))
     or exists (select 1 from public.work_orders w where w.tenant_id = p_tenant and w.customer_id = c.id and w.status in ('open', 'in_progress', 'waiting'))
     or exists (select 1 from public.quotes q where q.tenant_id = p_tenant and q.customer_id = c.id and q.status in ('draft', 'sent'))
     or exists (select 1 from public.service_requests s where s.tenant_id = p_tenant and s.customer_id = c.id and s.status in ('new', 'triaged')) then
    raise exception 'open obligations' using errcode = '22023';
  end if;
  select care_sector into v_sector from public.tenants where id = p_tenant;
  v_years := app.retention_years(v_sector, case v_sector when 'health' then 'clinical' else 'attendance' end);
  select greatest(c.created_at,
           coalesce((select max(x.created_at) from public.customer_reports x where x.tenant_id = p_tenant and x.customer_id = c.id), c.created_at),
           coalesce((select max(y.created_at) from public.channel_replies y where y.tenant_id = p_tenant and y.customer_id = c.id), c.created_at),
           coalesce((select max(z.asked_at) from public.channel_checkins z where z.tenant_id = p_tenant and z.customer_id = c.id), c.created_at),
           coalesce((select max(t.created_at) from public.care_tasks t where t.tenant_id = p_tenant and t.customer_id = c.id), c.created_at))
    into v_base;
  -- paciente menor na saúde: a guarda clínica conta dos 18 anos, se isso for mais tarde que o último registro
  if v_sector = 'health' and c.birth_date is not null then
    v_base := greatest(v_base, (c.birth_date + interval '18 years')::timestamptz);
  end if;
  v_until := v_base + make_interval(years => v_years);

  perform pg_catalog.set_config('app.erasing', 'on', true);
  -- o que estava em curso é encerrado
  update public.care_tasks set status = 'skipped', outcome = 'cancelled', done_at = now(), done_by = app.uid()
  where tenant_id = p_tenant and customer_id = c.id and status = 'open';
  update public.care_plans set status = 'cancelled', ended_at = now() where tenant_id = p_tenant and customer_id = c.id and status = 'active';
  -- acessos do canal
  with ended as (
    update public.customer_links set status = 'revoked', ended_at = now(), email = 'removido@invalido.test'
    where tenant_id = p_tenant and customer_id = c.id and status in ('pending', 'active')
    returning id)
  insert into public.channel_events (tenant_id, link_id, kind, detail) select p_tenant, e.id, 'revoked', 'erasure' from ended e;
  get diagnostics v_links = row_count;
  update public.customer_links set email = 'removido@invalido.test' where tenant_id = p_tenant and customer_id = c.id and email <> 'removido@invalido.test';
  update public.channel_requests set name = 'Titular removido', phone = null, linked_email = 'removido@invalido.test'
  where tenant_id = p_tenant and customer_id = c.id;
  update public.customer_shares set revoked_at = now(), revoked_by = app.uid()
  where tenant_id = p_tenant and customer_id = c.id and revoked_at is null;
  get diagnostics v_shares = row_count;
  -- consentimentos ativos viram retirados, um por finalidade e canal
  insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin, recorded_by)
  select p_tenant, c.legal_entity_id, c.id, k.purpose, k.channel, 'erasure-1', false, 'pedido de exclusão', app.uid()
  from (select distinct on (x.purpose, x.channel) x.purpose, x.channel, x.granted
        from public.consent_records x where x.tenant_id = p_tenant and x.customer_id = c.id
        order by x.purpose, x.channel, x.recorded_at desc, x.id desc) k
  where k.granted;
  -- contato apagado e cadastro trancado
  update public.customers set phone = null, email = null, erased_at = now(), erasure_request = r.id, retain_until = v_until
  where tenant_id = p_tenant and id = c.id;
  update public.data_requests set status = 'done', resolution = 'erased', resolved_at = now(), resolved_by = app.my_membership(p_tenant)
  where tenant_id = p_tenant and id = r.id;
  perform pg_catalog.set_config('app.erasing', 'off', true);
  perform app.audit(p_tenant, 'customer_erased', 'customers', c.id::text, null,
    jsonb_build_object('request', r.id, 'retain_until', v_until, 'links_ended', v_links, 'shares_revoked', v_shares),
    'exclusão atendida: contato apagado, histórico trancado');
  return v_until;
end $$;

-- ───────────── o titular acompanha o pedido ─────────────
-- Funciona também depois que o vínculo termina (a exclusão encerra o acesso ao canal): vale a pessoa que fez o pedido.
create function public.my_privacy_requests()
returns table (request_id uuid, company text, kind text, status text, state text, created_at timestamptz, due_at timestamptz,
  can_reiterate boolean, reiterations int, contact text, resolution text, resolution_note text, retain_until timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_uid();
  return query
  select r.id, t.name, r.kind, r.status,
         case when r.status <> 'open' then r.status when now() > r.due_at then 'overdue' else 'open' end,
         r.created_at, r.due_at,
         r.status = 'open' and now() > r.due_at and (r.reiterated_at is null or r.reiterated_at < now() - interval '24 hours'),
         r.reiterations, t.privacy_contact, r.resolution, r.resolution_note,
         case when r.resolution = 'erased' then c.retain_until end
  from public.data_requests r
  join public.customer_links l on l.tenant_id = r.tenant_id and l.id = r.link_id and l.user_id = app.uid()
  join public.tenants t on t.id = r.tenant_id
  join public.customers c on c.tenant_id = r.tenant_id and c.id = r.customer_id
  order by r.created_at desc, r.id
  limit 100;
end $$;

-- Vencido o prazo, o titular reitera; a empresa passa a ver o pedido no topo da caixa. Uma vez por dia.
create function public.reiterate_my_data_request(p_request uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare r public.data_requests;
begin
  perform app.require_uid();
  select d.* into r from public.data_requests d
  join public.customer_links l on l.tenant_id = d.tenant_id and l.id = d.link_id and l.user_id = app.uid()
  where d.id = p_request and d.status = 'open' for update of d;
  if not found or now() <= r.due_at or (r.reiterated_at is not null and r.reiterated_at >= now() - interval '24 hours') then
    raise exception 'cannot reiterate' using errcode = '22023';
  end if;
  update public.data_requests set reiterated_at = now(), reiterations = reiterations + 1
  where tenant_id = r.tenant_id and id = r.id;
  perform app.audit(r.tenant_id, 'data_request_reiterated', 'data_requests', r.id::text, null,
    jsonb_build_object('kind', r.kind, 'times', r.reiterations + 1), 'titular reiterou o pedido vencido');
end $$;

revoke all on function public.set_company_privacy_contact(uuid, text), public.request_my_data_right(uuid, text, text),
  public.register_data_request(uuid, uuid, text, text), public.data_requests_list(uuid, text),
  public.resolve_data_request(uuid, uuid, text, text, text), public.customer_data_export(uuid, uuid),
  public.execute_erasure(uuid, uuid), public.my_privacy_requests(), public.reiterate_my_data_request(uuid) from public, anon;
grant execute on function public.set_company_privacy_contact(uuid, text), public.request_my_data_right(uuid, text, text),
  public.register_data_request(uuid, uuid, text, text), public.data_requests_list(uuid, text),
  public.resolve_data_request(uuid, uuid, text, text, text), public.customer_data_export(uuid, uuid),
  public.execute_erasure(uuid, uuid), public.my_privacy_requests(), public.reiterate_my_data_request(uuid) to authenticated;
