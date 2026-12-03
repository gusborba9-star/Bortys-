-- Onda 4, fatia C2: convite de balcão, carteira do paciente e transparência (resposta do advogado, 2026-12-03).
--
-- Obs.: o convite de balcão guarda o e-mail reservado `balcao@invalid` (domínio .invalid nunca existe e o convite por
--    e-mail não aceita um endereço assim), para a coluna seguir obrigatória e o contrato do registro compatível.
-- risco: remove e recria duas funções do canal (customer_links e my_channel_companies) para acrescentar colunas à resposta;
--    só o app novo as chama e o módulo está desligado para todas as empresas; adiciona colunas com padrão e restrições
--    novas em customer_links (nenhuma linha existente as viola).
-- 1. Convite de balcão: o profissional, com o paciente à frente, gera um QR Code/link de uso único e validade
--    curta (5 min a 24 h), sem digitar e-mail. O paciente lê, entra (ou cria a conta), confere "Você é Maria S.?"
--    e fica vinculado àquela empresa e àquele profissional. A empresa vê com qual conta o vínculo foi feito e
--    pode encerrá-lo na hora se for a conta errada.
-- 2. Acompanhamento do atendimento (lembrete, retorno, check-in) é execução de contrato, não consentimento
--    (LGPD art. 7º, V; art. 11, II, f): sai da lista de consentimentos. Só o que é extra depende de consentimento:
--    novidades/promoções (marketing) e pesquisa de satisfação opcional (survey).
-- 3. Transparência (LGPD arts. 9º e 18): o paciente vê quem consultou a ficha (nome de exibição e hora, sem
--    dado pessoal do profissional) e com quem a empresa compartilhou o histórico (e-mail parcialmente oculto).
-- 4. A carteira do paciente mostra, por empresa, o profissional que o vinculou.

alter table public.customer_links add column mode text not null default 'email';
alter table public.customer_links add column linked_email text;
alter table public.customer_links add constraint customer_links_mode check (mode in ('email', 'counter'));
alter table public.customer_links add constraint customer_links_mode_email check (mode = 'email' or email = 'balcao@invalid');
alter table public.customer_links add constraint customer_links_linked_email_len
  check (linked_email is null or length(linked_email) between 3 and 254);
update public.customer_links set linked_email = email where user_id is not null;

-- Convite de balcão -------------------------------------------------------------------------------------------
create function public.create_counter_link(p_tenant uuid, p_customer uuid, p_minutes int default 120)
returns table (link_id uuid, link_token text, link_expires_at timestamptz)
language plpgsql security definer set search_path = '' as
$$
declare
  v_member uuid := app.my_membership(p_tenant);
  v_token text := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
  v_id uuid;
  v_exp timestamptz;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'channel.manage');
  if v_member is null or not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  if exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = p_customer and c.merged_into is not null) then
    raise exception 'customer was merged' using errcode = '22023';
  end if;
  if p_minutes is null or p_minutes not between 5 and 1440 then
    raise exception 'invalid expiry' using errcode = '22023';
  end if;
  if (select count(*) from public.customer_links l
      where l.tenant_id = p_tenant and l.customer_id = p_customer and l.status = 'pending' and l.expires_at > now()) >= 3
     or (select count(*) from public.customer_links l
         where l.tenant_id = p_tenant and l.customer_id = p_customer and l.status = 'active') >= 5 then
    raise exception 'too many links' using errcode = '53400';
  end if;
  v_exp := now() + make_interval(mins => p_minutes);
  insert into public.customer_links (tenant_id, customer_id, mode, email, token_hash, expires_at, created_by, created_member)
  values (p_tenant, p_customer, 'counter', 'balcao@invalid', app.invitation_hash(v_token), v_exp, app.uid(), v_member)
  returning id into v_id;
  perform app.audit(p_tenant, 'customer_link_created', 'customer_links', v_id::text, null,
    jsonb_build_object('customer', p_customer, 'mode', 'counter'), 'convite de balcão para o canal do cliente');
  return query select v_id, v_token, v_exp;
end $$;

-- O paciente confere a quem o convite se refere antes de aceitar: primeiro nome e inicial do último.
create function public.preview_customer_link(p_token text)
returns table (company text, customer_label text, link_mode text, professional text)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  perform app.require_uid();
  select * into l from public.customer_links
  where token_hash = app.invitation_hash(p_token) and status = 'pending' and expires_at > clock_timestamp()
    and (mode = 'counter' or email = app.email());
  if not found
     or not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
     or not app.module_effective(l.tenant_id, 'channel')
     or exists (select 1 from public.customers c where c.tenant_id = l.tenant_id and c.id = l.customer_id and c.merged_into is not null) then
    raise exception 'link not available' using errcode = '22023';
  end if;
  return query
  select t.name,
         split_part(btrim(c.name), ' ', 1)
           || case when position(' ' in btrim(c.name)) > 0
                   then ' ' || upper(left(regexp_replace(btrim(c.name), '^.*\s', ''), 1)) || '.' else '' end,
         l.mode, m.display_name
  from public.tenants t
  join public.customers c on c.tenant_id = t.id and c.id = l.customer_id
  left join public.memberships m on m.tenant_id = l.tenant_id and m.id = l.created_member
  where t.id = l.tenant_id;
end $$;

create or replace function public.accept_customer_link(p_token text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links; v_existing uuid;
begin
  perform app.require_uid();
  if app.email() is null then
    raise exception 'link not available' using errcode = '22023';
  end if;
  select * into l from public.customer_links
  where token_hash = app.invitation_hash(p_token) and status = 'pending' and expires_at > clock_timestamp()
    and (mode = 'counter' or email = app.email())
  for update;
  if not found
     or not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
     or not app.module_effective(l.tenant_id, 'channel')
     or exists (select 1 from public.customers c where c.tenant_id = l.tenant_id and c.id = l.customer_id and c.merged_into is not null) then
    raise exception 'link not available' using errcode = '22023';
  end if;
  -- quem já está vinculado a este cliente e lê outro convite continua com o vínculo que tem; o convite se encerra
  select a.id into v_existing from public.customer_links a
  where a.tenant_id = l.tenant_id and a.customer_id = l.customer_id and a.user_id = app.uid() and a.status = 'active';
  if found then
    update public.customer_links set status = 'revoked', ended_at = now() where tenant_id = l.tenant_id and id = l.id;
    return v_existing;
  end if;
  update public.customer_links set status = 'active', user_id = app.uid(), accepted_at = now(), linked_email = app.email()
  where tenant_id = l.tenant_id and id = l.id;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (l.tenant_id, l.id, 'linked', l.mode);
  perform app.audit(l.tenant_id, 'customer_link_accepted', 'customer_links', l.id::text, null,
    jsonb_build_object('customer', l.customer_id, 'mode', l.mode), 'cliente aceitou o vínculo');
  return l.id;
end $$;

-- Lista da empresa: agora com o tipo e a conta que aceitou.
drop function public.customer_links(uuid, uuid);
create function public.customer_links(p_tenant uuid, p_customer uuid)
returns table (link_id uuid, link_email text, link_status text, link_expires_at timestamptz,
               link_accepted_at timestamptz, link_ended_at timestamptz, link_mode text, link_account text)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'channel.manage');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
  select l.id, case when l.mode = 'counter' then null else l.email end,
         case when l.status = 'pending' and l.expires_at <= now() then 'expired' else l.status end,
         l.expires_at, l.accepted_at, l.ended_at, l.mode, l.linked_email
  from public.customer_links l
  where l.tenant_id = p_tenant and l.customer_id = p_customer
  order by l.created_at desc, l.id limit 50;
end $$;

-- Carteira do paciente: uma conta, várias empresas, cada uma com o profissional que o vinculou.
drop function public.my_channel_companies();
create function public.my_channel_companies()
returns table (link_id uuid, company text, customer_name text, since timestamptz, professional text)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_uid();
  return query
  select l.id, t.name, c.name, l.accepted_at, m.display_name
  from public.customer_links l
  join public.tenants t on t.id = l.tenant_id and t.status = 'active'
  join public.customers c on c.tenant_id = l.tenant_id and c.id = l.customer_id
  left join public.memberships m on m.tenant_id = l.tenant_id and m.id = l.created_member
  where l.user_id = app.uid() and l.status = 'active' and app.module_effective(l.tenant_id, 'channel')
  order by l.accepted_at desc, l.id limit 50;
end $$;

-- Consentimento só para o que é extra ---------------------------------------------------------------------------
create or replace function public.my_channel_consents(p_link uuid)
returns table (consent_purpose text, consent_granted boolean, consent_at timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select p.purpose,
         coalesce((select r.granted from public.consent_records r
                   where r.tenant_id = l.tenant_id and r.customer_id = l.customer_id and r.purpose = p.purpose
                     and r.channel = 'portal' order by r.recorded_at desc, r.id desc limit 1), false),
         (select r.recorded_at from public.consent_records r
          where r.tenant_id = l.tenant_id and r.customer_id = l.customer_id and r.purpose = p.purpose
            and r.channel = 'portal' order by r.recorded_at desc, r.id desc limit 1)
  from (values ('marketing'), ('survey')) p (purpose)
  order by p.purpose;
end $$;

create or replace function public.set_my_consent(p_link uuid, p_purpose text, p_granted boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links; c public.customers;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  if p_purpose is null or p_purpose not in ('marketing', 'survey') or p_granted is null then
    raise exception 'invalid consent' using errcode = '22023';
  end if;
  select * into c from public.customers where tenant_id = l.tenant_id and id = l.customer_id;
  insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin, recorded_by)
  values (l.tenant_id, c.legal_entity_id, l.customer_id, p_purpose, 'portal', 'canal-2', p_granted,
          'canal do cliente', app.uid());
  insert into public.channel_events (tenant_id, link_id, kind, detail)
  values (l.tenant_id, l.id, 'consent', left(p_purpose || case when p_granted then ':on' else ':off' end, 60));
  perform app.audit(l.tenant_id, 'channel_consent_set', 'customer_links', l.id::text, null,
    jsonb_build_object('purpose', p_purpose, 'granted', p_granted), 'consentimento do cliente');
end $$;

-- Transparência ----------------------------------------------------------------------------------------------
create function public.my_channel_accesses(p_link uuid)
returns table (access_at timestamptz, access_by text)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select a.at, coalesce(m.display_name, 'Equipe')
  from public.customer_accesses a
  left join public.memberships m on m.tenant_id = a.tenant_id and m.user_id = a.user_id
  where a.tenant_id = l.tenant_id and a.customer_id = l.customer_id
  order by a.at desc, a.id limit 100;
end $$;

create function public.my_channel_shares(p_link uuid)
returns table (share_email text, share_sections text[], share_at timestamptz, share_expires timestamptz)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select left(s.email, 2) || '***' || substr(s.email, position('@' in s.email)), s.sections, s.created_at, s.expires_at
  from public.customer_shares s
  where s.tenant_id = l.tenant_id and s.customer_id = l.customer_id and s.revoked_at is null and s.expires_at > now()
  order by s.created_at desc, s.id limit 50;
end $$;

revoke all on function public.create_counter_link(uuid, uuid, int), public.preview_customer_link(text),
  public.customer_links(uuid, uuid), public.my_channel_companies(), public.my_channel_accesses(uuid),
  public.my_channel_shares(uuid) from public, anon;
grant execute on function public.create_counter_link(uuid, uuid, int), public.preview_customer_link(text),
  public.customer_links(uuid, uuid), public.my_channel_companies(), public.my_channel_accesses(uuid),
  public.my_channel_shares(uuid) to authenticated;
