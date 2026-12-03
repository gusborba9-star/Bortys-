"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import {
  followupNoticeFor,
  readAddTask,
  readCancel,
  readFinish,
  readReassign,
  readStart,
  readTemplate,
  readTemplateActive,
} from "@/lib/followups";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const queue = (tenant: string) => `/empresas/${tenant}/acompanhamento`;
const ficha = (tenant: string, customer: string) => `/empresas/${tenant}/clientes/${customer}`;

/** Volta para a fila, ou para a ficha de onde o pedido saiu, e lê tudo de novo. */
function back(tenant: string, customer: string | null, notice: string): never {
  revalidatePath(queue(tenant));
  if (customer) revalidatePath(ficha(tenant, customer));
  redirect(`${customer ? ficha(tenant, customer) : queue(tenant)}?aviso=${notice}`);
}

function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  if (!isUuid(tenant)) redirect("/");
  redirect(`${isUuid(customer) ? ficha(tenant, customer) : queue(tenant)}?aviso=invalido`);
}

export async function saveTemplate(form: FormData): Promise<void> {
  await requireUser();
  const input = readTemplate(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("save_care_template", {
    p_tenant: input.tenant,
    p_template: input.template,
    p_name: input.name,
    p_steps: input.steps,
  });
  if (error) await reportFailure("save_care_template", error);
  back(input.tenant, null, error ? followupNoticeFor(error.code) : "salvo");
}

export async function setTemplateActive(form: FormData): Promise<void> {
  await requireUser();
  const input = readTemplateActive(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_care_template_active", {
    p_tenant: input.tenant,
    p_template: input.template,
    p_active: input.active,
  });
  if (error) await reportFailure("set_care_template_active", error);
  back(input.tenant, null, error ? followupNoticeFor(error.code) : "salvo");
}

export async function startPlan(form: FormData): Promise<void> {
  await requireUser();
  const input = readStart(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("start_care_plan", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_template: input.template,
    p_start: input.start,
  });
  if (error) await reportFailure("start_care_plan", error);
  back(input.tenant, input.customer, error ? followupNoticeFor(error.code) : "iniciado");
}

export async function addTask(form: FormData): Promise<void> {
  await requireUser();
  const input = readAddTask(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("add_care_task", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_title: input.title,
    p_kind: input.kind,
    p_due: input.due,
  });
  if (error) await reportFailure("add_care_task", error);
  back(input.tenant, input.customer, error ? followupNoticeFor(error.code) : "registrado");
}

export async function finishTask(form: FormData): Promise<void> {
  await requireUser();
  const input = readFinish(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("finish_care_task", {
    p_tenant: input.tenant,
    p_task: input.task,
    p_status: input.status,
    p_outcome: input.outcome,
    p_note: input.note,
  });
  if (error) await reportFailure("finish_care_task", error);
  back(input.tenant, input.customer, error ? followupNoticeFor(error.code) : "salvo");
}

export async function cancelPlan(form: FormData): Promise<void> {
  await requireUser();
  const input = readCancel(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("cancel_care_plan", { p_tenant: input.tenant, p_plan: input.plan });
  if (error) await reportFailure("cancel_care_plan", error);
  back(input.tenant, input.customer, error ? followupNoticeFor(error.code) : "cancelado");
}

export async function reassignTask(form: FormData): Promise<void> {
  await requireUser();
  const input = readReassign(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("reassign_care_task", {
    p_tenant: input.tenant,
    p_task: input.task,
    p_membership: input.to,
  });
  if (error) await reportFailure("reassign_care_task", error);
  back(input.tenant, null, error ? followupNoticeFor(error.code) : "passada");
}
