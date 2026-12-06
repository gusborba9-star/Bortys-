-- Exportação completa da empresa ao fim do contrato (portabilidade e plano de saída do fornecedor).
--
-- risco: só cria funções novas (uma interna e duas públicas); nenhuma tabela, coluna ou função existente é alterada.
-- As funções são só de leitura, exceto o registro de auditoria e o contador de uso por minuto (app.rate_hits).
--
-- Quem pode: somente a proprietária da empresa (papel com is_owner, sem unidade). Não há exceção para a plataforma:
-- o suporte vê contagens (acesso do suporte) e nunca leva a cópia dos dados.
-- Como: a cópia sai por seção, em páginas de até mil linhas, com cursor. A lista de seções é fechada aqui dentro
-- (nenhum nome vem do cliente para o SQL dinâmico) e um teste confere que toda tabela com tenant_id está nela ou na
-- lista de exclusões justificada: tabela nova sem decisão derruba a CI.
-- Fora da cópia, de propósito: credenciais (código do convite de balcão, hash de token), CPF e IP declarados de
-- responsáveis, filas e caixas técnicas (e-mail, eventos, idempotência) e controles internos da plataforma.
-- Registro: cada plano e cada seção iniciada gravam auditoria; uso em excesso (mais de 240 chamadas por minuto) recusa com 53400.

create function app.export_sections() returns table (section text, kind text, omit text[])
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
revoke all on function app.export_sections() from public, anon, authenticated;

-- Dono da cópia + teto de uso. Mesma resposta (42501) para quem não é dono e para empresa inexistente.
create function app.export_guard(p_tenant uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_window timestamptz := date_trunc('minute', now());
  v_hits integer;
begin
  if not app.is_owner(p_tenant) then
    raise exception 'owner only' using errcode = '42501';
  end if;
  insert into app.rate_hits as r (actor, bucket, window_start, hits)
  values (app.uid(), 'company_export', v_window, 1)
  on conflict (actor, bucket, window_start) do update set hits = r.hits + 1
  returning r.hits into v_hits;
  if v_hits > 240 then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  delete from app.rate_hits d where d.actor = app.uid() and d.bucket = 'company_export' and d.window_start < now() - interval '1 hour';
end $$;
revoke all on function app.export_guard(uuid) from public, anon, authenticated;

-- Plano: cabeçalho da empresa e quantidade de linhas por seção (para a cópia saber se veio completa).
create function public.company_export_plan(p_tenant uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  s record;
  v_n bigint;
  v_sections jsonb := '[]'::jsonb;
  v_tenant jsonb;
begin
  perform app.export_guard(p_tenant);
  select to_jsonb(t) into v_tenant from public.tenants t where t.id = p_tenant;
  for s in select * from app.export_sections() order by section loop
    execute format('select count(*) from public.%I t where t.tenant_id = $1', s.section) into v_n using p_tenant;
    v_sections := v_sections || jsonb_build_array(jsonb_build_object('section', s.section, 'rows', v_n, 'omitted', to_jsonb(s.omit)));
  end loop;
  perform app.audit(p_tenant, 'company_export_plan', 'tenants', p_tenant::text, null,
    jsonb_build_object('sections', jsonb_array_length(v_sections)), 'cópia completa da empresa solicitada');
  return jsonb_build_object('generated_at', now(), 'tenant', v_tenant, 'sections', v_sections);
end $$;

-- Página de uma seção. p_after é o cursor devolvido na página anterior (nulo na primeira).
create function public.company_export_page(p_tenant uuid, p_section text, p_after text default null, p_limit integer default 500)
returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  s record;
  v_filter text;
  v_order text;
  v_key text;
  v_a jsonb;
  v_rows jsonb;
  v_next text;
begin
  perform app.export_guard(p_tenant);
  select * into s from app.export_sections() x where x.section = p_section;
  if not found then raise exception 'unknown section' using errcode = '22023'; end if;
  if p_limit is null or p_limit < 1 or p_limit > 1000 then raise exception 'invalid limit' using errcode = '22023'; end if;
  if s.kind = 'uuid' then
    v_filter := '($4::text is null or t.id > $4::uuid)'; v_order := 't.id'; v_key := 't.id::text';
  elsif s.kind = 'bigint' then
    v_filter := '($4::text is null or t.id > $4::bigint)'; v_order := 't.id'; v_key := 't.id::text';
  else
    v_filter := '($4::text is null or (to_jsonb(t)::text collate "C") > $4::text)'; v_order := 'to_jsonb(t)::text collate "C"'; v_key := 'to_jsonb(t)::text';
  end if;
  execute format(
    'select coalesce(jsonb_agg(jsonb_build_object(''j'', q.j, ''k'', q.k) order by q.o), ''[]''::jsonb) from (
       select to_jsonb(t) - $3 as j, %s as k, row_number() over (order by %s) as o
       from public.%I t where t.tenant_id = $1 and %s order by %s limit $2 + 1) q',
    v_key, v_order, s.section, v_filter, v_order)
  into v_a using p_tenant, p_limit, s.omit, p_after;
  select coalesce(jsonb_agg(e -> 'j' order by o), '[]'::jsonb) into v_rows
  from jsonb_array_elements(v_a) with ordinality as x(e, o) where o <= p_limit;
  if jsonb_array_length(v_a) > p_limit then v_next := v_a -> (p_limit - 1) ->> 'k'; end if;
  if p_after is null then
    perform app.audit(p_tenant, 'company_export_section', 'tenants', p_tenant::text, null,
      jsonb_build_object('section', p_section), 'seção da cópia completa iniciada');
  end if;
  return jsonb_build_object('section', p_section, 'rows', v_rows, 'next', v_next);
end $$;

revoke all on function public.company_export_plan(uuid), public.company_export_page(uuid, text, text, integer) from public, anon;
grant execute on function public.company_export_plan(uuid), public.company_export_page(uuid, text, text, integer) to authenticated;
