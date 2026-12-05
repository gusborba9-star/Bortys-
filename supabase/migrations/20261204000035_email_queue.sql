-- Onda 4 / J3: fila de avisos por e-mail dos prazos de pedidos dos titulares.
-- Hoje o aviso só aparece dentro do app. Esta fila deixa o aviso pronto para sair por e-mail assim que houver domínio
-- e provedor: o banco decide quem, quando e qual aviso; quem envia é um trabalhador fora do banco, com chave própria.
-- O aviso é genérico: só a etapa (dia 10, dia 14, vencido) e o nome da empresa. Nunca nome, pedido ou dado do titular.
-- risco: a fila guarda endereço de e-mail; fica fechada ao app e só o trabalhador de envio a lê, por funções.

create table public.email_queue (
  tenant_id   uuid not null references public.tenants (id),
  id          uuid not null default gen_random_uuid(),
  kind        text not null check (kind in ('privacy_due')),
  stage       text not null check (stage in ('soon', 'urgent', 'overdue')),
  request_id  uuid not null,
  to_scope    text not null check (to_scope in ('contact', 'owners')),
  to_email    text check (length(to_email) <= 254),
  dedupe_key  text not null,
  status      text not null default 'pending' check (status in ('pending', 'sending', 'sent', 'failed')),
  attempts    int not null default 0 check (attempts >= 0),
  next_attempt_at timestamptz not null default now(),
  lease_token uuid,
  locked_until timestamptz,
  last_error  text check (length(last_error) <= 500),
  created_at  timestamptz not null default now(),
  sent_at     timestamptz,
  primary key (tenant_id, id),
  unique (dedupe_key),
  foreign key (tenant_id, request_id) references public.data_requests (tenant_id, id),
  check ((to_scope = 'contact') = (to_email is not null)),
  check ((status = 'sent') = (sent_at is not null))
);
create index email_queue_request_idx on public.email_queue (tenant_id, request_id);
create index email_queue_pending_idx on public.email_queue (next_attempt_at) where status in ('pending', 'sending');
alter table public.email_queue enable row level security;
revoke all on public.email_queue from public, anon, authenticated, bortys_worker;

-- Para cada pedido aberto, enfileira o aviso da etapa mais alta já alcançada, uma única vez.
create function app.queue_privacy_alerts() returns int
language plpgsql security definer set search_path = '' as
$$
declare
  r record;
  v_stage text;
  v_n int := 0;
begin
  for r in select d.tenant_id, d.id, d.created_at, d.due_at, t.privacy_contact
           from public.data_requests d join public.tenants t on t.id = d.tenant_id
           where d.status = 'open' and d.created_at <= now() - interval '10 days'
           order by d.created_at, d.id loop
    v_stage := case when r.due_at < now() then 'overdue'
                    when r.created_at <= now() - interval '14 days' then 'urgent'
                    else 'soon' end;
    insert into public.email_queue (tenant_id, kind, stage, request_id, to_scope, to_email, dedupe_key)
    values (r.tenant_id, 'privacy_due', v_stage, r.id,
            case when r.privacy_contact is null then 'owners' else 'contact' end, r.privacy_contact,
            'privacy_due:' || r.id::text || ':' || v_stage)
    on conflict (dedupe_key) do nothing;
    if found then v_n := v_n + 1; end if;
  end loop;
  return v_n;
end $$;
revoke all on function app.queue_privacy_alerts() from public, anon, authenticated, bortys_worker;

do $$
begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.unschedule(jobid) from cron.job where jobname = 'bortys-privacy-alerts';
    perform cron.schedule('bortys-privacy-alerts', '25 * * * *', 'select app.queue_privacy_alerts()');
  end if;
end $$;

-- ───────────── trabalhador de envio ─────────────
create function public.worker_claim_emails(p_limit int, p_lease_seconds int default 120)
returns table (id uuid, tenant_id uuid, tenant_name text, kind text, stage text, to_scope text, to_email text, lease_token uuid)
language plpgsql security definer set search_path = '' as
$$
begin
  -- quem caiu na última tentativa não deixa o aviso preso
  update public.email_queue set status = 'failed', last_error = coalesce(last_error, 'lease expired'), lease_token = null, locked_until = null
  where status = 'sending' and locked_until < now() and attempts >= 6;
  return query
  update public.email_queue q
  set status = 'sending', attempts = q.attempts + 1, lease_token = gen_random_uuid(),
      locked_until = now() + make_interval(secs => least(greatest(p_lease_seconds, 1), 3600))
  where q.id in (
    select c.id from public.email_queue c
    where (c.status = 'pending' and c.next_attempt_at <= now()) or (c.status = 'sending' and c.locked_until < now())
    order by c.created_at, c.id
    limit least(greatest(p_limit, 0), 100)
    for update skip locked)
  returning q.id, q.tenant_id, (select t.name from public.tenants t where t.id = q.tenant_id), q.kind, q.stage,
            q.to_scope, q.to_email, q.lease_token;
end $$;

create function public.worker_finish_email(p_id uuid, p_lease uuid, p_ok boolean, p_error text default null) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  if p_ok then
    update public.email_queue set status = 'sent', sent_at = now(), lease_token = null, locked_until = null, last_error = null
    where id = p_id and status = 'sending' and lease_token = p_lease;
  else
    update public.email_queue
    set status = case when attempts >= 6 then 'failed' else 'pending' end,
        next_attempt_at = now() + make_interval(secs => least(power(2, attempts)::int * 60, 21600)),
        lease_token = null, locked_until = null, last_error = left(coalesce(p_error, 'error'), 500)
    where id = p_id and status = 'sending' and lease_token = p_lease;
  end if;
  return found;
end $$;

revoke all on function public.worker_claim_emails(int, int), public.worker_finish_email(uuid, uuid, boolean, text) from public, anon, authenticated;
grant execute on function public.worker_claim_emails(int, int), public.worker_finish_email(uuid, uuid, boolean, text) to bortys_worker;
