import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type CustomerFinance = {
  today: string;
  summary: { to_receive_cents: number | string; overdue_cents: number | string; paid_cents: number | string; last_payment_on: string | null };
  items: { id: string; title: string; installment_no: number; installments: number; total_cents: number | string; paid_cents: number | string; due_on: string; status: string; overdue: boolean }[];
  attempts: { id: string; receivable_id: string; method: string; status: string; amount_cents: number | string; refunded_cents: number | string; created_at: string }[];
  documents: { id: string; receivable_id: string; kind: string; status: string; number: string | null; series: string | null; created_at: string }[];
};
export type CashReport = {
  period: { from: string; to: string };
  today: string;
  received_cents: number | string;
  reversed_cents: number | string;
  fees_cents: number | string;
  overdue_cents: number | string;
  paid_cents: number | string;
  paid_reversed_cents: number | string;
  net_cents: number | string;
  payables_overdue_cents: number | string;
  paid_by_day: { day: string; paid_cents: number | string; reversed_cents: number | string }[];
  outflow_forecast: { week_start: string; cents: number | string; installments: number }[];
  by_day: { day: string; received_cents: number | string; reversed_cents: number | string }[];
  by_method: { method: string; received_cents: number | string; reversed_cents: number | string }[];
  forecast: { week_start: string; cents: number | string; installments: number }[];
};

/** Financeiro de um cliente numa unidade. `null` para quem não lê o financeiro ou não o tem ligado. */
export async function customerFinance(tenant: string, unit: string, customer: string): Promise<CustomerFinance | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("customer_finance", { p_tenant: tenant, p_unit: unit, p_customer: customer });
  if (error && (error.code === "42501" || error.code === "22023")) return null;
  if (error) throw await readFailed("customer_finance", error, "Não foi possível ler o financeiro do cliente.");
  return data as CustomerFinance;
}

/** Caixa do período. `null` para quem não lê o financeiro; `"invalid"` para período fora do limite. */
export async function cashReport(tenant: string, unit: string, from: string | null, to: string | null): Promise<CashReport | null | "invalid"> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("cash_report", { p_tenant: tenant, p_unit: unit, p_from: from, p_to: to });
  if (error && error.code === "42501") return null;
  if (error && error.code === "22023") return "invalid";
  if (error) throw await readFailed("cash_report", error, "Não foi possível ler o caixa.");
  return data as CashReport;
}
