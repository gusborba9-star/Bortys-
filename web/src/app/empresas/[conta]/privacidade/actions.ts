"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import {
  privacyFailure,
  readContact,
  readErasure,
  readNoticeAck,
  readRegister,
  readResolve,
  readSector,
} from "@/lib/privacy";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const page = (tenant: string) => `/empresas/${tenant}/privacidade`;

function back(tenant: string, notice: string): never {
  revalidatePath(page(tenant));
  redirect(`${page(tenant)}?aviso=${notice}`);
}
function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  return redirect(isUuid(tenant) ? `${page(tenant)}?aviso=invalido` : "/");
}
const report = async (name: string, error: { code?: string }) => {
  if (error.code !== "42501" && error.code !== "22023" && error.code !== "23514") await reportFailure(name, error);
};

export async function setSector(form: FormData): Promise<void> {
  await requireUser();
  const input = readSector(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("set_company_sector", { p_tenant: input.tenant, p_sector: input.sector });
  if (error) await report("set_company_sector", error);
  back(input.tenant, error ? privacyFailure(error.code) : "tipo");
}

export async function setContact(form: FormData): Promise<void> {
  await requireUser();
  const input = readContact(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("set_company_privacy_contact", { p_tenant: input.tenant, p_email: input.email });
  if (error) await report("set_company_privacy_contact", error);
  back(input.tenant, error ? privacyFailure(error.code) : "contato");
}

export async function registerRequest(form: FormData): Promise<void> {
  await requireUser();
  const input = readRegister(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("register_data_request", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_kind: input.kind,
    p_note: input.note,
  });
  if (error) await report("register_data_request", error);
  back(input.tenant, error ? privacyFailure(error.code) : "registrado");
}

export async function resolveRequest(form: FormData): Promise<void> {
  await requireUser();
  const input = readResolve(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("resolve_data_request", {
    p_tenant: input.tenant,
    p_request: input.request,
    p_outcome: input.outcome,
    p_reason: input.reason,
    p_note: input.note,
  });
  if (error) await report("resolve_data_request", error);
  back(input.tenant, error ? privacyFailure(error.code) : input.outcome === "done" ? "respondido" : "recusado");
}

export async function eraseData(form: FormData): Promise<void> {
  await requireUser();
  const input = readErasure(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("execute_erasure", { p_tenant: input.tenant, p_request: input.request });
  if (error) await report("execute_erasure", error);
  // 22023 aqui é a empresa ainda dever algo à pessoa (reserva, OS, orçamento): vira aviso próprio
  back(input.tenant, error ? (error.code === "22023" ? "pendencia" : privacyFailure(error.code)) : "excluido");
}

export async function acknowledgeNotice(form: FormData): Promise<void> {
  await requireUser();
  const input = readNoticeAck(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("acknowledge_incident_notice", { p_tenant: input.tenant, p_notice: input.notice });
  if (error) await report("acknowledge_incident_notice", error);
  back(input.tenant, error ? privacyFailure(error.code) : "confirmado");
}
