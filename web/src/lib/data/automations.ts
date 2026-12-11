import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import type { Message } from "@/lib/i18n/translate";

export type AutomationRule = {
  id: string;
  name: string;
  event_type: string;
  conditions: Record<string, string>;
  action_type: "notify_internal" | "create_followup_task";
  action_config: Record<string, string | number>;
  enabled: boolean;
  rule_version: number;
  created_at: string;
};

export type AutomationRun = {
  id: string;
  rule_id: string;
  rule_name: string;
  event_type: string;
  outcome: "succeeded" | "skipped" | "rate_limited";
  details: Record<string, string | null>;
  created_at: string;
};

export type AutomationTask = {
  id: string;
  rule_id: string;
  related_type: string;
  related_id: string;
  title: string;
  description: string | null;
  due_at: string;
  status: "open" | "done" | "cancelled";
  created_at: string;
};

export type AutomationNotification = {
  id: string;
  rule_id: string;
  title: string;
  body: string;
  severity: "info" | "warning";
  read_at: string | null;
  created_at: string;
};

export type AutomationDashboard = {
  can_manage: boolean;
  rules: AutomationRule[];
  runs: AutomationRun[];
  tasks: AutomationTask[];
  notifications: AutomationNotification[];
};

export async function automationDashboard(tenant: string): Promise<AutomationDashboard | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("automation_dashboard", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("automation_dashboard", error, "Não foi possível ler as automações.");
  return data as AutomationDashboard;
}

export const AUTOMATION_EVENTS = [
  "work_orders.status_changed",
  "quotes.status_changed",
  "bookings.status_changed",
  "service_requests.status_changed",
  "customers.status_changed",
] as const;

export function automationEventLabel(value: string): Message {
  const labels: Record<string, Message> = {
    "work_orders.status_changed": "Mudança de status da ordem de serviço",
    "quotes.status_changed": "Mudança de status do orçamento",
    "bookings.status_changed": "Mudança de status do agendamento",
    "service_requests.status_changed": "Mudança de status da solicitação",
    "customers.status_changed": "Mudança de status do cliente",
  };
  return Object.hasOwn(labels, value) ? labels[value]! : "Evento desconhecido";
}

export function automationActionLabel(value: string): Message {
  return value === "create_followup_task" ? "Criar tarefa de acompanhamento" : "Notificação interna";
}

export function automationOutcomeLabel(value: string): Message {
  const labels: Record<string, Message> = {
    succeeded: "Executada",
    skipped: "Ignorada pelas condições",
    rate_limited: "Limite de execução atingido",
  };
  return Object.hasOwn(labels, value) ? labels[value]! : "Estado desconhecido";
}
