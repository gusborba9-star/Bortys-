"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { readEntryCreate, readEntryRevoke, readPolicy, readRequestDecision, readSentinelPolicy } from "@/lib/channel";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const hub = (tenant: string) => `/empresas/${tenant}/canal`;

function back(tenant: string, notice: string): never {
  revalidatePath(hub(tenant));
  redirect(`${hub(tenant)}?aviso=${notice}`);
}

const noticeFor = (code: string | undefined, fallback: string) =>
  code === "42501" ? "negado" : code === "53400" ? "limite" : code === "22023" || code === "23514" ? "invalido" : fallback;

export async function createEntry(form: FormData): Promise<void> {
  await requireUser();
  const input = readEntryCreate(form);
  if (!input) {
    const tenant = form.get("tenant");
    return redirect(isUuid(tenant) ? `${hub(tenant)}?aviso=invalido` : "/");
  }
  const supabase = await createClient();
  const { error } = await supabase.rpc("create_channel_entry", {
    p_tenant: input.tenant,
    p_label: input.label,
    p_unit: input.unit,
    p_member: input.member,
  });
  if (error) await reportFailure("create_channel_entry", error);
  back(input.tenant, error ? noticeFor(error.code, "falha") : "criado");
}

export async function revokeEntry(form: FormData): Promise<void> {
  await requireUser();
  const input = readEntryRevoke(form);
  if (!input) return redirect("/");
  const supabase = await createClient();
  const { error } = await supabase.rpc("revoke_channel_entry", { p_tenant: input.tenant, p_entry: input.entry });
  if (error) await reportFailure("revoke_channel_entry", error);
  back(input.tenant, error ? noticeFor(error.code, "falha") : "encerrado");
}

export async function decideRequest(form: FormData): Promise<void> {
  await requireUser();
  const input = readRequestDecision(form);
  if (!input) {
    const tenant = form.get("tenant");
    return redirect(isUuid(tenant) ? `${hub(tenant)}?aviso=invalido` : "/");
  }
  const supabase = await createClient();
  const { error } = input.approve
    ? await supabase.rpc("approve_channel_request", { p_tenant: input.tenant, p_request: input.request, p_customer: input.customer })
    : await supabase.rpc("reject_channel_request", { p_tenant: input.tenant, p_request: input.request });
  if (error) await reportFailure(input.approve ? "approve_channel_request" : "reject_channel_request", error);
  const failed = error?.message?.includes("choose an existing customer") ? "escolha" : noticeFor(error?.code, "falha");
  back(input.tenant, error ? failed : input.approve ? "aprovado" : "recusado");
}

export async function savePolicy(form: FormData): Promise<void> {
  await requireUser();
  const input = readPolicy(form);
  if (!input) {
    const tenant = form.get("tenant");
    return redirect(isUuid(tenant) ? `${hub(tenant)}?aviso=invalido` : "/");
  }
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_channel_policy", {
    p_tenant: input.tenant,
    p_hours: input.hours,
    p_hours_text: input.hoursText,
    p_urgency: input.urgency,
  });
  if (error) await reportFailure("set_channel_policy", error);
  back(input.tenant, error ? noticeFor(error.code, "falha") : "politica");
}

export async function saveSentinelPolicy(form: FormData): Promise<void> {
  await requireUser();
  const input = readSentinelPolicy(form);
  if (!input) {
    const tenant = form.get("tenant");
    return redirect(isUuid(tenant) ? `${hub(tenant)}?aviso=invalido` : "/");
  }
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_sentinel_policy", { p_tenant: input.tenant, p_return_days: input.returnDays, p_wait_days: input.waitDays });
  if (error) await reportFailure("set_sentinel_policy", error);
  back(input.tenant, error ? noticeFor(error.code, "falha") : "sentinela");
}
