-- T-11: anexos tipados. Infraestrutura genérica (clínica, serviço, comércio, pet): um anexo tem tipo de lista fechada,
-- formato e tamanho conferidos no banco, impressão digital do conteúdo, varredura antes de qualquer acesso, acesso
-- sempre por função (que só devolve a chave do arquivo quando está limpo e audita), retenção por tipo, remoção com motivo,
-- limpeza do arquivo físico pelo trabalhador e entrada na cópia da empresa. O banco guarda só metadados; os bytes ficam
-- em armazenamento privado, que nunca recebe a chave de volta para quem não passou pelo acesso.
--
-- risco: tabelas e funções novas; app.export_sections() é recriada com uma seção a mais; dois recursos entram no catálogo
-- de direitos (T-10) para o anexo poder ser retirado por empresa sem apagar o que já existe.

create table public.attachment_kinds (
  key             text primary key check (key ~ '^[a-z][a-z_]*$'),
  name            text not null check (length(btrim(name)) between 1 and 80),
  mimes           text[] not null check (cardinality(mimes) > 0),
  max_bytes       integer not null check (max_bytes between 1 and 26214400),
  retention_years integer not null check (retention_years between 1 and 30)
);
alter table public.attachment_kinds enable row level security;
revoke all on public.attachment_kinds from public, anon, authenticated, bortys_worker;

insert into public.attachment_kinds (key, name, mimes, max_bytes, retention_years) values
  ('document',        'Documento',                    '{application/pdf,image/jpeg,image/png}', 10485760, 5),
  ('photo',           'Foto',                         '{image/jpeg,image/png,image/webp}',       8388608, 5),
  ('clinical_report', 'Laudo ou relatório',           '{application/pdf}',                      10485760, 20),
  ('visit_evidence',  'Registro de visita',           '{image/jpeg,image/png}',                  8388608, 5),
  ('invoice',         'Nota ou comprovante',          '{application/pdf,image/jpeg,image/png}',  5242880, 5);

create table public.attachments (
  tenant_id     uuid not null,
  id            uuid not null default gen_random_uuid(),
  customer_id   uuid not null,
  subject_type  text not null check (subject_type in ('customer', 'booking', 'field_visit')),
  subject_id    uuid not null,
  kind          text not null references public.attachment_kinds (key),
  file_name     text not null check (length(file_name) >= 1 and length(file_name) <= 120 and file_name !~ '[/\\[:cntrl:]]'),
  mime          text not null,
  size_bytes    integer not null check (size_bytes between 1 and 26214400),
  sha256        text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  storage_key   text not null unique check (storage_key ~ '^[0-9a-f-]{36}/[0-9a-f-]{36}$'),
  status        text not null default 'pending' check (status in ('pending', 'clean', 'blocked', 'removed')),
  scanned_at    timestamptz,
  retain_until  date not null,
  created_by    uuid not null,
  created_at    timestamptz not null default now(),
  removed_at    timestamptz,
  removed_by    uuid,
  removed_reason text check (removed_reason is null or length(removed_reason) between 3 and 300),
  purged_at     timestamptz,
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  check ((status = 'removed') = (removed_at is not null)),
  check (purged_at is null or status = 'removed'),
  check (status in ('pending', 'removed') or scanned_at is not null)
);
create index attachments_customer_idx on public.attachments (tenant_id, customer_id, created_at desc);
create index attachments_subject_idx on public.attachments (tenant_id, subject_type, subject_id);
create index attachments_kind_idx on public.attachments (kind);
create index attachments_purge_idx on public.attachments (status, retain_until) where purged_at is null;

alter table public.attachments enable row level security;
revoke all on public.attachments from public, anon, authenticated, bortys_worker;

-- Só as funções mudam o anexo, e só como a máquina de estados permite. A chave do arquivo e o nome nunca mudam.
create function app.guard_attachment_change() returns trigger
language plpgsql set search_path = '' as
$$
declare
  v_op boolean := coalesce(pg_catalog.current_setting('app.attachment_op', true), '') = 'on'
                  or coalesce(pg_catalog.current_setting('app.erasing', true), '') = 'on';
begin
  if tg_op = 'DELETE' then
    if coalesce(pg_catalog.current_setting('app.erasing', true), '') = 'on' then return old; end if;
    raise exception 'attachments are never deleted' using errcode = '42501';
  end if;
  if not v_op then
    raise exception 'attachments change only through their functions' using errcode = '42501';
  end if;
  if (new.tenant_id, new.id, new.customer_id, new.subject_type, new.subject_id, new.kind, new.mime, new.size_bytes,
      new.sha256, new.storage_key, new.retain_until, new.created_by, new.created_at)
     is distinct from
     (old.tenant_id, old.id, old.customer_id, old.subject_type, old.subject_id, old.kind, old.mime, old.size_bytes,
      old.sha256, old.storage_key, old.retain_until, old.created_by, old.created_at) then
    raise exception 'attachment identity is immutable' using errcode = '42501';
  end if;
  if new.file_name is distinct from old.file_name and not (new.status = 'removed' and new.file_name = 'removido') then
    raise exception 'attachment name is immutable' using errcode = '42501';
  end if;
  if new.status is distinct from old.status
     and not ((old.status = 'pending' and new.status in ('clean', 'blocked', 'removed'))
              or (old.status in ('clean', 'blocked') and new.status = 'removed')) then
    raise exception 'invalid attachment transition' using errcode = '42501';
  end if;
  if old.status = 'removed' and (new.status <> 'removed' or new.removed_at is distinct from old.removed_at
                                 or new.removed_reason is distinct from old.removed_reason) then
    raise exception 'removed attachment stays removed' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger attachments_guard before update or delete on public.attachments
  for each row execute function app.guard_attachment_change();
create trigger b_guard_erased before insert or update or delete on public.attachments
  for each row execute function app.guard_erased();
create trigger no_truncate before truncate on public.attachments
  for each statement execute function app.forbid_change();
create trigger zz_audit after insert on public.attachments
  for each row execute function app.audit_row('keys');

-- Ao apagar o titular, os arquivos dele saem de circulação (o trabalhador apaga o físico) e o nome some.
create function app.scrub_attachments() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  perform pg_catalog.set_config('app.attachment_op', 'on', true);
  update public.attachments
     set status = 'removed', removed_at = now(), removed_reason = 'titular apagado', file_name = 'removido',
         scanned_at = coalesce(scanned_at, now())
   where tenant_id = new.tenant_id and customer_id = new.id and status <> 'removed';
  perform pg_catalog.set_config('app.attachment_op', 'off', true);
  return null;
end $$;
revoke all on function app.scrub_attachments() from public, anon, authenticated;
create trigger scrub_attachments after update of erased_at on public.customers
  for each row when (old.erased_at is null and new.erased_at is not null) execute function app.scrub_attachments();

-- Direitos (T-10): anexar pode ser retirado por empresa; ver, abrir e remover nunca ficam atrás de degrau.
insert into public.features (key, module_key, name, description, default_on) values
  ('crm.attachments', 'crm', 'Anexos tipados', 'Guardar documentos e fotos ligados ao cliente, com verificação de segurança antes de abrir', true),
  ('scheduling.field_visits', 'scheduling', 'Atendimento em campo', 'Agendar, registrar e acompanhar visitas fora da unidade', false);

create function app.gate_attachment() returns trigger
language plpgsql set search_path = '' as
$$
begin
  perform app.require_feature(new.tenant_id, 'crm.attachments');
  return new;
end $$;
create trigger a_feature_gate before insert on public.attachments
  for each row execute function app.gate_attachment();

-- O assunto do anexo precisa existir, ser do mesmo cliente e da mesma empresa. Migrations seguintes ampliam a lista.
create function app.attachment_subject_ok(p_tenant uuid, p_customer uuid, p_type text, p_id uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select case p_type
    when 'customer' then p_id = p_customer
    when 'booking' then exists (select 1 from public.bookings b
                                where b.tenant_id = p_tenant and b.id = p_id and b.customer_id = p_customer)
    else false end
$$;
revoke all on function app.attachment_subject_ok(uuid, uuid, text, uuid) from public, anon, authenticated;

-- Registra o anexo (ainda sem varredura) e devolve a chave onde o arquivo deve ser guardado.
create function public.register_attachment(p_tenant uuid, p_customer uuid, p_subject_type text, p_subject_id uuid, p_kind text,
                                           p_file_name text, p_mime text, p_size integer, p_sha256 text)
returns table (attachment_id uuid, storage_key text)
language plpgsql security definer set search_path = '' as
$$
declare
  k public.attachment_kinds;
  v_name text := btrim(p_file_name);
  v_id uuid := gen_random_uuid();
  v_key text;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'customers.write');
  if not app.can_see_customer(p_tenant, p_customer)
     or exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer and c.merged_into is not null) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  select * into k from public.attachment_kinds where key = p_kind;
  if not found or p_mime is null or not (p_mime = any (k.mimes)) then
    raise exception 'invalid type or format' using errcode = '22023';
  end if;
  if v_name is null or length(v_name) not between 1 and 120 or v_name ~ '[/\\[:cntrl:]]' or v_name ~ '^\.' then
    raise exception 'invalid file name' using errcode = '22023';
  end if;
  if p_size is null or p_size < 1 or p_size > k.max_bytes then
    raise exception 'invalid size' using errcode = '22023';
  end if;
  if p_sha256 is null or p_sha256 !~ '^[0-9a-f]{64}$' then
    raise exception 'invalid fingerprint' using errcode = '22023';
  end if;
  if not app.attachment_subject_ok(p_tenant, p_customer, p_subject_type, p_subject_id) then
    raise exception 'unknown subject' using errcode = '22023';
  end if;
  if (select count(*) from public.attachments a
      where a.tenant_id = p_tenant and a.customer_id = p_customer and a.status <> 'removed') >= 200 then
    raise exception 'attachment limit reached for this customer' using errcode = '53400';
  end if;
  v_key := p_tenant::text || '/' || v_id::text;
  insert into public.attachments (tenant_id, id, customer_id, subject_type, subject_id, kind, file_name, mime, size_bytes,
                                  sha256, storage_key, retain_until, created_by)
  values (p_tenant, v_id, p_customer, p_subject_type, p_subject_id, p_kind, v_name, p_mime, p_size, p_sha256, v_key,
          ((now() at time zone 'America/Sao_Paulo')::date + make_interval(years => k.retention_years))::date, app.uid());
  return query select v_id, v_key;
end $$;

-- A lista de uma ficha: nunca devolve a chave do arquivo nem a impressão digital.
create function public.customer_attachments(p_tenant uuid, p_customer uuid)
returns table (id uuid, subject_type text, subject_id uuid, kind text, kind_name text, file_name text, mime text, size_bytes integer,
               status text, created_at timestamptz, created_by uuid, retain_until date, removed_reason text)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.read');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
    select a.id, a.subject_type, a.subject_id, a.kind, k.name, a.file_name, a.mime, a.size_bytes, a.status, a.created_at,
           a.created_by, a.retain_until, a.removed_reason
    from public.attachments a join public.attachment_kinds k on k.key = a.kind
    where a.tenant_id = p_tenant and a.customer_id = p_customer
    order by a.created_at desc, a.id;
end $$;

-- O único caminho até o arquivo: só limpo, só para quem enxerga o cliente, sempre auditado.
create function public.open_attachment(p_tenant uuid, p_attachment uuid)
returns table (storage_key text, file_name text, mime text, size_bytes integer)
language plpgsql security definer set search_path = '' as
$$
declare a public.attachments;
begin
  perform app.require_perm(p_tenant, 'customers.read');
  select * into a from public.attachments x where x.tenant_id = p_tenant and x.id = p_attachment;
  if not found or not app.can_see_customer(p_tenant, a.customer_id) or a.status <> 'clean' then
    raise exception 'unknown attachment' using errcode = '22023';
  end if;
  perform app.audit(p_tenant, 'attachment_opened', 'attachments', a.id::text, null,
    jsonb_build_object('kind', a.kind, 'customer', a.customer_id), 'anexo aberto');
  return query select a.storage_key, a.file_name, a.mime, a.size_bytes;
end $$;

create function public.remove_attachment(p_tenant uuid, p_attachment uuid, p_reason text) returns void
language plpgsql security definer set search_path = '' as
$$
declare a public.attachments; v_reason text := btrim(p_reason);
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'customers.write');
  if v_reason is null or length(v_reason) not between 3 and 300 then
    raise exception 'reason required' using errcode = '22023';
  end if;
  select * into a from public.attachments x where x.tenant_id = p_tenant and x.id = p_attachment for update;
  if not found or not app.can_see_customer(p_tenant, a.customer_id) or a.status = 'removed' then
    raise exception 'unknown attachment' using errcode = '22023';
  end if;
  perform pg_catalog.set_config('app.attachment_op', 'on', true);
  update public.attachments set status = 'removed', removed_at = now(), removed_by = app.uid(), removed_reason = v_reason,
         file_name = 'removido', scanned_at = coalesce(scanned_at, now())
  where tenant_id = p_tenant and id = p_attachment;
  perform pg_catalog.set_config('app.attachment_op', 'off', true);
  perform app.audit(p_tenant, 'attachment_removed', 'attachments', a.id::text, null,
    jsonb_build_object('kind', a.kind), v_reason);
end $$;

-- Trabalhador: resultado da varredura. Só de «pendente» para «limpo» ou «bloqueado».
create function public.worker_attachment_scan(p_tenant uuid, p_attachment uuid, p_clean boolean) returns boolean
language plpgsql security definer set search_path = '' as
$$
declare v integer;
begin
  if p_clean is null then raise exception 'result required' using errcode = '22023'; end if;
  perform pg_catalog.set_config('app.attachment_op', 'on', true);
  update public.attachments set status = case when p_clean then 'clean' else 'blocked' end, scanned_at = now()
  where tenant_id = p_tenant and id = p_attachment and status = 'pending';
  get diagnostics v = row_count;
  perform pg_catalog.set_config('app.attachment_op', 'off', true);
  if v > 0 then
    perform app.audit(p_tenant, 'attachment_scanned', 'attachments', p_attachment::text, null,
      jsonb_build_object('clean', p_clean), 'varredura do anexo');
  end if;
  return v > 0;
end $$;

-- Trabalhador: o que o armazenamento precisa apagar. Anexo vencido na retenção é removido aqui, antes de entrar na fila.
create function public.worker_attachment_purge_queue(p_limit integer default 100)
returns table (tenant_id uuid, id uuid, storage_key text)
language plpgsql security definer set search_path = '' as
$$
begin
  perform pg_catalog.set_config('app.attachment_op', 'on', true);
  update public.attachments a set status = 'removed', removed_at = now(), removed_reason = 'retenção vencida',
         file_name = 'removido', scanned_at = coalesce(a.scanned_at, now())
  where a.status <> 'removed' and a.retain_until < (now() at time zone 'America/Sao_Paulo')::date;
  perform pg_catalog.set_config('app.attachment_op', 'off', true);
  return query
    select a.tenant_id, a.id, a.storage_key from public.attachments a
    where a.status = 'removed' and a.purged_at is null
    order by a.removed_at, a.id
    limit least(greatest(coalesce(p_limit, 100), 1), 500);
end $$;

create function public.worker_attachment_purged(p_ids uuid[]) returns integer
language plpgsql security definer set search_path = '' as
$$
declare v integer;
begin
  -- a baixa também vale para quem já teve a exclusão atendida: é justamente o último passo dela
  perform pg_catalog.set_config('app.attachment_op', 'on', true);
  perform pg_catalog.set_config('app.erasing', 'on', true);
  update public.attachments set purged_at = now() where id = any (p_ids) and status = 'removed' and purged_at is null;
  get diagnostics v = row_count;
  perform pg_catalog.set_config('app.erasing', 'off', true);
  perform pg_catalog.set_config('app.attachment_op', 'off', true);
  return v;
end $$;

revoke all on function public.register_attachment(uuid, uuid, text, uuid, text, text, text, integer, text),
  public.customer_attachments(uuid, uuid), public.open_attachment(uuid, uuid), public.remove_attachment(uuid, uuid, text),
  public.worker_attachment_scan(uuid, uuid, boolean), public.worker_attachment_purge_queue(integer),
  public.worker_attachment_purged(uuid[]) from public, anon, authenticated, bortys_worker;
grant execute on function public.register_attachment(uuid, uuid, text, uuid, text, text, text, integer, text),
  public.customer_attachments(uuid, uuid), public.open_attachment(uuid, uuid), public.remove_attachment(uuid, uuid, text) to authenticated;
grant execute on function public.worker_attachment_scan(uuid, uuid, boolean), public.worker_attachment_purge_queue(integer),
  public.worker_attachment_purged(uuid[]) to bortys_worker;

-- A cópia da empresa leva os metadados dos anexos (sem a chave do arquivo no armazenamento).
create or replace function app.export_sections() returns table (section text, kind text, omit text[])
language sql immutable set search_path = '' as
$$
  select * from (values
    ('attachments', 'uuid', '{storage_key}'),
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
