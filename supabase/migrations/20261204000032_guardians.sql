-- J1c: dependentes. Menor de 18 anos e adulto sob curatela só usam o canal depois que o responsável
-- declara, sob as penas da lei, quem é (nome, CPF, contato, data, hora, IP e conta). Aos 18 anos o acesso
-- do responsável acaba, o histórico fica e o canal só volta quando o jovem ativa a própria conta e dá os próprios
-- consentimentos. Adulto sob curatela judicial mantém o responsável (curador); adulto sem curatela decide por si.
-- risco: troca a restrição de tipo de evento do canal (channel_events_kind_check) para aceitar `guardian`; nenhuma linha existente a viola.
-- risco: gatilhos novos só LEEM outras tabelas e barram; a rotina de maioridade só escreve na tabela nova, em vínculos e em consentimentos.

alter table public.channel_events drop constraint channel_events_kind_check;
alter table public.channel_events add constraint channel_events_kind_check
  check (kind in ('linked', 'report', 'consent', 'unlinked', 'revoked', 'reply', 'transfer', 'hold', 'confirm', 'checkin', 'answer', 'closure', 'guardian'));

alter table public.customers
  add column legal_representation boolean not null default false;

-- Data de nascimento e representação legal só mudam pelas funções (que exigem a permissão certa e encerram o responsável).
create function app.guard_dependent_columns() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if current_user not in ('authenticated', 'anon', 'bortys_worker') then return new; end if;
  if tg_op = 'INSERT' then
    if new.legal_representation or new.birth_date is not null then
      raise exception 'dependent columns are managed by functions' using errcode = '42501';
    end if;
  elsif new.legal_representation is distinct from old.legal_representation or new.birth_date is distinct from old.birth_date then
    raise exception 'dependent columns are managed by functions' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger b_guard_dependent before insert or update on public.customers
  for each row execute function app.guard_dependent_columns();

-- ───────────── CPF ─────────────
create function app.cpf_valid(p text) returns boolean
language plpgsql immutable set search_path = '' as
$$
declare
  d int[] := '{}';
  i int; s int; r int;
begin
  if p is null or p !~ '^[0-9]{11}$' or p ~ '^(.)\1{10}$' then
    return false;
  end if;
  for i in 1..11 loop
    d[i] := substr(p, i, 1)::int;
  end loop;
  s := 0;
  for i in 1..9 loop s := s + d[i] * (11 - i); end loop;
  r := (s * 10) % 11;
  if r = 10 then r := 0; end if;
  if r <> d[10] then return false; end if;
  s := 0;
  for i in 1..10 loop s := s + d[i] * (12 - i); end loop;
  r := (s * 10) % 11;
  if r = 10 then r := 0; end if;
  return r = d[11];
end $$;
revoke all on function app.cpf_valid(text) from public, anon, authenticated;

-- ───────────── declaração do responsável ─────────────
create table public.customer_guardians (
  tenant_id   uuid not null,
  id          uuid not null default gen_random_uuid(),
  customer_id uuid not null,
  link_id     uuid not null,
  relation    text not null check (relation in ('parent', 'legal_guardian', 'curator')),
  name        text not null check (length(btrim(name)) between 3 and 120),
  cpf         text check (cpf ~ '^[0-9]{11}$'),
  contact     text check (length(btrim(contact)) between 3 and 120),
  case_ref    text check (length(btrim(case_ref)) between 3 and 80),
  declaration_version text not null check (length(declaration_version) between 1 and 40),
  declared_at timestamptz not null default now(),
  declared_ip inet not null,
  declared_by uuid not null,
  status      text not null default 'active' check (status in ('active', 'ended')),
  ended_at    timestamptz,
  ended_reason text check (ended_reason in ('adult', 'revoked', 'replaced', 'erased')),
  checked_at  timestamptz,
  checked_by  uuid,
  primary key (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id),
  constraint customer_guardians_ended_matches check ((status = 'ended') = (ended_at is not null) and (status = 'ended') = (ended_reason is not null)),
  constraint customer_guardians_active_complete check (status <> 'active' or (cpf is not null and contact is not null)),
  constraint customer_guardians_curator_case check (relation <> 'curator' or case_ref is not null),
  constraint customer_guardians_checked_pair check ((checked_at is null) = (checked_by is null))
);
create unique index customer_guardians_one_active_idx on public.customer_guardians (tenant_id, customer_id) where status = 'active';
create index customer_guardians_customer_idx on public.customer_guardians (tenant_id, customer_id, declared_at desc);
create index customer_guardians_link_idx on public.customer_guardians (tenant_id, link_id);
alter table public.customer_guardians enable row level security;
revoke all on public.customer_guardians from public, anon, authenticated, bortys_worker;
create trigger zz_rate_guard after insert on public.customer_guardians for each row execute function app.guard_rate('20');
create trigger b_guard_erased before insert or update or delete on public.customer_guardians
  for each row execute function app.guard_erased();

-- ───────────── quem é dependente ─────────────
create function app.customer_dependent(p_tenant uuid, p_customer uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select coalesce((select c.legal_representation
                       or (c.birth_date is not null and (c.birth_date + interval '18 years')::date > (now() at time zone 'America/Sao_Paulo')::date)
                   from public.customers c where c.tenant_id = p_tenant and c.id = p_customer), false);
$$;
revoke all on function app.customer_dependent(uuid, uuid) from public, anon, authenticated;

create function app.guard_guardian() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  if app.customer_dependent(new.tenant_id, new.customer_id)
     and not exists (select 1 from public.customer_guardians g
                     where g.tenant_id = new.tenant_id and g.customer_id = new.customer_id and g.status = 'active') then
    raise exception 'guardian declaration required' using errcode = '42501';
  end if;
  return new;
end $$;
revoke all on function app.guard_guardian() from public, anon, authenticated;

create trigger customer_reports_guardian before insert on public.customer_reports
  for each row execute function app.guard_guardian();
create trigger channel_checkins_guardian before update on public.channel_checkins
  for each row when (old.answered_at is null and new.answered_at is not null)
  execute function app.guard_guardian();

-- ───────────── encerrar a guarda (maioridade, fim da curatela, troca) ─────────────
-- Encerra a declaração ativa, derruba o acesso de quem a fez e retira os consentimentos que ele deu:
-- o titular precisa dar os próprios. O histórico do cadastro continua.
create function app.end_guardianship(p_tenant uuid, p_customer uuid, p_reason text) returns boolean
language plpgsql security definer set search_path = '' as
$$
declare
  g public.customer_guardians;
  c public.customers;
  l public.customer_links;
begin
  select * into g from public.customer_guardians where tenant_id = p_tenant and customer_id = p_customer and status = 'active' for update;
  if not found then return false; end if;
  select * into c from public.customers where tenant_id = p_tenant and id = p_customer;
  update public.customer_guardians set status = 'ended', ended_at = now(), ended_reason = p_reason where tenant_id = p_tenant and id = g.id;
  select * into l from public.customer_links where tenant_id = p_tenant and id = g.link_id;
  if p_reason <> 'replaced' then
    with ended as (
      update public.customer_links set status = 'revoked', ended_at = now()
      where tenant_id = p_tenant and customer_id = p_customer and status = 'active' and user_id is not distinct from l.user_id
      returning id)
    insert into public.channel_events (tenant_id, link_id, kind, detail) select p_tenant, e.id, 'revoked', p_reason from ended e;
    insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin, recorded_by)
    select p_tenant, c.legal_entity_id, c.id, k.purpose, k.channel, 'guardian-end-1', false, 'fim da representação legal', app.uid()
    from (select distinct on (x.purpose, x.channel) x.purpose, x.channel, x.granted
          from public.consent_records x where x.tenant_id = p_tenant and x.customer_id = p_customer
          order by x.purpose, x.channel, x.recorded_at desc, x.id desc) k
    where k.granted;
  end if;
  perform app.audit(p_tenant, 'guardian_ended', 'customer_guardians', g.id::text, null,
    jsonb_build_object('customer', p_customer, 'reason', p_reason, 'relation', g.relation), 'representação legal encerrada');
  return true;
end $$;
revoke all on function app.end_guardianship(uuid, uuid, text) from public, anon, authenticated;

-- Maioridade: roda todo dia (pg_cron, quando existir) ou por quem atende os titulares. Curador não entra.
create function app.process_adulthood(p_tenant uuid default null) returns int
language plpgsql security definer set search_path = '' as
$$
declare
  g record;
  v_n int := 0;
begin
  for g in select x.tenant_id, x.customer_id from public.customer_guardians x
           join public.customers c on c.tenant_id = x.tenant_id and c.id = x.customer_id
           where x.status = 'active' and x.relation in ('parent', 'legal_guardian')
             and c.legal_representation = false and c.erased_at is null and c.birth_date is not null
             and (c.birth_date + interval '18 years')::date <= (now() at time zone 'America/Sao_Paulo')::date
             and (p_tenant is null or x.tenant_id = p_tenant)
           order by x.tenant_id, x.customer_id loop
    if app.end_guardianship(g.tenant_id, g.customer_id, 'adult') then
      v_n := v_n + 1;
    end if;
  end loop;
  return v_n;
end $$;
revoke all on function app.process_adulthood(uuid) from public, anon, authenticated;

do $$
begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.unschedule(jobid) from cron.job where jobname = 'bortys-adulthood';
    perform cron.schedule('bortys-adulthood', '10 6 * * *', 'select app.process_adulthood()');
  end if;
end $$;

create function public.run_adulthood(p_tenant uuid) returns int
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'privacy.manage');
  perform app.lock_tenant(p_tenant);
  return app.process_adulthood(p_tenant);
end $$;

-- ───────────── a empresa ─────────────
create function public.set_customer_birth_date(p_tenant uuid, p_customer uuid, p_birth date) returns void
language plpgsql security definer set search_path = '' as
$$
declare c public.customers;
begin
  perform app.require_perm(p_tenant, 'customers.write');
  perform app.lock_tenant(p_tenant);
  select * into c from public.customers where tenant_id = p_tenant and id = p_customer and erased_at is null and merged_into is null;
  if not found or not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if p_birth is null or p_birth < date '1900-01-01' or p_birth > (now() at time zone 'America/Sao_Paulo')::date then
    raise exception 'invalid birth date' using errcode = '22023';
  end if;
  if c.birth_date is not null and c.birth_date <> p_birth then
    perform app.require_perm(p_tenant, 'privacy.manage');  -- corrigir uma data já registrada é de quem atende os titulares
  end if;
  if c.birth_date is not distinct from p_birth then return; end if;
  update public.customers set birth_date = p_birth where tenant_id = p_tenant and id = p_customer;
  perform app.audit(p_tenant, 'customer_birth_date_set', 'customers', p_customer::text, null,
    jsonb_build_object('corrected', c.birth_date is not null), 'data de nascimento registrada');
end $$;

create function public.mark_legal_representation(p_tenant uuid, p_customer uuid, p_on boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare c public.customers;
begin
  perform app.require_perm(p_tenant, 'customers.write');
  perform app.lock_tenant(p_tenant);
  select * into c from public.customers where tenant_id = p_tenant and id = p_customer and erased_at is null and merged_into is null;
  if not found or not app.can_see_customer(p_tenant, p_customer) or p_on is null then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if c.legal_representation = p_on then return; end if;
  if not p_on then
    perform app.require_perm(p_tenant, 'privacy.manage');  -- tirar a curatela exige quem atende os titulares
  end if;
  update public.customers set legal_representation = p_on where tenant_id = p_tenant and id = p_customer;
  if not p_on then
    perform app.end_guardianship(p_tenant, p_customer, 'revoked');
  end if;
  perform app.audit(p_tenant, 'legal_representation_set', 'customers', p_customer::text, null,
    jsonb_build_object('on', p_on), 'adulto sob curatela / representação legal');
end $$;

create function public.confirm_guardian_document(p_tenant uuid, p_guardian uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare g public.customer_guardians;
begin
  perform app.require_perm(p_tenant, 'customers.write');
  perform app.lock_tenant(p_tenant);
  select * into g from public.customer_guardians where tenant_id = p_tenant and id = p_guardian and status = 'active' for update;
  if not found or not app.can_see_customer(p_tenant, g.customer_id) then
    raise exception 'unknown guardian' using errcode = '22023';
  end if;
  update public.customer_guardians set checked_at = now(), checked_by = app.my_membership(p_tenant) where tenant_id = p_tenant and id = g.id;
  perform app.audit(p_tenant, 'guardian_document_checked', 'customer_guardians', g.id::text, null,
    jsonb_build_object('customer', g.customer_id, 'relation', g.relation), 'documento do responsável conferido na recepção');
end $$;

create function public.end_guardianship(p_tenant uuid, p_customer uuid) returns void
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'privacy.manage');
  perform app.lock_tenant(p_tenant);
  if not exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer and c.erased_at is null)
     or not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if not app.end_guardianship(p_tenant, p_customer, 'revoked') then
    raise exception 'no active guardian' using errcode = '22023';
  end if;
end $$;

create function public.customer_guardians_list(p_tenant uuid, p_customer uuid)
returns table (guardian_id uuid, relation text, name text, cpf_masked text, contact text, case_ref text, status text,
               declared_at timestamptz, checked_at timestamptz, ended_at timestamptz, ended_reason text)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.read');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
  select g.id, g.relation, g.name, case when g.cpf is null then null else '***.***.***-' || right(g.cpf, 2) end, g.contact, g.case_ref,
         g.status, g.declared_at, g.checked_at, g.ended_at, g.ended_reason
  from public.customer_guardians g
  where g.tenant_id = p_tenant and g.customer_id = p_customer
  order by g.declared_at desc, g.id limit 20;
end $$;

create function public.adulthood_notices(p_tenant uuid)
returns table (customer_id uuid, customer_name text, turns_on date, days_left int)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'customers.read');
  return query
  select c.id, c.name, (c.birth_date + interval '18 years')::date,
         ((c.birth_date + interval '18 years')::date - (now() at time zone 'America/Sao_Paulo')::date)
  from public.customer_guardians g
  join public.customers c on c.tenant_id = g.tenant_id and c.id = g.customer_id
  where g.tenant_id = p_tenant and g.status = 'active' and g.relation in ('parent', 'legal_guardian')
    and c.legal_representation = false and c.erased_at is null and c.birth_date is not null
    and (c.birth_date + interval '18 years')::date - (now() at time zone 'America/Sao_Paulo')::date between 0 and 30
    and app.can_see_customer(p_tenant, c.id)
  order by 3, c.name limit 200;
end $$;

-- ───────────── o responsável, no canal ─────────────
create function public.declare_guardian(p_link uuid, p_name text, p_cpf text, p_contact text, p_relation text,
                                        p_ip inet, p_birth date default null, p_case_ref text default null,
                                        p_version text default 'decl-1') returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  c public.customers;
  v_name text := btrim(coalesce(p_name, ''));
  v_contact text := btrim(coalesce(p_contact, ''));
  v_case text := nullif(btrim(coalesce(p_case_ref, '')), '');
  v_cpf text := regexp_replace(coalesce(p_cpf, ''), '[^0-9]', '', 'g');
  v_birth date;
  v_minor boolean;
  v_id uuid;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  select * into c from public.customers where tenant_id = l.tenant_id and id = l.customer_id for update;
  if length(v_name) not between 3 and 120 or length(v_contact) not between 3 and 120 or not app.cpf_valid(v_cpf)
     or p_relation is null or p_relation not in ('parent', 'legal_guardian', 'curator')
     or p_ip is null or p_version is null or length(p_version) not between 1 and 40
     or (v_case is not null and length(v_case) not between 3 and 80)
     or (p_relation = 'curator' and v_case is null) then
    raise exception 'invalid declaration' using errcode = '22023';
  end if;
  v_birth := coalesce(c.birth_date, p_birth);
  if p_birth is not null and c.birth_date is not null and p_birth <> c.birth_date then
    raise exception 'invalid declaration' using errcode = '22023';
  end if;
  if v_birth is not null and (v_birth < date '1900-01-01' or v_birth > (now() at time zone 'America/Sao_Paulo')::date) then
    raise exception 'invalid declaration' using errcode = '22023';
  end if;
  v_minor := v_birth is not null and (v_birth + interval '18 years')::date > (now() at time zone 'America/Sao_Paulo')::date;
  -- só quem é dependente tem responsável: menor, ou adulto marcado pela empresa como sob curatela
  if not (v_minor or c.legal_representation) then
    raise exception 'not a dependent' using errcode = '22023';
  end if;
  if not v_minor and p_relation <> 'curator' then
    raise exception 'invalid declaration' using errcode = '22023';
  end if;
  if c.birth_date is null and v_birth is not null then
    update public.customers set birth_date = v_birth where tenant_id = l.tenant_id and id = c.id;
  end if;
  update public.customer_guardians set status = 'ended', ended_at = now(), ended_reason = 'replaced'
  where tenant_id = l.tenant_id and customer_id = c.id and status = 'active';
  insert into public.customer_guardians (tenant_id, customer_id, link_id, relation, name, cpf, contact, case_ref,
                                         declaration_version, declared_ip, declared_by)
  values (l.tenant_id, c.id, l.id, p_relation, v_name, v_cpf, v_contact, v_case, p_version, p_ip, app.uid())
  returning id into v_id;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (l.tenant_id, l.id, 'guardian', p_relation);
  perform app.audit(l.tenant_id, 'guardian_declared', 'customer_guardians', v_id::text, null,
    jsonb_build_object('customer', c.id, 'relation', p_relation, 'version', p_version), 'declaração do responsável legal');
  return v_id;
end $$;

create function public.my_channel_guardianship(p_link uuid)
returns table (dependent boolean, guardian_active boolean, relation text, declared_at timestamptz, turns_adult_on date,
               days_left int, notice boolean, needs_declaration boolean)
language plpgsql stable security definer set search_path = '' as
$$
declare
  l public.customer_links;
  c public.customers;
  g public.customer_guardians;
  v_today date := (now() at time zone 'America/Sao_Paulo')::date;
  v_dep boolean;
  v_on date;
begin
  l := app.my_active_link(p_link);
  select * into c from public.customers where tenant_id = l.tenant_id and id = l.customer_id;
  select * into g from public.customer_guardians where tenant_id = l.tenant_id and customer_id = l.customer_id and status = 'active';
  v_dep := app.customer_dependent(l.tenant_id, l.customer_id);
  v_on := case when c.birth_date is not null and not c.legal_representation then (c.birth_date + interval '18 years')::date end;
  return query select v_dep, g.id is not null, g.relation, g.declared_at,
    v_on, case when v_on is null then null else v_on - v_today end,
    (g.id is not null and g.relation in ('parent', 'legal_guardian') and v_on is not null and v_on - v_today between 0 and 30),
    (v_dep and g.id is null);
end $$;

-- ───────────── exclusão: o que é pessoal do responsável sai, a prova da declaração fica ─────────────
create function app.scrub_guardians() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  update public.customer_guardians
  set cpf = null, contact = null, case_ref = null,
      status = 'ended', ended_at = coalesce(ended_at, now()), ended_reason = coalesce(ended_reason, 'erased')
  where tenant_id = new.tenant_id and customer_id = new.id and (cpf is not null or contact is not null or case_ref is not null or status = 'active');
  return null;
end $$;
revoke all on function app.scrub_guardians() from public, anon, authenticated;
create trigger customers_scrub_guardians after update of erased_at on public.customers
  for each row when (old.erased_at is null and new.erased_at is not null)
  execute function app.scrub_guardians();

-- ───────────── permissões de execução ─────────────
revoke all on function public.run_adulthood(uuid), public.set_customer_birth_date(uuid, uuid, date),
  public.mark_legal_representation(uuid, uuid, boolean), public.confirm_guardian_document(uuid, uuid),
  public.end_guardianship(uuid, uuid), public.customer_guardians_list(uuid, uuid), public.adulthood_notices(uuid),
  public.declare_guardian(uuid, text, text, text, text, inet, date, text, text), public.my_channel_guardianship(uuid)
  from public, anon;
grant execute on function public.run_adulthood(uuid), public.set_customer_birth_date(uuid, uuid, date),
  public.mark_legal_representation(uuid, uuid, boolean), public.confirm_guardian_document(uuid, uuid),
  public.end_guardianship(uuid, uuid), public.customer_guardians_list(uuid, uuid), public.adulthood_notices(uuid),
  public.declare_guardian(uuid, text, text, text, text, inet, date, text, text), public.my_channel_guardianship(uuid)
  to authenticated;
