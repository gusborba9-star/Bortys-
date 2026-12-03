import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type ShareRow = {
  id: string;
  email: string;
  sections: string[];
  created_at: string;
  expires_at: string;
  revoked_at: string | null;
  active: boolean;
  views: number;
  last_view: string | null;
};

/** Compartilhamentos desta ficha. `null` para quem não pode compartilhar. */
export async function customerShares(tenant: string, customer: string): Promise<ShareRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_share_list", { p_tenant: tenant, p_customer: customer });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("customer_share_list", error, "Não foi possível ler os compartilhamentos.");
  return (data as ShareRow[]).map((row) => ({ ...row, views: Number(row.views) }));
}

export type SharedWithMe = { share_id: string; company: string; customer: string; sections: string[]; expires_at: string };

export async function sharedWithMe(): Promise<SharedWithMe[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("my_customer_shares");
  if (error) throw await readFailed("my_customer_shares", error, "Não foi possível ler os compartilhamentos.");
  return data as SharedWithMe[];
}

export type SharedEntry = {
  at: string;
  kind: string;
  ref_id: string;
  detail: string | null;
  status: string | null;
  amount_cents: number | null;
};

export async function sharedTimeline(share: string, before: string | null, limit: number): Promise<SharedEntry[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("shared_customer_timeline", { p_share: share, p_before: before, p_limit: limit });
  if (error) throw await readFailed("shared_customer_timeline", error, "Não foi possível abrir a ficha compartilhada.");
  return (data as SharedEntry[]).map((row) => ({ ...row, amount_cents: row.amount_cents === null ? null : Number(row.amount_cents) }));
}
