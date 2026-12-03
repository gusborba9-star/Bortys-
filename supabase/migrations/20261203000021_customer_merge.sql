-- Onda 3, fatia 13: unir cadastros duplicados.
-- O que o mercado entrega: o CRM junta dois contatos reescrevendo o histórico de um no outro, sem volta, e perde o que
-- era de cada cadastro (consentimentos, ordens, conversas). Aqui a união é por vínculo: o cadastro repetido continua
-- inteiro e guardado, aponta para o que fica, e a ficha de quem fica passa a mostrar o histórico dos dois. Nada é
-- reescrito nem apagado (consentimentos e registros imutáveis seguem como foram gravados) e dá para desfazer.
-- A união respeita a carteira: só une quem enxerga os dois cadastros, e só da mesma empresa legal.

insert into public.permissions (code, description) values
  ('customers.merge', 'Unir cadastros duplicados de clientes');

alter table public.customers
  add column merged_into uuid,
  add column merged_at   timestamptz,
  add column merged_by   uuid,
  add constraint customers_merged_fk foreign key (tenant_id, merged_into) references public.customers (tenant_id, id),
  add constraint customers_merged_not_self check (merged_into is null or merged_into <> id),
  add constraint customers_merged_complete check ((merged_into is null) = (merged_at is null));
create index customers_merged_idx on public.customers (tenant_id, merged_into);

-- Só as funções de união mexem nas colunas da união: o aplicativo (papéis de cliente), mesmo com permissão de editar o
-- cliente, não consegue. As funções de união rodam como dono, e é por isso que passam; não há chave que o cliente possa ligar.
create function app.guard_merge() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if current_user not in ('authenticated', 'anon', 'bortys_worker') then return new; end if;
  if tg_op = 'INSERT' then
    if new.merged_into is not null or new.merged_at is not null or new.merged_by is not null then
      raise exception 'merge columns are managed by merge_customers' using errcode = '42501';
    end if;
  elsif new.merged_into is distinct from old.merged_into or new.merged_at is distinct from old.merged_at
        or new.merged_by is distinct from old.merged_by then
    raise exception 'merge columns are managed by merge_customers' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger b_guard_merge before insert or update on public.customers
  for each row execute function app.guard_merge();

create function app.require_merge(p_tenant uuid) returns void
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.merge');
  if not app.module_enabled(p_tenant, 'crm') then
    raise exception 'module crm is off' using errcode = '42501';
  end if;
end $$;
revoke all on function app.require_merge(uuid) from public, anon, authenticated;

-- Pares prováveis de duplicados que a pessoa enxerga (a RLS decide o que ela vê).
create function public.merge_candidates(p_tenant uuid)
returns table (a_id uuid, a_name text, b_id uuid, b_name text, reason text)
language plpgsql stable security invoker set search_path = '' as
$$
begin
  if not app.has_perm(p_tenant, 'customers.merge') then
    raise exception 'permission customers.merge required' using errcode = '42501';
  end if;
  return query
  select a.id, a.name, b.id, b.name,
         case when app.email_key(a.email) is not null and app.email_key(a.email) = app.email_key(b.email) then 'email'
              else 'phone_same_name' end
  from public.customers a
  join public.customers b
    on b.tenant_id = a.tenant_id and b.id > a.id and b.legal_entity_id = a.legal_entity_id
   and ((app.email_key(a.email) is not null and app.email_key(a.email) = app.email_key(b.email))
     or (app.phone_key(a.phone) is not null and app.phone_key(a.phone) = app.phone_key(b.phone)
         and app.name_key(a.name) = app.name_key(b.name)))
  where a.tenant_id = p_tenant and a.merged_into is null and b.merged_into is null
  order by a.name, b.name, a.id, b.id
  limit 100;
end $$;

create function public.merge_customers(p_tenant uuid, p_survivor uuid, p_duplicate uuid, p_reason text default null)
returns void
language plpgsql security definer set search_path = '' as
$$
declare
  s public.customers;
  d public.customers;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_merge(p_tenant);
  if p_survivor is null or p_duplicate is null or p_survivor = p_duplicate
     or length(coalesce(p_reason, '')) > 200 then
    raise exception 'invalid merge' using errcode = '22023';
  end if;
  if not app.can_see_customer(p_tenant, p_survivor) or not app.can_see_customer(p_tenant, p_duplicate) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  select * into s from public.customers where tenant_id = p_tenant and id = p_survivor for update;
  select * into d from public.customers where tenant_id = p_tenant and id = p_duplicate for update;
  if s.merged_into is not null or d.merged_into is not null or s.legal_entity_id <> d.legal_entity_id then
    raise exception 'these records cannot be merged' using errcode = '22023';
  end if;
  -- o que já estava unido ao repetido passa a apontar para quem fica; o que falta no cadastro de quem fica é preenchido
  update public.customers set merged_into = p_survivor where tenant_id = p_tenant and merged_into = p_duplicate;
  update public.customers
     set merged_into = p_survivor, merged_at = now(), merged_by = app.uid()
   where tenant_id = p_tenant and id = p_duplicate;
  update public.customers
     set phone = coalesce(nullif(btrim(phone), ''), d.phone), email = coalesce(nullif(btrim(email), ''), d.email)
   where tenant_id = p_tenant and id = p_survivor;
  -- quem respondia pelo repetido também responde por quem fica (o acompanhamento aparece na ficha de quem fica, sem mudar de dono)
  insert into public.customer_relationships (tenant_id, customer_id, membership_id, created_by)
  select p_tenant, p_survivor, r.membership_id, app.uid()
    from public.customer_relationships r where r.tenant_id = p_tenant and r.customer_id = p_duplicate
  on conflict do nothing;
  perform app.audit(p_tenant, 'customers_merged', 'customers', p_survivor::text, null,
    jsonb_build_object('duplicate', p_duplicate), left(p_reason, 200));
end $$;

create function public.unmerge_customer(p_tenant uuid, p_duplicate uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare d public.customers;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_merge(p_tenant);
  select * into d from public.customers where tenant_id = p_tenant and id = p_duplicate for update;
  if not found or d.merged_into is null or not app.can_see_customer(p_tenant, p_duplicate) then
    raise exception 'unknown merged record' using errcode = '22023';
  end if;
  update public.customers set merged_into = null, merged_at = null, merged_by = null
   where tenant_id = p_tenant and id = p_duplicate;
  perform app.audit(p_tenant, 'customers_unmerged', 'customers', p_duplicate::text, null,
    jsonb_build_object('was_merged_into', d.merged_into), null);
end $$;

-- Os cadastros unidos a um cliente (para a ficha dele).
create function public.customer_merged_records(p_tenant uuid, p_customer uuid)
returns table (id uuid, name text, merged_at timestamptz)
language plpgsql stable security invoker set search_path = '' as
$$
begin
  return query
  select c.id, c.name, c.merged_at from public.customers c
  where c.tenant_id = p_tenant and c.merged_into = p_customer
  order by c.merged_at desc, c.id limit 50;
end $$;

-- A importação não completa nem recria quem já foi unido a outro cadastro.
create or replace function public.customer_match(p_tenant uuid, p_rows jsonb)
returns table (ord integer, customer_id uuid, customer_name text, matched_by text)
language plpgsql stable security invoker set search_path = '' as
$$
begin
  if not app.has_perm(p_tenant, 'customers.import') then
    raise exception 'permission customers.import required' using errcode = '42501';
  end if;
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 1000 then
    raise exception 'at most 1000 rows per call' using errcode = '22023';
  end if;
  return query
    with r as (
      select o::integer as ord, x ->> 'name' as name, x ->> 'phone' as phone, x ->> 'email' as email
      from jsonb_array_elements(p_rows) with ordinality as e(x, o)
    ), hits as (
      select r.ord, c.id, c.name,
             case when app.email_key(r.email) is not null and app.email_key(c.email) = app.email_key(r.email) then 'email'
                  when app.phone_key(r.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone)
                       and app.name_key(c.name) = app.name_key(r.name) then 'phone_same_name'
                  when app.email_key(r.email) is null and app.phone_key(r.phone) is null then 'name_only'
                  else 'phone' end as by
      from r join public.customers c
        on c.tenant_id = p_tenant and c.merged_into is null
       and ((app.email_key(r.email) is not null and app.email_key(c.email) = app.email_key(r.email))
         or (app.phone_key(r.phone) is not null and app.phone_key(c.phone) = app.phone_key(r.phone))
         or (app.email_key(r.email) is null and app.phone_key(r.phone) is null
             and app.name_key(c.name) = app.name_key(r.name)
             and app.email_key(c.email) is null and app.phone_key(c.phone) is null))
    )
    select distinct on (h.ord) h.ord, h.id, h.name, h.by
    from hits h
    order by h.ord, case h.by when 'email' then 1 when 'phone_same_name' then 2 when 'name_only' then 3 else 4 end, h.name;
end $$;

-- A linha do tempo de quem ficou mostra também o histórico dos cadastros unidos a ele.
create or replace function public.customer_timeline(p_tenant uuid, p_customer uuid, p_before timestamptz default null, p_limit integer default 50)
returns table (at timestamptz, kind text, ref_id uuid, detail text, status text, amount_cents bigint, unit_id uuid)
language plpgsql stable security invoker set search_path = '' as
$$
declare v_limit integer := least(greatest(coalesce(p_limit, 50), 1), 200);
begin
  if not exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer) then
    return;
  end if;
  return query
  with grp as (
    select c.id from public.customers c where c.tenant_id = p_tenant and (c.id = p_customer or c.merged_into = p_customer)
  )
  select * from (
    select c.created_at, 'customer'::text, c.id, c.name, c.status, null::bigint, null::uuid
      from public.customers c where c.tenant_id = p_tenant and c.id in (select g.id from grp g)
    union all
    select r.created_at, 'responsible', r.membership_id, null, null, null::bigint, null::uuid
      from public.customer_relationships r where r.tenant_id = p_tenant and r.customer_id in (select g.id from grp g)
    union all
    select k.recorded_at, 'consent', k.id, k.purpose || ' / ' || k.channel, case when k.granted then 'granted' else 'denied' end, null::bigint, null::uuid
      from public.consent_records k where k.tenant_id = p_tenant and k.customer_id in (select g.id from grp g)
    union all
    select s.created_at, 'request', s.id, s.summary, s.status, null::bigint, s.unit_id
      from public.service_requests s where s.tenant_id = p_tenant and s.customer_id in (select g.id from grp g)
    union all
    select q.created_at, 'quote', q.id, q.currency, q.status, q.total_cents, q.unit_id
      from public.quotes q where q.tenant_id = p_tenant and q.customer_id in (select g.id from grp g)
    union all
    select b.starts_at, 'booking', b.id, null, b.status, null::bigint, b.unit_id
      from public.bookings b where b.tenant_id = p_tenant and b.customer_id in (select g.id from grp g)
    union all
    select w.created_at, 'work_order', w.id, null, w.status, null::bigint, w.unit_id
      from public.work_orders w where w.tenant_id = p_tenant and w.customer_id in (select g.id from grp g)
    union all
    select v.created_at, 'conversation', v.id, v.channel, v.status, null::bigint, v.unit_id
      from public.conversations v where v.tenant_id = p_tenant and v.customer_id in (select g.id from grp g)
  ) t (at, kind, ref_id, detail, status, amount_cents, unit_id)
  where p_before is null or t.at < p_before
  order by t.at desc, t.kind, t.ref_id
  limit v_limit;
end $$;

-- A ficha de quem permanece mostra também o acompanhamento dos cadastros unidos a ele.
create or replace function public.customer_followups(p_tenant uuid, p_customer uuid)
returns table (task_id uuid, plan_id uuid, plan_title text, plan_status text, title text, kind text, due_on date,
  status text, outcome text, note text, done_at timestamptz, mine boolean)
language plpgsql stable security definer set search_path = '' as
$$
declare v_member uuid := app.my_membership(p_tenant);
begin
  perform app.require_perm(p_tenant, 'followups.work');
  if not app.can_see_customer(p_tenant, p_customer) then return; end if;
  return query
  select t.id, t.plan_id, p.title, p.status, t.title, t.kind, t.due_on, t.status, t.outcome, t.note, t.done_at,
         t.assignee_id = v_member
  from public.care_tasks t
  left join public.care_plans p on p.tenant_id = t.tenant_id and p.id = t.plan_id
  where t.tenant_id = p_tenant
    and t.customer_id in (select c.id from public.customers c
                          where c.tenant_id = p_tenant and (c.id = p_customer or c.merged_into = p_customer))
  order by (t.status = 'open') desc, t.due_on desc, t.id
  limit 200;
end $$;

revoke all on function public.merge_candidates(uuid), public.merge_customers(uuid, uuid, uuid, text),
  public.unmerge_customer(uuid, uuid), public.customer_merged_records(uuid, uuid) from public, anon;
grant execute on function public.merge_candidates(uuid), public.merge_customers(uuid, uuid, uuid, text),
  public.unmerge_customer(uuid, uuid), public.customer_merged_records(uuid, uuid) to authenticated;
