-- J1d: registro de incidente de segurança e aviso às empresas. A Bortys é operadora: avisa a empresa em até 24 horas
-- da CIÊNCIA do incidente (primeiro aviso preliminar, depois atualizações), e guarda o registro por 5 anos.
-- Os avisos são genéricos: nunca levam dado pessoal. Quem cuida da plataforma registra e envia; a empresa lê e confirma o recebimento.
-- risco: só tabelas e funções novas; nenhuma tabela existente é alterada.

create table public.security_incidents (
  id          uuid primary key default gen_random_uuid(),
  title       text not null check (length(btrim(title)) between 3 and 140),
  description text not null check (length(btrim(description)) between 10 and 2000),
  severity    text not null check (severity in ('low', 'medium', 'high', 'critical')),
  status      text not null default 'open' check (status in ('open', 'closed')),
  data_kinds  text[] not null default '{}' check (data_kinds <@ array['contact', 'clinical', 'guardian', 'credentials', 'financial', 'other']),
  occurred_at timestamptz,
  aware_at    timestamptz not null,
  notice_due_at timestamptz not null,
  created_at  timestamptz not null default now(),
  created_by  uuid not null,
  retain_until timestamptz not null,
  closed_at   timestamptz,
  closed_by   uuid,
  closing_note text check (length(closing_note) <= 2000),
  constraint security_incidents_due check (notice_due_at = aware_at + interval '24 hours'),
  constraint security_incidents_retention check (retain_until = created_at + interval '5 years'),
  constraint security_incidents_closed check ((status = 'closed') = (closed_at is not null) and (closed_at is null) = (closed_by is null)),
  constraint security_incidents_occurred check (occurred_at is null or occurred_at <= aware_at)
);
alter table public.security_incidents enable row level security;
revoke all on public.security_incidents from public, anon, authenticated, bortys_worker;

create table public.incident_tenants (
  incident_id uuid not null references public.security_incidents (id),
  tenant_id   uuid not null references public.tenants (id),
  added_at    timestamptz not null default now(),
  added_by    uuid not null,
  primary key (incident_id, tenant_id)
);
alter table public.incident_tenants enable row level security;
revoke all on public.incident_tenants from public, anon, authenticated, bortys_worker;

create table public.incident_notices (
  id          uuid primary key default gen_random_uuid(),
  incident_id uuid not null,
  tenant_id   uuid not null,
  kind        text not null check (kind in ('preliminary', 'update', 'final')),
  summary     text not null check (length(btrim(summary)) between 10 and 1500),
  sent_at     timestamptz not null default now(),
  sent_by     uuid not null,
  acknowledged_at timestamptz,
  acknowledged_by uuid,
  foreign key (incident_id, tenant_id) references public.incident_tenants (incident_id, tenant_id),
  constraint incident_notices_ack check ((acknowledged_at is null) = (acknowledged_by is null))
);
create index incident_notices_tenant_idx on public.incident_notices (tenant_id, sent_at desc);
create index incident_notices_incident_idx on public.incident_notices (incident_id, tenant_id, sent_at desc);
create index incident_tenants_tenant_idx on public.incident_tenants (tenant_id);
create unique index incident_notices_one_preliminary_idx on public.incident_notices (incident_id, tenant_id) where kind = 'preliminary';
create unique index incident_notices_one_final_idx on public.incident_notices (incident_id, tenant_id) where kind = 'final';
alter table public.incident_notices enable row level security;
revoke all on public.incident_notices from public, anon, authenticated, bortys_worker;

-- O registro não se apaga nem se reescreve: depois de criado só muda o fechamento; aviso enviado só ganha a confirmação.
create function app.guard_incident_record() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  if tg_op = 'DELETE' then
    if tg_table_name = 'security_incidents' then
      if old.retain_until <= now() and app.is_db_admin() then return old; end if;
    end if;
    raise exception 'incident records are kept' using errcode = '42501';
  end if;
  if tg_table_name = 'security_incidents' then
    if new.id is distinct from old.id or new.title is distinct from old.title or new.description is distinct from old.description
       or new.severity is distinct from old.severity or new.aware_at is distinct from old.aware_at
       or new.notice_due_at is distinct from old.notice_due_at or new.created_at is distinct from old.created_at
       or new.created_by is distinct from old.created_by or new.retain_until is distinct from old.retain_until
       or new.occurred_at is distinct from old.occurred_at or new.data_kinds is distinct from old.data_kinds
       or old.status = 'closed' then
      raise exception 'incident records are kept' using errcode = '42501';
    end if;
  else
    if new.id is distinct from old.id or new.incident_id is distinct from old.incident_id or new.tenant_id is distinct from old.tenant_id
       or new.kind is distinct from old.kind or new.summary is distinct from old.summary or new.sent_at is distinct from old.sent_at
       or new.sent_by is distinct from old.sent_by or old.acknowledged_at is not null then
      raise exception 'incident records are kept' using errcode = '42501';
    end if;
  end if;
  return new;
end $$;
revoke all on function app.guard_incident_record() from public, anon, authenticated;
create trigger b_guard_incident before update or delete on public.security_incidents
  for each row execute function app.guard_incident_record();
create trigger b_guard_incident_notice before update or delete on public.incident_notices
  for each row execute function app.guard_incident_record();

-- ───────────── a Bortys ─────────────
create function public.platform_open_incident(p_title text, p_description text, p_severity text, p_aware_at timestamptz,
                                              p_occurred_at timestamptz default null, p_kinds text[] default '{}') returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v_id uuid;
begin
  perform app.require_platform(array['owner', 'operator']);
  if p_aware_at is null or p_aware_at > now() + interval '5 minutes' or p_aware_at < now() - interval '30 days'
     or (p_occurred_at is not null and p_occurred_at > p_aware_at) then
    raise exception 'invalid awareness time' using errcode = '22023';
  end if;
  insert into public.security_incidents (title, description, severity, data_kinds, occurred_at, aware_at, notice_due_at, created_by, retain_until, created_at)
  select btrim(p_title), btrim(p_description), p_severity, coalesce(p_kinds, '{}'), p_occurred_at, p_aware_at,
         p_aware_at + interval '24 hours', app.uid(), n + interval '5 years', n
  from (select now() as n) x
  returning id into v_id;
  perform app.audit(null, 'incident_opened', 'security_incidents', v_id::text, null,
    jsonb_build_object('severity', p_severity, 'aware_at', p_aware_at), 'incidente de segurança registrado');
  return v_id;
end $$;

create function public.platform_incident_add_tenant(p_incident uuid, p_tenant uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  if not exists (select 1 from public.security_incidents i where i.id = p_incident and i.status = 'open')
     or not exists (select 1 from public.tenants t where t.id = p_tenant) then
    raise exception 'unknown incident' using errcode = '22023';
  end if;
  insert into public.incident_tenants (incident_id, tenant_id, added_by) values (p_incident, p_tenant, app.uid())
  on conflict do nothing;
  perform app.audit(p_tenant, 'incident_tenant_added', 'security_incidents', p_incident::text, null, null, 'empresa afetada registrada');
end $$;

create function public.platform_send_incident_notice(p_incident uuid, p_tenant uuid, p_kind text, p_summary text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  i public.security_incidents;
  v_id uuid;
  v_has_prelim boolean;
begin
  perform app.require_platform(array['owner', 'operator']);
  select * into i from public.security_incidents where id = p_incident for update;
  if not found or i.status <> 'open'
     or not exists (select 1 from public.incident_tenants t where t.incident_id = p_incident and t.tenant_id = p_tenant)
     or p_kind is null or p_kind not in ('preliminary', 'update', 'final') then
    raise exception 'unknown incident' using errcode = '22023';
  end if;
  v_has_prelim := exists (select 1 from public.incident_notices n where n.incident_id = p_incident and n.tenant_id = p_tenant and n.kind = 'preliminary');
  if (p_kind = 'preliminary') = v_has_prelim then
    raise exception 'notice order' using errcode = '22023';  -- primeiro o preliminar (uma vez); só depois atualização ou aviso final
  end if;
  if exists (select 1 from public.incident_notices n where n.incident_id = p_incident and n.tenant_id = p_tenant and n.kind = 'final') then
    raise exception 'notice order' using errcode = '22023';
  end if;
  insert into public.incident_notices (incident_id, tenant_id, kind, summary, sent_by)
  values (p_incident, p_tenant, p_kind, btrim(p_summary), app.uid()) returning id into v_id;
  perform app.audit(p_tenant, 'incident_notice_sent', 'incident_notices', v_id::text, null,
    jsonb_build_object('incident', p_incident, 'kind', p_kind, 'late', p_kind = 'preliminary' and now() > i.notice_due_at), 'aviso de incidente enviado à empresa');
  return v_id;
end $$;

create function public.platform_close_incident(p_incident uuid, p_note text) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  if not exists (select 1 from public.security_incidents i where i.id = p_incident and i.status = 'open') then
    raise exception 'unknown incident' using errcode = '22023';
  end if;
  if exists (select 1 from public.incident_tenants t where t.incident_id = p_incident
             and not exists (select 1 from public.incident_notices n where n.incident_id = t.incident_id and n.tenant_id = t.tenant_id and n.kind = 'preliminary')) then
    raise exception 'tenants without notice' using errcode = '22023';
  end if;
  if p_note is null or length(btrim(p_note)) not between 3 and 2000 then
    raise exception 'invalid note' using errcode = '22023';
  end if;
  update public.security_incidents set status = 'closed', closed_at = now(), closed_by = app.uid(), closing_note = btrim(p_note) where id = p_incident;
  perform app.audit(null, 'incident_closed', 'security_incidents', p_incident::text, null, null, 'incidente encerrado');
end $$;

-- Lista para a equipe da Bortys: o relógio das 24 horas e quantas empresas ainda estão sem o aviso preliminar.
create function public.platform_incidents(p_status text default null)
returns table (incident_id uuid, title text, severity text, status text, aware_at timestamptz, notice_due_at timestamptz,
               tenants_total int, tenants_noticed int, deadline text, hours_left numeric, created_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  if p_status is not null and p_status not in ('open', 'closed') then
    raise exception 'invalid status' using errcode = '22023';
  end if;
  return query
  select i.id, i.title, i.severity, i.status, i.aware_at, i.notice_due_at,
         (select count(*)::int from public.incident_tenants t where t.incident_id = i.id),
         (select count(*)::int from public.incident_tenants t where t.incident_id = i.id
            and exists (select 1 from public.incident_notices n where n.incident_id = t.incident_id and n.tenant_id = t.tenant_id and n.kind = 'preliminary')),
         case when i.status = 'closed' then 'closed'
              when not exists (select 1 from public.incident_tenants t where t.incident_id = i.id
                     and not exists (select 1 from public.incident_notices n where n.incident_id = t.incident_id and n.tenant_id = t.tenant_id and n.kind = 'preliminary')) then 'noticed'
              when now() > i.notice_due_at then 'overdue'
              when now() > i.notice_due_at - interval '6 hours' then 'soon'
              else 'ok' end,
         round((extract(epoch from (i.notice_due_at - now())) / 3600)::numeric, 1),
         i.created_at
  from public.security_incidents i
  where p_status is null or i.status = p_status
  order by (i.status = 'open') desc, i.notice_due_at, i.id limit 200;
end $$;

create function public.platform_incident_tenants(p_incident uuid)
returns table (tenant_id uuid, tenant_name text, preliminary_at timestamptz, last_notice_at timestamptz, notices int, acknowledged boolean)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  if not exists (select 1 from public.security_incidents i where i.id = p_incident) then
    raise exception 'unknown incident' using errcode = '22023';
  end if;
  return query
  select t.tenant_id, x.name,
         (select min(n.sent_at) from public.incident_notices n where n.incident_id = t.incident_id and n.tenant_id = t.tenant_id and n.kind = 'preliminary'),
         (select max(n.sent_at) from public.incident_notices n where n.incident_id = t.incident_id and n.tenant_id = t.tenant_id),
         (select count(*)::int from public.incident_notices n where n.incident_id = t.incident_id and n.tenant_id = t.tenant_id),
         coalesce((select bool_and(n.acknowledged_at is not null) from public.incident_notices n where n.incident_id = t.incident_id and n.tenant_id = t.tenant_id), false)
  from public.incident_tenants t join public.tenants x on x.id = t.tenant_id
  where t.incident_id = p_incident
  order by x.name, t.tenant_id limit 500;
end $$;

-- ───────────── a empresa ─────────────
create function public.incident_notices_list(p_tenant uuid)
returns table (notice_id uuid, kind text, severity text, summary text, sent_at timestamptz, aware_at timestamptz,
               acknowledged_at timestamptz, closed boolean)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'privacy.manage');
  return query
  select n.id, n.kind, i.severity, n.summary, n.sent_at, i.aware_at, n.acknowledged_at, i.status = 'closed'
  from public.incident_notices n join public.security_incidents i on i.id = n.incident_id
  where n.tenant_id = p_tenant
  order by n.sent_at desc, n.id limit 100;
end $$;

create function public.acknowledge_incident_notice(p_tenant uuid, p_notice uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_member uuid;
begin
  perform app.require_perm(p_tenant, 'privacy.manage');
  v_member := app.my_membership(p_tenant);
  update public.incident_notices set acknowledged_at = now(), acknowledged_by = v_member
  where id = p_notice and tenant_id = p_tenant and acknowledged_at is null and v_member is not null;
  if not found then
    raise exception 'unknown notice' using errcode = '22023';
  end if;
  perform app.audit(p_tenant, 'incident_notice_acknowledged', 'incident_notices', p_notice::text, null, null, 'recebimento do aviso confirmado');
end $$;

create function public.incident_notices_pending(p_tenant uuid) returns int
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'privacy.manage');
  return (select count(*)::int from public.incident_notices n where n.tenant_id = p_tenant and n.acknowledged_at is null);
end $$;

revoke all on function public.platform_open_incident(text, text, text, timestamptz, timestamptz, text[]),
  public.platform_incident_add_tenant(uuid, uuid), public.platform_send_incident_notice(uuid, uuid, text, text),
  public.platform_close_incident(uuid, text), public.platform_incidents(text), public.platform_incident_tenants(uuid),
  public.incident_notices_list(uuid), public.acknowledge_incident_notice(uuid, uuid), public.incident_notices_pending(uuid)
  from public, anon;
grant execute on function public.platform_open_incident(text, text, text, timestamptz, timestamptz, text[]),
  public.platform_incident_add_tenant(uuid, uuid), public.platform_send_incident_notice(uuid, uuid, text, text),
  public.platform_close_incident(uuid, text), public.platform_incidents(text), public.platform_incident_tenants(uuid),
  public.incident_notices_list(uuid), public.acknowledge_incident_notice(uuid, uuid), public.incident_notices_pending(uuid)
  to authenticated;

-- O que a página de privacidade da empresa mostra de cabeçalho: tipo, contato do encarregado e o que está esperando.
create function public.company_privacy(p_tenant uuid)
returns table (care_sector text, privacy_contact text, open_requests int, overdue_requests int, notices_pending int, can_manage boolean)
language plpgsql stable security definer set search_path = '' as
$$
declare v_manage boolean;
begin
  if app.my_membership(p_tenant) is null then
    raise exception 'permission denied' using errcode = '42501';
  end if;
  v_manage := app.has_perm(p_tenant, 'privacy.manage');
  return query
  select t.care_sector, t.privacy_contact,
         case when v_manage then (select count(*)::int from public.data_requests r where r.tenant_id = p_tenant and r.status = 'open') else 0 end,
         case when v_manage then (select count(*)::int from public.data_requests r where r.tenant_id = p_tenant and r.status = 'open' and r.due_at < now()) else 0 end,
         case when v_manage then (select count(*)::int from public.incident_notices n where n.tenant_id = p_tenant and n.acknowledged_at is null) else 0 end,
         v_manage
  from public.tenants t where t.id = p_tenant;
end $$;
revoke all on function public.company_privacy(uuid) from public, anon;
grant execute on function public.company_privacy(uuid) to authenticated;
