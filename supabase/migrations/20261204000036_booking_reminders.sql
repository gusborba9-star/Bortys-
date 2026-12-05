-- Onda 4.1 / lembretes automáticos de agendamento por e-mail.
-- A empresa liga a função; o banco decide quem recebe e quando. Só sai lembrete de agendamento confirmado,
-- ao cliente que deu consentimento para avisos de serviço NO CANAL e-mail (consentimento vale por canal), que não
-- foi excluído. A regra é conferida de novo na hora de reservar o envio: consentimento retirado, cancelamento ou
-- exclusão entre o enfileirar e o enviar tiram o aviso da fila. O texto do lembrete leva só empresa e horário.
-- risco: a fila passa a guardar o e-mail do cliente; apagado junto com a exclusão e sem acesso do app.

alter table public.tenants add column booking_reminders boolean not null default false;

-- a fila serve a dois tipos de aviso: prazo de pedido (empresa) e lembrete de agendamento (cliente)
alter table public.email_queue drop constraint email_queue_kind_check;
alter table public.email_queue add constraint email_queue_kind_check check (kind in ('privacy_due', 'booking_reminder'));
alter table public.email_queue drop constraint email_queue_stage_check;
alter table public.email_queue add constraint email_queue_stage_check check (stage in ('soon', 'urgent', 'overdue', 'day_before'));
alter table public.email_queue drop constraint email_queue_to_scope_check;
alter table public.email_queue add constraint email_queue_to_scope_check check (to_scope in ('contact', 'owners', 'customer'));
-- o endereço acompanha o aviso a um contato ou a um cliente; o aviso aos proprietários não leva endereço
do $$
declare c record;
begin
  for c in select conname from pg_constraint
           where conrelid = 'public.email_queue'::regclass and contype = 'c'
             and pg_get_constraintdef(oid) like '%to_scope%contact%to_email IS NOT NULL%' loop
    execute format('alter table public.email_queue drop constraint %I', c.conname);
  end loop;
end $$;
alter table public.email_queue add constraint email_queue_email_scope_check
  check ((to_scope in ('contact', 'customer')) = (to_email is not null));
alter table public.email_queue alter column request_id drop not null;
alter table public.email_queue add column booking_id uuid;
alter table public.email_queue add constraint email_queue_booking_fkey
  foreign key (tenant_id, booking_id) references public.bookings (tenant_id, id) on delete cascade;
create index email_queue_booking_idx on public.email_queue (tenant_id, booking_id);
alter table public.email_queue add constraint email_queue_kind_ref_check check (
  (kind = 'privacy_due' and request_id is not null and booking_id is null and to_scope in ('contact', 'owners'))
  or (kind = 'booking_reminder' and booking_id is not null and request_id is null and to_scope = 'customer'
      and stage = 'day_before'));

create function public.set_company_booking_reminders(p_tenant uuid, p_on boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_old boolean;
begin
  if p_on is null then raise exception 'invalid value' using errcode = '22023'; end if;
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'company.legal');
  select booking_reminders into v_old from public.tenants where id = p_tenant for update;
  if not found then raise exception 'unknown company' using errcode = '22023'; end if;
  if v_old = p_on then return; end if;
  update public.tenants set booking_reminders = p_on where id = p_tenant;
  perform app.audit(p_tenant, 'company_booking_reminders_set', 'tenants', p_tenant::text, null,
    jsonb_build_object('on', p_on), 'lembretes de agendamento por e-mail');
end $$;

-- um lembrete é válido enquanto a empresa mantém ligado, o agendamento está confirmado e no futuro,
-- o cliente tem e-mail (a exclusão só passa sem agendamento aberto e apaga o e-mail) e o último consentimento dele para e-mail é concedido
create function app.reminder_valid(p_tenant uuid, p_booking uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select exists (
    select 1
    from public.bookings b
    join public.tenants t on t.id = b.tenant_id
    join public.customers c on c.tenant_id = b.tenant_id and c.id = b.customer_id
    where b.tenant_id = p_tenant and b.id = p_booking
      and t.booking_reminders
      and b.status = 'confirmed' and b.starts_at > now()
      and c.email is not null
      and coalesce((select r.granted from public.consent_records r
                    where r.tenant_id = c.tenant_id and r.customer_id = c.id
                      and r.purpose = 'service_updates' and r.channel = 'email'
                    order by r.recorded_at desc, r.id desc limit 1), false)
  );
$$;
revoke all on function app.reminder_valid(uuid, uuid) from public, anon, authenticated, bortys_worker;

-- enfileira, uma vez por agendamento, o lembrete de quem tem agendamento nas próximas 24 h (e daqui a mais de 1 h)
create function app.queue_booking_reminders() returns int
language plpgsql security definer set search_path = '' as
$$
declare
  r record;
  v_n int := 0;
begin
  for r in select b.tenant_id, b.id, c.email
           from public.bookings b
           join public.customers c on c.tenant_id = b.tenant_id and c.id = b.customer_id
           where b.status = 'confirmed' and b.starts_at > now() + interval '1 hour'
             and b.starts_at <= now() + interval '24 hours'
           order by b.starts_at, b.id loop
    if not app.reminder_valid(r.tenant_id, r.id) then continue; end if;
    insert into public.email_queue (tenant_id, kind, stage, booking_id, to_scope, to_email, dedupe_key)
    values (r.tenant_id, 'booking_reminder', 'day_before', r.id, 'customer', r.email, 'booking_reminder:' || r.id::text)
    on conflict (dedupe_key) do nothing;
    if found then v_n := v_n + 1; end if;
  end loop;
  return v_n;
end $$;
revoke all on function app.queue_booking_reminders() from public, anon, authenticated, bortys_worker;

-- exclusão do cliente: o e-mail dele sai da fila (enviado ou não)
create function app.scrub_reminders() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  delete from public.email_queue q
  using public.bookings b
  where q.kind = 'booking_reminder' and q.tenant_id = new.tenant_id
    and b.tenant_id = q.tenant_id and b.id = q.booking_id and b.customer_id = new.id;
  return null;
end $$;
revoke all on function app.scrub_reminders() from public, anon, authenticated;
create trigger customers_scrub_reminders after update of erased_at on public.customers
  for each row when (old.erased_at is null and new.erased_at is not null)
  execute function app.scrub_reminders();

-- endereços dos proprietários ativos da empresa (a conta mora no serviço de autenticação; sem ele, lista vazia)
create function app.owner_emails(p_tenant uuid) returns text[]
language plpgsql stable security definer set search_path = '' as
$$
declare v text[];
begin
  if to_regclass('auth.users') is null then return '{}'; end if;
  execute $q$
    select coalesce(array_agg(distinct lower(u.email)) filter (where u.email is not null), '{}')
    from public.memberships m
    join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id and a.unit_id is null
    join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id and r.is_owner
    join auth.users u on u.id = m.user_id
    where m.tenant_id = $1 and m.status = 'active' and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now())
  $q$ into v using p_tenant;
  return v;
end $$;
revoke all on function app.owner_emails(uuid) from public, anon, authenticated, bortys_worker;

-- trabalhador: devolve também o horário e os destinatários; lembrete que deixou de valer sai da fila antes de ser reservado
drop function public.worker_claim_emails(int, int);
create function public.worker_claim_emails(p_limit int, p_lease_seconds int default 120)
returns table (id uuid, tenant_id uuid, tenant_name text, kind text, stage text, to_scope text, to_email text, lease_token uuid, starts_at timestamptz, recipients text[])
language plpgsql security definer set search_path = '' as
$$
begin
  update public.email_queue set status = 'failed', last_error = coalesce(last_error, 'lease expired'), lease_token = null, locked_until = null
  where status = 'sending' and locked_until < now() and attempts >= 6;
  update public.email_queue q set status = 'failed', last_error = 'no longer valid', lease_token = null, locked_until = null
  where q.kind = 'booking_reminder' and q.status in ('pending', 'sending')
    and (q.status = 'pending' or q.locked_until < now())
    and not app.reminder_valid(q.tenant_id, q.booking_id);
  return query
  update public.email_queue q
  set status = 'sending', attempts = q.attempts + 1, lease_token = gen_random_uuid(),
      locked_until = now() + make_interval(secs => least(greatest(p_lease_seconds, 1), 3600))
  where q.id in (
    select c.id from public.email_queue c
    where ((c.status = 'pending' and c.next_attempt_at <= now()) or (c.status = 'sending' and c.locked_until < now()))
    order by c.created_at, c.id
    limit least(greatest(p_limit, 0), 100)
    for update skip locked)
  returning q.id, q.tenant_id, (select t.name from public.tenants t where t.id = q.tenant_id), q.kind, q.stage,
            q.to_scope, q.to_email, q.lease_token,
            (select b.starts_at from public.bookings b where b.tenant_id = q.tenant_id and b.id = q.booking_id),
            case when q.to_scope = 'owners' then app.owner_emails(q.tenant_id) else array[q.to_email] end;
end $$;
revoke all on function public.worker_claim_emails(int, int) from public, anon, authenticated;
grant execute on function public.worker_claim_emails(int, int) to bortys_worker;

revoke all on function public.set_company_booking_reminders(uuid, boolean) from public, anon;
grant execute on function public.set_company_booking_reminders(uuid, boolean) to authenticated;

do $$
begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.unschedule(jobid) from cron.job where jobname = 'bortys-booking-reminders';
    perform cron.schedule('bortys-booking-reminders', '*/15 * * * *', 'select app.queue_booking_reminders()');
  end if;
end $$;
