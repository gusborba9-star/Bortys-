"use server";

import { readAllow, readEntitlement, readFeatureGrant, readToggle } from "@/lib/modules";
import { staffAct } from "../../act";

const page = (request: { tenant: string }) => `/plataforma/empresas/${request.tenant}`;

export async function setEntitlement(form: FormData): Promise<void> {
  await staffAct(form, (data) => readEntitlement(data), page, (supabase, request, reason) =>
    supabase.rpc("platform_set_entitlement", {
      p_tenant: request.tenant,
      p_module: request.module,
      p_valid_until: request.until,
      p_reason: reason,
    }),
  );
}

export async function setPilot(form: FormData): Promise<void> {
  await staffAct(form, readAllow, page, (supabase, request, reason) =>
    supabase.rpc("platform_allow_module", {
      p_tenant: request.tenant,
      p_module: request.module,
      p_allowed: request.allowed,
      p_reason: reason,
    }),
  );
}

export async function setForCompany(form: FormData): Promise<void> {
  await staffAct(form, readToggle, page, (supabase, request, reason) =>
    supabase.rpc("platform_set_tenant_module", {
      p_tenant: request.tenant,
      p_module: request.module,
      p_enabled: request.enabled,
      p_reason: reason,
    }),
  );
}

export async function setFeature(form: FormData): Promise<void> {
  await staffAct(form, (data) => readFeatureGrant(data), page, (supabase, request, reason) =>
    supabase.rpc("platform_set_tenant_feature", {
      p_tenant: request.tenant,
      p_feature: request.feature,
      p_granted: request.granted,
      p_valid_until: request.until,
      p_reason: reason,
    }),
  );
}
