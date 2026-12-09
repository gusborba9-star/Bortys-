import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

type Num = number | string;

export type Supplier = {
  id: string;
  name: string;
  document: string | null;
  contact: string | null;
  payment_terms_days: number;
  lead_time_days: number;
  active: boolean;
  prices: { stock_item_id: string; unit_cost_cents: Num; min_order_qty: Num; lead_time_days: number | null }[];
};
export type PurchaseItem = {
  id: string;
  name: string;
  on_hand: Num;
  min_qty: Num;
  max_qty: Num | null;
  avg_cost_cents: Num;
  last_cost_cents: Num | null;
};
export type PurchaseRequest = {
  id: string;
  status: string;
  note: string | null;
  created_at: string;
  quotes: number;
  items: { id: string; stock_item_id: string; qty: Num; name: string }[];
};
export type PurchaseOrder = {
  id: string;
  status: string;
  total_cents: Num;
  expected_on: string | null;
  created_at: string;
  sent_at: string | null;
  close_reason: string | null;
  supplier_id: string;
  supplier_name: string;
  created_by_me: boolean;
  items: { id: string; stock_item_id: string; name: string; qty: Num; received_qty: Num; unit_cost_cents: Num; reference_cost_cents: Num }[];
};
export type PurchasingOverview = {
  today: string;
  threshold_cents: Num | null;
  suppliers: Supplier[];
  items: PurchaseItem[];
  requests: PurchaseRequest[];
  orders: PurchaseOrder[];
  savings_cents: Num;
};
export type Need = {
  stock_item_id: string;
  name: string;
  on_hand: Num;
  on_order: Num;
  min_qty: Num;
  avg_daily: Num;
  days_cover: Num | null;
  lead_days: number;
  status: "needs" | "excess" | "ok";
  suggested_qty: Num;
  best_supplier: string | null;
  best_cost_cents: Num | null;
  second_cost_cents: Num | null;
  excess_cents: Num | null;
};
export type QuoteComparison = {
  items: {
    request_item_id: string;
    name: string;
    qty: Num;
    reference_cost_cents: Num;
    offers: { quote_id: string; supplier_id: string; supplier_name: string; lead_time_days: number; unit_cost_cents: Num; best: boolean }[];
  }[];
  suppliers: { supplier_id: string; supplier_name: string; covers_all: boolean; total_cents: Num }[];
  all_covered: boolean;
  best_combination_cents: Num | null;
  best_single_cents: Num | null;
  savings_vs_worst_cents: Num | null;
};
export type PayableRow = {
  id: string;
  title: string;
  supplier_id: string | null;
  supplier_name: string | null;
  source_type: string;
  total_cents: Num;
  paid_cents: Num;
  due_on: string;
  installment_no: number;
  installments: number;
  status: string;
  overdue: boolean;
  payments: { id: string; kind: string; amount_cents: Num; method: string; paid_on: string; reverses_id: string | null }[];
};
export type PayablesView = {
  today: string;
  summary: { to_pay_cents: Num; overdue_cents: Num; due_7_cents: Num; due_30_cents: Num; paid_cents: Num };
  items: PayableRow[];
  unbilled: {
    id: string;
    received_on: string;
    invoice_number: string | null;
    goods_cents: Num;
    invoice_total_cents: Num | null;
    variance_cents: Num;
    supplier_name: string;
    payment_terms_days: number;
  }[];
};
export type PayablesReport = {
  aging: { not_due: Num; d1_30: Num; d31_60: Num; d61_90: Num; d90_plus: Num };
  by_supplier: { supplier: string; open_cents: Num; installments: number }[];
};

/** Visão de compras da unidade. `null` para quem não lê o estoque ou não o tem ligado. */
export async function purchasingOverview(tenant: string, unit: string): Promise<PurchasingOverview | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("purchasing_overview", { p_tenant: tenant, p_unit: unit });
  if (error && error.code === "42501") return null;
  if (error) throw await readFailed("purchasing_overview", error, "Não foi possível ler as compras.");
  return data as PurchasingOverview;
}

export async function purchaseNeeds(tenant: string, unit: string): Promise<Need[]> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("purchase_needs", { p_tenant: tenant, p_unit: unit, p_horizon: 30 });
  if (error) throw await readFailed("purchase_needs", error, "Não foi possível calcular as necessidades de compra.");
  return data as Need[];
}

export async function compareQuotes(tenant: string, unit: string, request: string): Promise<QuoteComparison> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("compare_purchase_quotes", { p_tenant: tenant, p_unit: unit, p_request: request });
  if (error) throw await readFailed("compare_purchase_quotes", error, "Não foi possível comparar as cotações.");
  return data as QuoteComparison;
}

/** Contas a pagar da unidade. `null` para quem não lê o financeiro ou não o tem ligado. */
export async function payablesView(tenant: string, unit: string, status: string | null): Promise<PayablesView | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("payables_overview", { p_tenant: tenant, p_unit: unit, p_status: status, p_limit: 200 });
  if (error && error.code === "42501") return null;
  if (error) throw await readFailed("payables_overview", error, "Não foi possível ler as contas a pagar.");
  return data as PayablesView;
}

export async function payablesReport(tenant: string, unit: string): Promise<PayablesReport> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("payables_report", { p_tenant: tenant, p_unit: unit });
  if (error) throw await readFailed("payables_report", error, "Não foi possível ler o relatório de contas a pagar.");
  return data as PayablesReport;
}

export async function payablesIntegrity(tenant: string, unit: string): Promise<{ balance_mismatches: number; ledger_mismatches: number; stock_mismatches: number }> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("payables_integrity", { p_tenant: tenant, p_unit: unit });
  if (error) throw await readFailed("payables_integrity", error, "Não foi possível conferir as contas a pagar.");
  return data as { balance_mismatches: number; ledger_mismatches: number; stock_mismatches: number };
}
