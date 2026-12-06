-- Audit direct reads of the privacy request inbox. Do not copy request notes or names into the audit payload.
CREATE OR REPLACE FUNCTION public.data_requests_list(
  p_tenant uuid,
  p_scope text DEFAULT 'open'::text
)
RETURNS TABLE(
  request_id uuid,
  customer_id uuid,
  customer_name text,
  kind text,
  source text,
  note text,
  status text,
  created_at timestamptz,
  due_at timestamptz,
  alert text,
  reiterations integer,
  reiterated_at timestamptz,
  resolution text,
  resolution_note text,
  resolved_at timestamptz,
  erased boolean
)
LANGUAGE plpgsql
VOLATILE
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_rows integer := 0;
BEGIN
  PERFORM app.require_privacy(p_tenant);
  IF p_scope IS NULL OR p_scope NOT IN ('open', 'all') THEN
    RAISE EXCEPTION 'invalid scope' USING errcode = '22023';
  END IF;

  RETURN QUERY
  SELECT r.id, r.customer_id, c.name, r.kind, r.source, r.note, r.status, r.created_at, r.due_at,
         CASE WHEN r.status <> 'open' THEN NULL
              WHEN now() > r.due_at THEN 'overdue'
              WHEN now() >= r.created_at + interval '14 days' THEN 'urgent'
              WHEN now() >= r.created_at + interval '10 days' THEN 'soon'
              ELSE 'ok' END,
         r.reiterations, r.reiterated_at, r.resolution, r.resolution_note, r.resolved_at,
         c.erased_at IS NOT NULL
  FROM public.data_requests r
  JOIN public.customers c ON c.tenant_id = r.tenant_id AND c.id = r.customer_id
  WHERE r.tenant_id = p_tenant AND (p_scope = 'all' OR r.status = 'open')
  ORDER BY (r.status = 'open') DESC, r.reiterated_at DESC NULLS LAST, r.due_at, r.id
  LIMIT 200;

  GET DIAGNOSTICS v_rows = ROW_COUNT;
  PERFORM app.audit(
    p_tenant,
    'data_requests_list_viewed',
    'data_requests',
    p_tenant::text,
    NULL,
    jsonb_build_object('rows', v_rows, 'scope', p_scope),
    NULL
  );
END
$function$;
