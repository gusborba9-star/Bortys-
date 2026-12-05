import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type RequestRow = { id: string; unit_id: string; customer_id: string; summary: string; status: string; created_at: string };
export type QuoteRow = {
  id: string;
  unit_id: string;
  customer_id: string;
  status: string;
  total_cents: number | string;
  valid_until: string | null;
  created_at: string;
};
export type LineRow = {
  id: string;
  description: string;
  quantity: number | string;
  unit_price_cents: number | string;
  catalog_item_id: string | null;
};
export type OrderRow = {
  id: string;
  unit_id: string;
  customer_id: string;
  quote_id: string | null;
  status: string;
  created_at: string;
};

const LIMIT = 200;

export async function serviceRequests(tenant: string): Promise<RequestRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("service_requests")
    .select("id,unit_id,customer_id,summary,status,created_at")
    .eq("tenant_id", tenant)
    .order("created_at", { ascending: false })
    .limit(LIMIT);
  if (error) throw await readFailed("service_requests", error, "Não foi possível ler as solicitações.");
  return data as RequestRow[];
}

export async function quotes(tenant: string): Promise<QuoteRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("quotes")
    .select("id,unit_id,customer_id,status,total_cents,valid_until,created_at")
    .eq("tenant_id", tenant)
    .order("created_at", { ascending: false })
    .limit(LIMIT);
  if (error) throw await readFailed("quotes", error, "Não foi possível ler os orçamentos.");
  return data as QuoteRow[];
}

export async function quote(tenant: string, id: string): Promise<{ quote: QuoteRow; lines: LineRow[]; order: string | null } | null> {
  await requireUser();
  const supabase = await createClient();
  const [head, lines, order] = await Promise.all([
    supabase
      .from("quotes")
      .select("id,unit_id,customer_id,status,total_cents,valid_until,created_at")
      .eq("tenant_id", tenant)
      .eq("id", id)
      .maybeSingle(),
    supabase
      .from("quote_lines")
      .select("id,description,quantity,unit_price_cents,catalog_item_id")
      .eq("tenant_id", tenant)
      .eq("quote_id", id)
      .order("description")
      .limit(LIMIT),
    supabase.from("work_orders").select("id,status").eq("tenant_id", tenant).eq("quote_id", id).limit(5),
  ]);
  const failure = head.error ?? lines.error ?? order.error;
  if (failure) throw await readFailed("quote", failure, "Não foi possível ler o orçamento.");
  if (!head.data) return null;
  const active = (order.data as { id: string; status: string }[]).find((o) => o.status !== "cancelled");
  return { quote: head.data as QuoteRow, lines: lines.data as LineRow[], order: active?.id ?? null };
}

export async function orders(tenant: string): Promise<OrderRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("work_orders")
    .select("id,unit_id,customer_id,quote_id,status,created_at")
    .eq("tenant_id", tenant)
    .order("created_at", { ascending: false })
    .limit(LIMIT);
  if (error) throw await readFailed("work_orders", error, "Não foi possível ler as ordens de serviço.");
  return data as OrderRow[];
}
