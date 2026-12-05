import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type StockRow = { id: string; catalog_item_id: string; on_hand: number | string };
export type MoveRow = { id: string; stock_item_id: string; delta: number | string; reason: string; created_at: string };
export type EntryRow = {
  id: string;
  direction: string;
  amount_cents: number | string;
  source_type: string;
  source_id: string;
  reverses_id: string | null;
  created_at: string;
};
export type DoneOrder = { id: string; quote_id: string | null; customer_id: string };

const LIMIT = 200;

export async function stockItems(tenant: string, unit: string): Promise<StockRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("stock_items")
    .select("id,catalog_item_id,on_hand")
    .eq("tenant_id", tenant)
    .eq("unit_id", unit)
    .limit(LIMIT);
  if (error) throw await readFailed("stock_items", error, "Não foi possível ler o estoque.");
  return data as StockRow[];
}

export async function stockMoves(tenant: string, unit: string): Promise<MoveRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("stock_movements")
    .select("id,stock_item_id,delta,reason,created_at")
    .eq("tenant_id", tenant)
    .eq("unit_id", unit)
    .order("created_at", { ascending: false })
    .limit(30);
  if (error) throw await readFailed("stock_movements", error, "Não foi possível ler os movimentos.");
  return data as MoveRow[];
}

export async function ledger(tenant: string, unit: string): Promise<EntryRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("ledger_entries")
    .select("id,direction,amount_cents,source_type,source_id,reverses_id,created_at")
    .eq("tenant_id", tenant)
    .eq("unit_id", unit)
    .order("created_at", { ascending: false })
    .limit(LIMIT);
  if (error) throw await readFailed("ledger_entries", error, "Não foi possível ler o financeiro.");
  return data as EntryRow[];
}

/** Ordens concluídas da unidade, para registrar o recebimento. */
export async function doneOrders(tenant: string, unit: string): Promise<DoneOrder[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("work_orders")
    .select("id,quote_id,customer_id")
    .eq("tenant_id", tenant)
    .eq("unit_id", unit)
    .eq("status", "done")
    .limit(LIMIT);
  if (error) throw await readFailed("work_orders", error, "Não foi possível ler as ordens de serviço.");
  return data as DoneOrder[];
}

export async function quoteTotals(tenant: string, ids: string[]): Promise<Map<string, number>> {
  await requireUser();
  if (ids.length === 0) return new Map();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("quotes")
    .select("id,total_cents,status")
    .eq("tenant_id", tenant)
    .in("id", ids)
    .limit(LIMIT);
  if (error) throw await readFailed("quotes", error, "Não foi possível ler os orçamentos.");
  return new Map(
    (data as { id: string; total_cents: number | string; status: string }[])
      .filter((q) => q.status === "approved")
      .map((q) => [q.id, Number(q.total_cents)]),
  );
}
