-- Onda 4, fatia C1: canal do cliente (Blueprint §27, Roadmap §19 etapa 1).
-- O que o mercado entrega: portal que cria uma conta nova por empresa, formulário solto que cai numa caixa
-- de e-mail sem dono e sem contexto, e consentimento escondido num termo único.
-- O que o Bortys entrega: o cliente entra por um vínculo de uso único preso ao e-mail dele, escolhe o que a
-- empresa pode fazer (consentimento por finalidade, revogável a qualquer hora), e cada relato dele chega à
-- equipe já ligado à ficha, com responsável e prazo, na mesma fila do acompanhamento. O cliente enxerga só o
-- que ele mesmo enviou e vê quando algo foi tratado; nunca vê anotação interna. Desligado por padrão: o módulo
-- `channel` precisa de direito concedido pela plataforma e de ativação pela empresa.
-- Nada de diagnóstico, prontuário ou conteúdo clínico: o relato é texto curto operacional (até 1000 caracteres).

insert into public.modules (key, name) values
  ('channel', 'Canal do cliente: vínculo, relatos e consentimentos');
insert into public.module_dependencies (module_key, depends_on) values ('channel', 'crm');

insert into public.permissions (code, description) values
  ('channel.manage', 'Convidar clientes para o canal, revogar vínculos e acompanhar os relatos recebidos');

create table public.customer_links (
  tenant_id   uuid not null references public.tenants (id),
  id          uuid not null default gen_random_uuid(),
  customer_id uuid not null,
  email       text not null check (length(email) between 3 and 254),
  token_hash  bytea not null unique,
  status      text not null default 'pending' check (status in ('pending', 'active', 'revoked', 'unlinked')),
  expires_at  timestamptz not null,
  created_by  uuid not null,
  created_member uuid not null,
  created_at  timestamptz not null default now(),
  user_id     uuid,
  accepted_at timestamptz,
  ended_at    timestamptz,
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, created_member) references public.memberships (tenant_id, id),
  constraint customer_links_email_lower check (email = lower(email)),
  constraint customer_links_pending_no_user check (status <> 'pending' or user_id is null),
  constraint customer_links_active_has_user check (status <> 'active' or user_id is not null),
  constraint customer_links_ended_matches check ((status in ('revoked', 'unlinked')) = (ended_at is not null))
);
create index customer_links_customer_idx on public.customer_links (tenant_id, customer_id, status);
create index customer_links_member_idx on public.customer_links (tenant_id, created_member);
create index customer_links_user_idx on public.customer_links (user_id, status);
-- uma pessoa tem no máximo um vínculo ativo por cadastro
create unique index customer_links_one_active_idx on public.customer_links (tenant_id, customer_id, user_id)
  where status = 'active';

create table public.customer_reports (
  tenant_id   uuid not null,
  id          uuid not null default gen_random_uuid(),
  link_id     uuid not null,
  customer_id uuid not null,
  kind        text not null check (kind in ('question', 'report', 'request')),
  body        text not null check (length(btrim(body)) between 1 and 1000),
  task_id     uuid,
  created_at  timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, task_id) references public.care_tasks (tenant_id, id)
);
create index customer_reports_link_idx on public.customer_reports (tenant_id, link_id, created_at desc);
create index customer_reports_customer_idx on public.customer_reports (tenant_id, customer_id, created_at desc);
create index customer_reports_task_idx on public.customer_reports (tenant_id, task_id);

create table public.channel_events (
  tenant_id uuid not null,
  id        uuid not null default gen_random_uuid(),
  link_id   uuid not null,
  kind      text not null check (kind in ('linked', 'report', 'consent', 'unlinked', 'revoked')),
  detail    text check (length(detail) <= 60),
  at        timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id)
);
create index channel_events_link_idx on public.channel_events (tenant_id, link_id, at desc);

do $$
declare t text;
begin
  foreach t in array array['customer_links', 'customer_reports', 'channel_events'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated, bortys_worker', t);
  end loop;
end $$;

-- ───────────── lado da empresa ─────────────
create function app.require_channel(p_tenant uuid, p_code text) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, p_code);
  if not app.module_enabled(p_tenant, 'channel') then
    raise exception 'module channel is off' using errcode = '42501';
  end if;
end $$;
revoke all on function app.require_channel(uuid, text) from public, anon, authenticated;

-- Quem recebe o relato: quem convidou, se ainda está ativo; senão, quem tem a gestão do canal.
create function app.channel_assignee(p_tenant uuid, p_link uuid) returns uuid
language sql stable security definer set search_path = '' as
$$
  with can_work as (
    select m.id, m.created_at from public.memberships m
    where m.tenant_id = p_tenant and m.status = 'active'
      and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now())
      and exists (select 1 from public.role_assignments a
                  join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
                  where a.tenant_id = m.tenant_id and a.membership_id = m.id
                    and (r.is_owner or exists (select 1 from public.role_permissions rp
                                               where rp.tenant_id = r.tenant_id and rp.role_id = r.id
                                                 and rp.permission_code = 'followups.work'))))
  select coalesce(
    (select w.id from public.customer_links l join can_work w on w.id = l.created_member
      where l.tenant_id = p_tenant and l.id = p_link),
    (select w.id from can_work w order by w.created_at, w.id limit 1))
$$;
revoke all on function app.channel_assignee(uuid, uuid) from public, anon, authenticated;

create function public.create_customer_link(p_tenant uuid, p_customer uuid, p_email text, p_days int default 7)
returns table (link_id uuid, link_token text, link_expires_at timestamptz)
language plpgsql security definer set search_path = '' as
$$
declare
  v_email text := lower(btrim(coalesce(p_email, '')));
  v_member uuid := app.my_membership(p_tenant);
  v_token text := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
  v_id uuid;
  v_exp timestamptz;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'channel.manage');
  if v_member is null or not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer and c.merged_into is not null) then
    raise exception 'customer was merged' using errcode = '22023';
  end if;
  if v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' or length(v_email) > 254 then
    raise exception 'invalid email' using errcode = '22023';
  end if;
  if p_days is null or p_days not between 1 and 30 then
    raise exception 'invalid expiry' using errcode = '22023';
  end if;
  if (select count(*) from public.customer_links l
      where l.tenant_id = p_tenant and l.customer_id = p_customer and l.status = 'pending' and l.expires_at > now()) >= 3
     or (select count(*) from public.customer_links l
         where l.tenant_id = p_tenant and l.customer_id = p_customer and l.status = 'active') >= 5 then
    raise exception 'too many links' using errcode = '53400';
  end if;
  v_exp := now() + make_interval(days => p_days);
  insert into public.customer_links (tenant_id, customer_id, email, token_hash, expires_at, created_by, created_member)
  values (p_tenant, p_customer, v_email, app.invitation_hash(v_token), v_exp, app.uid(), v_member)
  returning id into v_id;
  perform app.audit(p_tenant, 'customer_link_created', 'customer_links', v_id::text, null,
    jsonb_build_object('customer', p_customer), 'convite para o canal do cliente');
  return query select v_id, v_token, v_exp;
end $$;

create function public.revoke_customer_link(p_tenant uuid, p_link uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'channel.manage');
  select * into l from public.customer_links where tenant_id = p_tenant and id = p_link for update;
  if not found or not app.can_see_customer(p_tenant, l.customer_id) then
    raise exception 'unknown link' using errcode = '22023';
  end if;
  if l.status not in ('pending', 'active') then return; end if;
  update public.customer_links set status = 'revoked', ended_at = now() where tenant_id = p_tenant and id = p_link;
  insert into public.channel_events (tenant_id, link_id, kind) values (p_tenant, p_link, 'revoked');
  perform app.audit(p_tenant, 'customer_link_revoked', 'customer_links', p_link::text,
    jsonb_build_object('status', l.status), jsonb_build_object('status', 'revoked'), 'vínculo encerrado pela empresa');
end $$;

create function public.customer_links(p_tenant uuid, p_customer uuid)
returns table (link_id uuid, link_email text, link_status text, link_expires_at timestamptz,
               link_accepted_at timestamptz, link_ended_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'channel.manage');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
  select l.id, l.email, case when l.status = 'pending' and l.expires_at <= now() then 'expired' else l.status end,
         l.expires_at, l.accepted_at, l.ended_at
  from public.customer_links l
  where l.tenant_id = p_tenant and l.customer_id = p_customer
  order by l.created_at desc, l.id limit 50;
end $$;

-- Relatos do cliente que a pessoa enxerga, com o andamento da tarefa que eles geraram.
create function public.customer_reports(p_tenant uuid, p_customer uuid)
returns table (report_id uuid, report_kind text, report_body text, report_at timestamptz,
               task_id uuid, task_status text, task_due date, task_assignee uuid)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'followups.work');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
  select r.id, r.kind, r.body, r.created_at, t.id, t.status, t.due_on, t.assignee_id
  from public.customer_reports r
  left join public.care_tasks t on t.tenant_id = r.tenant_id and t.id = r.task_id
  where r.tenant_id = p_tenant and r.customer_id = p_customer
  order by r.created_at desc, r.id limit 100;
end $$;

-- ───────────── lado do cliente ─────────────
-- O vínculo só vale para a pessoa cujo e-mail validado é o do convite. Qualquer falha responde igual.
create function public.accept_customer_link(p_token text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  perform app.require_uid();
  select * into l from public.customer_links
  where token_hash = app.invitation_hash(p_token) and status = 'pending' and expires_at > clock_timestamp()
    and email = app.email()
  for update;
  if not found
     or not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
     or not app.module_effective(l.tenant_id, 'channel')
     or exists (select 1 from public.customers c where c.tenant_id = l.tenant_id and c.id = l.customer_id and c.merged_into is not null) then
    raise exception 'link not available' using errcode = '22023';
  end if;
  update public.customer_links set status = 'active', user_id = app.uid(), accepted_at = now()
  where tenant_id = l.tenant_id and id = l.id;
  insert into public.channel_events (tenant_id, link_id, kind) values (l.tenant_id, l.id, 'linked');
  perform app.audit(l.tenant_id, 'customer_link_accepted', 'customer_links', l.id::text, null,
    jsonb_build_object('customer', l.customer_id), 'cliente aceitou o vínculo');
  return l.id;
end $$;

create function app.my_active_link(p_link uuid) returns public.customer_links
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  perform app.require_uid();
  select * into l from public.customer_links where id = p_link and user_id = app.uid() and status = 'active';
  if not found
     or not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
     or not app.module_effective(l.tenant_id, 'channel') then
    raise exception 'unknown link' using errcode = '22023';
  end if;
  return l;
end $$;
revoke all on function app.my_active_link(uuid) from public, anon, authenticated;

create function public.my_channel_companies()
returns table (link_id uuid, company text, customer_name text, since timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_uid();
  return query
  select l.id, t.name, c.name, l.accepted_at
  from public.customer_links l
  join public.tenants t on t.id = l.tenant_id and t.status = 'active'
  join public.customers c on c.tenant_id = l.tenant_id and c.id = l.customer_id
  where l.user_id = app.uid() and l.status = 'active' and app.module_effective(l.tenant_id, 'channel')
  order by l.accepted_at desc, l.id limit 50;
end $$;

create function public.send_channel_report(p_link uuid, p_kind text, p_body text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_body text := btrim(coalesce(p_body, ''));
  v_id uuid;
  v_task uuid;
  v_assignee uuid;
  v_label text;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  if p_kind is null or p_kind not in ('question', 'report', 'request') or length(v_body) not between 1 and 1000 then
    raise exception 'invalid report' using errcode = '22023';
  end if;
  if (select count(*) from public.customer_reports r
      where r.tenant_id = l.tenant_id and r.link_id = l.id and r.created_at > now() - interval '24 hours') >= 10 then
    raise exception 'too many reports' using errcode = '53400';
  end if;
  v_label := case p_kind when 'question' then 'Pergunta do cliente' when 'report' then 'Relato do cliente' else 'Pedido do cliente' end;
  v_assignee := app.channel_assignee(l.tenant_id, l.id);
  if v_assignee is not null
     and (select count(*) from public.care_tasks t
          where t.tenant_id = l.tenant_id and t.customer_id = l.customer_id and t.status = 'open' and t.plan_id is null) < 100 then
    insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by)
    values (l.tenant_id, l.customer_id, v_label, 'contact', current_date, v_assignee, app.uid())
    returning id into v_task;
  end if;
  insert into public.customer_reports (tenant_id, link_id, customer_id, kind, body, task_id)
  values (l.tenant_id, l.id, l.customer_id, p_kind, v_body, v_task)
  returning id into v_id;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (l.tenant_id, l.id, 'report', p_kind);
  perform app.audit(l.tenant_id, 'channel_report_sent', 'customer_reports', v_id::text, null,
    jsonb_build_object('kind', p_kind, 'task', v_task), 'relato enviado pelo cliente');
  return v_id;
end $$;

create function public.my_channel_reports(p_link uuid)
returns table (report_id uuid, report_kind text, report_body text, report_at timestamptz, report_state text)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select r.id, r.kind, r.body, r.created_at,
         case when t.status is null then 'received' when t.status = 'open' then 'received' else 'handled' end
  from public.customer_reports r
  left join public.care_tasks t on t.tenant_id = r.tenant_id and t.id = r.task_id
  where r.tenant_id = l.tenant_id and r.link_id = l.id
  order by r.created_at desc, r.id limit 50;
end $$;

create function public.my_channel_consents(p_link uuid)
returns table (consent_purpose text, consent_granted boolean, consent_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links; c public.customers;
begin
  l := app.my_active_link(p_link);
  select * into c from public.customers where tenant_id = l.tenant_id and id = l.customer_id;
  return query
  select p.purpose,
         coalesce((select r.granted from public.consent_records r
                   where r.tenant_id = l.tenant_id and r.customer_id = l.customer_id and r.purpose = p.purpose
                     and r.channel = 'portal' order by r.recorded_at desc, r.id desc limit 1), false),
         (select r.recorded_at from public.consent_records r
          where r.tenant_id = l.tenant_id and r.customer_id = l.customer_id and r.purpose = p.purpose
            and r.channel = 'portal' order by r.recorded_at desc, r.id desc limit 1)
  from (values ('service_updates'), ('marketing')) p (purpose)
  order by p.purpose;
end $$;

create function public.set_my_consent(p_link uuid, p_purpose text, p_granted boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links; c public.customers;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  if p_purpose is null or p_purpose not in ('service_updates', 'marketing') or p_granted is null then
    raise exception 'invalid consent' using errcode = '22023';
  end if;
  select * into c from public.customers where tenant_id = l.tenant_id and id = l.customer_id;
  insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin, recorded_by)
  values (l.tenant_id, c.legal_entity_id, l.customer_id, p_purpose, 'portal', 'canal-1', p_granted,
          'canal do cliente', app.uid());
  insert into public.channel_events (tenant_id, link_id, kind, detail)
  values (l.tenant_id, l.id, 'consent', left(p_purpose || case when p_granted then ':on' else ':off' end, 60));
  perform app.audit(l.tenant_id, 'channel_consent_set', 'customer_links', l.id::text, null,
    jsonb_build_object('purpose', p_purpose, 'granted', p_granted), 'consentimento do cliente');
end $$;

create function public.my_channel_events(p_link uuid)
returns table (event_kind text, event_detail text, event_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select e.kind, e.detail, e.at from public.channel_events e
  where e.tenant_id = l.tenant_id and e.link_id = l.id
  order by e.at desc, e.id limit 100;
end $$;

-- O cliente encerra o vínculo quando quiser; a empresa mantém só o histórico operacional.
create function public.unlink_channel(p_link uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  perform app.require_uid();
  select * into l from public.customer_links where id = p_link and user_id = app.uid() and status = 'active' for update;
  if not found then raise exception 'unknown link' using errcode = '22023'; end if;
  perform app.lock_tenant(l.tenant_id);
  update public.customer_links set status = 'unlinked', ended_at = now() where tenant_id = l.tenant_id and id = l.id;
  insert into public.channel_events (tenant_id, link_id, kind) values (l.tenant_id, l.id, 'unlinked');
  perform app.audit(l.tenant_id, 'customer_link_unlinked', 'customer_links', l.id::text,
    jsonb_build_object('status', 'active'), jsonb_build_object('status', 'unlinked'), 'cliente encerrou o vínculo');
end $$;

revoke all on function public.create_customer_link(uuid, uuid, text, int), public.revoke_customer_link(uuid, uuid),
  public.customer_links(uuid, uuid), public.customer_reports(uuid, uuid), public.accept_customer_link(text),
  public.my_channel_companies(), public.send_channel_report(uuid, text, text), public.my_channel_reports(uuid),
  public.my_channel_consents(uuid), public.set_my_consent(uuid, text, boolean), public.my_channel_events(uuid),
  public.unlink_channel(uuid) from public, anon;
grant execute on function public.create_customer_link(uuid, uuid, text, int), public.revoke_customer_link(uuid, uuid),
  public.customer_links(uuid, uuid), public.customer_reports(uuid, uuid), public.accept_customer_link(text),
  public.my_channel_companies(), public.send_channel_report(uuid, text, text), public.my_channel_reports(uuid),
  public.my_channel_consents(uuid), public.set_my_consent(uuid, text, boolean), public.my_channel_events(uuid),
  public.unlink_channel(uuid) to authenticated;
