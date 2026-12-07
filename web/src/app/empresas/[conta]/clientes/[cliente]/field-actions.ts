"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { customerNoticeFor } from "@/lib/customers";
import { readAttachmentRemove, readCancel, readFinish, readResolve, readSchedule, readVisitRef } from "@/lib/field";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const page = (tenant: string, customer: string) => `/empresas/${tenant}/clientes/${customer}`;

function back(tenant: string, customer: string, notice: string): never {
  revalidatePath(page(tenant, customer));
  revalidatePath(`/empresas/${tenant}/campo`);
  redirect(`${page(tenant, customer)}?aviso=${notice}`);
}
function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  return redirect(isUuid(tenant) && isUuid(customer) ? `${page(tenant, customer)}?aviso=invalido` : "/");
}
/** Recusa esperada do banco (permissão, recurso, dado inválido) não é falha do sistema. */
const expected = (code: string | undefined) => code === "42501" || code === "22023" || code === "23514" || code === "0A000" || code === "53400";
const report = async (name: string, error: { code?: string }) => {
  if (!expected(error.code)) await reportFailure(name, error);
};

export async function scheduleVisit(form: FormData): Promise<void> {
  await requireUser();
  const input = readSchedule(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("schedule_field_visit", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_professional: input.professional,
    p_when: input.when,
    p_address_note: input.note,
  });
  if (error) await report("schedule_field_visit", error);
  back(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "visita_agendada");
}

export async function checkinVisit(form: FormData): Promise<void> {
  await requireUser();
  const input = readVisitRef(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("field_visit_checkin", { p_tenant: input.tenant, p_visit: input.visit });
  if (error) await report("field_visit_checkin", error);
  back(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "chegada");
}

export async function finishVisit(form: FormData): Promise<void> {
  await requireUser();
  const input = readFinish(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("field_visit_finish", {
    p_tenant: input.tenant,
    p_visit: input.visit,
    p_outcome: input.outcome,
    p_note: input.note,
    p_guidance: input.guidance,
  });
  if (error) await report("field_visit_finish", error);
  back(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "visita_encerrada");
}

export async function cancelVisit(form: FormData): Promise<void> {
  await requireUser();
  const input = readCancel(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("cancel_field_visit", { p_tenant: input.tenant, p_visit: input.visit, p_reason: input.reason });
  if (error) await report("cancel_field_visit", error);
  back(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "visita_cancelada");
}

export async function resolveVisitFollowup(form: FormData): Promise<void> {
  await requireUser();
  const input = readResolve(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("resolve_field_visit_followup", { p_tenant: input.tenant, p_visit: input.visit, p_note: input.note });
  if (error) await report("resolve_field_visit_followup", error);
  back(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "pendencia_resolvida");
}

export async function removeAttachment(form: FormData): Promise<void> {
  await requireUser();
  const input = readAttachmentRemove(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("remove_attachment", { p_tenant: input.tenant, p_attachment: input.attachment, p_reason: input.reason });
  if (error) await report("remove_attachment", error);
  back(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "anexo_removido");
}
