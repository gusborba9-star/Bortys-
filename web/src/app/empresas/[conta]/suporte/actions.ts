"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { readDecision, readGrant, supportFailure } from "@/lib/support";
import { createClient } from "@/lib/supabase/server";

const page = (tenant: string) => `/empresas/${tenant}/suporte`;

function back(tenant: string, notice: string): never {
  revalidatePath(page(tenant));
  redirect(`${page(tenant)}?aviso=${notice}`);
}
function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  return redirect(isUuid(tenant) ? `${page(tenant)}?aviso=invalido` : "/");
}
const report = async (name: string, error: { code?: string; message?: string }) => {
  if (error.code !== "42501" && error.code !== "22023" && error.code !== "23514") await reportFailure(name, error);
};

export async function grantSupport(form: FormData): Promise<void> {
  await requireUser();
  const input = readGrant(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("grant_support_access", {
    p_tenant: input.tenant,
    p_hours: input.hours,
    p_reason: input.reason,
    p_request: input.request,
  });
  if (error) await report("grant_support_access", error);
  back(input.tenant, error ? supportFailure(error.code, error.message) : "liberado");
}

export async function denySupport(form: FormData): Promise<void> {
  await requireUser();
  const input = readDecision(form, "request");
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("deny_support_request", { p_tenant: input.tenant, p_request: input.id });
  if (error) await report("deny_support_request", error);
  back(input.tenant, error ? supportFailure(error.code, error.message) : "recusado");
}

export async function revokeSupport(form: FormData): Promise<void> {
  await requireUser();
  const input = readDecision(form, "access");
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("revoke_support_access", { p_tenant: input.tenant, p_access: input.id });
  if (error) await report("revoke_support_access", error);
  back(input.tenant, error ? supportFailure(error.code, error.message) : "revogado");
}
