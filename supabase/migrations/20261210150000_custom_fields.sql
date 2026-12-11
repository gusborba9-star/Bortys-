-- I-1 / F3: campos configuráveis para QUALQUER entidade registrada em app.extensible_entities.
-- Definições versionadas; os valores históricos mantêm a versão usada na validação. Habilitar uma nova entidade é
-- uma linha no registro + app.enable_extensible_entity(): nenhuma função de campos precisa ser reescrita.
-- O registro complementa o domínio: não cria chaves estrangeiras nem substitui tabelas com regras próprias.

create table app.extensible_entities (
  entity          text primary key check (entity ~ '^[a-z][a-z0-9_]{1,39}$'),
  table_name      text not null unique check (table_name ~ '^[a-z][a-z0-9_]{1,62}$'),
  label           text not null check (length(btrim(label)) between 1 and 80),
  registry_version integer not null default 1 check (registry_version > 0),
  -- coluna da própria tabela que escolhe o "tipo" do registro (null = escopo único '*')
  kind_column     text check (kind_column is null or kind_column ~ '^[a-z][a-z0-9_]{1,62}$'),
  kind_values     text[],
  -- quem lê definições fora do catálogo: pela empresa legal do cliente, pela unidade ou ninguém além do catálogo
  scope_mode      text not null check (scope_mode in ('none', 'legal_entity', 'unit')),
  scoped_perms    text[] not null default '{}',
  -- obrigatoriedade: ao gravar o valor, ou só quando o registro chega a certos status
  required_mode   text not null check (required_mode in ('on_write', 'on_status')),
  required_statuses text[] not null default '{}',
  -- eventos que a entidade já emite no outbox (contrato com as automações)
  events          text[] not null default '{}',
  check ((scope_mode = 'none') = (cardinality(scoped_perms) = 0)),
  check ((required_mode = 'on_status') = (cardinality(required_statuses) > 0))
);
alter table app.extensible_entities enable row level security;
revoke all on app.extensible_entities from public, anon, authenticated, service_role, bortys_worker;

insert into app.extensible_entities
  (entity, table_name, label, kind_column, kind_values, scope_mode, scoped_perms, required_mode, required_statuses, events)
values
  ('customer_asset', 'customer_assets', 'Itens de clientes', 'kind', '{animal,equipment,vehicle,other}', 'legal_entity',
   '{customers.read,customers.write}', 'on_write', '{}', '{}'),
  ('work_order', 'work_orders', 'Ordens de serviço', null, null, 'unit',
   '{workorders.read,workorders.write}', 'on_status', '{in_progress,done}', '{work_orders.status_changed}'),
  ('catalog_item', 'catalog_items', 'Itens do catálogo', 'kind', '{product,service}', 'none',
   '{}', 'on_write', '{}', '{}');

create function app.extensible_entity(p_entity text) returns app.extensible_entities
language plpgsql stable security definer set search_path = '' as
$$
declare r app.extensible_entities;
begin
  select * into r from app.extensible_entities e where e.entity = p_entity;
  if not found then
    raise exception 'unknown extensible entity' using errcode = '22023';
  end if;
  return r;
end $$;
revoke all on function app.extensible_entity(text) from public, anon, authenticated, service_role;

-- valida o escopo (tipo) de uma definição contra o registro; '__all__' só vale para leitura
create function app.extensible_check_kind(p_entity text, p_kind text, p_allow_all boolean) returns void
language plpgsql stable security definer set search_path = '' as
$$
declare r app.extensible_entities;
begin
  r := app.extensible_entity(p_entity);
  if p_kind is null then
    raise exception 'invalid custom field scope' using errcode = '22023';
  end if;
  if p_kind = '*' or (p_allow_all and p_kind = '__all__') then return; end if;
  if r.kind_column is null
     or p_kind !~ '^[a-z][a-z0-9_]{1,39}$'
     or (r.kind_values is not null and not p_kind = any (r.kind_values)) then
    raise exception 'invalid custom field scope for %', p_entity using errcode = '22023';
  end if;
end $$;
revoke all on function app.extensible_check_kind(text, text, boolean) from public, anon, authenticated, service_role;

create table public.field_definitions (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references public.tenants(id) on delete cascade,
  entity text not null check (entity ~ '^[a-z][a-z0-9_]{1,39}$'),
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
  constraint field_definitions_kind_check check (kind = '*' or kind ~ '^[a-z][a-z0-9_]{1,39}$'),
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

-- configuração da empresa, como o catálogo: sem a fila de conta/unidade (só o dado operacional que a usa a segue)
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
declare
  v_entity_def app.extensible_entities;
begin
  v_entity_def := app.extensible_entity(p_entity);
  perform app.extensible_check_kind(p_entity, p_kind, true);
  if p_tenant is null then
    raise exception 'invalid field definition scope' using errcode = '22023';
  end if;

  if not (app.has_perm(p_tenant, 'catalog.read', null) or app.has_perm(p_tenant, 'catalog.write', null)) then
    if p_kind = '__all__' then
      raise exception 'permission required to read custom fields' using errcode = '42501';
    end if;
    if v_entity_def.scope_mode = 'legal_entity' then
      if p_legal_entity is null or not exists (
        select 1 from unnest(v_entity_def.scoped_perms) perm
        where app.has_perm_entity(p_tenant, perm, p_legal_entity)) then
        raise exception 'permission required to read custom fields' using errcode = '42501';
      end if;
    elsif v_entity_def.scope_mode = 'unit' then
      if p_unit is null or not exists (
        select 1 from unnest(v_entity_def.scoped_perms) perm
        where app.has_perm(p_tenant, perm, p_unit)) then
        raise exception 'permission required to read custom fields' using errcode = '42501';
      end if;
    else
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
  p_options := case when pg_catalog.jsonb_typeof(p_options) = 'null' then null else p_options end;
  perform app.require_write(p_tenant, 'catalog.write', null);
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(p_tenant::text || ':' || p_entity || ':' || p_field_key, 0)
  );

  perform app.extensible_check_kind(p_entity, p_kind, false);
  if p_tenant is null
     or p_field_key is null or p_field_key !~ '^[a-z][a-z0-9_]{1,39}$'
     or p_field_key = any(array['id','tenant_id','legal_entity_id','customer_id','unit_id','kind','label','status',
       'created_at','updated_at','attributes','attributes_versions'])
     or length(v_label) not between 1 and 80
     or p_field_type is null or p_field_type not in ('text','number','date','choice') then
    raise exception 'invalid custom field definition' using errcode = '22023';
  end if;

  if p_field_type = 'choice' then
    if p_options is null or jsonb_typeof(p_options) <> 'array' then
      raise exception 'choice fields require an array of options' using errcode = '22023';
    end if;
    if jsonb_array_length(p_options) not between 1 and 50 then
      raise exception 'choice fields require 1 to 50 options' using errcode = '22023';
    end if;
    if exists (
         select 1 from jsonb_array_elements(p_options) e(value)
         where jsonb_typeof(e.value) <> 'string'
            or length(btrim(e.value #>> '{}')) not between 1 and 80
       ) then
      raise exception 'choice fields require non-empty text options up to 80 characters' using errcode = '22023';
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
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(p_tenant::text || ':' || p_entity || ':' || p_field_key, 0)
  );
  perform app.extensible_check_kind(p_entity, p_kind, false);
  if p_tenant is null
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
  v_def app.extensible_entities;
  v_entity text;
  v_kind text;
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
  select * into v_def from app.extensible_entities e where e.table_name = tg_table_name;
  if not found or tg_table_schema <> 'public' then
    raise exception 'table is not a registered extensible entity' using errcode = '22023';
  end if;
  v_entity := v_def.entity;
  v_kind := case when v_def.kind_column is null then '*' else to_jsonb(new) ->> v_def.kind_column end;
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
        if jsonb_typeof(v_value) <> 'string'
           or (v_value #>> '{}') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' then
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

  if v_def.required_mode = 'on_write' then
    v_required_check := tg_op = 'INSERT' or v_attributes_changed;
  else
    v_required_check := v_status = any (v_def.required_statuses)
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

-- Habilita a entidade registrada: colunas, limites e gatilho de validação. Idempotente e aditiva.
create function app.enable_extensible_entity(p_entity text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  r app.extensible_entities;
  t text;
  v_rel regclass;
begin
  r := app.extensible_entity(p_entity);
  t := r.table_name;
  v_rel := pg_catalog.to_regclass(pg_catalog.format('public.%I', t));
  if v_rel is null
     or not exists (select 1 from pg_attribute a where a.attrelid = v_rel and a.attname = 'tenant_id' and not a.attisdropped)
     or (r.kind_column is not null and not exists (select 1 from pg_attribute a where a.attrelid = v_rel and a.attname = r.kind_column and not a.attisdropped)) then
    raise exception 'entity table must exist in public with tenant_id and its kind column' using errcode = '22023';
  end if;
  execute pg_catalog.format('alter table public.%I add column if not exists attributes jsonb not null default %L::jsonb', t, '{}');
  execute pg_catalog.format('alter table public.%I add column if not exists attributes_versions jsonb not null default %L::jsonb', t, '{}');
  if not exists (select 1 from pg_constraint c where c.conrelid = v_rel and c.conname = t || '_attributes_check') then
    execute pg_catalog.format('alter table public.%I add constraint %I check (jsonb_typeof(attributes) = %L and pg_column_size(attributes) <= 8192)',
      t, t || '_attributes_check', 'object');
  end if;
  if not exists (select 1 from pg_constraint c where c.conrelid = v_rel and c.conname = t || '_attributes_versions_check') then
    execute pg_catalog.format('alter table public.%I add constraint %I check (jsonb_typeof(attributes_versions) = %L and pg_column_size(attributes_versions) <= 4096)',
      t, t || '_attributes_versions_check', 'object');
  end if;
  if not exists (select 1 from pg_trigger g where g.tgrelid = v_rel and g.tgname = 'z_custom_fields') then
    execute pg_catalog.format('create trigger z_custom_fields before insert or update on public.%I
                    for each row execute function app.validate_custom_fields()', t);
  end if;
end $$;
revoke all on function app.enable_extensible_entity(text) from public, anon, authenticated, service_role;

do $$
declare e text;
begin
  for e in select entity from app.extensible_entities order by entity loop
    perform app.enable_extensible_entity(e);
  end loop;
end $$;

-- Lista as entidades que aceitam campos configuráveis (telas e formulários consomem este contrato).
create function public.extensible_entities_list(p_tenant uuid)
returns table (entity text, label text, registry_version integer, kind_column text, kind_values text[],
               scope_mode text, required_mode text, events text[])
language plpgsql stable security definer set search_path = '' as
$$
begin
  if p_tenant is null or not (app.has_perm(p_tenant, 'catalog.read', null) or app.has_perm(p_tenant, 'catalog.write', null)) then
    raise exception 'permission required to read custom fields' using errcode = '42501';
  end if;
  return query
  select e.entity, e.label, e.registry_version, e.kind_column, e.kind_values, e.scope_mode, e.required_mode, e.events
  from app.extensible_entities e order by e.label;
end $$;
revoke all on function public.extensible_entities_list(uuid) from public, anon, authenticated, service_role;
grant execute on function public.extensible_entities_list(uuid) to authenticated;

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
comment on table app.extensible_entities is 'Registro declarativo das entidades que aceitam campos configuráveis; habilitar uma entidade nova é uma linha aqui + app.enable_extensible_entity.';
comment on column public.work_orders.attributes_versions is 'Versão da definição usada para validar cada valor de attributes.';
