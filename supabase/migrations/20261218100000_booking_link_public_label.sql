-- O link do cliente nunca mostra o nome interno do recurso: só o rótulo público (nulo ou vazio => sem recurso).
-- create or replace preserva as permissões já definidas (função interna, sem acesso de anon/authenticated).
create or replace function app.link_view_ext(p_link uuid, p_tenant uuid, p_unit uuid, p_kind text, p_subject uuid, p_expires timestamptz, p_company text)
returns jsonb
language plpgsql stable security definer set search_path = '' as
$$
declare
  r public.order_requests; w public.work_orders; b public.bookings; p record; v_done int; v_item uuid; v_ok boolean; v_when boolean;
  v_unavailable constant jsonb := pg_catalog.jsonb_build_object('ok', false, 'error', 'unavailable');
begin
  if p_kind = 'order_response' then
    select * into r from public.order_requests x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_subject and x.link_id = p_link;
    if not found then return v_unavailable; end if;
    select * into w from public.work_orders x where x.tenant_id = r.tenant_id and x.id = r.order_id;
    if not found or w.status = 'cancelled' then return v_unavailable; end if;
    return pg_catalog.jsonb_build_object('ok', true, 'kind', 'order_response', 'company', p_company, 'expires_at', p_expires,
      'request', pg_catalog.jsonb_build_object('kind', r.kind, 'title', r.title, 'body', r.body, 'amount_cents', r.amount_cents,
        'state', app.request_state(r), 'answered_at', r.answered_at, 'answer', r.answer_text));
  elsif p_kind = 'booking_change' then
    select * into b from public.bookings x where x.tenant_id = p_tenant and x.unit_id = p_unit and x.id = p_subject;
    if not found then return v_unavailable; end if;
    select * into p from app.booking_policy(p_tenant, p_unit);
    select count(*) into v_done from public.booking_changes c where c.tenant_id = p_tenant and c.booking_id = b.id and c.kind = 'rescheduled';
    v_item := app.booking_item(p_tenant, b.id);
    v_when := b.status = 'confirmed' and now() <= b.starts_at - make_interval(mins => p.notice_min);
    return pg_catalog.jsonb_build_object('ok', true, 'kind', 'booking_change', 'company', p_company, 'expires_at', p_expires,
      'booking', pg_catalog.jsonb_build_object('starts_at', b.starts_at, 'ends_at', b.ends_at, 'state', b.status,
        'service', (select i.name from public.catalog_items i where i.tenant_id = p_tenant and i.id = v_item),
        'resource', (select nullif(pg_catalog.btrim(x.public_label), '') from public.resources x where x.tenant_id = b.tenant_id and x.id = b.resource_id)),
      'policy', pg_catalog.jsonb_build_object('notice_min', p.notice_min, 'reschedules_left', greatest(p.max_reschedules - v_done, 0),
        'can_reschedule', v_when and v_item is not null and v_done < p.max_reschedules,
        'can_cancel', v_when and p.allow_cancel));
  end if;
  return v_unavailable;
end $$;
