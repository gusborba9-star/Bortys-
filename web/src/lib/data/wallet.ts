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
  unit_id: string;
  unit_only: boolean;
  catalog_item_id: string | null;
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
  operated_unit_id: string | null;
  payment_id: string | null;
  payout_ledger_id: string | null;
  reverses_id: string | null;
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
  expired_pending: number;
};
export type WalletIntegrity = { checked: number; inconsistent: unknown[]; payments_inconsistent: unknown[]; cash_inconsistent: unknown[] };
export type PolicyRow = { id: string; catalog_item_id: string | null; service_name: string | null; notice_hours: number; late_cancel_action: string; no_show_action: string; share_units: boolean };
export type WalletPolicies = { share_units: boolean; default: { notice_hours: number; late_cancel_action: string; no_show_action: string }; items: PolicyRow[] };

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

export async function walletPolicies(tenant: string, unit: string): Promise<WalletPolicies | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("wallet_policies_list", { p_tenant: tenant, p_unit: unit });
  if (error && error.code === "42501") return null;
  if (error) throw await readFailed("wallet_policies_list", error, "Não foi possível ler a política da carteira.");
  return data as WalletPolicies;
}

export type BookingService = { booking: string; item: string; name: string };
/** Serviços registrados nos agendamentos do dia (um agendamento pode ter vários; os antigos podem não ter nenhum). */
export async function bookingServices(tenant: string, unit: string, bookings: string[]): Promise<Map<string, BookingService[]>> {
  const out = new Map<string, BookingService[]>();
  if (bookings.length === 0) return out;
  await requireUser();
  const { data, error } = await (await createClient()).rpc("booking_services_of", { p_tenant: tenant, p_unit: unit, p_bookings: bookings });
  if (error && error.code === "42501") return out;
  if (error) throw await readFailed("booking_services_of", error, "Não foi possível ler os serviços dos agendamentos.");
  for (const row of (data ?? []) as BookingService[]) out.set(row.booking, [...(out.get(row.booking) ?? []), row]);
  return out;
}

export type SettlementPair = { unit: string; unit_name: string; to_receive_cents: number | string; to_pay_cents: number | string; net_cents: number | string; entries: number };
export type SettlementEntry = { entry: string; at: string; kind: string; instrument: string; sold_unit: string; used_unit: string; cents: number | string; ref_type: string | null; ref: string | null; reverses: string | null };
export type SettlementOpen = { instrument: string; title: string; units_left: number | string; consumed_cents: number | string; refunded_cents: number | string; unconsumed_cents: number | string };
export type Settlement = {
  from: string; to: string; unit: string; pairs: SettlementPair[]; entries: SettlementEntry[]; open: SettlementOpen[];
  to_receive_cents: number | string; to_pay_cents: number | string; refunded_cents: number | string;
};
/** Compensação gerencial entre unidades no período. `null` para quem não lê o financeiro. */
export async function walletSettlement(tenant: string, unit: string, from: string | null, to: string | null): Promise<Settlement | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("wallet_settlement", { p_tenant: tenant, p_unit: unit, p_from: from, p_to: to });
  if (error && (error.code === "42501" || error.code === "22023")) return null;
  if (error) throw await readFailed("wallet_settlement", error, "Não foi possível ler a compensação entre unidades.");
  return data as Settlement;
}
