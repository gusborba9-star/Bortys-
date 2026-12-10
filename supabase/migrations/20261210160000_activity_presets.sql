-- Etapa 3 / I-2: presets de atividade versionados, aditivos e idempotentes.
-- O preset é um ponto de partida, nunca um fork nem uma configuração imposta.
-- Preços começam em zero; quantidades de receitas e mínimos de estoque não são inventados.
-- Novas versões só acrescentam itens ausentes. Definições, catálogo e escolhas já existentes não são sobrescritos.

create table app.activity_presets (
  preset_key   text not null check (preset_key ~ '^[a-z][a-z0-9_]{1,39}$'),
  version      int not null check (version > 0),
  title        text not null check (length(btrim(title)) between 2 and 80),
  description  text not null check (length(btrim(description)) between 10 and 500),
  sort_order   int not null default 100,
  payload      jsonb not null check (
    jsonb_typeof(payload) = 'object'
    and jsonb_typeof(payload -> 'fields') = 'array'
    and jsonb_typeof(payload -> 'catalog') = 'array'
  ),
  published    boolean not null default false,
  created_at   timestamptz not null default now(),
  primary key (preset_key, version)
);
alter table app.activity_presets enable row level security;
revoke all on app.activity_presets from public, anon, authenticated, service_role, bortys_worker;

create table public.applied_activity_presets (
  tenant_id       uuid not null references public.tenants (id),
  preset_key      text not null check (preset_key ~ '^[a-z][a-z0-9_]{1,39}$'),
  applied_version int not null default 0 check (applied_version >= 0),
  applied_at      timestamptz,
  applied_by      uuid,
  primary key (tenant_id, preset_key),
  check ((applied_version = 0) = (applied_at is null))
);

-- O mapa liga cada item do preset ao registro real criado ou encontrado na empresa.
-- Ele é a âncora da idempotência entre versões e impede reativar ou sobrescrever itens editados.
create table public.activity_preset_items (
  tenant_id        uuid not null,
  preset_key       text not null,
  item_key         text not null check (item_key ~ '^[a-z][a-z0-9_]{1,63}
alter table public.applied_activity_presets enable row level security;
alter table public.activity_preset_items enable row level security;
alter table public.activity_preset_recipes enable row level security;
revoke all on public.applied_activity_presets, public.activity_preset_items, public.activity_preset_recipes from public, anon, authenticated, service_role;

do $$
declare t text;
begin
  foreach t in array array['applied_activity_presets', 'activity_preset_items', 'activity_preset_recipes'] loop
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
    execute format('create trigger no_truncate before truncate on public.%I
                    for each statement execute function app.forbid_change()', t);
  end loop;
end $$;

-- Quatro modelos representativos. Os mesmos contratos e telas servem a todos.
-- Não há preço presumido, dado clínico, estoque inicial ou receita de consumo presumida.
insert into app.activity_presets (preset_key, version, title, description, sort_order, payload, published)
values
('clinic', 1, 'Clínica', 'Estrutura inicial para clínicas e serviços profissionais, com campos operacionais e serviços de referência.', 10,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','equipment','field_key','equipment_type','label','Tipo de equipamento','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','equipment','field_key','serial_number','label','Número de série','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','equipment','field_key','last_maintenance','label','Última manutenção','field_type','date','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','procedure_type','label','Tipo de atendimento','field_type','choice','required',false,'options',jsonb_build_array('Consulta','Retorno','Procedimento')),
     jsonb_build_object('entity','work_order','kind','*','field_key','room','label','Sala','field_type','text','required',false,'options',null)
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','consultation','kind','service','name','Consulta','price_cents',0,'duration_min',30),
     jsonb_build_object('key','return_visit','kind','service','name','Retorno','price_cents',0,'duration_min',20),
     jsonb_build_object('key','procedure','kind','service','name','Procedimento','price_cents',0,'duration_min',45)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true),
('pet_shop', 1, 'Pet shop', 'Campos para animais e ordens de atendimento, com serviços iniciais de banho e cuidados.', 20,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','breed','label','Raça','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','birth_date','label','Data de nascimento','field_type','date','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','size','label','Porte','field_type','choice','required',false,'options',jsonb_build_array('Pequeno','Médio','Grande')),
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','temperament','label','Temperamento','field_type','choice','required',false,'options',jsonb_build_array('Calmo','Ativo','Sensível')),
     jsonb_build_object('entity','work_order','kind','*','field_key','weight_kg','label','Peso (kg)','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','grooming_notes','label','Orientações do atendimento','field_type','text','required',false,'options',null)
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','bath','kind','service','name','Banho','price_cents',0,'duration_min',60),
     jsonb_build_object('key','grooming','kind','service','name','Tosa','price_cents',0,'duration_min',60),
     jsonb_build_object('key','bath_grooming','kind','service','name','Banho e tosa','price_cents',0,'duration_min',90)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true),
('workshop', 1, 'Oficina', 'Cadastro de veículos e dados de execução, com serviços iniciais de diagnóstico e manutenção.', 30,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','plate','label','Placa','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','brand','label','Marca','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','model','label','Modelo','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','model_year','label','Ano do modelo','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','mileage','label','Quilometragem','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','service_type','label','Tipo de serviço','field_type','choice','required',false,'options',jsonb_build_array('Diagnóstico','Manutenção','Reparo')),
     jsonb_build_object('entity','work_order','kind','*','field_key','technical_notes','label','Observações técnicas','field_type','text','required',false,'options',null)
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','diagnostics','kind','service','name','Diagnóstico','price_cents',0,'duration_min',45),
     jsonb_build_object('key','preventive_maintenance','kind','service','name','Manutenção preventiva','price_cents',0,'duration_min',90),
     jsonb_build_object('key','repair','kind','service','name','Reparo','price_cents',0,'duration_min',120)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true),
('laundry', 1, 'Lavanderia', 'Campos para peças e lotes de atendimento, com serviços iniciais de lavagem e acabamento.', 40,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','other','field_key','fabric','label','Tecido','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','other','field_key','color','label','Cor','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','other','field_key','care_instructions','label','Instruções de cuidado','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','weight_kg','label','Peso (kg)','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','stain_notes','label','Manchas e tratamento','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','service_type','label','Tipo de serviço','field_type','choice','required',false,'options',jsonb_build_array('Lavagem','Passadoria','Lavagem especial'))
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','wash','kind','service','name','Lavagem','price_cents',0,'duration_min',60),
     jsonb_build_object('key','ironing','kind','service','name','Passadoria','price_cents',0,'duration_min',45),
     jsonb_build_object('key','special_wash','kind','service','name','Lavagem especial','price_cents',0,'duration_min',90)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true);

create function public.activity_presets_list(p_tenant uuid)
returns table (
  preset_key text, version int, title text, description text,
  applied_version int, fields_count int, services_count int, has_update boolean
)
language plpgsql stable security definer set search_path = ''
as $$
begin
  if not app.has_perm(p_tenant, 'catalog.read', null) and not app.has_perm(p_tenant, 'catalog.write', null) then
    raise exception 'permission catalog.read required' using errcode = '42501';
  end if;
  return query
  select p.preset_key, p.version, p.title, p.description,
         coalesce(a.applied_version, 0),
         jsonb_array_length(p.payload -> 'fields'),
         (select count(*)::int from jsonb_array_elements(p.payload -> 'catalog') c(value) where c.value ->> 'kind' = 'service'),
         coalesce(a.applied_version, 0) < p.version
  from app.activity_presets p
  left join public.applied_activity_presets a on a.tenant_id = p_tenant and a.preset_key = p.preset_key
  where p.published
    and p.version = (select max(x.version) from app.activity_presets x where x.preset_key = p.preset_key and x.published)
  order by p.sort_order, p.preset_key;
end $$;

create function public.apply_activity_preset(p_tenant uuid, p_preset_key text)
returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_preset app.activity_presets;
  v_item jsonb;
  v_field jsonb;
  v_recipe jsonb;
  v_item_id uuid;
  v_service_id uuid;
  v_material_id uuid;
  v_recipe_id uuid;
  v_recipe_created boolean;
  v_created boolean;
  v_fields_added int := 0;
  v_fields_preserved int := 0;
  v_items_added int := 0;
  v_items_preserved int := 0;
  v_recipes_added int := 0;
  v_applied_before int := 0;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_preset_key is null or p_preset_key !~ '^[a-z][a-z0-9_]{1,39}$' then
    raise exception 'invalid activity preset' using errcode = '22023';
  end if;
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(p_tenant::text || ':activity-preset:' || p_preset_key, 0)
  );
  select * into v_preset from app.activity_presets p
   where p.preset_key = p_preset_key and p.published
   order by p.version desc limit 1;
  if not found then raise exception 'unknown activity preset' using errcode = '22023'; end if;

  select coalesce(a.applied_version, 0) into v_applied_before
    from public.applied_activity_presets a
   where a.tenant_id = p_tenant and a.preset_key = p_preset_key;
  v_applied_before := coalesce(v_applied_before, 0);

  insert into public.applied_activity_presets (tenant_id, preset_key, applied_version, applied_at, applied_by)
  values (p_tenant, p_preset_key, 0, null, null)
  on conflict (tenant_id, preset_key) do nothing;

  for v_field in select value from jsonb_array_elements(v_preset.payload -> 'fields') loop
    if exists (
      select 1 from public.field_definitions d
       where d.tenant_id = p_tenant and d.entity = (v_field ->> 'entity')
         and d.field_key = (v_field ->> 'field_key')
    ) then
      v_fields_preserved := v_fields_preserved + 1;
    else
      perform public.save_field_definition(
        p_tenant,
        v_field ->> 'entity',
        v_field ->> 'kind',
        v_field ->> 'field_key',
        v_field ->> 'label',
        v_field ->> 'field_type',
        coalesce((v_field ->> 'required')::boolean, false),
        nullif(v_field -> 'options', 'null'::jsonb)
      );
      v_fields_added := v_fields_added + 1;
    end if;
  end loop;

  for v_item in select value from jsonb_array_elements(v_preset.payload -> 'catalog') loop
    select m.entity_id, m.created_by_preset into v_item_id, v_created
      from public.activity_preset_items m
     where m.tenant_id = p_tenant and m.preset_key = p_preset_key and m.item_key = (v_item ->> 'key');
    if found then
      v_items_preserved := v_items_preserved + 1;
      continue;
    end if;

    select c.id into v_item_id
      from public.catalog_items c
     where c.tenant_id = p_tenant
       and c.kind = (v_item ->> 'kind')
       and lower(btrim(c.name)) = lower(btrim(v_item ->> 'name'))
     order by c.id
     limit 1;
    v_created := false;
    if not found then
      insert into public.catalog_items (tenant_id, kind, name, price_cents, duration_min)
      values (
        p_tenant,
        v_item ->> 'kind',
        v_item ->> 'name',
        coalesce((v_item ->> 'price_cents')::bigint, 0),
        nullif(v_item ->> 'duration_min', '')::int
      ) returning id into v_item_id;
      v_created := true;
      v_items_added := v_items_added + 1;
    else
      v_items_preserved := v_items_preserved + 1;
    end if;
    insert into public.activity_preset_items
      (tenant_id, preset_key, item_key, entity_id, created_by_preset, introduced_version)
    values (p_tenant, p_preset_key, v_item ->> 'key', v_item_id, v_created, v_preset.version);
  end loop;

  -- Receitas só entram quando ambos os itens foram criados pelo preset.
  -- Quantidades só são publicadas quando revisadas; nenhuma receita presumida é incluída na v1.
  for v_recipe in select value from jsonb_array_elements(coalesce(v_preset.payload -> 'recipes', '[]'::jsonb)) loop
    if exists (select 1 from public.activity_preset_recipes r
      where r.tenant_id = p_tenant and r.preset_key = p_preset_key and r.recipe_key = (v_recipe ->> 'key')) then
      continue;
    end if;

    select m.entity_id into v_item_id
      from public.activity_preset_items m
     where m.tenant_id = p_tenant and m.preset_key = p_preset_key
       and m.item_key = (v_recipe ->> 'service_key') and m.created_by_preset;
    if not found then continue; end if;
    v_service_id := v_item_id;

    select m.entity_id into v_item_id
      from public.activity_preset_items m
     where m.tenant_id = p_tenant and m.preset_key = p_preset_key
       and m.item_key = (v_recipe ->> 'material_key') and m.created_by_preset;
    if not found then continue; end if;
    v_material_id := v_item_id;

    if v_recipe ->> 'qty' is null or (v_recipe ->> 'qty') !~ '^[0-9]{1,9}(\\.[0-9]{1,3})?$'
       or (v_recipe ->> 'qty')::numeric <= 0 then
      raise exception 'invalid recipe quantity in activity preset' using errcode = '22023';
    end if;

    insert into public.service_recipes (tenant_id, service_item_id, material_item_id, qty, updated_by)
    values (p_tenant, v_service_id, v_material_id, (v_recipe ->> 'qty')::numeric, app.uid())
    on conflict (tenant_id, service_item_id, material_item_id) do nothing
    returning id into v_recipe_id;
    v_recipe_created := found;
    if not v_recipe_created then
      select r.id into v_recipe_id from public.service_recipes r
       where r.tenant_id = p_tenant and r.service_item_id = v_service_id and r.material_item_id = v_material_id;
    else
      v_recipes_added := v_recipes_added + 1;
    end if;

    insert into public.activity_preset_recipes
      (tenant_id, preset_key, recipe_key, service_item_id, material_item_id, created_by_preset, introduced_version)
    values (p_tenant, p_preset_key, v_recipe ->> 'key', v_service_id, v_material_id, v_recipe_created, v_preset.version);
  end loop;

  update public.applied_activity_presets
     set applied_version = v_preset.version, applied_at = clock_timestamp(), applied_by = app.uid()
   where tenant_id = p_tenant and preset_key = p_preset_key;

  perform app.audit(p_tenant, 'activity_preset_applied', 'applied_activity_presets', p_preset_key,
    jsonb_build_object('version', v_applied_before),
    jsonb_build_object('version', v_preset.version, 'fields_added', v_fields_added,
      'fields_preserved', v_fields_preserved, 'items_added', v_items_added,
      'items_preserved', v_items_preserved, 'recipes_added', v_recipes_added),
    'aplicação aditiva de preset de atividade');

  return jsonb_build_object(
    'preset_key', p_preset_key, 'version', v_preset.version,
    'fields_added', v_fields_added, 'fields_preserved', v_fields_preserved,
    'items_added', v_items_added, 'items_preserved', v_items_preserved,
    'recipes_added', v_recipes_added,
    'already_current', v_applied_before >= v_preset.version
  );
end $$;

revoke all on function public.activity_presets_list(uuid), public.apply_activity_preset(uuid, text) from public, anon;
grant execute on function public.activity_presets_list(uuid), public.apply_activity_preset(uuid, text) to authenticated;

comment on table public.applied_activity_presets is 'Versão do preset de atividade aplicada por empresa; atualização aditiva e idempotente.';
comment on table public.activity_preset_items is 'Mapa idempotente entre itens de um preset e os registros reais da empresa.';
),
  entity_id        uuid not null,
  created_by_preset boolean not null,
  introduced_version int not null check (introduced_version > 0),
  created_at       timestamptz not null default now(),
  primary key (tenant_id, preset_key, item_key),
  foreign key (tenant_id, preset_key) references public.applied_activity_presets (tenant_id, preset_key),
  foreign key (tenant_id, entity_id) references public.catalog_items (tenant_id, id)
);

create table public.activity_preset_recipes (
  tenant_id          uuid not null,
  preset_key         text not null,
  recipe_key         text not null check (recipe_key ~ '^[a-z][a-z0-9_]{1,63}
alter table public.applied_activity_presets enable row level security;
alter table public.activity_preset_items enable row level security;
revoke all on public.applied_activity_presets, public.activity_preset_items from public, anon, authenticated, service_role;

do $$
declare t text;
begin
  foreach t in array array['applied_activity_presets', 'activity_preset_items'] loop
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
    execute format('create trigger no_truncate before truncate on public.%I
                    for each statement execute function app.forbid_change()', t);
  end loop;
end $$;

-- Quatro modelos representativos. Os mesmos contratos e telas servem a todos.
-- Não há preço presumido, dado clínico, estoque inicial ou receita de consumo presumida.
insert into app.activity_presets (preset_key, version, title, description, sort_order, payload, published)
values
('clinic', 1, 'Clínica', 'Estrutura inicial para clínicas e serviços profissionais, com campos operacionais e serviços de referência.', 10,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','equipment','field_key','equipment_type','label','Tipo de equipamento','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','equipment','field_key','serial_number','label','Número de série','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','equipment','field_key','last_maintenance','label','Última manutenção','field_type','date','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','procedure_type','label','Tipo de atendimento','field_type','choice','required',false,'options',jsonb_build_array('Consulta','Retorno','Procedimento')),
     jsonb_build_object('entity','work_order','kind','*','field_key','room','label','Sala','field_type','text','required',false,'options',null)
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','consultation','kind','service','name','Consulta','price_cents',0,'duration_min',30),
     jsonb_build_object('key','return_visit','kind','service','name','Retorno','price_cents',0,'duration_min',20),
     jsonb_build_object('key','procedure','kind','service','name','Procedimento','price_cents',0,'duration_min',45)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true),
('pet_shop', 1, 'Pet shop', 'Campos para animais e ordens de atendimento, com serviços iniciais de banho e cuidados.', 20,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','breed','label','Raça','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','birth_date','label','Data de nascimento','field_type','date','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','size','label','Porte','field_type','choice','required',false,'options',jsonb_build_array('Pequeno','Médio','Grande')),
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','temperament','label','Temperamento','field_type','choice','required',false,'options',jsonb_build_array('Calmo','Ativo','Sensível')),
     jsonb_build_object('entity','work_order','kind','*','field_key','weight_kg','label','Peso (kg)','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','grooming_notes','label','Orientações do atendimento','field_type','text','required',false,'options',null)
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','bath','kind','service','name','Banho','price_cents',0,'duration_min',60),
     jsonb_build_object('key','grooming','kind','service','name','Tosa','price_cents',0,'duration_min',60),
     jsonb_build_object('key','bath_grooming','kind','service','name','Banho e tosa','price_cents',0,'duration_min',90)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true),
('workshop', 1, 'Oficina', 'Cadastro de veículos e dados de execução, com serviços iniciais de diagnóstico e manutenção.', 30,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','plate','label','Placa','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','brand','label','Marca','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','model','label','Modelo','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','model_year','label','Ano do modelo','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','mileage','label','Quilometragem','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','service_type','label','Tipo de serviço','field_type','choice','required',false,'options',jsonb_build_array('Diagnóstico','Manutenção','Reparo')),
     jsonb_build_object('entity','work_order','kind','*','field_key','technical_notes','label','Observações técnicas','field_type','text','required',false,'options',null)
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','diagnostics','kind','service','name','Diagnóstico','price_cents',0,'duration_min',45),
     jsonb_build_object('key','preventive_maintenance','kind','service','name','Manutenção preventiva','price_cents',0,'duration_min',90),
     jsonb_build_object('key','repair','kind','service','name','Reparo','price_cents',0,'duration_min',120)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true),
('laundry', 1, 'Lavanderia', 'Campos para peças e lotes de atendimento, com serviços iniciais de lavagem e acabamento.', 40,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','other','field_key','fabric','label','Tecido','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','other','field_key','color','label','Cor','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','other','field_key','care_instructions','label','Instruções de cuidado','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','weight_kg','label','Peso (kg)','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','stain_notes','label','Manchas e tratamento','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','service_type','label','Tipo de serviço','field_type','choice','required',false,'options',jsonb_build_array('Lavagem','Passadoria','Lavagem especial'))
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','wash','kind','service','name','Lavagem','price_cents',0,'duration_min',60),
     jsonb_build_object('key','ironing','kind','service','name','Passadoria','price_cents',0,'duration_min',45),
     jsonb_build_object('key','special_wash','kind','service','name','Lavagem especial','price_cents',0,'duration_min',90)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true);

create function public.activity_presets_list(p_tenant uuid)
returns table (
  preset_key text, version int, title text, description text,
  applied_version int, fields_count int, services_count int, has_update boolean
)
language plpgsql stable security definer set search_path = ''
as $$
begin
  if not app.has_perm(p_tenant, 'catalog.read', null) and not app.has_perm(p_tenant, 'catalog.write', null) then
    raise exception 'permission catalog.read required' using errcode = '42501';
  end if;
  return query
  select p.preset_key, p.version, p.title, p.description,
         coalesce(a.applied_version, 0),
         jsonb_array_length(p.payload -> 'fields'),
         (select count(*)::int from jsonb_array_elements(p.payload -> 'catalog') c(value) where c.value ->> 'kind' = 'service'),
         coalesce(a.applied_version, 0) < p.version
  from app.activity_presets p
  left join public.applied_activity_presets a on a.tenant_id = p_tenant and a.preset_key = p.preset_key
  where p.published
    and p.version = (select max(x.version) from app.activity_presets x where x.preset_key = p.preset_key and x.published)
  order by p.sort_order, p.preset_key;
end $$;

create function public.apply_activity_preset(p_tenant uuid, p_preset_key text)
returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_preset app.activity_presets;
  v_item jsonb;
  v_field jsonb;
  v_recipe jsonb;
  v_item_id uuid;
  v_service_id uuid;
  v_material_id uuid;
  v_recipe_id uuid;
  v_recipe_created boolean;
  v_created boolean;
  v_fields_added int := 0;
  v_fields_preserved int := 0;
  v_items_added int := 0;
  v_items_preserved int := 0;
  v_recipes_added int := 0;
  v_applied_before int := 0;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_preset_key is null or p_preset_key !~ '^[a-z][a-z0-9_]{1,39}$' then
    raise exception 'invalid activity preset' using errcode = '22023';
  end if;
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(p_tenant::text || ':activity-preset:' || p_preset_key, 0)
  );
  select * into v_preset from app.activity_presets p
   where p.preset_key = p_preset_key and p.published
   order by p.version desc limit 1;
  if not found then raise exception 'unknown activity preset' using errcode = '22023'; end if;

  select coalesce(a.applied_version, 0) into v_applied_before
    from public.applied_activity_presets a
   where a.tenant_id = p_tenant and a.preset_key = p_preset_key;
  v_applied_before := coalesce(v_applied_before, 0);

  insert into public.applied_activity_presets (tenant_id, preset_key, applied_version, applied_at, applied_by)
  values (p_tenant, p_preset_key, 0, null, null)
  on conflict (tenant_id, preset_key) do nothing;

  for v_field in select value from jsonb_array_elements(v_preset.payload -> 'fields') loop
    if exists (
      select 1 from public.field_definitions d
       where d.tenant_id = p_tenant and d.entity = (v_field ->> 'entity')
         and d.field_key = (v_field ->> 'field_key')
    ) then
      v_fields_preserved := v_fields_preserved + 1;
    else
      perform public.save_field_definition(
        p_tenant,
        v_field ->> 'entity',
        v_field ->> 'kind',
        v_field ->> 'field_key',
        v_field ->> 'label',
        v_field ->> 'field_type',
        coalesce((v_field ->> 'required')::boolean, false),
        nullif(v_field -> 'options', 'null'::jsonb)
      );
      v_fields_added := v_fields_added + 1;
    end if;
  end loop;

  for v_item in select value from jsonb_array_elements(v_preset.payload -> 'catalog') loop
    select m.entity_id, m.created_by_preset into v_item_id, v_created
      from public.activity_preset_items m
     where m.tenant_id = p_tenant and m.preset_key = p_preset_key and m.item_key = (v_item ->> 'key');
    if found then
      v_items_preserved := v_items_preserved + 1;
      continue;
    end if;

    select c.id into v_item_id
      from public.catalog_items c
     where c.tenant_id = p_tenant
       and c.kind = (v_item ->> 'kind')
       and lower(btrim(c.name)) = lower(btrim(v_item ->> 'name'))
     order by c.id
     limit 1;
    v_created := false;
    if not found then
      insert into public.catalog_items (tenant_id, kind, name, price_cents, duration_min)
      values (
        p_tenant,
        v_item ->> 'kind',
        v_item ->> 'name',
        coalesce((v_item ->> 'price_cents')::bigint, 0),
        nullif(v_item ->> 'duration_min', '')::int
      ) returning id into v_item_id;
      v_created := true;
      v_items_added := v_items_added + 1;
    else
      v_items_preserved := v_items_preserved + 1;
    end if;
    insert into public.activity_preset_items
      (tenant_id, preset_key, item_key, entity_id, created_by_preset, introduced_version)
    values (p_tenant, p_preset_key, v_item ->> 'key', v_item_id, v_created, v_preset.version);
  end loop;

  -- Receitas só entram quando ambos os itens foram criados pelo preset.
  -- Quantidades só são publicadas quando revisadas; nenhuma receita presumida é incluída na v1.
  for v_recipe in select value from jsonb_array_elements(coalesce(v_preset.payload -> 'recipes', '[]'::jsonb)) loop
    if exists (select 1 from public.activity_preset_recipes r
      where r.tenant_id = p_tenant and r.preset_key = p_preset_key and r.recipe_key = (v_recipe ->> 'key')) then
      continue;
    end if;

    select m.entity_id into v_item_id
      from public.activity_preset_items m
     where m.tenant_id = p_tenant and m.preset_key = p_preset_key
       and m.item_key = (v_recipe ->> 'service_key') and m.created_by_preset;
    if not found then continue; end if;
    v_service_id := v_item_id;

    select m.entity_id into v_item_id
      from public.activity_preset_items m
     where m.tenant_id = p_tenant and m.preset_key = p_preset_key
       and m.item_key = (v_recipe ->> 'material_key') and m.created_by_preset;
    if not found then continue; end if;
    v_material_id := v_item_id;

    if v_recipe ->> 'qty' is null or (v_recipe ->> 'qty') !~ '^[0-9]{1,9}(\\.[0-9]{1,3})?$'
       or (v_recipe ->> 'qty')::numeric <= 0 then
      raise exception 'invalid recipe quantity in activity preset' using errcode = '22023';
    end if;

    insert into public.service_recipes (tenant_id, service_item_id, material_item_id, qty, updated_by)
    values (p_tenant, v_service_id, v_material_id, (v_recipe ->> 'qty')::numeric, app.uid())
    on conflict (tenant_id, service_item_id, material_item_id) do nothing
    returning id into v_recipe_id;
    v_recipe_created := found;
    if not v_recipe_created then
      select r.id into v_recipe_id from public.service_recipes r
       where r.tenant_id = p_tenant and r.service_item_id = v_service_id and r.material_item_id = v_material_id;
    else
      v_recipes_added := v_recipes_added + 1;
    end if;

    insert into public.activity_preset_recipes
      (tenant_id, preset_key, recipe_key, service_item_id, material_item_id, created_by_preset, introduced_version)
    values (p_tenant, p_preset_key, v_recipe ->> 'key', v_service_id, v_material_id, v_recipe_created, v_preset.version);
  end loop;

  update public.applied_activity_presets
     set applied_version = v_preset.version, applied_at = clock_timestamp(), applied_by = app.uid()
   where tenant_id = p_tenant and preset_key = p_preset_key;

  perform app.audit(p_tenant, 'activity_preset_applied', 'applied_activity_presets', p_preset_key,
    jsonb_build_object('version', v_applied_before),
    jsonb_build_object('version', v_preset.version, 'fields_added', v_fields_added,
      'fields_preserved', v_fields_preserved, 'items_added', v_items_added,
      'items_preserved', v_items_preserved, 'recipes_added', v_recipes_added),
    'aplicação aditiva de preset de atividade');

  return jsonb_build_object(
    'preset_key', p_preset_key, 'version', v_preset.version,
    'fields_added', v_fields_added, 'fields_preserved', v_fields_preserved,
    'items_added', v_items_added, 'items_preserved', v_items_preserved,
    'recipes_added', v_recipes_added,
    'already_current', v_applied_before >= v_preset.version
  );
end $$;

revoke all on function public.activity_presets_list(uuid), public.apply_activity_preset(uuid, text) from public, anon;
grant execute on function public.activity_presets_list(uuid), public.apply_activity_preset(uuid, text) to authenticated;

comment on table public.applied_activity_presets is 'Versão do preset de atividade aplicada por empresa; atualização aditiva e idempotente.';
comment on table public.activity_preset_items is 'Mapa idempotente entre itens de um preset e os registros reais da empresa.';
),
  service_item_id    uuid not null,
  material_item_id   uuid not null,
  created_by_preset  boolean not null,
  introduced_version int not null check (introduced_version > 0),
  created_at         timestamptz not null default now(),
  primary key (tenant_id, preset_key, recipe_key),
  foreign key (tenant_id, preset_key) references public.applied_activity_presets (tenant_id, preset_key),
  foreign key (tenant_id, service_item_id) references public.catalog_items (tenant_id, id),
  foreign key (tenant_id, material_item_id) references public.catalog_items (tenant_id, id),
  check (service_item_id <> material_item_id)
);

alter table public.applied_activity_presets enable row level security;
alter table public.activity_preset_items enable row level security;
revoke all on public.applied_activity_presets, public.activity_preset_items from public, anon, authenticated, service_role;

do $$
declare t text;
begin
  foreach t in array array['applied_activity_presets', 'activity_preset_items'] loop
    execute format('create trigger a0_account_gate before insert or update or delete on public.%I
                    for each row execute function app.gate_account_writes()', t);
    execute format('create trigger no_truncate before truncate on public.%I
                    for each statement execute function app.forbid_change()', t);
  end loop;
end $$;

-- Quatro modelos representativos. Os mesmos contratos e telas servem a todos.
-- Não há preço presumido, dado clínico, estoque inicial ou receita de consumo presumida.
insert into app.activity_presets (preset_key, version, title, description, sort_order, payload, published)
values
('clinic', 1, 'Clínica', 'Estrutura inicial para clínicas e serviços profissionais, com campos operacionais e serviços de referência.', 10,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','equipment','field_key','equipment_type','label','Tipo de equipamento','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','equipment','field_key','serial_number','label','Número de série','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','equipment','field_key','last_maintenance','label','Última manutenção','field_type','date','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','procedure_type','label','Tipo de atendimento','field_type','choice','required',false,'options',jsonb_build_array('Consulta','Retorno','Procedimento')),
     jsonb_build_object('entity','work_order','kind','*','field_key','room','label','Sala','field_type','text','required',false,'options',null)
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','consultation','kind','service','name','Consulta','price_cents',0,'duration_min',30),
     jsonb_build_object('key','return_visit','kind','service','name','Retorno','price_cents',0,'duration_min',20),
     jsonb_build_object('key','procedure','kind','service','name','Procedimento','price_cents',0,'duration_min',45)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true),
('pet_shop', 1, 'Pet shop', 'Campos para animais e ordens de atendimento, com serviços iniciais de banho e cuidados.', 20,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','breed','label','Raça','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','birth_date','label','Data de nascimento','field_type','date','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','size','label','Porte','field_type','choice','required',false,'options',jsonb_build_array('Pequeno','Médio','Grande')),
     jsonb_build_object('entity','customer_asset','kind','animal','field_key','temperament','label','Temperamento','field_type','choice','required',false,'options',jsonb_build_array('Calmo','Ativo','Sensível')),
     jsonb_build_object('entity','work_order','kind','*','field_key','weight_kg','label','Peso (kg)','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','grooming_notes','label','Orientações do atendimento','field_type','text','required',false,'options',null)
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','bath','kind','service','name','Banho','price_cents',0,'duration_min',60),
     jsonb_build_object('key','grooming','kind','service','name','Tosa','price_cents',0,'duration_min',60),
     jsonb_build_object('key','bath_grooming','kind','service','name','Banho e tosa','price_cents',0,'duration_min',90)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true),
('workshop', 1, 'Oficina', 'Cadastro de veículos e dados de execução, com serviços iniciais de diagnóstico e manutenção.', 30,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','plate','label','Placa','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','brand','label','Marca','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','model','label','Modelo','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','model_year','label','Ano do modelo','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','vehicle','field_key','mileage','label','Quilometragem','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','service_type','label','Tipo de serviço','field_type','choice','required',false,'options',jsonb_build_array('Diagnóstico','Manutenção','Reparo')),
     jsonb_build_object('entity','work_order','kind','*','field_key','technical_notes','label','Observações técnicas','field_type','text','required',false,'options',null)
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','diagnostics','kind','service','name','Diagnóstico','price_cents',0,'duration_min',45),
     jsonb_build_object('key','preventive_maintenance','kind','service','name','Manutenção preventiva','price_cents',0,'duration_min',90),
     jsonb_build_object('key','repair','kind','service','name','Reparo','price_cents',0,'duration_min',120)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true),
('laundry', 1, 'Lavanderia', 'Campos para peças e lotes de atendimento, com serviços iniciais de lavagem e acabamento.', 40,
 jsonb_build_object(
   'fields', jsonb_build_array(
     jsonb_build_object('entity','customer_asset','kind','other','field_key','fabric','label','Tecido','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','other','field_key','color','label','Cor','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','customer_asset','kind','other','field_key','care_instructions','label','Instruções de cuidado','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','weight_kg','label','Peso (kg)','field_type','number','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','stain_notes','label','Manchas e tratamento','field_type','text','required',false,'options',null),
     jsonb_build_object('entity','work_order','kind','*','field_key','service_type','label','Tipo de serviço','field_type','choice','required',false,'options',jsonb_build_array('Lavagem','Passadoria','Lavagem especial'))
   ),
   'catalog', jsonb_build_array(
     jsonb_build_object('key','wash','kind','service','name','Lavagem','price_cents',0,'duration_min',60),
     jsonb_build_object('key','ironing','kind','service','name','Passadoria','price_cents',0,'duration_min',45),
     jsonb_build_object('key','special_wash','kind','service','name','Lavagem especial','price_cents',0,'duration_min',90)
   ),
   'recipes', jsonb_build_array(),
   'stock_rules', jsonb_build_array()
 ), true);

create function public.activity_presets_list(p_tenant uuid)
returns table (
  preset_key text, version int, title text, description text,
  applied_version int, fields_count int, services_count int, has_update boolean
)
language plpgsql stable security definer set search_path = ''
as $$
begin
  if not app.has_perm(p_tenant, 'catalog.read', null) and not app.has_perm(p_tenant, 'catalog.write', null) then
    raise exception 'permission catalog.read required' using errcode = '42501';
  end if;
  return query
  select p.preset_key, p.version, p.title, p.description,
         coalesce(a.applied_version, 0),
         jsonb_array_length(p.payload -> 'fields'),
         (select count(*)::int from jsonb_array_elements(p.payload -> 'catalog') c(value) where c.value ->> 'kind' = 'service'),
         coalesce(a.applied_version, 0) < p.version
  from app.activity_presets p
  left join public.applied_activity_presets a on a.tenant_id = p_tenant and a.preset_key = p.preset_key
  where p.published
    and p.version = (select max(x.version) from app.activity_presets x where x.preset_key = p.preset_key and x.published)
  order by p.sort_order, p.preset_key;
end $$;

create function public.apply_activity_preset(p_tenant uuid, p_preset_key text)
returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_preset app.activity_presets;
  v_item jsonb;
  v_field jsonb;
  v_recipe jsonb;
  v_item_id uuid;
  v_service_id uuid;
  v_material_id uuid;
  v_recipe_id uuid;
  v_recipe_created boolean;
  v_created boolean;
  v_fields_added int := 0;
  v_fields_preserved int := 0;
  v_items_added int := 0;
  v_items_preserved int := 0;
  v_recipes_added int := 0;
  v_applied_before int := 0;
begin
  perform app.require_write(p_tenant, 'catalog.write', null);
  if p_preset_key is null or p_preset_key !~ '^[a-z][a-z0-9_]{1,39}$' then
    raise exception 'invalid activity preset' using errcode = '22023';
  end if;
  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(p_tenant::text || ':activity-preset:' || p_preset_key, 0)
  );
  select * into v_preset from app.activity_presets p
   where p.preset_key = p_preset_key and p.published
   order by p.version desc limit 1;
  if not found then raise exception 'unknown activity preset' using errcode = '22023'; end if;

  select coalesce(a.applied_version, 0) into v_applied_before
    from public.applied_activity_presets a
   where a.tenant_id = p_tenant and a.preset_key = p_preset_key;
  v_applied_before := coalesce(v_applied_before, 0);

  insert into public.applied_activity_presets (tenant_id, preset_key, applied_version, applied_at, applied_by)
  values (p_tenant, p_preset_key, 0, null, null)
  on conflict (tenant_id, preset_key) do nothing;

  for v_field in select value from jsonb_array_elements(v_preset.payload -> 'fields') loop
    if exists (
      select 1 from public.field_definitions d
       where d.tenant_id = p_tenant and d.entity = (v_field ->> 'entity')
         and d.field_key = (v_field ->> 'field_key')
    ) then
      v_fields_preserved := v_fields_preserved + 1;
    else
      perform public.save_field_definition(
        p_tenant,
        v_field ->> 'entity',
        v_field ->> 'kind',
        v_field ->> 'field_key',
        v_field ->> 'label',
        v_field ->> 'field_type',
        coalesce((v_field ->> 'required')::boolean, false),
        nullif(v_field -> 'options', 'null'::jsonb)
      );
      v_fields_added := v_fields_added + 1;
    end if;
  end loop;

  for v_item in select value from jsonb_array_elements(v_preset.payload -> 'catalog') loop
    select m.entity_id, m.created_by_preset into v_item_id, v_created
      from public.activity_preset_items m
     where m.tenant_id = p_tenant and m.preset_key = p_preset_key and m.item_key = (v_item ->> 'key');
    if found then
      v_items_preserved := v_items_preserved + 1;
      continue;
    end if;

    select c.id into v_item_id
      from public.catalog_items c
     where c.tenant_id = p_tenant
       and c.kind = (v_item ->> 'kind')
       and lower(btrim(c.name)) = lower(btrim(v_item ->> 'name'))
     order by c.id
     limit 1;
    v_created := false;
    if not found then
      insert into public.catalog_items (tenant_id, kind, name, price_cents, duration_min)
      values (
        p_tenant,
        v_item ->> 'kind',
        v_item ->> 'name',
        coalesce((v_item ->> 'price_cents')::bigint, 0),
        nullif(v_item ->> 'duration_min', '')::int
      ) returning id into v_item_id;
      v_created := true;
      v_items_added := v_items_added + 1;
    else
      v_items_preserved := v_items_preserved + 1;
    end if;
    insert into public.activity_preset_items
      (tenant_id, preset_key, item_key, entity_id, created_by_preset, introduced_version)
    values (p_tenant, p_preset_key, v_item ->> 'key', v_item_id, v_created, v_preset.version);
  end loop;

  -- Receitas só entram quando ambos os itens foram criados pelo preset.
  -- Quantidades só são publicadas quando revisadas; nenhuma receita presumida é incluída na v1.
  for v_recipe in select value from jsonb_array_elements(coalesce(v_preset.payload -> 'recipes', '[]'::jsonb)) loop
    if exists (select 1 from public.activity_preset_recipes r
      where r.tenant_id = p_tenant and r.preset_key = p_preset_key and r.recipe_key = (v_recipe ->> 'key')) then
      continue;
    end if;

    select m.entity_id into v_item_id
      from public.activity_preset_items m
     where m.tenant_id = p_tenant and m.preset_key = p_preset_key
       and m.item_key = (v_recipe ->> 'service_key') and m.created_by_preset;
    if not found then continue; end if;
    v_service_id := v_item_id;

    select m.entity_id into v_item_id
      from public.activity_preset_items m
     where m.tenant_id = p_tenant and m.preset_key = p_preset_key
       and m.item_key = (v_recipe ->> 'material_key') and m.created_by_preset;
    if not found then continue; end if;
    v_material_id := v_item_id;

    if v_recipe ->> 'qty' is null or (v_recipe ->> 'qty') !~ '^[0-9]{1,9}(\\.[0-9]{1,3})?$'
       or (v_recipe ->> 'qty')::numeric <= 0 then
      raise exception 'invalid recipe quantity in activity preset' using errcode = '22023';
    end if;

    insert into public.service_recipes (tenant_id, service_item_id, material_item_id, qty, updated_by)
    values (p_tenant, v_service_id, v_material_id, (v_recipe ->> 'qty')::numeric, app.uid())
    on conflict (tenant_id, service_item_id, material_item_id) do nothing
    returning id into v_recipe_id;
    v_recipe_created := found;
    if not v_recipe_created then
      select r.id into v_recipe_id from public.service_recipes r
       where r.tenant_id = p_tenant and r.service_item_id = v_service_id and r.material_item_id = v_material_id;
    else
      v_recipes_added := v_recipes_added + 1;
    end if;

    insert into public.activity_preset_recipes
      (tenant_id, preset_key, recipe_key, service_item_id, material_item_id, created_by_preset, introduced_version)
    values (p_tenant, p_preset_key, v_recipe ->> 'key', v_service_id, v_material_id, v_recipe_created, v_preset.version);
  end loop;

  update public.applied_activity_presets
     set applied_version = v_preset.version, applied_at = clock_timestamp(), applied_by = app.uid()
   where tenant_id = p_tenant and preset_key = p_preset_key;

  perform app.audit(p_tenant, 'activity_preset_applied', 'applied_activity_presets', p_preset_key,
    jsonb_build_object('version', v_applied_before),
    jsonb_build_object('version', v_preset.version, 'fields_added', v_fields_added,
      'fields_preserved', v_fields_preserved, 'items_added', v_items_added,
      'items_preserved', v_items_preserved, 'recipes_added', v_recipes_added),
    'aplicação aditiva de preset de atividade');

  return jsonb_build_object(
    'preset_key', p_preset_key, 'version', v_preset.version,
    'fields_added', v_fields_added, 'fields_preserved', v_fields_preserved,
    'items_added', v_items_added, 'items_preserved', v_items_preserved,
    'recipes_added', v_recipes_added,
    'already_current', v_applied_before >= v_preset.version
  );
end $$;

revoke all on function public.activity_presets_list(uuid), public.apply_activity_preset(uuid, text) from public, anon;
grant execute on function public.activity_presets_list(uuid), public.apply_activity_preset(uuid, text) to authenticated;

comment on table public.applied_activity_presets is 'Versão do preset de atividade aplicada por empresa; atualização aditiva e idempotente.';
comment on table public.activity_preset_items is 'Mapa idempotente entre itens de um preset e os registros reais da empresa.';
