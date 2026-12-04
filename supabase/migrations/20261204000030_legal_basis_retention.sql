-- Onda 4, J1a: tipo da empresa (base legal do canal) e classes de retenção por tipo de dado
-- (decisões jurídicas de 2026-12-04, docs/onda-4/11).
--
-- Mercado: as ferramentas de clínica e de serviços guardam tudo «para sempre» ou apagam no cancelamento, sem prazo por
-- tipo de dado, e pedem o mesmo aceite genérico a qualquer empresa. Aqui a empresa declara se atua na área da saúde:
-- na saúde, o acompanhamento se apoia na tutela da saúde e o canal não pede consentimento para o cuidado em si; fora
-- da saúde, o paciente só envia algo ao canal depois de um consentimento específico, revogável, que a própria empresa
-- não consegue dispensar. A tabela de retenção vive no banco (uma função pura, testada), é a mesma que a empresa lê
-- e que o paciente vê, e não pode ser encurtada por configuração.
--
-- risco: coluna nova em tenants com padrão `other` (a base mais exigente, que pede consentimento); empresas existentes da saúde precisam ser marcadas por quem tem a permissão `company.legal`.
-- risco: dois gatilhos BEFORE só leem e recusam (relato novo e resposta de check-in em empresa fora da saúde sem consentimento); não gravam em outras tabelas.

insert into public.permissions (code, description) values
  ('company.legal', 'Definir o tipo da empresa (saúde ou outra área) e consultar as regras de retenção');

alter table public.tenants
  add column care_sector text not null default 'other',
  add constraint tenants_care_sector_check check (care_sector in ('health', 'other'));

-- Prazo de guarda, em anos, por tipo de dado. 0 = apagar no pedido de exclusão; null = enquanto valer o consentimento.
-- Classe desconhecida é erro: um «null» silencioso viraria guarda eterna ou apagamento indevido.
create function app.retention_years(p_sector text, p_class text) returns int
language plpgsql immutable set search_path = '' as
$$
begin
  if p_sector is null or p_sector not in ('health', 'other') then
    raise exception 'unknown sector' using errcode = '22023';
  end if;
  if p_class is null or p_class not in ('clinical', 'attendance', 'administrative', 'access_trail', 'fiscal', 'accessory', 'marketing') then
    raise exception 'unknown retention class' using errcode = '22023';
  end if;
  return case p_class
    when 'clinical' then case when p_sector = 'health' then 20 else null end
    when 'attendance' then case when p_sector = 'other' then 5 else null end
    when 'administrative' then 5
    when 'access_trail' then 5
    when 'fiscal' then 5
    when 'accessory' then 0
    else null
  end;
end $$;
revoke all on function app.retention_years(text, text) from public, anon, authenticated;

create function app.retention_rules_for(p_sector text)
returns table (retention_class text, retention_years int, retention_from text)
language sql immutable set search_path = '' as
$$
  select c.k, app.retention_years(p_sector, c.k), c.f
  from (values
    ('clinical', 'last_record'), ('attendance', 'end_of_relationship'), ('administrative', 'end_of_relationship'),
    ('access_trail', 'event'), ('fiscal', 'event'), ('accessory', 'request'), ('marketing', 'revocation')) c (k, f)
  where (p_sector = 'health' and c.k <> 'attendance') or (p_sector = 'other' and c.k <> 'clinical')
  order by c.k
$$;
revoke all on function app.retention_rules_for(text) from public, anon, authenticated;

-- Quem define o tipo: quem tem a permissão. Na saúde não se volta para «outra área» com cadastros existentes:
-- isso encurtaria prazos de guarda e trocaria a base legal do que já foi tratado.
create function public.set_company_sector(p_tenant uuid, p_sector text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_old text;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'company.legal');
  if p_sector is null or p_sector not in ('health', 'other') then
    raise exception 'invalid sector' using errcode = '22023';
  end if;
  select care_sector into v_old from public.tenants where id = p_tenant for update;
  if not found then raise exception 'unknown company' using errcode = '22023'; end if;
  if v_old = p_sector then return; end if;
  if v_old = 'health' and p_sector = 'other'
     and exists (select 1 from public.customers c where c.tenant_id = p_tenant) then
    raise exception 'sector cannot be lowered with records' using errcode = '22023';
  end if;
  update public.tenants set care_sector = p_sector where id = p_tenant;
  perform app.audit(p_tenant, 'company_sector_set', 'tenants', p_tenant::text,
    jsonb_build_object('sector', v_old), jsonb_build_object('sector', p_sector), 'tipo da empresa definido');
end $$;

-- Regras de retenção da empresa: qualquer pessoa ativa da empresa as lê.
create function public.retention_rules(p_tenant uuid)
returns table (retention_class text, retention_years int, retention_from text)
language plpgsql stable security definer set search_path = '' as
$$
declare v_sector text;
begin
  if app.my_membership(p_tenant) is null then
    raise exception 'permission denied' using errcode = '42501';
  end if;
  select care_sector into v_sector from public.tenants where id = p_tenant;
  return query select * from app.retention_rules_for(v_sector);
end $$;

-- ───────────── base legal do canal ─────────────
-- Saúde: tutela da saúde, sem consentimento para o cuidado. Outra área: consentimento específico (finalidade
-- `channel_care`, canal `portal`), o último registro vale. É finalidade própria: não se confunde com marketing nem com pesquisa.
create function app.channel_basis_ok(p_tenant uuid, p_customer uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  select (select t.care_sector from public.tenants t where t.id = p_tenant) = 'health'
      or coalesce((select r.granted from public.consent_records r
                   where r.tenant_id = p_tenant and r.customer_id = p_customer
                     and r.purpose = 'channel_care' and r.channel = 'portal'
                   order by r.recorded_at desc, r.id desc limit 1), false)
$$;
revoke all on function app.channel_basis_ok(uuid, uuid) from public, anon, authenticated;

create function app.guard_channel_basis() returns trigger
language plpgsql security definer set search_path = '' as
$$
begin
  if not app.channel_basis_ok(new.tenant_id, new.customer_id) then
    raise exception 'consent required' using errcode = '42501';
  end if;
  return new;
end $$;
revoke all on function app.guard_channel_basis() from public, anon, authenticated;

create trigger customer_reports_basis before insert on public.customer_reports
  for each row execute function app.guard_channel_basis();
create trigger channel_checkins_basis before update on public.channel_checkins
  for each row when (old.answered_at is null and new.answered_at is not null)
  execute function app.guard_channel_basis();

-- O paciente dá ou retira o consentimento do canal; cada decisão fica registrada e a última vale.
create function public.set_my_channel_basis(p_link uuid, p_granted boolean) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links; c public.customers;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  if p_granted is null then
    raise exception 'invalid consent' using errcode = '22023';
  end if;
  select * into c from public.customers where tenant_id = l.tenant_id and id = l.customer_id;
  insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin, recorded_by)
  values (l.tenant_id, c.legal_entity_id, l.customer_id, 'channel_care', 'portal', 'base-1', p_granted,
          'canal do cliente', app.uid());
  insert into public.channel_events (tenant_id, link_id, kind, detail)
  values (l.tenant_id, l.id, 'consent', case when p_granted then 'channel_care:on' else 'channel_care:off' end);
  perform app.audit(l.tenant_id, 'channel_basis_consent_set', 'customer_links', l.id::text, null,
    jsonb_build_object('granted', p_granted), 'consentimento do canal');
end $$;

-- O que o paciente vê: em que base a empresa o atende e quanto tempo cada tipo de dado fica guardado.
create function public.my_channel_basis(p_link uuid)
returns table (basis text, consent_required boolean, consent_given boolean)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links; v_sector text;
begin
  l := app.my_active_link(p_link);
  select care_sector into v_sector from public.tenants where id = l.tenant_id;
  return query select case v_sector when 'health' then 'health_care' else 'consent' end,
                      v_sector <> 'health', app.channel_basis_ok(l.tenant_id, l.customer_id);
end $$;

create function public.my_channel_retention(p_link uuid)
returns table (retention_class text, retention_years int, retention_from text)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links; v_sector text;
begin
  l := app.my_active_link(p_link);
  select care_sector into v_sector from public.tenants where id = l.tenant_id;
  return query select * from app.retention_rules_for(v_sector);
end $$;

revoke all on function public.set_company_sector(uuid, text), public.retention_rules(uuid),
  public.my_channel_basis(uuid), public.my_channel_retention(uuid), public.set_my_channel_basis(uuid, boolean) from public, anon;
grant execute on function public.set_company_sector(uuid, text), public.retention_rules(uuid),
  public.my_channel_basis(uuid), public.my_channel_retention(uuid), public.set_my_channel_basis(uuid, boolean) to authenticated;
