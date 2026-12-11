"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { AUTOMATION_EVENTS } from "@/lib/data/automations";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const path = (tenant: string) => `/empresas/${tenant}/automacoes`;
const fail = (tenant: string, code: string): never => redirect(`${path(tenant)}?aviso=${code}`);
const clean = (value: FormDataEntryValue | null, max: number) =>
  typeof value === "string" ? value.trim().slice(0, max) : "";

export async function saveAutomationRule(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const name = clean(form.get("name"), 80);
  const eventType = clean(form.get("event_type"), 80);
  const actionType = clean(form.get("action_type"), 40);
  const title = clean(form.get("title"), 120);
  const from = clean(form.get("from"), 40);
  const to = clean(form.get("to"), 40);
  const description = clean(form.get("description"), 300);
  const severity = clean(form.get("severity"), 20);
  const dueRaw = clean(form.get("due_in_hours"), 3);

  if (!isUuid(tenant) || name.length < 3 || title.length < 3 ||
      !AUTOMATION_EVENTS.includes(eventType as (typeof AUTOMATION_EVENTS)[number]) ||
      !["notify_internal", "create_followup_task"].includes(actionType) ||
      (actionType === "create_followup_task" && (!/^\d{1,3}$/.test(dueRaw) || Number(dueRaw) < 1 || Number(dueRaw) > 720)) ||
      (actionType === "notify_internal" && !["info", "warning"].includes(severity))) {
    if (!isUuid(tenant)) redirect("/");
    fail(tenant, "invalido");
  }

  const conditions: Record<string, string> = {};
  if (from) conditions.from = from;
  if (to) conditions.to = to;
  const actionConfig = actionType === "notify_internal"
    ? { title, severity }
    : { title, description, due_in_hours: Number(dueRaw) };

  const { error } = await (await createClient()).rpc("save_automation_rule", {
    p_tenant: tenant,
    p_rule_id: null,
    p_name: name,
    p_event_type: eventType,
    p_conditions: conditions,
    p_action_type: actionType,
    p_action_config: actionConfig,
  });
  if (error?.code === "42501") fail(tenant, "negado");
  if (error && ["22023", "23514", "23502"].includes(error.code)) fail(tenant, "invalido");
  if (error) {
    await reportFailure("save_automation_rule", error);
    fail(tenant, "falhou");
  }
  revalidatePath(path(tenant));
  redirect(`${path(tenant)}?aviso=salvo`);
}

export async function toggleAutomationRule(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const rule = form.get("rule");
  const enabled = form.get("enabled");
  if (!isUuid(tenant) || !isUuid(rule) || !["true", "false"].includes(String(enabled))) redirect("/");
  const { error } = await (await createClient()).rpc("set_automation_rule_enabled", {
    p_tenant: tenant, p_rule_id: rule, p_enabled: enabled === "true",
  });
  if (error?.code === "42501") fail(tenant, "negado");
  if (error) {
    await reportFailure("set_automation_rule_enabled", error);
    fail(tenant, "falhou");
  }
  revalidatePath(path(tenant));
  redirect(`${path(tenant)}?aviso=atualizado`);
}

export async function setAutomationTaskStatus(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const task = form.get("task");
  const status = clean(form.get("status"), 20);
  if (!isUuid(tenant) || !isUuid(task) || !["open", "done", "cancelled"].includes(status)) redirect("/");
  const { error } = await (await createClient()).rpc("set_automation_task_status", {
    p_tenant: tenant, p_task_id: task, p_status: status,
  });
  if (error?.code === "42501") fail(tenant, "negado");
  if (error) {
    await reportFailure("set_automation_task_status", error);
    fail(tenant, "falhou");
  }
  revalidatePath(path(tenant));
  redirect(`${path(tenant)}?aviso=atualizado`);
}

export async function markAutomationNotificationRead(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const notification = form.get("notification");
  if (!isUuid(tenant) || !isUuid(notification)) redirect("/");
  const { error } = await (await createClient()).rpc("mark_automation_notification_read", {
    p_tenant: tenant, p_notification_id: notification,
  });
  if (error?.code === "42501") fail(tenant, "negado");
  if (error) {
    await reportFailure("mark_automation_notification_read", error);
    fail(tenant, "falhou");
  }
  revalidatePath(path(tenant));
  redirect(`${path(tenant)}?aviso=atualizado`);
}
