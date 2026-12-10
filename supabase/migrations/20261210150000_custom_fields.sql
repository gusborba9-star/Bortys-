-- I-1: campos configuráveis e validados para itens do cliente e ordens de serviço.
-- Definições versionadas; os valores históricos mantêm a versão usada na validação.
-- A mudança é aditiva: customer_assets mantém attributes existentes; work_orders recebe attributes.
alter table public.customer_assets
  add column attributes_versions jsonb not null default '{}'::jsonb;
alter table public.customer_assets
  add constraint customer_assets_attributes_versions_check
  check (jsonb_typeof(attributes_versions) = 'object' and pg_column_size(attributes_versions) <= 4096);

alter table public.work_orders
  add column attributes jsonb not null default '{}'::jsonb,
  add column attributes_versions jsonb not null default '{}'::jsonb;
alter table public.work_orders
  add constraint work_orders_attributes_check
  check (jsonb_typeof(attributes) = 'object' and pg_column_size(attributes) <= 8192),
  add constraint work_orders_attributes_versions_check
  check (jsonb_typeof(attributes_versions) = 'object' and pg_column_size(attributes_versions) <= 4096);

create table public.field_definitions (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references public.tenants(id) on delete cascade,
  entity text not null check (entity in ('customer_asset', 'work_order')),
  kind text not null default '*',
  field_key text not null,
  label text not null,
  field_type text not null check (field_type in ('text', 'number', 'date', 'choice')),
  required boolean not null default false,
  options jsonb,
  version integer not null check (version > 0),
  active boolean not null default true,
  created_at timestamptz not null default now(),
  created_by uuid,
  constraint field_definitions_kind_check check (
    (kind = '*' or kind ~ '^[a-z][a-z0-9_]{1,39}$')
    and (entity <> 'work_order' or kind = '*')
  ),
  constraint field_definitions_key_check check (field_key ~ '^[a-z][a-z0-9_]{1,39}$'),
  constraint field_definitions_label_check check (length(btrim(label)) between 1 and 80),
  constraint field_definitions_options_check check (
    (field_type = 'choice' and options is not null and jsonb_typeof(options) = 'array')
    or (field_type <> 'choice' and options is null)
  ),
  constraint field_definitions_version_key unique (tenant_id, entity, field_key, version)
);
create unique index field_definitions_one_active_scope
  on public.field_definitions (tenant_id, entity, kind, field_key) where active;
create index field_definitions_lookup
  on public.field_definitions (tenant_id, entity, kind, active, field_key, version desc);

alter table public.field_definitions enable row level security;
revoke all on table public.field_definitions from public, anon, authenticated, service_role;

create trigger a0_account_gate before insert or update or delete on public.field_definitions
  for each row execute function app.gate_account_writes();
create trigger zz_audit after insert or update or delete on public.field_definitions
  for each row execute function app.audit_row('keys');

create or replace function public.field_definitions_list(
  p_tenant uuid,
  p_entity text,
  p_kind text default '*',
  p_unit uuid default null,
  p_legal_entity uuid default null
)
returns table (
  id uuid,
  kind text,
  field_key text,
  label text,
  field_type text,
  required boolean,
  options jsonb,
  version integer,
  active boolean,
  created_at timestamptz
)
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  if p_tenant is null or p_entity is null or p_entity not in ('customer_asset', 'work_order')
     or p_kind is null then
    raise exception 'invalid field definition scope' using errcode = '22023';
  end if;

  if p_entity = 'customer_asset' then
    if p_kind not in ('*', '__all__') and p_kind !~ '^[a-z][a-z0-9_]{1,39}$' then
      raise exception 'invalid asset kind' using errcode = '22023';
    end if;
    if p_kind = '__all__' then
      if not (app.has_perm(p_tenant, 'catalog.read', null) or app.has_perm(p_tenant, 'catalog.write', null)) then
        raise exception 'permission required to read custom fields' using errcode = '42501';
      end if;
    elsif not (app.has_perm(p_tenant, 'catalog.read', null) or app.has_perm(p_tenant, 'catalog.write', null))
       and not (p_legal_entity is not null and (
         app.has_perm_entity(p_tenant, 'customers.read', p_legal_entity)
         or app.has_perm_entity(p_tenant, 'customers.write', p_legal_entity))) then
      raise exception 'permission required to read custom fields' using errcode = '42501';
    end if;
  else
    if p_kind not in ('*', '__all__') then
      raise exception 'work order fields use the global scope' using errcode = '22023';
    end if;
    if p_kind = '__all__' then
      if not (app.has_perm(p_tenant, 'catalog.read', null) or app.has_perm(p_tenant, 'catalog.write', null)) then
        raise exception 'permission required to read custom fields' using errcode = '42501';
      end if;
    elsif not (app.has_perm(p_tenant, 'catalog.read', null) or app.has_perm(p_tenant, 'catalog.write', null))
       and not (p_unit is not null and (
         app.has_perm(p_tenant, 'workorders.read', p_unit)
         or app.has_perm(p_tenant, 'workorders.write', p_unit))) then
      raise exception 'permission required to read custom fields' using errcode = '42501';
    end if;
  end if;

  return query
  select d.id, d.kind, d.field_key, d.label, d.field_type, d.required,
         d.options, d.version, d.active, d.created_at
  from public.field_definitions d
  where d.tenant_id = p_tenant and d.entity = p_entity
    and (p_kind = '__all__' or d.kind = '*' or d.kind = p_kind)
  order by d.field_key, d.kind, d.version desc;
end
$$;

create or replace function public.save_field_definition(
  p_tenant uuid,
  p_entity text,
  p_kind text,
  p_field_key text,
  p_label text,
  p_field_type text,
  p_required boolean,
  p_options jsonb default null
)
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_label text := btrim(coalesce(p_label, ''));
  v_options jsonb;
  v_option_count integer;
  v_version integer;
  v_existing_type text;
  v_current public.field_definitions%rowtype;
  v_has_current boolean := false;
  v_active_count integer;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);

  if p_tenant is null or p_entity is null or p_entity not in ('customer_asset', 'work_order')
     or p_kind is null
     or (p_entity = 'work_order' and p_kind <> '*')
     or (p_entity = 'customer_asset' and p_kind <> '*' and p_kind !~ '^[a-z][a-z0-9_]{1,39}$')
     or p_field_key is null or p_field_key !~ '^[a-z][a-z0-9_]{1,39}$'
     or p_field_key = any(array['id','tenant_id','legal_entity_id','customer_id','unit_id','kind','label','status',
       'created_at','updated_at','attributes','attributes_versions'])
     or length(v_label) not between 1 and 80
     or p_field_type not in ('text','number','date','choice') then
    raise exception 'invalid custom field definition' using errcode = '22023';
  end if;

  if p_field_type = 'choice' then
    if p_options is null or jsonb_typeof(p_options) <> 'array'
       or jsonb_array_length(p_options) not between 1 and 50
       or exists (
         select 1 from jsonb_array_elements(p_options) e(value)
         where jsonb_typeof(e.value) <> 'string'
            or length(btrim(e.value #>> '{}')) not between 1 and 80
       ) then
      raise exception 'choice fields require 1 to 50 non-empty text options' using errcode = '22023';
    end if;
    select jsonb_agg(to_jsonb(btrim(value)) order by ordinality)
      into v_options
    from jsonb_array_elements_text(p_options) with ordinality as e(value, ordinality);
    select count(*) into v_option_count from jsonb_array_elements_text(v_options);
    if v_option_count <> (
      select count(distinct lower(value)) from jsonb_array_elements_text(v_options)
    ) then
      raise exception 'choice options must be unique' using errcode = '22023';
    end if;
  else
    if p_options is not null then
      raise exception 'options are only valid for choice fields' using errcode = '22023';
    end if;
    v_options := null;
  end if;

  select d.field_type into v_existing_type
  from public.field_definitions d
  where d.tenant_id = p_tenant and d.entity = p_entity and d.field_key = p_field_key
  order by d.version desc limit 1;
  if v_existing_type is not null and v_existing_type <> p_field_type then
    raise exception 'field type is immutable; create a new key' using errcode = '22023';
  end if;

  select * into v_current
  from public.field_definitions d
  where d.tenant_id = p_tenant and d.entity = p_entity and d.kind = p_kind
    and d.field_key = p_field_key and d.active
  limit 1;
  v_has_current := found;

  if v_has_current
     and v_current.label = v_label
     and v_current.field_type = p_field_type
     and v_current.required = coalesce(p_required, false)
     and v_current.options is not distinct from v_options then
    return v_current.version;
  end if;

  select count(*) into v_active_count
  from public.field_definitions d
  where d.tenant_id = p_tenant and d.entity = p_entity and d.kind = p_kind and d.active;
  if not v_has_current and v_active_count >= 30 then
    raise exception 'maximum of 30 active fields per scope' using errcode = '22023';
  end if;

  select coalesce(max(d.version), 0) + 1 into v_version
  from public.field_definitions d
  where d.tenant_id = p_tenant and d.entity = p_entity and d.field_key = p_field_key;

  update public.field_definitions
  set active = false
  where tenant_id = p_tenant and entity = p_entity and kind = p_kind
    and field_key = p_field_key and active;

  insert into public.field_definitions (
    tenant_id, entity, kind, field_key, label, field_type, required, options, version, active, created_by
  ) values (
    p_tenant, p_entity, p_kind, p_field_key, v_label, p_field_type,
    coalesce(p_required, false), v_options, v_version, true, app.uid()
  );

  return v_version;
end
$$;

create or replace function public.deactivate_field_definition(
  p_tenant uuid,
  p_entity text,
  p_kind text,
  p_field_key text
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_changed integer;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_entity is null or p_entity not in ('customer_asset', 'work_order')
     or p_kind is null
     or (p_entity = 'work_order' and p_kind <> '*')
     or (p_entity = 'customer_asset' and p_kind <> '*' and p_kind !~ '^[a-z][a-z0-9_]{1,39} or p_field_key !~ '^[a-z][a-z0-9_]{1,39}$' then
    raise exception 'invalid custom field scope' using errcode = '22023';
  end if;
  update public.field_definitions
  set active = false
  where tenant_id = p_tenant and entity = p_entity and kind = p_kind
    and field_key = p_field_key and active;
  get diagnostics v_changed = row_count;
  return v_changed > 0;
end
$$;

create or replace function app.validate_custom_fields()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_entity text := case when tg_table_name = 'customer_assets' then 'customer_asset' else 'work_order' end;
  v_kind text := case when tg_table_name = 'customer_assets' then to_jsonb(new) ->> 'kind' else '*' end;
  v_old_attributes jsonb := '{}'::jsonb;
  v_old_versions jsonb := '{}'::jsonb;
  v_versions jsonb := '{}'::jsonb;
  v_attributes_changed boolean := true;
  v_required_check boolean := false;
  v_status text;
  v_old_status text;
  v_key text;
  v_value jsonb;
  v_definition record;
  v_required record;
  v_date date;
begin
  if tg_op = 'UPDATE' then
    v_old_attributes := old.attributes;
    v_old_versions := old.attributes_versions;
    v_attributes_changed := new.attributes is distinct from old.attributes;
    v_old_status := to_jsonb(old) ->> 'status';
  end if;
  v_status := to_jsonb(new) ->> 'status';

  if jsonb_typeof(new.attributes) <> 'object' or pg_column_size(new.attributes) > 8192 then
    raise exception 'custom attributes must be an object up to 8 KB' using errcode = '22023';
  end if;

  for v_key, v_value in select e.key, e.value from jsonb_each(new.attributes) e loop
    if tg_op = 'UPDATE' and v_old_attributes ? v_key
       and (v_old_attributes -> v_key) = v_value then
      v_versions := v_versions || jsonb_build_object(v_key, coalesce(v_old_versions -> v_key, '0'::jsonb));
      continue;
    end if;

    select d.* into v_definition
    from public.field_definitions d
    where d.tenant_id = new.tenant_id and d.entity = v_entity
      and d.field_key = v_key and d.active and d.kind in ('*', v_kind)
    order by case when d.kind = v_kind then 0 else 1 end, d.version desc
    limit 1;

    if not found then
      raise exception 'unknown or inactive custom field: %', v_key using errcode = '22023';
    end if;

    case v_definition.field_type
      when 'text' then
        if jsonb_typeof(v_value) <> 'string' or length(v_value #>> '{}') > 500 then
          raise exception 'invalid text value for custom field: %', v_key using errcode = '22023';
        end if;
      when 'number' then
        if jsonb_typeof(v_value) <> 'number'
           or abs((v_value #>> '{}')::numeric) > 999999999999 then
          raise exception 'invalid number value for custom field: %', v_key using errcode = '22023';
        end if;
      when 'date' then
        if jsonb_typeof(v_value) <> 'string' or (v_value #>> '{}') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}
        begin
          v_date := (v_value #>> '{}')::date;
        exception when others then
          raise exception 'invalid date value for custom field: %', v_key using errcode = '22023';
        end;
      when 'choice' then
        if jsonb_typeof(v_value) <> 'string' or not exists (
          select 1 from jsonb_array_elements_text(v_definition.options) o(value)
          where o.value = v_value #>> '{}'
        ) then
          raise exception 'invalid choice value for custom field: %', v_key using errcode = '22023';
        end if;
      else
        raise exception 'unsupported custom field type: %', v_definition.field_type using errcode = '22023';
    end case;

    v_versions := v_versions || jsonb_build_object(v_key, v_definition.version);
  end loop;

  if tg_table_name = 'customer_assets' then
    v_required_check := tg_op = 'INSERT' or v_attributes_changed;
  else
    v_required_check := v_status in ('in_progress', 'done')
      and (tg_op = 'INSERT' or v_attributes_changed or v_status is distinct from v_old_status);
  end if;

  if v_required_check then
    for v_required in
      select distinct on (d.field_key) d.field_key, d.required
      from public.field_definitions d
      where d.tenant_id = new.tenant_id and d.entity = v_entity
        and d.active and d.kind in ('*', v_kind)
      order by d.field_key, case when d.kind = v_kind then 0 else 1 end, d.version desc
    loop
      if v_required.required and (
        not (new.attributes ? v_required.field_key)
        or (jsonb_typeof(new.attributes -> v_required.field_key) = 'string'
            and btrim(new.attributes ->> v_required.field_key) = '')
      ) then
        raise exception 'required custom field missing: %', v_required.field_key using errcode = '23514';
      end if;
    end loop;
  end if;

  new.attributes_versions := v_versions;
  return new;
end
$$;

create trigger z_custom_fields before insert or update on public.customer_assets
  for each row execute function app.validate_custom_fields();
create trigger z_custom_fields before insert or update on public.work_orders
  for each row execute function app.validate_custom_fields();

revoke all on function public.field_definitions_list(uuid, text, text, uuid, uuid) from public, anon, authenticated, service_role;
revoke all on function public.save_field_definition(uuid, text, text, text, text, text, boolean, jsonb) from public, anon, authenticated, service_role;
revoke all on function public.deactivate_field_definition(uuid, text, text, text) from public, anon, authenticated, service_role;
grant execute on function public.field_definitions_list(uuid, text, text, uuid, uuid) to authenticated;
grant execute on function public.save_field_definition(uuid, text, text, text, text, text, boolean, jsonb) to authenticated;
grant execute on function public.deactivate_field_definition(uuid, text, text, text) to authenticated;
revoke all on function app.validate_custom_fields() from public, anon, authenticated, service_role;

comment on table public.field_definitions is 'Definições versionadas de campos personalizados por empresa, entidade e tipo de item.';
comment on column public.customer_assets.attributes_versions is 'Versão da definição usada para validar cada valor de attributes; 0 identifica legado não validado.';
comment on column public.work_orders.attributes is 'Campos personalizados da ordem de serviço, validados contra field_definitions.';
comment on column public.work_orders.attributes_versions is 'Versão da definição usada para validar cada valor de attributes.';
 then
          raise exception 'invalid date value for custom field: %', v_key using errcode = '22023';
        end if;
        begin
          v_date := (v_value #>> '{}')::date;
        exception when others then
          raise exception 'invalid date value for custom field: %', v_key using errcode = '22023';
        end;
      when 'choice' then
        if jsonb_typeof(v_value) <> 'string' or not exists (
          select 1 from jsonb_array_elements_text(v_definition.options) o(value)
          where o.value = v_value #>> '{}'
        ) then
          raise exception 'invalid choice value for custom field: %', v_key using errcode = '22023';
        end if;
      else
        raise exception 'unsupported custom field type: %', v_definition.field_type using errcode = '22023';
    end case;

    v_versions := v_versions || jsonb_build_object(v_key, v_definition.version);
  end loop;

  if tg_table_name = 'customer_assets' then
    v_required_check := tg_op = 'INSERT' or v_attributes_changed;
  else
    v_required_check := v_status in ('in_progress', 'done')
      and (tg_op = 'INSERT' or v_attributes_changed or v_status is distinct from v_old_status);
  end if;

  if v_required_check then
    for v_required in
      select distinct on (d.field_key) d.field_key, d.required
      from public.field_definitions d
      where d.tenant_id = new.tenant_id and d.entity = v_entity
        and d.active and d.kind in ('*', v_kind)
      order by d.field_key, case when d.kind = v_kind then 0 else 1 end, d.version desc
    loop
      if v_required.required and (
        not (new.attributes ? v_required.field_key)
        or (jsonb_typeof(new.attributes -> v_required.field_key) = 'string'
            and btrim(new.attributes ->> v_required.field_key) = '')
      ) then
        raise exception 'required custom field missing: %', v_required.field_key using errcode = '23514';
      end if;
    end loop;
  end if;

  new.attributes_versions := v_versions;
  return new;
end
$$;

create trigger z_custom_fields before insert or update on public.customer_assets
  for each row execute function app.validate_custom_fields();
create trigger z_custom_fields before insert or update on public.work_orders
  for each row execute function app.validate_custom_fields();

revoke all on function public.field_definitions_list(uuid, text, text, uuid, uuid) from public, anon, authenticated, service_role;
revoke all on function public.save_field_definition(uuid, text, text, text, text, text, boolean, jsonb) from public, anon, authenticated, service_role;
revoke all on function public.deactivate_field_definition(uuid, text, text, text) from public, anon, authenticated, service_role;
grant execute on function public.field_definitions_list(uuid, text, text, uuid, uuid) to authenticated;
grant execute on function public.save_field_definition(uuid, text, text, text, text, text, boolean, jsonb) to authenticated;
grant execute on function public.deactivate_field_definition(uuid, text, text, text) to authenticated;
revoke all on function app.validate_custom_fields() from public, anon, authenticated, service_role;

comment on table public.field_definitions is 'Definições versionadas de campos personalizados por empresa, entidade e tipo de item.';
comment on column public.customer_assets.attributes_versions is 'Versão da definição usada para validar cada valor de attributes; 0 identifica legado não validado.';
comment on column public.work_orders.attributes is 'Campos personalizados da ordem de serviço, validados contra field_definitions.';
comment on column public.work_orders.attributes_versions is 'Versão da definição usada para validar cada valor de attributes.';
)
     or p_field_key is null or p_field_key !~ '^[a-z][a-z0-9_]{1,39}$' then
    raise exception 'invalid custom field scope' using errcode = '22023';
  end if;
  update public.field_definitions
  set active = false
  where tenant_id = p_tenant and entity = p_entity and kind = p_kind
    and field_key = p_field_key and active;
  get diagnostics v_changed = row_count;
  return v_changed > 0;
end
$$;

create or replace function app.validate_custom_fields()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_entity text := case when tg_table_name = 'customer_assets' then 'customer_asset' else 'work_order' end;
  v_kind text := case when tg_table_name = 'customer_assets' then to_jsonb(new) ->> 'kind' else '*' end;
  v_old_attributes jsonb := '{}'::jsonb;
  v_old_versions jsonb := '{}'::jsonb;
  v_versions jsonb := '{}'::jsonb;
  v_attributes_changed boolean := true;
  v_required_check boolean := false;
  v_status text;
  v_old_status text;
  v_key text;
  v_value jsonb;
  v_definition record;
  v_required record;
  v_date date;
begin
  if tg_op = 'UPDATE' then
    v_old_attributes := old.attributes;
    v_old_versions := old.attributes_versions;
    v_attributes_changed := new.attributes is distinct from old.attributes;
    v_old_status := to_jsonb(old) ->> 'status';
  end if;
  v_status := to_jsonb(new) ->> 'status';

  if jsonb_typeof(new.attributes) <> 'object' or pg_column_size(new.attributes) > 8192 then
    raise exception 'custom attributes must be an object up to 8 KB' using errcode = '22023';
  end if;

  for v_key, v_value in select e.key, e.value from jsonb_each(new.attributes) e loop
    if tg_op = 'UPDATE' and v_old_attributes ? v_key
       and (v_old_attributes -> v_key) = v_value then
      v_versions := v_versions || jsonb_build_object(v_key, coalesce(v_old_versions -> v_key, '0'::jsonb));
      continue;
    end if;

    select d.* into v_definition
    from public.field_definitions d
    where d.tenant_id = new.tenant_id and d.entity = v_entity
      and d.field_key = v_key and d.active and d.kind in ('*', v_kind)
    order by case when d.kind = v_kind then 0 else 1 end, d.version desc
    limit 1;

    if not found then
      raise exception 'unknown or inactive custom field: %', v_key using errcode = '22023';
    end if;

    case v_definition.field_type
      when 'text' then
        if jsonb_typeof(v_value) <> 'string' or length(v_value #>> '{}') > 500 then
          raise exception 'invalid text value for custom field: %', v_key using errcode = '22023';
        end if;
      when 'number' then
        if jsonb_typeof(v_value) <> 'number'
           or abs((v_value #>> '{}')::numeric) > 999999999999 then
          raise exception 'invalid number value for custom field: %', v_key using errcode = '22023';
        end if;
      when 'date' then
        if jsonb_typeof(v_value) <> 'string' or (v_value #>> '{}') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}
        begin
          v_date := (v_value #>> '{}')::date;
        exception when others then
          raise exception 'invalid date value for custom field: %', v_key using errcode = '22023';
        end;
      when 'choice' then
        if jsonb_typeof(v_value) <> 'string' or not exists (
          select 1 from jsonb_array_elements_text(v_definition.options) o(value)
          where o.value = v_value #>> '{}'
        ) then
          raise exception 'invalid choice value for custom field: %', v_key using errcode = '22023';
        end if;
      else
        raise exception 'unsupported custom field type: %', v_definition.field_type using errcode = '22023';
    end case;

    v_versions := v_versions || jsonb_build_object(v_key, v_definition.version);
  end loop;

  if tg_table_name = 'customer_assets' then
    v_required_check := tg_op = 'INSERT' or v_attributes_changed;
  else
    v_required_check := v_status in ('in_progress', 'done')
      and (tg_op = 'INSERT' or v_attributes_changed or v_status is distinct from v_old_status);
  end if;

  if v_required_check then
    for v_required in
      select distinct on (d.field_key) d.field_key, d.required
      from public.field_definitions d
      where d.tenant_id = new.tenant_id and d.entity = v_entity
        and d.active and d.kind in ('*', v_kind)
      order by d.field_key, case when d.kind = v_kind then 0 else 1 end, d.version desc
    loop
      if v_required.required and (
        not (new.attributes ? v_required.field_key)
        or (jsonb_typeof(new.attributes -> v_required.field_key) = 'string'
            and btrim(new.attributes ->> v_required.field_key) = '')
      ) then
        raise exception 'required custom field missing: %', v_required.field_key using errcode = '23514';
      end if;
    end loop;
  end if;

  new.attributes_versions := v_versions;
  return new;
end
$$;

create trigger z_custom_fields before insert or update on public.customer_assets
  for each row execute function app.validate_custom_fields();
create trigger z_custom_fields before insert or update on public.work_orders
  for each row execute function app.validate_custom_fields();

revoke all on function public.field_definitions_list(uuid, text, text, uuid, uuid) from public, anon, authenticated, service_role;
revoke all on function public.save_field_definition(uuid, text, text, text, text, text, boolean, jsonb) from public, anon, authenticated, service_role;
revoke all on function public.deactivate_field_definition(uuid, text, text, text) from public, anon, authenticated, service_role;
grant execute on function public.field_definitions_list(uuid, text, text, uuid, uuid) to authenticated;
grant execute on function public.save_field_definition(uuid, text, text, text, text, text, boolean, jsonb) to authenticated;
grant execute on function public.deactivate_field_definition(uuid, text, text, text) to authenticated;
revoke all on function app.validate_custom_fields() from public, anon, authenticated, service_role;

comment on table public.field_definitions is 'Definições versionadas de campos personalizados por empresa, entidade e tipo de item.';
comment on column public.customer_assets.attributes_versions is 'Versão da definição usada para validar cada valor de attributes; 0 identifica legado não validado.';
comment on column public.work_orders.attributes is 'Campos personalizados da ordem de serviço, validados contra field_definitions.';
comment on column public.work_orders.attributes_versions is 'Versão da definição usada para validar cada valor de attributes.';
 then
          raise exception 'invalid date value for custom field: %', v_key using errcode = '22023';
        end if;
        begin
          v_date := (v_value #>> '{}')::date;
        exception when others then
          raise exception 'invalid date value for custom field: %', v_key using errcode = '22023';
        end;
      when 'choice' then
        if jsonb_typeof(v_value) <> 'string' or not exists (
          select 1 from jsonb_array_elements_text(v_definition.options) o(value)
          where o.value = v_value #>> '{}'
        ) then
          raise exception 'invalid choice value for custom field: %', v_key using errcode = '22023';
        end if;
      else
        raise exception 'unsupported custom field type: %', v_definition.field_type using errcode = '22023';
    end case;

    v_versions := v_versions || jsonb_build_object(v_key, v_definition.version);
  end loop;

  if tg_table_name = 'customer_assets' then
    v_required_check := tg_op = 'INSERT' or v_attributes_changed;
  else
    v_required_check := v_status in ('in_progress', 'done')
      and (tg_op = 'INSERT' or v_attributes_changed or v_status is distinct from v_old_status);
  end if;

  if v_required_check then
    for v_required in
      select distinct on (d.field_key) d.field_key, d.required
      from public.field_definitions d
      where d.tenant_id = new.tenant_id and d.entity = v_entity
        and d.active and d.kind in ('*', v_kind)
      order by d.field_key, case when d.kind = v_kind then 0 else 1 end, d.version desc
    loop
      if v_required.required and (
        not (new.attributes ? v_required.field_key)
        or (jsonb_typeof(new.attributes -> v_required.field_key) = 'string'
            and btrim(new.attributes ->> v_required.field_key) = '')
      ) then
        raise exception 'required custom field missing: %', v_required.field_key using errcode = '23514';
      end if;
    end loop;
  end if;

  new.attributes_versions := v_versions;
  return new;
end
$$;

create trigger z_custom_fields before insert or update on public.customer_assets
  for each row execute function app.validate_custom_fields();
create trigger z_custom_fields before insert or update on public.work_orders
  for each row execute function app.validate_custom_fields();

revoke all on function public.field_definitions_list(uuid, text, text, uuid, uuid) from public, anon, authenticated, service_role;
revoke all on function public.save_field_definition(uuid, text, text, text, text, text, boolean, jsonb) from public, anon, authenticated, service_role;
revoke all on function public.deactivate_field_definition(uuid, text, text, text) from public, anon, authenticated, service_role;
grant execute on function public.field_definitions_list(uuid, text, text, uuid, uuid) to authenticated;
grant execute on function public.save_field_definition(uuid, text, text, text, text, text, boolean, jsonb) to authenticated;
grant execute on function public.deactivate_field_definition(uuid, text, text, text) to authenticated;
revoke all on function app.validate_custom_fields() from public, anon, authenticated, service_role;

comment on table public.field_definitions is 'Definições versionadas de campos personalizados por empresa, entidade e tipo de item.';
comment on column public.customer_assets.attributes_versions is 'Versão da definição usada para validar cada valor de attributes; 0 identifica legado não validado.';
comment on column public.work_orders.attributes is 'Campos personalizados da ordem de serviço, validados contra field_definitions.';
comment on column public.work_orders.attributes_versions is 'Versão da definição usada para validar cada valor de attributes.';
