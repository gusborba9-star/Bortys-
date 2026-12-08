import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type ReceivableRow = {
  id: string;
  source_type: string;
  source_id: string | null;
  kind: string;
  title: string;
  customer_id: string | null;
  total_cents: number | string;
  paid_cents: number | string;
  currency: string;
  due_on: string;
  status: string;
  overdue: boolean;
  created_at: string;
};
export type ReceivablesView = {
  today: string;
  summary: { to_receive_cents: number | string; overdue_cents: number | string; received_cents: number | string };
  items: ReceivableRow[];
};
export type PaymentRow = {
  id: string;
  kind: string;
  amount_cents: number | string;
  method: string;
  received_on: string;
  reverses_id: string | null;
  note: string | null;
  created_at: string;
};
export type ApprovedQuote = { id: string; customer_id: string; total_cents: number | string };

/** Visão da unidade. `null` para quem não lê o financeiro ou não o tem ligado. */
export async function receivablesView(tenant: string, unit: string, status: string | null): Promise<ReceivablesView | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("receivables_overview", {
    p_tenant: tenant,
    p_unit: unit,
    p_status: status,
    p_limit: 200,
  });
  if (error && error.code === "42501") return null;
  if (error) throw await readFailed("receivables_overview", error, "Não foi possível ler as contas a receber.");
  return data as ReceivablesView;
}

export async function receivablePayments(tenant: string, unit: string, receivable: string): Promise<PaymentRow[]> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("receivable_payments_list", {
    p_tenant: tenant,
    p_unit: unit,
    p_receivable: receivable,
  });
  if (error) throw await readFailed("receivable_payments_list", error, "Não foi possível ler as baixas.");
  return data as PaymentRow[];
}

export async function approvedQuotes(tenant: string, unit: string): Promise<ApprovedQuote[]> {
  await requireUser();
  const { data, error } = await (await createClient())
    .from("quotes")
    .select("id,customer_id,total_cents")
    .eq("tenant_id", tenant)
    .eq("unit_id", unit)
    .eq("status", "approved")
    .limit(100);
  if (error) throw await readFailed("quotes", error, "Não foi possível ler os orçamentos aprovados.");
  return data as ApprovedQuote[];
}
