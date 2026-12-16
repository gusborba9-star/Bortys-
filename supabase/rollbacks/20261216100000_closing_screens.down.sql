-- Desfaz 20261216100000_closing_screens.sql: volta às definições do Fechamento (20261215190000).
-- Os eventos `link_shared` e `link_unavailable` já gravados impedem a volta da restrição antiga: são removidos só se a tabela
-- ainda estiver sem eles (o histórico é append-only, então a restrição é mantida ampla quando há registro).
drop function public.acceptance_request_change(text, text, text);
drop function public.closing_settings(uuid);
drop function public.closing_links(uuid, uuid, uuid);
drop function public.mark_link_shared(uuid, uuid, uuid, text);
drop function public.closing_board(uuid, uuid, int);
create function public.closing_board(p_tenant uuid, p_unit uuid, p_limit int default 100) returns jsonb
language plpgsql security definer set search_path = '' as
$$
declare v_limit int := least(greatest(coalesce(p_limit, 100), 1), 200);
begin
  perform app.closing_gate(p_tenant, p_unit, 'quotes.read');
  return coalesce((
    select jsonb_agg(row_to_json(x)::jsonb order by x.created_at desc) from (
      select q.id as quote_id, q.status, q.total_cents, q.valid_until, q.created_at,
             (pr.id is not null) as proposed, (a.id is not null) as accepted, (f.id is not null) as formalized,
             (q.status = 'approved') as effectuated, (w.id is not null) as has_order,
             coalesce(w.status = 'done', false) as concluded
      from public.quotes q
      left join public.quote_proposals pr on pr.tenant_id = q.tenant_id and pr.quote_id = q.id and pr.state = 'current'
      left join public.acceptances a on a.tenant_id = pr.tenant_id and a.proposal_id = pr.id
      left join public.formalizations f on f.tenant_id = pr.tenant_id and f.proposal_id = pr.id
      left join public.work_orders w on w.tenant_id = q.tenant_id and w.quote_id = q.id and w.status <> 'cancelled'
      where q.tenant_id = p_tenant and q.unit_id = p_unit and q.status in ('sent', 'approved')
        and not coalesce(w.status = 'done', false)
      order by q.created_at desc limit v_limit) x), '[]'::jsonb);
end $$;
revoke all on function public.closing_board(uuid, uuid, int) from public, anon;
grant execute on function public.closing_board(uuid, uuid, int) to authenticated;

create or replace function app.closing_evidence(p_tenant uuid) returns jsonb
language plpgsql stable set search_path = '' as
$$
declare h jsonb; ip text; ua text;
begin
  begin
    h := nullif(pg_catalog.current_setting('request.headers', true), '')::jsonb;
  exception when others then
    h := null;
  end;
  ip := nullif(btrim(split_part(coalesce(h ->> 'cf-connecting-ip', h ->> 'x-forwarded-for', ''), ',', 1)), '');  -- o cabeçalho da borda vem antes: o outro o cliente pode preencher
  ua := nullif(btrim(left(coalesce(h ->> 'user-agent', ''), 300)), '');
  return pg_catalog.jsonb_build_object(
    'ip_hash', case when ip is null then null else app.closing_text_hash(ip || ':' || p_tenant::text) end,
    'ua_hash', case when ua is null then null else app.closing_text_hash(ua || ':' || p_tenant::text) end);
end $$;
revoke all on function app.closing_evidence(uuid) from public, anon, authenticated;

create or replace function public.acceptance_view(p_token text) returns jsonb
language plpgsql volatile security definer set search_path = '' as
$$
declare l public.acceptance_links; p public.quote_proposals; q public.quotes; v_known boolean; v_acc public.acceptances;
        v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  perform app.public_read_guard('acceptance:all', 3000);
  if p_token is null or p_token !~ '^[0-9a-f]{64}$' then
    perform app.public_read_guard('acceptance:unknown', 60);
    return v_unavailable;
  end if;
  select * into l from public.acceptance_links where token_hash = app.closing_text_hash(p_token);
  v_known := found;
  perform app.public_read_guard(case when v_known then 'acceptance:' || l.id::text else 'acceptance:unknown' end,
                                case when v_known then 120 else 60 end);
  if not v_known then return v_unavailable; end if;
  select * into p from public.quote_proposals where tenant_id = l.tenant_id and id = l.proposal_id;
  select * into q from public.quotes where tenant_id = p.tenant_id and unit_id = p.unit_id and id = p.quote_id;
  select * into v_acc from public.acceptances where tenant_id = p.tenant_id and proposal_id = p.id;
  if l.state <> 'active' or l.expires_at <= now() or p.state <> 'current'
     or not exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
     or not exists (select 1 from public.units u where u.tenant_id = l.tenant_id and u.id = l.unit_id and u.state = 'active')
     or not app.feature_effective(l.tenant_id, 'sales.acceptance_link') then
    return v_unavailable;
  end if;
  update public.acceptance_links set view_count = view_count + 1, opened_at = coalesce(opened_at, now()) where tenant_id = l.tenant_id and id = l.id;
  if l.opened_at is null then
    perform app.closing_event(l.tenant_id, l.unit_id, p.quote_id, p.id, 'link_opened', 'customer');
  end if;
  return pg_catalog.jsonb_build_object('ok', true,
    'can_accept', v_acc.id is null and q.status = 'sent' and q.valid_until > now(),
    'accepted', v_acc.id is not null, 'accepted_at', v_acc.accepted_at,
    'expires_at', l.expires_at, 'proposal_hash', p.content_hash, 'terms_hash', p.terms_hash, 'proposal', p.content);
end $$;
revoke all on function public.acceptance_view(text) from public, authenticated;
grant execute on function public.acceptance_view(text) to anon;

drop trigger a_guard on public.acceptance_links;
create trigger a_guard before update or delete on public.acceptance_links
  for each row execute function app.guard_closing_row('state', 'opened_at', 'view_count', 'revoked_at', 'revoked_reason');
alter table public.acceptance_links drop column blocked_count, drop column blocked_at;

do $$
begin
  if not exists (select 1 from public.closing_events where kind in ('link_shared', 'link_unavailable', 'change_requested')) then
    alter table public.closing_events drop constraint closing_events_kind_check;
    alter table public.closing_events add constraint closing_events_kind_check check (kind in (
      'proposal_issued', 'proposal_superseded', 'proposal_withdrawn', 'link_created', 'link_revoked', 'link_opened', 'accepted',
      'formalized', 'effectuated', 'order_created'));
  end if;
end $$;
