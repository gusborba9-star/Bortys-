import "server-only";

import { requireUser } from "@/lib/auth/session";
import type { CatalogModule, FeatureCatalogRow, FeatureRow, ModuleRow, StaffFeatureRow } from "@/lib/modules";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const UNREADABLE = "Não foi possível ler os módulos.";

/** Os módulos pela visão da empresa. `null` quando o banco diz que a pessoa não os administra. */
export async function companyModules(tenant: string): Promise<ModuleRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("tenant_module_status", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("tenant_module_status", error, UNREADABLE);
  return data as ModuleRow[];
}

/** O catálogo visto de uma empresa. O banco só responde à equipe da Bortys com segundo fator. */
export async function staffTenantModules(tenant: string): Promise<ModuleRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_tenant_modules", { p_tenant: tenant });
  if (error) throw await readFailed("platform_tenant_modules", error, UNREADABLE);
  return data as ModuleRow[];
}

export async function catalogue(): Promise<CatalogModule[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_modules");
  if (error) throw await readFailed("platform_modules", error, UNREADABLE);
  return data as CatalogModule[];
}

export type Company = { id: string; name: string; slug: string; status: string; members: number; units: number };

const PAGE = 50;

async function companies(args: Record<string, string | number | null>): Promise<Company[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_tenants", args);
  if (error) throw await readFailed("platform_tenants", error, "Não foi possível ler as contas.");
  return data as Company[];
}

/** Uma página de contas, na ordem do identificador; `next` é de onde a seguinte continua. */
export async function companyPage(search: string | null, after: string | null) {
  const rows = await companies({ p_search: search, p_after: after, p_limit: PAGE + 1 });
  const shown = rows.slice(0, PAGE);
  return { companies: shown, next: rows.length > PAGE ? shown.at(-1)!.slug : null };
}

export async function company(id: string): Promise<Company | null> {
  return (await companies({ p_id: id }))[0] ?? null;
}

/** Os direitos avulsos desta empresa. Qualquer pessoa ativa dela pode ver; `null` quando o banco recusa. */
export async function companyFeatures(tenant: string): Promise<FeatureRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("tenant_features_status", { p_tenant: tenant });
  if (error && error.code === "42501") return null;
  if (error) throw await readFailed("tenant_features_status", error, UNREADABLE);
  return data as FeatureRow[];
}

/** Os direitos avulsos de uma empresa pela visão da Bortys (padrão, exceção e motivo). */
export async function staffTenantFeatures(tenant: string): Promise<StaffFeatureRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_tenant_features", { p_tenant: tenant });
  if (error) throw await readFailed("platform_tenant_features", error, UNREADABLE);
  return data as StaffFeatureRow[];
}

/** O catálogo de direitos avulsos (visão da Bortys). */
export async function featureCatalogue(): Promise<FeatureCatalogRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_features");
  if (error) throw await readFailed("platform_features", error, UNREADABLE);
  return (data as FeatureCatalogRow[]).map((row) => ({ ...row, overrides: Number(row.overrides) }));
}
