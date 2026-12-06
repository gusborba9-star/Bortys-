-- T-10: trilha de direitos por empresa.
-- Recursos avulsos dentro de um módulo (check-in, decisão da Sentinela, lembrete de agendamento) passam a ter
-- direito próprio, checado no banco: um padrão por recurso e uma exceção por empresa, com validade e motivo.
-- Regras de arquitetura:
--  * retirar o direito só impede NOVO registro; nada é apagado e quem tem permissão continua consultando;
--  * direitos do titular, aviso de urgência e prazo básico da fila não têm direito próprio, não ficam atrás de degrau;
--  * a política e as condições comerciais ficam fora deste repositório: o banco só aplica o que a Bortys registrar.
--
-- risco: tabelas e funções novas e três gatilhos de bloqueio (padrão: tudo ligado, o comportamento atual não muda).
-- Para desfazer: remover os três gatilhos `a_feature_gate`, as funções e as duas tabelas.

create table public.features (
  key         text primary key check (key ~ '^[a-z][a-z_]*[.][a-z][a-z_]*$'),
  module_key  text not null references public.modules (key),
  name        text not null check (length(btrim(name)) between 1 and 80),
  description text not null check (length(btrim(description)) between 1 and 300),
  default_on  boolean not null default true,
  changed_at  timestamptz not null default now(),
  changed_by  uuid
);
create index features_module_idx on public.features (module_key);

create table public.tenant_features (
  tenant_id   uuid not null references public.tenants (id),
  feature_key text not null references public.features (key),
  granted     boolean not null,
  valid_until timestamptz,
  reason      text not null check (length(btrim(reason)) between 5 and 2000),
  changed_at  timestamptz not null default now(),
  changed_by  uuid,
  primary key (tenant_id, feature_key)
);
create index tenant_features_feature_idx on public.tenant_features (feature_key);

alter table public.features enable row level security;
alter table public.tenant_features enable row level security;
revoke all on public.features, public.tenant_features from public, anon, authenticated, bortys_worker;

insert into public.features (key, module_key, name, description) values
  ('channel.checkin', 'channel', 'Check-in pelo canal', 'Enviar pergunta de acompanhamento ao cliente pelo canal e acompanhar a resposta'),
  ('channel.sentinel', 'channel', 'Decisões da Sentinela', 'Registrar a decisão sobre um sinal de continuidade (resolver ou adiar)'),
  ('scheduling.reminders', 'scheduling', 'Lembretes de agendamento', 'Gerar lembretes por e-mail para agendamentos confirmados');

-- ───────────────────────── a regra ─────────────────────────

-- O recurso vale para a empresa: o módulo dele está valendo e o direito está ligado (exceção vigente da empresa,
-- ou o padrão do recurso quando não há exceção ou ela venceu).
create function app.feature_effective(p_tenant uuid, p_feature text) returns boolean
language sql stable security definer set search_path = '' as
$$
  select exists (
    select 1 from public.features f
    where f.key = p_feature and app.module_effective(p_tenant, f.module_key)
      and coalesce((select tf.granted from public.tenant_features tf
                    where tf.tenant_id = p_tenant and tf.feature_key = f.key
                      and (tf.valid_until is null or tf.valid_until > now())), f.default_on))
$$;
revoke all on function app.feature_effective(uuid, text) from public, anon, authenticated;

create function app.require_feature(p_tenant uuid, p_feature text) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  if not app.feature_effective(p_tenant, p_feature) then
    raise exception 'feature % is not available for this company', p_feature using errcode = '0A000';
  end if;
end $$;
revoke all on function app.require_feature(uuid, text) from public, anon, authenticated;

-- ───────────────────────── onde a regra bloqueia (só registro novo) ─────────────────────────

create function app.gate_checkin() returns trigger
language plpgsql set search_path = '' as
$$
begin
  perform app.require_feature(new.tenant_id, 'channel.checkin');
  return new;
end $$;
create trigger a_feature_gate before insert on public.channel_checkins
  for each row execute function app.gate_checkin();

create function app.gate_sentinel() returns trigger
language plpgsql set search_path = '' as
$$
begin
  perform app.require_feature(new.tenant_id, 'channel.sentinel');
  return new;
end $$;
create trigger a_feature_gate before insert on public.sentinel_decisions
  for each row execute function app.gate_sentinel();

-- O agendador roda em lote: sem o direito o lembrete simplesmente não é gerado (nunca derruba o lote).
create function app.gate_reminder() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if new.kind = 'booking_reminder' and not app.feature_effective(new.tenant_id, 'scheduling.reminders') then
    return null;
  end if;
  return new;
end $$;
create trigger a_feature_gate before insert on public.email_queue
  for each row execute function app.gate_reminder();

-- ───────────────────────── painéis ─────────────────────────

-- A empresa vê o que tem; qualquer pessoa ativa dela pode saber (a tela explica por que um botão não funciona).
create function public.tenant_features_status(p_tenant uuid)
returns table (feature_key text, name text, description text, module_key text, available boolean, source text, valid_until timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  if app.my_membership(p_tenant) is null then
    raise exception 'not a member of this company' using errcode = '42501';
  end if;
  return query
    select f.key, f.name, f.description, f.module_key, app.feature_effective(p_tenant, f.key),
           case when not app.module_effective(p_tenant, f.module_key) then 'module'
                when tf.feature_key is not null and (tf.valid_until is null or tf.valid_until > now()) then 'company'
                else 'default' end,
           case when tf.feature_key is not null and (tf.valid_until is null or tf.valid_until > now()) then tf.valid_until end
    from public.features f
    left join public.tenant_features tf on tf.tenant_id = p_tenant and tf.feature_key = f.key
    order by f.module_key, f.key;
end $$;

-- A Bortys vê o padrão e a exceção de uma empresa, com o motivo.
create function public.platform_tenant_features(p_tenant uuid)
returns table (feature_key text, name text, module_key text, default_on boolean, available boolean,
               override_granted boolean, override_until timestamptz, override_reason text, changed_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  if not exists (select 1 from public.tenants t where t.id = p_tenant) then
    raise exception 'unknown tenant' using errcode = '22023';
  end if;
  return query
    select f.key, f.name, f.module_key, f.default_on, app.feature_effective(p_tenant, f.key),
           tf.granted, tf.valid_until, tf.reason, tf.changed_at
    from public.features f
    left join public.tenant_features tf on tf.tenant_id = p_tenant and tf.feature_key = f.key
    order by f.module_key, f.key;
end $$;

-- O catálogo de direitos avulsos com o padrão de cada um e quantas empresas têm exceção.
create function public.platform_features()
returns table (feature_key text, name text, module_key text, default_on boolean, overrides bigint)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator', 'support']);
  return query
    select f.key, f.name, f.module_key, f.default_on,
           (select count(*) from public.tenant_features tf where tf.feature_key = f.key)
    from public.features f
    order by f.module_key, f.key;
end $$;

-- Exceção por empresa: p_granted true/false grava (com validade opcional); null remove a exceção e volta ao padrão.
create function public.platform_set_tenant_feature(p_tenant uuid, p_feature text, p_granted boolean,
                                                  p_valid_until timestamptz, p_reason text)
returns void language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner', 'operator']);
  perform app.require_reason(p_reason);
  perform app.lock_tenant(p_tenant);
  if not exists (select 1 from public.tenants t where t.id = p_tenant)
     or not exists (select 1 from public.features f where f.key = p_feature) then
    raise exception 'unknown tenant or feature' using errcode = '22023';
  end if;
  if p_granted is null then
    if p_valid_until is not null then raise exception 'removing needs no validity' using errcode = '22023'; end if;
    delete from public.tenant_features where tenant_id = p_tenant and feature_key = p_feature;
  else
    if p_valid_until is not null and (p_valid_until <= now() or p_valid_until > now() + interval '5 years') then
      raise exception 'validity must be in the future, within 5 years' using errcode = '22023';
    end if;
    insert into public.tenant_features (tenant_id, feature_key, granted, valid_until, reason, changed_by)
    values (p_tenant, p_feature, p_granted, p_valid_until, btrim(p_reason), app.uid())
    on conflict (tenant_id, feature_key) do update
      set granted = excluded.granted, valid_until = excluded.valid_until, reason = excluded.reason,
          changed_at = now(), changed_by = excluded.changed_by;
  end if;
  perform app.audit(p_tenant, 'platform_feature', 'tenant_features', p_feature, null,
    jsonb_build_object('granted', p_granted, 'valid_until', p_valid_until), p_reason);
end $$;

-- Padrão do recurso para todas as empresas sem exceção: só a proprietária da plataforma.
create function public.platform_set_feature_default(p_feature text, p_default_on boolean, p_reason text)
returns void language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_platform(array['owner']);
  perform app.require_reason(p_reason);
  if p_default_on is null then raise exception 'choose on or off' using errcode = '22023'; end if;
  update public.features set default_on = p_default_on, changed_at = now(), changed_by = app.uid() where key = p_feature;
  if not found then raise exception 'unknown feature' using errcode = '22023'; end if;
  perform app.audit(null, 'platform_feature_default', 'features', p_feature, null,
    jsonb_build_object('default_on', p_default_on), p_reason);
end $$;

revoke all on function public.tenant_features_status(uuid), public.platform_tenant_features(uuid), public.platform_features(),
  public.platform_set_tenant_feature(uuid, text, boolean, timestamptz, text),
  public.platform_set_feature_default(text, boolean, text) from public, anon;
grant execute on function public.tenant_features_status(uuid), public.platform_tenant_features(uuid), public.platform_features(),
  public.platform_set_tenant_feature(uuid, text, boolean, timestamptz, text),
  public.platform_set_feature_default(text, boolean, text) to authenticated;

-- A cópia da empresa leva as exceções de direito dela (o catálogo não tem dono por empresa).
create or replace function app.export_sections() returns table (section text, kind text, omit text[])
language sql immutable set search_path = '' as
$$
  select * from (values
    ('audit_events', 'bigint', '{}'::text[]),
    ('bookings', 'uuid', '{}'),
    ('care_closures', 'uuid', '{}'),
    ('care_plans', 'uuid', '{}'),
    ('care_tasks', 'uuid', '{}'),
    ('care_template_steps', 'row', '{}'),
    ('care_templates', 'uuid', '{}'),
    ('catalog_items', 'uuid', '{}'),
    ('channel_checkins', 'uuid', '{}'),
    ('channel_events', 'uuid', '{}'),
    ('channel_holds', 'row', '{}'),
    ('channel_mutes', 'row', '{}'),
    ('channel_policies', 'row', '{}'),
    ('channel_replies', 'uuid', '{}'),
    ('channel_requests', 'uuid', '{}'),
    ('consent_records', 'uuid', '{}'),
    ('conversations', 'uuid', '{}'),
    ('customer_accesses', 'uuid', '{}'),
    ('customer_assets', 'uuid', '{}'),
    ('customer_guardians', 'uuid', '{cpf,declared_ip}'),
    ('customer_imports', 'uuid', '{}'),
    ('customer_links', 'uuid', '{token_hash}'),
    ('customer_relationships', 'row', '{}'),
    ('customer_reports', 'uuid', '{}'),
    ('customer_share_views', 'row', '{}'),
    ('customer_shares', 'uuid', '{}'),
    ('customer_transfers', 'uuid', '{}'),
    ('customers', 'uuid', '{}'),
    ('data_requests', 'uuid', '{}'),
    ('external_links', 'uuid', '{}'),
    ('incident_notices', 'uuid', '{}'),
    ('ledger_entries', 'uuid', '{}'),
    ('legal_entities', 'uuid', '{}'),
    ('memberships', 'uuid', '{}'),
    ('messages', 'uuid', '{}'),
    ('payment_references', 'uuid', '{}'),
    ('quote_cancellations', 'uuid', '{}'),
    ('quote_lines', 'uuid', '{}'),
    ('quotes', 'uuid', '{}'),
    ('resources', 'uuid', '{}'),
    ('role_assignments', 'uuid', '{}'),
    ('role_permissions', 'row', '{}'),
    ('roles', 'uuid', '{}'),
    ('sentinel_decisions', 'row', '{}'),
    ('service_requests', 'uuid', '{}'),
    ('stock_items', 'uuid', '{}'),
    ('stock_movements', 'uuid', '{}'),
    ('support_access', 'uuid', '{}'),
    ('support_access_log', 'bigint', '{}'),
    ('tenant_entitlements', 'row', '{}'),
    ('tenant_features', 'row', '{}'),
    ('tenant_limits', 'row', '{}'),
    ('tenant_modules', 'row', '{}'),
    ('unit_closures', 'uuid', '{}'),
    ('units', 'uuid', '{}'),
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;
