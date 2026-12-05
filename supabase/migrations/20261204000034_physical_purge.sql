-- Onda 4 / J2: limpeza física ao fim da guarda.
-- A exclusão (J1b) tranca o histórico até `retain_until`. Passado esse prazo, o conteúdo some de verdade:
-- atendimentos, conversas, orçamentos, planos e o nome do cadastro. Ficam, só como prova e só por mais 5 anos,
-- a trilha de acessos, os pedidos do titular, os consentimentos, os vínculos e a declaração do responsável (sem nome,
-- CPF nem contato). Depois dos 5 anos, some a trilha, os pedidos, os vínculos e a declaração; ficam só os
-- consentimentos (sem dado pessoal, só prova) e o cadastro vazio que os sustenta.
-- risco: apaga dado de pessoa. Só roda para cadastro já excluído (erased_at) e com a guarda vencida; a chave local
-- `app.erasing` fica ligada apenas dentro da função e desligada ao fim.

alter table public.customers add column purged_at timestamptz;
alter table public.customers add constraint customers_purge_after_erasure check (purged_at is null or erased_at is not null);

create function app.guard_purge_column() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if current_user not in ('authenticated', 'anon', 'bortys_worker') then return new; end if;
  if tg_op = 'INSERT' then
    if new.purged_at is not null then
      raise exception 'purged_at is managed by the purge' using errcode = '42501';
    end if;
  elsif new.purged_at is distinct from old.purged_at then
    raise exception 'purged_at is managed by the purge' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger b_guard_purge before insert or update on public.customers
  for each row execute function app.guard_purge_column();

-- o histórico de mensagens e de cancelamentos é só de acrescentar, mas some junto com a limpeza física do titular
create or replace function app.forbid_change() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if tg_op = 'DELETE' and tg_table_name in ('messages', 'quote_cancellations', 'customer_accesses', 'customer_share_views')
     and coalesce(pg_catalog.current_setting('app.erasing', true), '') = 'on' then
    return old;
  end if;
  raise exception '% is append-only', tg_table_name using errcode = '42501';
end $$;

-- erro antigo: o curador exige o número do termo, então a exclusão não pode zerar essa coluna
create or replace function app.scrub_guardians() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  update public.customer_guardians
  set cpf = null, contact = null, case_ref = case when relation = 'curator' then 'removido' else null end,
      status = 'ended', ended_at = coalesce(ended_at, now()), ended_reason = coalesce(ended_reason, 'erased')
  where tenant_id = new.tenant_id and customer_id = new.id
    and (cpf is not null or contact is not null or case_ref is not null or status = 'active');
  return null;
end $$;

-- fase 1: conteúdo
create function app.purge_customer(p_tenant uuid, p_customer uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  c public.customers;
begin
  select * into c from public.customers where tenant_id = p_tenant and id = p_customer for update;
  if not found or c.erased_at is null or c.purged_at is not null or c.retain_until is null or c.retain_until > now() then
    return null;
  end if;
  perform pg_catalog.set_config('app.erasing', 'on', true);

  delete from public.channel_checkins    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.channel_replies     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_reports    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_share_views where tenant_id = p_tenant
    and share_id in (select id from public.customer_shares where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.customer_shares     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.messages            where tenant_id = p_tenant
    and conversation_id in (select id from public.conversations where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.conversations       where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.care_closures       where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.care_tasks          where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.care_plans          where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.quote_cancellations where tenant_id = p_tenant
    and quote_id in (select id from public.quotes where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.quote_lines         where tenant_id = p_tenant
    and quote_id in (select id from public.quotes where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.work_orders         where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.quotes              where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.service_requests    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.bookings            where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_assets     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.channel_requests    where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.sentinel_decisions  where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_relationships where tenant_id = p_tenant and customer_id = p_customer;

  -- o que fica como prova perde os dados pessoais
  update public.customer_guardians
     set name = 'Responsável removido', cpf = null, contact = null,
         case_ref = case when case_ref is null then null else 'removido' end
   where tenant_id = p_tenant and customer_id = p_customer;
  update public.customers
     set name = 'Titular removido', birth_date = null, import_fills = null, purged_at = now()
   where tenant_id = p_tenant and id = p_customer;
  perform pg_catalog.set_config('app.erasing', 'off', true);
  perform app.audit(p_tenant, 'customer_purged', 'customers', p_customer::text, null,
    '{}'::jsonb, 'guarda vencida: conteúdo apagado');
  return '{}'::jsonb;
end $$;
revoke all on function app.purge_customer(uuid, uuid) from public, anon, authenticated, bortys_worker;

-- fase 2: prova (5 anos depois da limpeza)
create function app.expire_evidence(p_tenant uuid, p_customer uuid) returns boolean
language plpgsql security definer set search_path = '' as
$$
declare
  c public.customers;
begin
  select * into c from public.customers where tenant_id = p_tenant and id = p_customer for update;
  if not found or c.purged_at is null or c.purged_at > now() - interval '5 years' then return false; end if;
  perform pg_catalog.set_config('app.erasing', 'on', true);
  delete from public.channel_events where tenant_id = p_tenant
    and link_id in (select id from public.customer_links where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.channel_holds where tenant_id = p_tenant
    and link_id in (select id from public.customer_links where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.channel_mutes where tenant_id = p_tenant
    and link_id in (select id from public.customer_links where tenant_id = p_tenant and customer_id = p_customer);
  delete from public.data_requests      where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_guardians where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_links     where tenant_id = p_tenant and customer_id = p_customer;
  delete from public.customer_accesses  where tenant_id = p_tenant and customer_id = p_customer;
  -- os consentimentos e o cadastro vazio ficam: não guardam dado pessoal e provam o que foi autorizado e retirado
  perform pg_catalog.set_config('app.erasing', 'off', true);
  perform app.audit(p_tenant, 'customer_evidence_expired', 'customers', p_customer::text, null, '{}'::jsonb,
    'prova de 5 anos apagada');
  return true;
end $$;
revoke all on function app.expire_evidence(uuid, uuid) from public, anon, authenticated, bortys_worker;

create function app.purge_expired(p_limit int default 200) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  r record;
  v_purged int := 0;
  v_expired int := 0;
begin
  for r in select tenant_id, id from public.customers
           where erased_at is not null and purged_at is null and retain_until <= now()
           order by retain_until, id limit greatest(p_limit, 1) loop
    if app.purge_customer(r.tenant_id, r.id) is not null then v_purged := v_purged + 1; end if;
  end loop;
  for r in select tenant_id, id from public.customers
           where purged_at is not null and purged_at <= now() - interval '5 years'
           order by purged_at, id limit greatest(p_limit, 1) loop
    if app.expire_evidence(r.tenant_id, r.id) then v_expired := v_expired + 1; end if;
  end loop;
  return jsonb_build_object('purged', v_purged, 'evidence_expired', v_expired);
end $$;
revoke all on function app.purge_expired(int) from public, anon, authenticated, bortys_worker;

do $$
begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.unschedule(jobid) from cron.job where jobname = 'bortys-purge';
    perform cron.schedule('bortys-purge', '40 6 * * *', 'select app.purge_expired()');
  end if;
end $$;
