import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type WalletInstrument = {
  id: string;
  kind: string;
  measure: "money" | "units";
  title: string;
  origin: string;
  status: string;
  initial_amount: number | string;
  valid_until: string | null;
  restricted_to: string | null;
  service_name: string | null;
  source_type: string | null;
  receivable_id: string | null;
  created_at: string;
  balance: number | string;
  held: number | string;
  available: number | string;
  situation: string;
};
export type WalletEntry = {
  id: string;
  instrument_id: string;
  kind: string;
  amount: number | string;
  ref_type: string | null;
  ref_id: string | null;
  reason: string | null;
  created_at: string;
};
export type CustomerWallet = {
  today: string;
  instruments: WalletInstrument[];
  entries: WalletEntry[];
  totals: { money_available_cents: number | string; units_available: number | string };
};
export type WalletAlerts = {
  expiring: { id: string; customer_id: string; kind: string; title: string; available: number | string; valid_until: string }[];
  low_balance: { id: string; customer_id: string; kind: string; title: string; available: number | string; initial_amount: number | string }[];
  idle: { id: string; customer_id: string; kind: string; title: string; available: number | string; last_movement: string }[];
};
export type WalletIntegrity = { checked: number; inconsistent: unknown[]; payments_inconsistent: unknown[] };

/** Carteira de um cliente numa unidade. `null` para quem não lê o financeiro ou não o tem ligado. */
export async function customerWallet(tenant: string, unit: string, customer: string): Promise<CustomerWallet | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("customer_wallet", { p_tenant: tenant, p_unit: unit, p_customer: customer });
  if (error && (error.code === "42501" || error.code === "22023")) return null;
  if (error) throw await readFailed("customer_wallet", error, "Não foi possível ler a carteira do cliente.");
  return data as CustomerWallet;
}

export async function walletAlerts(tenant: string, unit: string): Promise<WalletAlerts | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("wallet_alerts", { p_tenant: tenant, p_unit: unit, p_days: 30 });
  if (error && error.code === "42501") return null;
  if (error) throw await readFailed("wallet_alerts", error, "Não foi possível ler os sinais da carteira.");
  return data as WalletAlerts;
}

export async function walletIntegrity(tenant: string, unit: string): Promise<WalletIntegrity | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("wallet_integrity", { p_tenant: tenant, p_unit: unit });
  if (error && error.code === "42501") return null;
  if (error) throw await readFailed("wallet_integrity", error, "Não foi possível conferir a carteira.");
  return data as WalletIntegrity;
}

export type ServiceItem = { id: string; name: string };
/** Serviços ativos do catálogo, para pacotes (o pacote vale por unidades de um serviço). */
export async function serviceItems(tenant: string): Promise<ServiceItem[]> {
  await requireUser();
  const { data, error } = await (await createClient())
    .from("catalog_items")
    .select("id,name")
    .eq("tenant_id", tenant)
    .eq("kind", "service")
    .eq("active", true)
    .order("name")
    .limit(200);
  if (error) throw await readFailed("catalog_items", error, "Não foi possível ler o catálogo.");
  return data as ServiceItem[];
}
