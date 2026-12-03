import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type QueueRow = {
  task_id: string;
  customer_id: string;
  customer: string;
  title: string;
  kind: string;
  due_on: string;
  state: "overdue" | "today" | "upcoming";
  mine: boolean;
  plan_id: string | null;
};

/** Fila de tarefas abertas. `null` para quem não trabalha com acompanhamento. */
export async function followupQueue(tenant: string, scope: "mine" | "all"): Promise<QueueRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("my_followup_queue", { p_tenant: tenant, p_scope: scope });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("my_followup_queue", error, "Não foi possível ler a fila de acompanhamento.");
  return data as QueueRow[];
}

export type TaskRow = {
  task_id: string;
  plan_id: string | null;
  plan_title: string | null;
  plan_status: string | null;
  title: string;
  kind: string;
  due_on: string;
  status: string;
  outcome: string | null;
  note: string | null;
  done_at: string | null;
  mine: boolean;
};

export async function customerFollowups(tenant: string, customer: string): Promise<TaskRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_followups", { p_tenant: tenant, p_customer: customer });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("customer_followups", error, "Não foi possível ler o acompanhamento.");
  return data as TaskRow[];
}

export type TemplateRow = { id: string; name: string; active: boolean; steps: { title: string; kind: string; offset_days: number }[] };

export async function careTemplates(tenant: string): Promise<TemplateRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("care_templates", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("care_templates", error, "Não foi possível ler os modelos.");
  return data as TemplateRow[];
}

export type MetricRow = {
  template: string;
  planned: number;
  on_time: number;
  late: number;
  skipped: number;
  overdue_open: number;
  returned: number;
  return_tasks_done: number;
};

export async function followupMetrics(tenant: string, days: number): Promise<MetricRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("followup_metrics", { p_tenant: tenant, p_days: days });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("followup_metrics", error, "Não foi possível ler os indicadores.");
  return (data as Record<string, number | string>[]).map((row) => ({
    template: String(row.template),
    planned: Number(row.planned),
    on_time: Number(row.on_time),
    late: Number(row.late),
    skipped: Number(row.skipped),
    overdue_open: Number(row.overdue_open),
    returned: Number(row.returned),
    return_tasks_done: Number(row.return_tasks_done),
  }));
}
