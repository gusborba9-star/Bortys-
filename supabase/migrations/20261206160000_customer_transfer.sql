-- Onda 4.1 (TCC), T-9: passar um cliente de um profissional para outro, de uma vez e com histórico.
-- O que o mercado entrega: trocar o «dono do registro» é editar um campo, sem motivo, sem rastro e sem levar as tarefas abertas.
-- O que o Bortys entrega: a transferência é uma operação só (entra o novo, sai o antigo, o cliente nunca fica sem responsável),
-- exige motivo de lista fechada, leva as tarefas abertas de acompanhamento, deixa histórico imutável visível a quem enxerga
-- o cliente e entra na cópia da empresa.
--
-- risco: tabela e função novas; app.export_sections() é recriada só com uma seção a mais.

create table public.customer_transfers (
  tenant_id       uuid not null,
  id              uuid not null default gen_random_uuid(),
  customer_id     uuid not null,
  from_membership uuid not null,
  to_membership   uuid not null,
  reason          text not null check (reason in ('absence', 'specialty', 'workload', 'request', 'leaving', 'other')),
  note            text check (note is null or (btrim(note) <> '' and length(note) <= 300)),
  tasks_moved     integer not null check (tasks_moved >= 0),
  created_by      uuid not null,
  created_at      timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, from_membership) references public.memberships (tenant_id, id),
  foreign key (tenant_id, to_membership) references public.memberships (tenant_id, id),
  check (from_membership <> to_membership)
);
create index customer_transfers_customer_idx on public.customer_transfers (tenant_id, customer_id, created_at desc);
create index customer_transfers_from_idx on public.customer_transfers (tenant_id, from_membership);
create index customer_transfers_to_idx on public.customer_transfers (tenant_id, to_membership);

alter table public.customer_transfers enable row level security;
revoke all on public.customer_transfers from public, anon, authenticated, bortys_worker;
grant select on public.customer_transfers to authenticated;
create policy read on public.customer_transfers for select to authenticated
  using (tenant_id = any ((select app.shared_tenants())::uuid[])
         or (tenant_id, customer_id) in (select p.tenant_id, p.customer_id from app.my_portfolio() p));
-- Só de acrescentar. Única exceção: ao apagar o titular, a observação livre (que pode citá-lo) é zerada.
create function app.guard_transfer_change() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'UPDATE' and coalesce(pg_catalog.current_setting('app.erasing', true), '') = 'on'
     and new.note is null
     and (new.tenant_id, new.id, new.customer_id, new.from_membership, new.to_membership, new.reason, new.tasks_moved, new.created_by, new.created_at)
         is not distinct from
         (old.tenant_id, old.id, old.customer_id, old.from_membership, old.to_membership, old.reason, old.tasks_moved, old.created_by, old.created_at) then
    return new;
  end if;
  raise exception '% is append-only', tg_table_name using errcode = '42501';
end $$;
create trigger transfers_append_only before update or delete on public.customer_transfers
  for each row execute function app.guard_transfer_change();
create trigger b_guard_erased before insert or update or delete on public.customer_transfers
  for each row execute function app.guard_erased();
create function app.scrub_transfer_notes() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  update public.customer_transfers set note = null
  where tenant_id = new.tenant_id and customer_id = new.id and note is not null;
  return null;
end $$;
revoke all on function app.scrub_transfer_notes() from public, anon, authenticated;
create trigger scrub_transfer_notes after update of erased_at on public.customers
  for each row when (old.erased_at is null and new.erased_at is not null) execute function app.scrub_transfer_notes();
create trigger no_truncate before truncate on public.customer_transfers
  for each statement execute function app.forbid_change();
create trigger zz_audit after insert on public.customer_transfers
  for each row execute function app.audit_row('keys');

-- Passa o cliente de p_from para p_to. Quem pode: o próprio p_from (passa a sua ficha) ou quem tem a guarda (customers.custody).
-- Devolve quantas tarefas abertas de acompanhamento foram junto.
create function public.transfer_customer(p_tenant uuid, p_customer uuid, p_from uuid, p_to uuid, p_reason text, p_note text default null)
returns integer
language plpgsql security definer set search_path = '' as
$$
declare
  v_me uuid; v_note text := nullif(btrim(p_note), ''); v_moved integer;
begin
  perform app.lock_tenant(p_tenant);
  if (select t.customer_visibility from public.tenants t where t.id = p_tenant) <> 'by_professional' then
    raise exception 'this company shares its customers' using errcode = '22023';
  end if;
  if p_reason is null or p_reason not in ('absence', 'specialty', 'workload', 'request', 'leaving', 'other') then
    raise exception 'invalid reason' using errcode = '22023';
  end if;
  if v_note is not null and length(v_note) > 300 then
    raise exception 'note too long' using errcode = '22023';
  end if;
  if p_from is null or p_to is null or p_from = p_to then
    raise exception 'choose two different people' using errcode = '22023';
  end if;
  v_me := app.my_membership(p_tenant);
  if not ((v_me is not null and v_me = p_from) or app.has_perm(p_tenant, 'customers.custody')) then
    raise exception 'only the responsible person or custody may transfer' using errcode = '42501';
  end if;
  if not exists (select 1 from public.customers c
                 where c.tenant_id = p_tenant and c.id = p_customer and c.merged_into is null) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if not exists (select 1 from public.customer_relationships r
                 where r.tenant_id = p_tenant and r.customer_id = p_customer and r.membership_id = p_from) then
    raise exception 'that person is not responsible for this customer' using errcode = '22023';
  end if;
  if not exists (select 1 from public.memberships m
                 where m.tenant_id = p_tenant and m.id = p_to and m.status = 'active'
                   and m.user_id is not null and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now())) then
    raise exception 'unknown or inactive membership' using errcode = '22023';
  end if;
  if not exists (select 1 from public.role_assignments a
                 join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
                 where a.tenant_id = p_tenant and a.membership_id = p_to
                   and (r.is_owner or exists (select 1 from public.role_permissions rp
                        where rp.tenant_id = r.tenant_id and rp.role_id = r.id
                          and rp.permission_code = 'customers.read'))) then
    raise exception 'that person cannot work with customers' using errcode = '22023';
  end if;
  insert into public.customer_relationships (tenant_id, customer_id, membership_id, created_by)
  values (p_tenant, p_customer, p_to, app.uid()) on conflict do nothing;
  delete from public.customer_relationships
  where tenant_id = p_tenant and customer_id = p_customer and membership_id = p_from;
  update public.care_tasks t set assignee_id = p_to
  where t.tenant_id = p_tenant and t.customer_id = p_customer and t.status = 'open' and t.assignee_id = p_from;
  get diagnostics v_moved = row_count;
  insert into public.customer_transfers (tenant_id, customer_id, from_membership, to_membership, reason, note, tasks_moved, created_by)
  values (p_tenant, p_customer, p_from, p_to, p_reason, v_note, v_moved, app.uid());
  perform app.audit(p_tenant, 'customer_transferred', 'customers', p_customer::text, null,
    jsonb_build_object('from', p_from, 'to', p_to, 'reason', p_reason, 'tasks', v_moved), 'cliente passado a outro profissional');
  return v_moved;
end $$;
revoke all on function public.transfer_customer(uuid, uuid, uuid, uuid, text, text) from public, anon;
grant execute on function public.transfer_customer(uuid, uuid, uuid, uuid, text, text) to authenticated;

-- A cópia da empresa passa a levar o histórico de transferências.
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
    ('tenant_limits', 'row', '{}'),
    ('tenant_modules', 'row', '{}'),
    ('unit_closures', 'uuid', '{}'),
    ('units', 'uuid', '{}'),
    ('work_orders', 'uuid', '{}')
  ) as s(section, kind, omit)
$$;
