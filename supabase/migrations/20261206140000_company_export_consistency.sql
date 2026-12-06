-- Cópia completa da empresa: prova de que nada mudou durante a cópia (e teto de uso por tipo de chamada).
--
-- risco: só substitui funções da cópia (criadas na migração 20261206130000, sem consumidor publicado): o plano passa a
-- trazer, por seção, uma impressão digital das linhas; a página ganha um limite de chave para tabelas de registro que
-- só crescem; entra uma função de conferência; o guarda de uso passa a ter teto próprio por tipo. Nenhuma tabela ou
-- dado é alterado.
--
-- Por que não basta a contagem: duas linhas trocadas por outras duas, ou um valor editado, mantêm a contagem. A impressão
-- digital soma, por linha da empresa, um hash de (posição física, identificador da transação que a gravou). Qualquer
-- inserção, edição ou exclusão confirmada muda a soma, mesmo que o valor volte ao que era (a linha nova tem outro
-- identificador). A rota guarda a impressão do plano e confere cada seção logo depois de lida. Se nenhuma seção mudou entre o plano e a
-- sua conferência, o arquivo é exatamente o estado da empresa no momento do plano; se alguma mudou, a cópia diz qual e deve
-- ser refeita. Isto é detecção de mudança, não um retrato congelado (um retrato exigiria uma transação única de
-- leitura, que não existe entre chamadas separadas; para empresas grandes seria a cópia assíncrona, decisão futura).
-- Alarme falso possível: manutenção física do banco (vacuum com congelamento) também muda o identificador; o efeito é
-- pedir uma nova cópia, nunca aceitar uma cópia alterada.
-- Registros de auditoria só crescem e a própria cópia grava auditoria: por isso as tabelas de chave numérica são
-- cortadas no maior identificador existente no plano (p_upto).

create function app.export_guard(p_tenant uuid, p_bucket text, p_limit integer) returns void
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
  values (app.uid(), p_bucket, v_window, 1)
  on conflict (actor, bucket, window_start) do update set hits = r.hits + 1
  returning r.hits into v_hits;
  if v_hits > p_limit then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  delete from app.rate_hits d where d.actor = app.uid() and d.bucket = p_bucket and d.window_start < now() - interval '1 hour';
end $$;
revoke all on function app.export_guard(uuid, text, integer) from public, anon, authenticated;

-- Impressão digital de uma seção: soma dos hashes das linhas e quantidade. Interna: o nome da tabela vem da lista fechada.
create function app.export_fingerprint(p_tenant uuid, p_section text, p_upto bigint) returns text
language plpgsql security definer set search_path = '' as
$$
declare
  s record;
  v text;
begin
  select * into s from app.export_sections() x where x.section = p_section;
  if not found then raise exception 'unknown section' using errcode = '22023'; end if;
  execute format(
    'select coalesce(sum(hashtextextended(t.ctid::text || '':'' || t.xmin::text, 0)::numeric), 0)::text || '':'' || count(*)::text
     from public.%I t where t.tenant_id = $1 %s',
    s.section, case when s.kind = 'bigint' then 'and t.id <= $2::bigint' else '' end)
  into v using p_tenant, p_upto;
  return v;
end $$;
revoke all on function app.export_fingerprint(uuid, text, bigint) from public, anon, authenticated;

create or replace function public.company_export_plan(p_tenant uuid) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare
  s record;
  v_n bigint;
  v_upto bigint;
  v_sections jsonb := '[]'::jsonb;
  v_tenant jsonb;
begin
  perform app.export_guard(p_tenant, 'company_export_plan', 6);
  select to_jsonb(t) into v_tenant from public.tenants t where t.id = p_tenant;
  for s in select * from app.export_sections() order by section loop
    v_upto := null;
    if s.kind = 'bigint' then
      execute format('select max(t.id) from public.%I t where t.tenant_id = $1', s.section) into v_upto using p_tenant;
      v_upto := coalesce(v_upto, 0);
    end if;
    execute format('select count(*) from public.%I t where t.tenant_id = $1 %s', s.section,
                   case when s.kind = 'bigint' then 'and t.id <= $2::bigint' else '' end) into v_n using p_tenant, v_upto;
    v_sections := v_sections || jsonb_build_array(jsonb_build_object(
      'section', s.section, 'rows', v_n, 'omitted', to_jsonb(s.omit), 'upto', v_upto,
      'fingerprint', app.export_fingerprint(p_tenant, s.section, v_upto)));
  end loop;
  perform app.audit(p_tenant, 'company_export_plan', 'tenants', p_tenant::text, null,
    jsonb_build_object('sections', jsonb_array_length(v_sections)), 'cópia completa da empresa solicitada');
  return jsonb_build_object('generated_at', now(), 'tenant', v_tenant, 'sections', v_sections);
end $$;

drop function public.company_export_page(uuid, text, text, integer);
create function public.company_export_page(p_tenant uuid, p_section text, p_after text default null, p_limit integer default 500,
                                           p_upto bigint default null)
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
  perform app.export_guard(p_tenant, 'company_export', 600);
  select * into s from app.export_sections() x where x.section = p_section;
  if not found then raise exception 'unknown section' using errcode = '22023'; end if;
  if p_limit is null or p_limit < 1 or p_limit > 1000 then raise exception 'invalid limit' using errcode = '22023'; end if;
  if s.kind = 'uuid' then
    v_filter := '($4::text is null or t.id > $4::uuid)'; v_order := 't.id'; v_key := 't.id::text';
  elsif s.kind = 'bigint' then
    v_filter := '($4::text is null or t.id > $4::bigint) and ($5::bigint is null or t.id <= $5::bigint)'; v_order := 't.id'; v_key := 't.id::text';
  else
    v_filter := '($4::text is null or (to_jsonb(t)::text collate "C") > $4::text)'; v_order := 'to_jsonb(t)::text collate "C"'; v_key := 'to_jsonb(t)::text';
  end if;
  execute format(
    'select coalesce(jsonb_agg(jsonb_build_object(''j'', q.j, ''k'', q.k) order by q.o), ''[]''::jsonb) from (
       select to_jsonb(t) - $3 as j, %s as k, row_number() over (order by %s) as o
       from public.%I t where t.tenant_id = $1 and %s order by %s limit $2 + 1) q',
    v_key, v_order, s.section, v_filter, v_order)
  into v_a using p_tenant, p_limit, s.omit, p_after, p_upto;
  select coalesce(jsonb_agg(e -> 'j' order by o), '[]'::jsonb) into v_rows
  from jsonb_array_elements(v_a) with ordinality as x(e, o) where o <= p_limit;
  if jsonb_array_length(v_a) > p_limit then v_next := v_a -> (p_limit - 1) ->> 'k'; end if;
  if p_after is null then
    perform app.audit(p_tenant, 'company_export_section', 'tenants', p_tenant::text, null,
      jsonb_build_object('section', p_section), 'seção da cópia completa iniciada');
  end if;
  return jsonb_build_object('section', p_section, 'rows', v_rows, 'next', v_next);
end $$;

-- Conferência de uma seção depois de lida: a mesma impressão digital do plano, tirada agora.
create function public.company_export_check(p_tenant uuid, p_section text, p_upto bigint default null) returns text
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.export_guard(p_tenant, 'company_export', 600);
  return app.export_fingerprint(p_tenant, p_section, p_upto);
end $$;

drop function app.export_guard(uuid);

revoke all on function public.company_export_page(uuid, text, text, integer, bigint), public.company_export_check(uuid, text, bigint) from public, anon;
grant execute on function public.company_export_page(uuid, text, text, integer, bigint), public.company_export_check(uuid, text, bigint) to authenticated;
