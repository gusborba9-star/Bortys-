import "server-only";

import { requireUser } from "@/lib/auth/session";
import { requireStaff } from "@/lib/auth/staff";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

type Client = Awaited<ReturnType<typeof createClient>>;
async function call<T>(
  run: (supabase: Client) => PromiseLike<{ data: unknown; error: { code?: string; message?: string } | null }>,
  name: string,
  message: string,
  closedAs: string[] = ["42501"],
): Promise<T | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await run(supabase);
  if (error && closedAs.includes(error.code ?? "")) return null;
  if (error) throw await readFailed(name, error, message);
  return data as T;
}

export type CompanyPrivacy = {
  care_sector: "health" | "other";
  privacy_contact: string | null;
  open_requests: number;
  overdue_requests: number;
  notices_pending: number;
  can_manage: boolean;
};
export async function companyPrivacy(tenant: string): Promise<CompanyPrivacy | null> {
  const rows = await call<CompanyPrivacy[]>((s) => s.rpc("company_privacy", { p_tenant: tenant }), "company_privacy", "Não foi possível ler a privacidade da empresa.");
  return rows?.[0] ?? null;
}

export type RetentionRule = { retention_class: string; retention_years: number | null; retention_from: string };
export async function retentionRules(tenant: string): Promise<RetentionRule[]> {
  return (await call<RetentionRule[]>((s) => s.rpc("retention_rules", { p_tenant: tenant }), "retention_rules", "Não foi possível ler os prazos de guarda.")) ?? [];
}

export type DataRequest = {
  request_id: string;
  customer_id: string;
  customer_name: string;
  kind: string;
  source: string;
  note: string | null;
  status: string;
  created_at: string;
  due_at: string;
  alert: string;
  reiterations: number;
  reiterated_at: string | null;
  resolution: string | null;
  resolution_note: string | null;
  resolved_at: string | null;
  erased: boolean;
};
/** A caixa de pedidos dos titulares. `null` para quem não atende os titulares. */
export async function dataRequests(tenant: string, scope: "open" | "closed" | "all" = "open"): Promise<DataRequest[] | null> {
  return call<DataRequest[]>((s) => s.rpc("data_requests_list", { p_tenant: tenant, p_scope: scope }), "data_requests_list", "Não foi possível ler os pedidos dos titulares.");
}

export type NoticeRow = {
  notice_id: string;
  kind: string;
  severity: string;
  summary: string;
  sent_at: string;
  aware_at: string;
  acknowledged_at: string | null;
  closed: boolean;
};
export async function incidentNotices(tenant: string): Promise<NoticeRow[] | null> {
  return call<NoticeRow[]>((s) => s.rpc("incident_notices_list", { p_tenant: tenant }), "incident_notices_list", "Não foi possível ler os avisos de incidente.");
}

export type Guardian = {
  guardian_id: string;
  relation: string;
  name: string;
  cpf_masked: string | null;
  contact: string | null;
  case_ref: string | null;
  status: string;
  declared_at: string;
  checked_at: string | null;
  ended_at: string | null;
  ended_reason: string | null;
};
export async function guardiansOf(tenant: string, customer: string): Promise<Guardian[] | null> {
  return call<Guardian[]>((s) => s.rpc("customer_guardians_list", { p_tenant: tenant, p_customer: customer }), "customer_guardians_list", "Não foi possível ler os responsáveis.", ["42501", "22023"]);
}
export type AdulthoodNotice = { customer_id: string; customer_name: string; turns_on: string; days_left: number };
export async function adulthoodNotices(tenant: string): Promise<AdulthoodNotice[]> {
  return (await call<AdulthoodNotice[]>((s) => s.rpc("adulthood_notices", { p_tenant: tenant }), "adulthood_notices", "Não foi possível ler os avisos de maioridade.")) ?? [];
}
export type Dependence = { birth_date: string | null; legal_representation: boolean };
export async function customerDependence(tenant: string, customer: string): Promise<Dependence | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("customers")
    .select("birth_date,legal_representation")
    .eq("tenant_id", tenant)
    .eq("id", customer)
    .maybeSingle();
  if (error) throw await readFailed("customers", error, "Não foi possível ler o cadastro.");
  return (data as Dependence | null) ?? null;
}

export type MyBasis = { basis: "health_care" | "consent"; consent_required: boolean; consent_given: boolean };
export type MyGuardianship = {
  dependent: boolean;
  guardian_active: boolean;
  relation: string | null;
  declared_at: string | null;
  turns_adult_on: string | null;
  days_left: number | null;
  notice: boolean;
  needs_declaration: boolean;
};
export type MyRequest = {
  request_id: string;
  company: string;
  kind: string;
  status: string;
  state: "open" | "overdue" | "done" | "refused";
  created_at: string;
  due_at: string;
  can_reiterate: boolean;
  reiterations: number;
  contact: string | null;
  resolution: string | null;
  resolution_note: string | null;
  retain_until: string | null;
};
/** Tudo da página de privacidade do paciente, de uma vez. */
export async function myPrivacy(link: string): Promise<{
  basis: MyBasis;
  retention: RetentionRule[];
  guardianship: MyGuardianship;
} | null> {
  await requireUser();
  const supabase = await createClient();
  const [basis, retention, guardianship] = await Promise.all([
    supabase.rpc("my_channel_basis", { p_link: link }),
    supabase.rpc("my_channel_retention", { p_link: link }),
    supabase.rpc("my_channel_guardianship", { p_link: link }),
  ]);
  for (const answer of [basis, retention, guardianship]) {
    if (answer.error?.code === "22023") return null;
    if (answer.error) throw await readFailed("my_privacy", answer.error, "Não foi possível ler a privacidade.");
  }
  return {
    basis: (basis.data as MyBasis[])[0]!,
    retention: retention.data as RetentionRule[],
    guardianship: (guardianship.data as MyGuardianship[])[0]!,
  };
}
export async function myPrivacyRequests(): Promise<MyRequest[]> {
  return (await call<MyRequest[]>((s) => s.rpc("my_privacy_requests"), "my_privacy_requests", "Não foi possível ler os seus pedidos.")) ?? [];
}

export type Incident = {
  incident_id: string;
  title: string;
  severity: string;
  status: string;
  aware_at: string;
  notice_due_at: string;
  tenants_total: number;
  tenants_noticed: number;
  deadline: string;
  hours_left: number;
  created_at: string;
};
export type IncidentTenant = {
  tenant_id: string;
  tenant_name: string;
  preliminary_at: string | null;
  last_notice_at: string | null;
  notices: number;
  acknowledged: boolean;
};
export async function platformIncidents(): Promise<Incident[]> {
  await requireStaff();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_incidents", { p_status: null });
  if (error) throw await readFailed("platform_incidents", error, "Não foi possível ler os incidentes.");
  return data as Incident[];
}
export async function platformIncidentTenants(incident: string): Promise<IncidentTenant[]> {
  await requireStaff();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_incident_tenants", { p_incident: incident });
  if (error) throw await readFailed("platform_incident_tenants", error, "Não foi possível ler as empresas do incidente.");
  return data as IncidentTenant[];
}
export async function platformTenantNames(): Promise<{ id: string; name: string }[]> {
  await requireStaff();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_tenants", { p_search: null, p_after: null });
  if (error) throw await readFailed("platform_tenants", error, "Não foi possível ler as empresas.");
  return (data as { id: string; name: string }[]).map((row) => ({ id: row.id, name: row.name }));
}
