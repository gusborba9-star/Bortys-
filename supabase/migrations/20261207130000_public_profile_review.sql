-- O3-11 (revisão): cor de destaque da página e proteção contra abuso da leitura anônima.
--
-- risco: acrescenta uma coluna com padrão e recria duas funções (assinatura de `save_public_profile` ganha um
-- parâmetro; `public_profile` passa de sql estável para plpgsql com contagem). Nenhum dado existente muda.
--
--  * `accent`: lista fechada de cores (a página nunca recebe CSS livre; evita injeção e páginas ilegíveis);
--  * `public_profile(text)` agora conta chamadas por janela de um minuto, sem depender de IP nem de cabeçalho que o
--    cliente possa forjar: um balde por empresa publicada (300/min), um balde comum para endereços inexistentes
--    (300/min, nunca cria linha por endereço, logo uma varredura não incha a tabela) e um teto global (3000/min).
--    Excesso responde 53400, o mesmo código dos demais tetos. A leitura segue sem CAPTCHA: o limite protege o banco
--    e o tráfego legítimo de uma empresa está longe do teto. Limite por visitante e WAF ficam na borda (Vercel).

alter table public.public_profiles
  add column accent text not null default 'azul' check (accent in ('azul', 'verde', 'grafite', 'vinho', 'laranja'));

drop function public.save_public_profile(uuid, text, text, text, text, text, text, text, text, text, text, text, text, boolean, boolean);

create function public.save_public_profile(p_tenant uuid, p_slug text, p_display_name text, p_tagline text, p_about text,
  p_phone text, p_whatsapp text, p_email text, p_city text, p_state text, p_address text, p_hours text, p_policy text,
  p_show_prices boolean, p_searchable boolean, p_accent text) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_slug text := lower(btrim(coalesce(p_slug, '')));
  v_accent text := coalesce(nullif(btrim(p_accent), ''), 'azul');
begin
  perform app.require_perm(p_tenant, 'access.manage');
  perform app.require_feature(p_tenant, 'crm.public_profile');
  if not app.public_slug_ok(v_slug) then
    raise exception 'invalid public address' using errcode = '22023';
  end if;
  if v_accent not in ('azul', 'verde', 'grafite', 'vinho', 'laranja') then
    raise exception 'invalid accent' using errcode = '22023';
  end if;
  insert into public.public_profiles as p (tenant_id, slug, display_name, tagline, about, phone, whatsapp, email, city, state,
      address_line, hours, policy, show_prices, searchable, accent, updated_by)
    values (p_tenant, v_slug, btrim(coalesce(p_display_name, '')), nullif(btrim(p_tagline), ''), nullif(btrim(p_about), ''),
      app.digits(p_phone), app.digits(p_whatsapp), nullif(lower(btrim(p_email)), ''), nullif(btrim(p_city), ''),
      nullif(upper(btrim(p_state)), ''), nullif(btrim(p_address), ''), nullif(btrim(p_hours), ''), nullif(btrim(p_policy), ''),
      coalesce(p_show_prices, false), coalesce(p_searchable, false), v_accent, app.uid())
  on conflict (tenant_id) do update set slug = excluded.slug, display_name = excluded.display_name,
      tagline = excluded.tagline, about = excluded.about, phone = excluded.phone, whatsapp = excluded.whatsapp,
      email = excluded.email, city = excluded.city, state = excluded.state, address_line = excluded.address_line,
      hours = excluded.hours, policy = excluded.policy, show_prices = excluded.show_prices,
      searchable = excluded.searchable, accent = excluded.accent, updated_at = now(), updated_by = app.uid();
  perform app.audit(p_tenant, 'public_profile_saved', 'public_profiles', p_tenant::text, null,
    pg_catalog.jsonb_build_object('slug', v_slug), 'perfil público salvo');
end $$;

-- Conta uma chamada anônima; recusa o excesso. Só o servidor chama (definer).
create function app.public_read_guard(p_bucket text, p_limit integer) returns void
language plpgsql security definer set search_path = '' as
$$
declare
  v_window timestamptz := date_trunc('minute', now());
  v_hits integer;
begin
  insert into app.rate_hits as r (actor, bucket, window_start, hits)
  values ('00000000-0000-0000-0000-000000000000', p_bucket, v_window, 1)
  on conflict (actor, bucket, window_start) do update set hits = r.hits + 1
  returning r.hits into v_hits;
  if v_hits > p_limit then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  delete from app.rate_hits d
  where d.actor = '00000000-0000-0000-0000-000000000000' and d.bucket = p_bucket and d.window_start < now() - interval '1 hour';
end $$;
revoke all on function app.public_read_guard(text, integer) from public, anon, authenticated;

drop function public.public_profile(text);

create function public.public_profile(p_slug text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare
  v_known boolean;
  v_result jsonb;
begin
  perform app.public_read_guard('public_profile:all', 3000);
  select exists (select 1 from public.public_profiles x where x.slug = p_slug) into v_known;
  perform app.public_read_guard(case when v_known then 'public_profile:' || p_slug else 'public_profile:unknown' end, 300);
  select pg_catalog.jsonb_build_object(
    'slug', p.slug, 'display_name', p.display_name, 'tagline', p.tagline, 'about', p.about,
    'phone', p.phone, 'whatsapp', p.whatsapp, 'email', p.email, 'city', p.city, 'state', p.state,
    'address_line', p.address_line, 'hours', p.hours, 'policy', p.policy, 'searchable', p.searchable, 'accent', p.accent,
    'services', coalesce((
      select pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object(
        'name', c.name, 'duration_min', c.duration_min,
        'price_cents', case when p.show_prices then c.price_cents end) order by s.position)
      from public.public_profile_services s
      join public.catalog_items c on c.tenant_id = s.tenant_id and c.id = s.item_id
      where s.tenant_id = p.tenant_id and c.active and c.kind = 'service'), '[]'::jsonb))
  into v_result
  from public.public_profiles p
  join public.tenants t on t.id = p.tenant_id
  where p.slug = p_slug and p.published and t.status = 'active'
    and app.feature_effective(p.tenant_id, 'crm.public_profile');
  return v_result;
end $$;

revoke all on function public.save_public_profile(uuid, text, text, text, text, text, text, text, text, text, text, text, text, boolean, boolean, text),
  public.public_profile(text) from public, anon;
grant execute on function public.save_public_profile(uuid, text, text, text, text, text, text, text, text, text, text, text, text, boolean, boolean, text) to authenticated;
grant execute on function public.public_profile(text) to anon;
