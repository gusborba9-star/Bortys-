-- Etapa 3 / I-3: automações configuráveis, com ações internas, idempotência e limites.
-- O worker só executa ações fixas; nenhuma regra pode executar SQL, chamar URL ou alterar o estado do negócio.
-- As ações v1 criam tarefas internas ou notificações. Elas não emitem eventos e, portanto, não formam ciclos.

create table public.automation_rules (
  tenant_id     uuid not null references public.tenants (id),
  id            uuid not null default gen_random_uuid(),
  name          text not null check (length(btrim(name)) between 3 and 80),
  event_type    text not null check (event_type in (
    'work_orders.status_changed',
    'quotes.status_changed',
    'bookings.status_changed',
    'service_requests.status_changed',
    'customers.status_changed'
  )),
  conditions    jsonb not null default '{}'::jsonb check (jsonb_typeof(conditions) = 'object'),
  action_type   text not null check (action_type in ('notify_internal', 'create_followup_task')),
  action_config jsonb not null check (jsonb_typeof(action_config) = 'object'),
  enabled       boolean not null default true,
  rule_version  int not null default 1 check (rule_version > 0),
  created_at    timestamptz not null default now(),
  created_by    uuid,
  updated_at    timestamptz not null default now(),
  updated_by    uuid,
  primary key (tenant_id, id),
  unique (tenant_id, id)
);
create unique index automation_rules_name on public.automation_rules (tenant_id, lower(btrim(name)));
create index automation_rules_event on public.automation_rules (tenant_id, event_type) where enabled;

create table public.automation_runs (
  tenant_id    uuid not null references public.tenants (id),
  id           uuid not null default gen_random_uuid(),
  rule_id      uuid not null,
  event_id     uuid not null references public.outbox_events (id),
  event_type   text not null,
  rule_version int not null,
  outcome      text not null check (outcome in ('succeeded', 'skipped', 'rate_limited')),
  details      jsonb not null default '{}'::jsonb check (jsonb_typeof(details) = 'object'),
  created_at   timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, rule_id, event_id),
  foreign key (tenant_id, rule_id) references public.automation_rules (tenant_id, id)
);
create index automation_runs_recent on public.automation_runs (tenant_id, created_at desc);
create index automation_runs_event on public.automation_runs (tenant_id, event_id);

create table public.automation_tasks (
  tenant_id    uuid not null references public.tenants (id),
  id           uuid not null default gen_random_uuid(),
  rule_id      uuid not null,
  event_id     uuid not null references public.outbox_events (id),
  related_type text not null check (related_type in ('work_orders','quotes','bookings','service_requests','customers')),
  related_id   uuid not null,
  unit_id      uuid,
  customer_id  uuid,
  title        text not null check (length(btrim(title)) between 3 and 120),
  description  text check (description is null or length(description) <= 300),
  due_at       timestamptz not null,
  status       text not null default 'open' check (status in ('open','done','cancelled')),
  created_at   timestamptz not null default now(),
  completed_at timestamptz,
  primary key (tenant_id, id),
  unique (tenant_id, rule_id, event_id),
  foreign key (tenant_id, rule_id) references public.automation_rules (tenant_id, id),
  foreign key (tenant_id, unit_id) references public.units (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  check ((status = 'done') = (completed_at is not null))
);
create index automation_tasks_due on public.automation_tasks (tenant_id, status, due_at);

create table public.automation_notifications (
  tenant_id    uuid not null references public.tenants (id),
  id           uuid not null default gen_random_uuid(),
  rule_id      uuid not null,
  event_id     uuid not null references public.outbox_events (id),
  title        text not null check (length(btrim(title)) between 3 and 120),
  body         text not null check (length(body) between 1 and 300),
  severity     text not null default 'info' check (severity in ('info','warning')),
  read_at      timestamptz,
  read_by      uuid,
  created_at   timestamptz not null default now(),
  primary key (tenant_id, id),
  unique (tenant_id, rule_id, event_id),
  foreign key (tenant_id, rule_id) references public.automation_rules (tenant_id, id)
);
create index automation_notifications_recent on public.automation_notifications (tenant_id, created_at desc);

do $$
declare t text;
begin
  foreach t in array array['automation_rules', 'automation_tasks', 'automation_notifications', 'automation_runs'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated, service_role', t);
    execute format('create trigger no_truncate before truncate on public.%I
                    for each statement execute function app.forbid_change()', t);
  end loop;
  foreach t in array array['automation_rules', 'automation_tasks', 'automation_notifications'] loop
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
  end loop;
  create trigger append_only before update or delete on public.automation_runs
    for each row execute function app.forbid_change();
end $$;

create function public.save_automation_rule(
  p_tenant uuid,
  p_rule_id uuid,
  p_name text,
  p_event_type text,
  p_conditions jsonb,
  p_action_type text,
  p_action_config jsonb
) returns uuid
language plpgsql security definer set search_path = ''
as $$
declare
  v_id uuid;
  v_old public.automation_rules;
  v_conditions jsonb := coalesce(p_conditions, '{}'::jsonb);
  v_config jsonb := p_action_config;
  v_due int;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_name is null or length(btrim(p_name)) not between 3 and 80
     or p_event_type is null or p_event_type not in ('work_orders.status_changed','quotes.status_changed','bookings.status_changed',
                             'service_requests.status_changed','customers.status_changed')
     or p_action_type is null or p_action_type not in ('notify_internal','create_followup_task')
     or jsonb_typeof(v_conditions) <> 'object'
     or v_config is null or jsonb_typeof(v_config) <> 'object' then
    raise exception 'invalid automation rule' using errcode = '22023';
  end if;

  if exists (select 1 from jsonb_object_keys(v_conditions) k where k not in ('from','to','unit_id')) then
    raise exception 'unsupported automation condition' using errcode = '22023';
  end if;
  if (v_conditions ? 'from' and (jsonb_typeof(v_conditions -> 'from') <> 'string'
      or length(v_conditions ->> 'from') > 40))
     or (v_conditions ? 'to' and (jsonb_typeof(v_conditions -> 'to') <> 'string'
      or length(v_conditions ->> 'to') > 40)) then
    raise exception 'invalid status condition' using errcode = '22023';
  end if;
  if v_conditions ? 'unit_id' then
    if jsonb_typeof(v_conditions -> 'unit_id') <> 'string'
       or app.try_uuid(v_conditions ->> 'unit_id') is null
       or not exists (select 1 from public.units u
                       where u.tenant_id = p_tenant and u.id = app.try_uuid(v_conditions ->> 'unit_id')) then
      raise exception 'invalid automation unit scope' using errcode = '22023';
    end if;
  end if;

  if jsonb_typeof(v_config -> 'title') is distinct from 'string'
     or length(btrim(v_config ->> 'title')) not between 3 and 120 then
    raise exception 'automation action needs a valid title' using errcode = '22023';
  end if;
  if v_action_type = 'notify_internal' then
    if exists (select 1 from jsonb_object_keys(v_config) k where k not in ('title','severity'))
       or (v_config ? 'severity' and jsonb_typeof(v_config -> 'severity') is distinct from 'string')
       or coalesce(v_config ->> 'severity','info') not in ('info','warning') then
      raise exception 'invalid internal notification configuration' using errcode = '22023';
    end if;
  else
    if exists (select 1 from jsonb_object_keys(v_config) k where k not in ('title','description','due_in_hours'))
       or (v_config ? 'description' and (jsonb_typeof(v_config -> 'description') is distinct from 'string'
           or length(v_config ->> 'description') > 300))
       or jsonb_typeof(v_config -> 'due_in_hours') is distinct from 'number'
       or (v_config ->> 'due_in_hours') !~ '^[0-9]{1,3}
      raise exception 'invalid follow-up task configuration' using errcode = '22023';
    end if;
    v_due := (v_config ->> 'due_in_hours')::int;
    if v_due not between 1 and 720 then
      raise exception 'follow-up deadline must be between 1 and 720 hours' using errcode = '22023';
    end if;
  end if;

  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(p_tenant::text || ':automation-rules', 0)
  );
  if p_rule_id is null then
    if (select count(*) from public.automation_rules r where r.tenant_id = p_tenant) >= 20 then
      raise exception 'automation rule limit reached' using errcode = '23514';
    end if;
    insert into public.automation_rules
      (tenant_id,name,event_type,conditions,action_type,action_config,created_by,updated_by)
    values (p_tenant,btrim(p_name),p_event_type,v_conditions,p_action_type,v_config,app.uid(),app.uid())
    returning id into v_id;
    perform app.audit(p_tenant,'automation_rule_created','automation_rules',v_id::text,null,
      jsonb_build_object('name',btrim(p_name),'event_type',p_event_type,'action_type',p_action_type),'regra de automação');
  else
    select * into v_old from public.automation_rules r
     where r.tenant_id = p_tenant and r.id = p_rule_id for update;
    if not found then raise exception 'unknown automation rule' using errcode = '22023'; end if;
    update public.automation_rules set name=btrim(p_name),event_type=p_event_type,conditions=v_conditions,
      action_type=p_action_type,action_config=v_config,rule_version=rule_version+1,
      updated_at=clock_timestamp(),updated_by=app.uid()
     where tenant_id=p_tenant and id=p_rule_id;
    v_id := p_rule_id;
    perform app.audit(p_tenant,'automation_rule_updated','automation_rules',v_id::text,
      jsonb_build_object('name',v_old.name,'event_type',v_old.event_type,'action_type',v_old.action_type,'version',v_old.rule_version),
      jsonb_build_object('name',btrim(p_name),'event_type',p_event_type,'action_type',p_action_type,'version',v_old.rule_version+1),
      'regra de automação');
  end if;
  return v_id;
end $$;

create function public.set_automation_rule_enabled(p_tenant uuid, p_rule_id uuid, p_enabled boolean) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare v_old boolean;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_enabled is null then raise exception 'enabled is required' using errcode = '22023'; end if;
  select enabled into v_old from public.automation_rules
   where tenant_id=p_tenant and id=p_rule_id for update;
  if not found then raise exception 'unknown automation rule' using errcode = '22023'; end if;
  if v_old = p_enabled then return false; end if;
  update public.automation_rules set enabled=p_enabled,updated_at=clock_timestamp(),updated_by=app.uid()
   where tenant_id=p_tenant and id=p_rule_id;
  perform app.audit(p_tenant,'automation_rule_toggled','automation_rules',p_rule_id::text,
    jsonb_build_object('enabled',v_old),jsonb_build_object('enabled',p_enabled),'ativação de automação');
  return true;
end $$;

create function public.set_automation_task_status(p_tenant uuid, p_task_id uuid, p_status text) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare v_old text;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_status is null or p_status not in ('open','done','cancelled') then
    raise exception 'invalid automation task status' using errcode = '22023';
  end if;
  select status into v_old from public.automation_tasks
   where tenant_id=p_tenant and id=p_task_id for update;
  if not found then raise exception 'unknown automation task' using errcode = '22023'; end if;
  if v_old = p_status then return false; end if;
  update public.automation_tasks set status=p_status,
    completed_at=case when p_status='done' then clock_timestamp() else null end
   where tenant_id=p_tenant and id=p_task_id;
  perform app.audit(p_tenant,'automation_task_status_changed','automation_tasks',p_task_id::text,
    jsonb_build_object('status',v_old),jsonb_build_object('status',p_status),'tarefa de automação');
  return true;
end $$;

create function public.mark_automation_notification_read(p_tenant uuid, p_notification_id uuid) returns boolean
language plpgsql security definer set search_path = ''
as $$
begin
  perform app.require_write(p_tenant, 'catalog.read', null);
  update public.automation_notifications set read_at=clock_timestamp(),read_by=app.uid()
   where tenant_id=p_tenant and id=p_notification_id and read_at is null;
  return found;
end $$;

create function public.automation_dashboard(p_tenant uuid) returns jsonb
language plpgsql stable security definer set search_path = ''
as $$
begin
  if not app.has_perm(p_tenant,'catalog.read',null) and not app.has_perm(p_tenant,'catalog.write',null) then
    raise exception 'permission catalog.read required' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'rules',coalesce((select jsonb_agg(x.row_data order by x.created_at desc) from (
      select jsonb_build_object('id',r.id,'name',r.name,'event_type',r.event_type,'conditions',r.conditions,
        'action_type',r.action_type,'action_config',r.action_config,'enabled',r.enabled,'rule_version',r.rule_version,
        'created_at',r.created_at) as row_data,r.created_at
      from public.automation_rules r where r.tenant_id=p_tenant order by r.created_at desc limit 50
    ) x),'[]'::jsonb),
    'runs',coalesce((select jsonb_agg(x.row_data order by x.created_at desc) from (
      select jsonb_build_object('id',r.id,'rule_id',r.rule_id,'event_type',r.event_type,'outcome',r.outcome,
        'details',r.details,'created_at',r.created_at) as row_data,r.created_at
      from public.automation_runs r where r.tenant_id=p_tenant order by r.created_at desc limit 50
    ) x),'[]'::jsonb),
    'tasks',coalesce((select jsonb_agg(x.row_data order by x.due_at asc) from (
      select jsonb_build_object('id',t.id,'rule_id',t.rule_id,'related_type',t.related_type,'related_id',t.related_id,
        'title',t.title,'description',t.description,
        'due_at',t.due_at,'status',t.status,'created_at',t.created_at) as row_data,t.due_at
      from public.automation_tasks t where t.tenant_id=p_tenant and t.status='open'
      order by t.due_at asc limit 50
    ) x),'[]'::jsonb),
    'notifications',coalesce((select jsonb_agg(x.row_data order by x.created_at desc) from (
      select jsonb_build_object('id',n.id,'rule_id',n.rule_id,'title',n.title,'body',n.body,
        'severity',n.severity,'read_at',n.read_at,'created_at',n.created_at) as row_data,n.created_at
      from public.automation_notifications n where n.tenant_id=p_tenant
      order by n.created_at desc limit 50
    ) x),'[]'::jsonb)
  );
end $$;

create function app.process_automation_event(p_event public.outbox_events) returns void
language plpgsql security definer set search_path = ''
as $$
declare
  v_rule public.automation_rules;
  v_run uuid;
  v_unit uuid;
  v_customer uuid;
  v_match boolean;
  v_count int;
  v_due int;
  v_body text;
  v_outcome text;
  v_reason text;
  v_related_found boolean;
begin
  for v_rule in
    select * from public.automation_rules r
     where r.tenant_id=p_event.tenant_id and r.event_type=p_event.event_type and r.enabled
     order by r.created_at,r.id
  loop
    v_match := true;
    v_reason := null;
    v_unit := null;
    v_customer := null;
    v_related_found := true;

    if v_rule.conditions ? 'from' and (v_rule.conditions ->> 'from') is distinct from (p_event.payload ->> 'from') then
      v_match := false;
    end if;
    if v_rule.conditions ? 'to' and (v_rule.conditions ->> 'to') is distinct from (p_event.payload ->> 'to') then
      v_match := false;
    end if;
    if v_rule.conditions ? 'unit_id' and (v_rule.conditions ->> 'unit_id') is distinct from (p_event.payload ->> 'unit_id') then
      v_match := false;
    end if;

    if v_rule.action_type='create_followup_task' then
      if p_event.aggregate_type='work_orders' then
        select w.unit_id,w.customer_id into v_unit,v_customer from public.work_orders w
         where w.tenant_id=p_event.tenant_id and w.id=p_event.aggregate_id;
        v_related_found := found;
      elsif p_event.aggregate_type='quotes' then
        select q.unit_id,q.customer_id into v_unit,v_customer from public.quotes q
         where q.tenant_id=p_event.tenant_id and q.id=p_event.aggregate_id;
        v_related_found := found;
      elsif p_event.aggregate_type='bookings' then
        select b.unit_id,b.customer_id into v_unit,v_customer from public.bookings b
         where b.tenant_id=p_event.tenant_id and b.id=p_event.aggregate_id;
        v_related_found := found;
      elsif p_event.aggregate_type='service_requests' then
        select r.unit_id,r.customer_id into v_unit,v_customer from public.service_requests r
         where r.tenant_id=p_event.tenant_id and r.id=p_event.aggregate_id;
        v_related_found := found;
      elsif p_event.aggregate_type='customers' then
        v_customer := p_event.aggregate_id;
        v_related_found := exists (select 1 from public.customers c
          where c.tenant_id=p_event.tenant_id and c.id=p_event.aggregate_id);
      else
        v_related_found := false;
      end if;
      if not v_related_found then
        v_reason := 'related_record_missing';
      elsif v_unit is not null and not exists (select 1 from public.units u
        where u.tenant_id=p_event.tenant_id and u.id=v_unit and u.state='active') then
        v_reason := 'unit_inactive';
      end if;
    end if;

    if not exists (select 1 from public.tenants t where t.id=p_event.tenant_id and t.status='active') then
      v_reason := 'tenant_inactive';
    end if;

    perform pg_catalog.pg_advisory_xact_lock(
      pg_catalog.hashtextextended(p_event.tenant_id::text || ':automation-rate', 0)
    );
    select count(*)::int into v_count from public.automation_runs r
     where r.tenant_id=p_event.tenant_id and r.outcome='succeeded'
       and r.created_at >= clock_timestamp() - interval '1 hour';

    if not v_match then
      v_outcome := 'skipped';
      v_reason := 'conditions_not_matched';
    elsif v_reason is not null then
      v_outcome := 'skipped';
    elsif v_count >= 200 then
      v_outcome := 'rate_limited';
      v_reason := 'tenant_hourly_limit';
    else
      v_outcome := 'succeeded';
    end if;

    v_run := null;
    insert into public.automation_runs (tenant_id,rule_id,event_id,event_type,rule_version,outcome,details)
    values (p_event.tenant_id,v_rule.id,p_event.id,p_event.event_type,v_rule.rule_version,v_outcome,
      jsonb_build_object('from',p_event.payload ->> 'from','to',p_event.payload ->> 'to',
                         'reason',v_reason))
    on conflict (tenant_id,rule_id,event_id) do nothing
    returning id into v_run;
    if v_run is null or v_outcome <> 'succeeded' then
      continue;
    end if;

    if v_rule.action_type='notify_internal' then
      v_body := concat('Evento ',p_event.event_type,': ',
        coalesce(p_event.payload ->> 'from','(vazio)'),' → ',
        coalesce(p_event.payload ->> 'to','(vazio)'));
      insert into public.automation_notifications (tenant_id,rule_id,event_id,title,body,severity)
      values (p_event.tenant_id,v_rule.id,p_event.id,v_rule.action_config ->> 'title',v_body,
        coalesce(v_rule.action_config ->> 'severity','info'))
      on conflict (tenant_id,rule_id,event_id) do nothing;
    else
      v_due := (v_rule.action_config ->> 'due_in_hours')::int;
      insert into public.automation_tasks
        (tenant_id,rule_id,event_id,related_type,related_id,unit_id,customer_id,title,description,due_at)
      values (p_event.tenant_id,v_rule.id,p_event.id,p_event.aggregate_type,p_event.aggregate_id,
        v_unit,v_customer,v_rule.action_config ->> 'title',
        nullif(v_rule.action_config ->> 'description',''),
        p_event.occurred_at + make_interval(hours => v_due))
      on conflict (tenant_id,rule_id,event_id) do nothing;
    end if;

    perform app.audit(p_event.tenant_id,'automation_executed','automation_rules',v_rule.id::text,null,
      jsonb_build_object('event_id',p_event.id,'event_type',p_event.event_type,'action_type',v_rule.action_type),
      'execução de automação');
  end loop;
end $$;

insert into app.event_handlers (event_type,consumer,handler) values
  ('work_orders.status_changed','automation_rules','process_automation_event'),
  ('quotes.status_changed','automation_rules','process_automation_event'),
  ('bookings.status_changed','automation_rules','process_automation_event'),
  ('service_requests.status_changed','automation_rules','process_automation_event'),
  ('customers.status_changed','automation_rules','process_automation_event')
on conflict (event_type,consumer) do nothing;

revoke all on function app.process_automation_event(public.outbox_events) from public, anon, authenticated, service_role;
revoke all on function public.save_automation_rule(uuid,uuid,text,text,jsonb,text,jsonb),
  public.set_automation_rule_enabled(uuid,uuid,boolean),
  public.set_automation_task_status(uuid,uuid,text),
  public.mark_automation_notification_read(uuid,uuid),
  public.automation_dashboard(uuid) from public, anon;
grant execute on function public.save_automation_rule(uuid,uuid,text,text,jsonb,text,jsonb),
  public.set_automation_rule_enabled(uuid,uuid,boolean),
  public.set_automation_task_status(uuid,uuid,text),
  public.mark_automation_notification_read(uuid,uuid),
  public.automation_dashboard(uuid) to authenticated;

comment on table public.automation_rules is 'Regras de automação por tenant, evento, condições limitadas e ação autorizada.';
comment on table public.automation_runs is 'Execução idempotente de uma regra para um evento do outbox.';
comment on table public.automation_tasks is 'Tarefas internas criadas por automações; não alteram o estado do domínio.';
comment on table public.automation_notifications is 'Notificações internas criadas por automações; sem envio externo.';
 then
      raise exception 'invalid follow-up task configuration' using errcode = '22023';
    end if;
    v_due := (v_config ->> 'due_in_hours')::int;
    if v_due not between 1 and 720 then
      raise exception 'follow-up deadline must be between 1 and 720 hours' using errcode = '22023';
    end if;
  end if;

  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(p_tenant::text || ':automation-rules', 0)
  );
  if p_rule_id is null then
    if (select count(*) from public.automation_rules r where r.tenant_id = p_tenant) >= 20 then
      raise exception 'automation rule limit reached' using errcode = '23514';
    end if;
    insert into public.automation_rules
      (tenant_id,name,event_type,conditions,action_type,action_config,created_by,updated_by)
    values (p_tenant,btrim(p_name),p_event_type,v_conditions,p_action_type,v_config,app.uid(),app.uid())
    returning id into v_id;
    perform app.audit(p_tenant,'automation_rule_created','automation_rules',v_id::text,null,
      jsonb_build_object('name',btrim(p_name),'event_type',p_event_type,'action_type',p_action_type),'regra de automação');
  else
    select * into v_old from public.automation_rules r
     where r.tenant_id = p_tenant and r.id = p_rule_id for update;
    if not found then raise exception 'unknown automation rule' using errcode = '22023'; end if;
    update public.automation_rules set name=btrim(p_name),event_type=p_event_type,conditions=v_conditions,
      action_type=p_action_type,action_config=v_config,rule_version=rule_version+1,
      updated_at=clock_timestamp(),updated_by=app.uid()
     where tenant_id=p_tenant and id=p_rule_id;
    v_id := p_rule_id;
    perform app.audit(p_tenant,'automation_rule_updated','automation_rules',v_id::text,
      jsonb_build_object('name',v_old.name,'event_type',v_old.event_type,'action_type',v_old.action_type,'version',v_old.rule_version),
      jsonb_build_object('name',btrim(p_name),'event_type',p_event_type,'action_type',p_action_type,'version',v_old.rule_version+1),
      'regra de automação');
  end if;
  return v_id;
end $$;

create function public.set_automation_rule_enabled(p_tenant uuid, p_rule_id uuid, p_enabled boolean) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare v_old boolean;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_enabled is null then raise exception 'enabled is required' using errcode = '22023'; end if;
  select enabled into v_old from public.automation_rules
   where tenant_id=p_tenant and id=p_rule_id for update;
  if not found then raise exception 'unknown automation rule' using errcode = '22023'; end if;
  if v_old = p_enabled then return false; end if;
  update public.automation_rules set enabled=p_enabled,updated_at=clock_timestamp(),updated_by=app.uid()
   where tenant_id=p_tenant and id=p_rule_id;
  perform app.audit(p_tenant,'automation_rule_toggled','automation_rules',p_rule_id::text,
    jsonb_build_object('enabled',v_old),jsonb_build_object('enabled',p_enabled),'ativação de automação');
  return true;
end $$;

create function public.set_automation_task_status(p_tenant uuid, p_task_id uuid, p_status text) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare v_old text;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_status not in ('open','done','cancelled') then
    raise exception 'invalid automation task status' using errcode = '22023';
  end if;
  select status into v_old from public.automation_tasks
   where tenant_id=p_tenant and id=p_task_id for update;
  if not found then raise exception 'unknown automation task' using errcode = '22023'; end if;
  if v_old = p_status then return false; end if;
  update public.automation_tasks set status=p_status,
    completed_at=case when p_status='done' then clock_timestamp() else null end
   where tenant_id=p_tenant and id=p_task_id;
  perform app.audit(p_tenant,'automation_task_status_changed','automation_tasks',p_task_id::text,
    jsonb_build_object('status',v_old),jsonb_build_object('status',p_status),'tarefa de automação');
  return true;
end $$;

create function public.mark_automation_notification_read(p_tenant uuid, p_notification_id uuid) returns boolean
language plpgsql security definer set search_path = ''
as $$
begin
  perform app.require_write(p_tenant, 'catalog.read', null);
  update public.automation_notifications set read_at=clock_timestamp(),read_by=app.uid()
   where tenant_id=p_tenant and id=p_notification_id and read_at is null;
  return found;
end $$;

create function public.automation_dashboard(p_tenant uuid) returns jsonb
language plpgsql stable security definer set search_path = ''
as $$
begin
  if not app.has_perm(p_tenant,'catalog.read',null) and not app.has_perm(p_tenant,'catalog.write',null) then
    raise exception 'permission catalog.read required' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'rules',coalesce((select jsonb_agg(x.row_data order by x.created_at desc) from (
      select jsonb_build_object('id',r.id,'name',r.name,'event_type',r.event_type,'conditions',r.conditions,
        'action_type',r.action_type,'action_config',r.action_config,'enabled',r.enabled,'rule_version',r.rule_version,
        'created_at',r.created_at) as row_data,r.created_at
      from public.automation_rules r where r.tenant_id=p_tenant order by r.created_at desc limit 50
    ) x),'[]'::jsonb),
    'runs',coalesce((select jsonb_agg(x.row_data order by x.created_at desc) from (
      select jsonb_build_object('id',r.id,'rule_id',r.rule_id,'event_type',r.event_type,'outcome',r.outcome,
        'details',r.details,'created_at',r.created_at) as row_data,r.created_at
      from public.automation_runs r where r.tenant_id=p_tenant order by r.created_at desc limit 50
    ) x),'[]'::jsonb),
    'tasks',coalesce((select jsonb_agg(x.row_data order by x.due_at asc) from (
      select jsonb_build_object('id',t.id,'rule_id',t.rule_id,'related_type',t.related_type,'related_id',t.related_id,
        'customer_id',t.customer_id,'unit_id',t.unit_id,'title',t.title,'description',t.description,
        'due_at',t.due_at,'status',t.status,'created_at',t.created_at) as row_data,t.due_at
      from public.automation_tasks t where t.tenant_id=p_tenant and t.status='open'
      order by t.due_at asc limit 50
    ) x),'[]'::jsonb),
    'notifications',coalesce((select jsonb_agg(x.row_data order by x.created_at desc) from (
      select jsonb_build_object('id',n.id,'rule_id',n.rule_id,'title',n.title,'body',n.body,
        'severity',n.severity,'read_at',n.read_at,'created_at',n.created_at) as row_data,n.created_at
      from public.automation_notifications n where n.tenant_id=p_tenant
      order by n.created_at desc limit 50
    ) x),'[]'::jsonb)
  );
end $$;

create function app.process_automation_event(p_event public.outbox_events) returns void
language plpgsql security definer set search_path = ''
as $$
declare
  v_rule public.automation_rules;
  v_run uuid;
  v_unit uuid;
  v_customer uuid;
  v_match boolean;
  v_count int;
  v_due int;
  v_body text;
begin
  for v_rule in
    select * from public.automation_rules r
     where r.tenant_id=p_event.tenant_id and r.event_type=p_event.event_type and r.enabled
     order by r.created_at,r.id
  loop
    v_match := true;
    if v_rule.conditions ? 'from' and v_rule.conditions ->> 'from' is distinct from p_event.payload ->> 'from' then
      v_match := false;
    end if;
    if v_rule.conditions ? 'to' and v_rule.conditions ->> 'to' is distinct from p_event.payload ->> 'to' then
      v_match := false;
    end if;
    if v_rule.conditions ? 'unit_id' and v_rule.conditions ->> 'unit_id' is distinct from p_event.payload ->> 'unit_id' then
      v_match := false;
    end if;

    perform pg_catalog.pg_advisory_xact_lock(
      pg_catalog.hashtextextended(p_event.tenant_id::text || ':automation-rate', 0)
    );
    insert into public.automation_runs (tenant_id,rule_id,event_id,event_type,rule_version,outcome,details)
    values (p_event.tenant_id,v_rule.id,p_event.id,p_event.event_type,v_rule.rule_version,
      case when not v_match then 'skipped' else 'succeeded' end,
      jsonb_build_object('from',p_event.payload ->> 'from','to',p_event.payload ->> 'to'))
    on conflict (tenant_id,rule_id,event_id) do nothing
    returning id into v_run;
    if v_run is null then continue; end if;

    if not v_match then continue; end if;

    select count(*)::int into v_count from public.automation_runs r
     where r.tenant_id=p_event.tenant_id and r.outcome='succeeded'
       and r.created_at >= clock_timestamp() - interval '1 hour';
    if v_count > 200 then
      update public.automation_runs set outcome='rate_limited',
        details=jsonb_build_object('reason','tenant_hourly_limit')
       where tenant_id=p_event.tenant_id and id=v_run;
      continue;
    end if;

    if not exists (select 1 from public.tenants t where t.id=p_event.tenant_id and t.status='active') then
      update public.automation_runs set outcome='skipped',details=jsonb_build_object('reason','tenant_inactive')
       where tenant_id=p_event.tenant_id and id=v_run;
      continue;
    end if;

    if v_rule.action_type='notify_internal' then
      v_body := concat('Evento ',p_event.event_type,': ',
        coalesce(p_event.payload ->> 'from','(vazio)'),' → ',
        coalesce(p_event.payload ->> 'to','(vazio)'));
      insert into public.automation_notifications (tenant_id,rule_id,event_id,title,body,severity)
      values (p_event.tenant_id,v_rule.id,p_event.id,v_rule.action_config ->> 'title',v_body,
        coalesce(v_rule.action_config ->> 'severity','info'))
      on conflict (tenant_id,rule_id,event_id) do nothing;
    else
      v_unit := null;
      v_customer := null;
      if p_event.aggregate_type='work_orders' then
        select w.unit_id,w.customer_id into v_unit,v_customer from public.work_orders w
         where w.tenant_id=p_event.tenant_id and w.id=p_event.aggregate_id;
      elsif p_event.aggregate_type='quotes' then
        select q.unit_id,q.customer_id into v_unit,v_customer from public.quotes q
         where q.tenant_id=p_event.tenant_id and q.id=p_event.aggregate_id;
      elsif p_event.aggregate_type='bookings' then
        select b.unit_id,b.customer_id into v_unit,v_customer from public.bookings b
         where b.tenant_id=p_event.tenant_id and b.id=p_event.aggregate_id;
      elsif p_event.aggregate_type='service_requests' then
        select s.unit_id,s.customer_id into v_unit,v_customer from public.service_requests s
         where s.tenant_id=p_event.tenant_id and s.id=p_event.aggregate_id;
      elsif p_event.aggregate_type='customers' then
        v_customer := p_event.aggregate_id;
      end if;

      if v_unit is not null and not exists (select 1 from public.units u
        where u.tenant_id=p_event.tenant_id and u.id=v_unit and u.state='active') then
        update public.automation_runs set outcome='skipped',details=jsonb_build_object('reason','unit_inactive')
         where tenant_id=p_event.tenant_id and id=v_run;
        continue;
      end if;

      v_due := (v_rule.action_config ->> 'due_in_hours')::int;
      insert into public.automation_tasks
        (tenant_id,rule_id,event_id,related_type,related_id,unit_id,customer_id,title,description,due_at)
      values (p_event.tenant_id,v_rule.id,p_event.id,p_event.aggregate_type,p_event.aggregate_id,
        v_unit,v_customer,v_rule.action_config ->> 'title',
        nullif(v_rule.action_config ->> 'description',''),
        p_event.occurred_at + make_interval(hours => v_due))
      on conflict (tenant_id,rule_id,event_id) do nothing;
    end if;

    perform app.audit(p_event.tenant_id,'automation_executed','automation_rules',v_rule.id::text,null,
      jsonb_build_object('event_id',p_event.id,'event_type',p_event.event_type,'action_type',v_rule.action_type),
      'execução de automação');
  end loop;
end $$;

insert into app.event_handlers (event_type,consumer,handler) values
  ('work_orders.status_changed','automation_rules','process_automation_event'),
  ('quotes.status_changed','automation_rules','process_automation_event'),
  ('bookings.status_changed','automation_rules','process_automation_event'),
  ('service_requests.status_changed','automation_rules','process_automation_event'),
  ('customers.status_changed','automation_rules','process_automation_event')
on conflict (event_type,consumer) do nothing;

revoke all on function app.process_automation_event(public.outbox_events) from public, anon, authenticated, service_role;
revoke all on function public.save_automation_rule(uuid,uuid,text,text,jsonb,text,jsonb),
  public.set_automation_rule_enabled(uuid,uuid,boolean),
  public.set_automation_task_status(uuid,uuid,text),
  public.mark_automation_notification_read(uuid,uuid),
  public.automation_dashboard(uuid) from public, anon;
grant execute on function public.save_automation_rule(uuid,uuid,text,text,jsonb,text,jsonb),
  public.set_automation_rule_enabled(uuid,uuid,boolean),
  public.set_automation_task_status(uuid,uuid,text),
  public.mark_automation_notification_read(uuid,uuid),
  public.automation_dashboard(uuid) to authenticated;

comment on table public.automation_rules is 'Regras de automação por tenant, evento, condições limitadas e ação autorizada.';
comment on table public.automation_runs is 'Execução idempotente de uma regra para um evento do outbox.';
comment on table public.automation_tasks is 'Tarefas internas criadas por automações; não alteram o estado do domínio.';
comment on table public.automation_notifications is 'Notificações internas criadas por automações; sem envio externo.';
