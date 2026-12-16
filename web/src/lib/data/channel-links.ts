import "server-only";

import { requireUser } from "@/lib/auth/session";
import type { BookingPolicy, OrderChannel, OutboxRow } from "@/lib/channel-links";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

/** O canal de uma ordem. `null` quando o acesso não permite ler (a tela só não mostra o bloco). */
export async function orderChannel(tenant: string, unit: string, order: string): Promise<OrderChannel | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("order_channel", { p_tenant: tenant, p_unit: unit, p_order: order });
  if (error && (error.code === "42501" || error.code === "0A000" || error.code === "22023")) return null;
  if (error) throw await readFailed("order_channel", error, "Não foi possível ler o canal da ordem.");
  return data as OrderChannel;
}

export async function outboxOf(tenant: string, unit: string, customer: string | null): Promise<OutboxRow[] | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("outbox_list", { p_tenant: tenant, p_unit: unit, p_customer: customer, p_link: null, p_limit: 50 });
  if (error && (error.code === "42501" || error.code === "0A000")) return null;
  if (error) throw await readFailed("outbox_list", error, "Não foi possível ler a fila de mensagens.");
  return (data ?? []) as OutboxRow[];
}

export async function bookingPolicy(tenant: string, unit: string): Promise<BookingPolicy | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("booking_change_policy_get", { p_tenant: tenant, p_unit: unit });
  if (error && (error.code === "42501" || error.code === "0A000")) return null;
  if (error) throw await readFailed("booking_change_policy_get", error, "Não foi possível ler as regras de remarcação.");
  return data as BookingPolicy;
}
