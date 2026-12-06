-- Audit direct RPC reads of free-text customer reports and incident notices.
-- Record row counts only; never copy report bodies or incident summaries into the audit event.
CREATE OR REPLACE FUNCTION public.customer_reports(p_tenant uuid, p_customer uuid)
RETURNS TABLE(
  report_id uuid,
  report_kind text,
  report_body text,
  report_at timestamptz,
  task_id uuid,
  task_status text,
  task_due date,
  task_assignee uuid
)
LANGUAGE plpgsql
VOLATILE
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_rows integer := 0;
BEGIN
  PERFORM app.require_perm(p_tenant, 'followups.work');
  IF NOT app.can_see_customer(p_tenant, p_customer) THEN
    RAISE EXCEPTION 'unknown customer' USING errcode = '22023';
  END IF;

  RETURN QUERY
  SELECT r.id, r.kind, r.body, r.created_at, t.id, t.status, t.due_on, t.assignee_id
  FROM public.customer_reports r
  LEFT JOIN public.care_tasks t ON t.tenant_id = r.tenant_id AND t.id = r.task_id
  WHERE r.tenant_id = p_tenant AND r.customer_id = p_customer
  ORDER BY r.created_at DESC, r.id
  LIMIT 100;

  GET DIAGNOSTICS v_rows = ROW_COUNT;
  PERFORM app.audit(
    p_tenant, 'customer_reports_viewed', 'customer_reports', p_customer::text,
    NULL, jsonb_build_object('rows', v_rows), NULL
  );
END
$function$;

CREATE OR REPLACE FUNCTION public.incident_notices_list(p_tenant uuid)
RETURNS TABLE(
  notice_id uuid,
  kind text,
  severity text,
  summary text,
  sent_at timestamptz,
  aware_at timestamptz,
  acknowledged_at timestamptz,
  closed boolean
)
LANGUAGE plpgsql
VOLATILE
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_rows integer := 0;
BEGIN
  PERFORM app.require_perm(p_tenant, 'privacy.manage');

  RETURN QUERY
  SELECT n.id, n.kind, i.severity, n.summary, n.sent_at, i.aware_at,
         n.acknowledged_at, i.status = 'closed'
  FROM public.incident_notices n
  JOIN public.security_incidents i ON i.id = n.incident_id
  WHERE n.tenant_id = p_tenant
  ORDER BY n.sent_at DESC, n.id
  LIMIT 100;

  GET DIAGNOSTICS v_rows = ROW_COUNT;
  PERFORM app.audit(
    p_tenant, 'incident_notices_viewed', 'incident_notices', p_tenant::text,
    NULL, jsonb_build_object('rows', v_rows), NULL
  );
END
$function$;
