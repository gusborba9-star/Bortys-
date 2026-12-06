-- Log access to guardian records because this RPC returns third-party personal data.
-- Only the row count is recorded; no CPF, contact, name or case reference is copied to the audit event.
CREATE OR REPLACE FUNCTION public.customer_guardians_list(p_tenant uuid, p_customer uuid)
RETURNS TABLE(
  guardian_id uuid,
  relation text,
  name text,
  cpf_masked text,
  contact text,
  case_ref text,
  status text,
  declared_at timestamptz,
  checked_at timestamptz,
  ended_at timestamptz,
  ended_reason text
)
LANGUAGE plpgsql
VOLATILE
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_rows integer := 0;
BEGIN
  PERFORM app.require_perm(p_tenant, 'customers.read');
  IF NOT app.can_see_customer(p_tenant, p_customer) THEN
    RAISE EXCEPTION 'unknown customer' USING errcode = '22023';
  END IF;

  RETURN QUERY
  SELECT g.id, g.relation, g.name,
         CASE WHEN g.cpf IS NULL THEN NULL ELSE '***.***.***-' || right(g.cpf, 2) END,
         g.contact, g.case_ref, g.status, g.declared_at, g.checked_at, g.ended_at, g.ended_reason
  FROM public.customer_guardians g
  WHERE g.tenant_id = p_tenant AND g.customer_id = p_customer
  ORDER BY g.declared_at DESC, g.id
  LIMIT 20;

  GET DIAGNOSTICS v_rows = ROW_COUNT;
  PERFORM app.audit(
    p_tenant,
    'guardian_list_viewed',
    'customer_guardians',
    p_customer::text,
    NULL,
    jsonb_build_object('rows', v_rows),
    NULL
  );
END
$function$;
