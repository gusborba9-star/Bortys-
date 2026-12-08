import "server-only";

import { requireUser } from "@/lib/auth/session";
import { dayBounds } from "@/lib/operations";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type Item = {
  id: string;
  kind: string;
  name: string;
  price_cents: number | string;
  duration_min: number | null;
  buffer_before: number;
  buffer_after: number;
  active: boolean;
};
export type Resource = { id: string; unit_id: string; name: string; active: boolean };
export type Booking = {
  id: string;
  resource_id: string;
  customer_id: string | null;
  starts_at: string;
  ends_at: string;
  status: string;
  hold_expires_at: string | null;
};
export type Person = { id: string; name: string };

const LIMIT = 200;

export async function tenantZone(tenant: string): Promise<string> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.from("tenants").select("timezone").eq("id", tenant).maybeSingle();
  if (error) throw await readFailed("tenants", error, "Não foi possível ler a empresa.");
  return (data as { timezone: string } | null)?.timezone ?? "America/Sao_Paulo";
}

export async function catalogItems(tenant: string): Promise<Item[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("catalog_items")
    .select("id,kind,name,price_cents,duration_min,buffer_before,buffer_after,active")
    .eq("tenant_id", tenant)
    .order("kind")
    .order("name")
    .limit(LIMIT);
  if (error) throw await readFailed("catalog_items", error, "Não foi possível ler o catálogo.");
  return data as Item[];
}

export async function resources(tenant: string, unit: string): Promise<Resource[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("resources")
    .select("id,unit_id,name,active")
    .eq("tenant_id", tenant)
    .eq("unit_id", unit)
    .order("name")
    .limit(LIMIT);
  if (error) throw await readFailed("resources", error, "Não foi possível ler os recursos.");
  return data as Resource[];
}

/** Os agendamentos de um dia de parede da empresa; terminados também aparecem, para o histórico do dia. */
export async function bookingsOfDay(tenant: string, unit: string, day: string, tz: string): Promise<Booking[]> {
  await requireUser();
  const bounds = dayBounds(day, tz);
  if (!bounds) return [];
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("bookings")
    .select("id,resource_id,customer_id,starts_at,ends_at,status,hold_expires_at")
    .eq("tenant_id", tenant)
    .eq("unit_id", unit)
    .gte("starts_at", bounds.from)
    .lt("starts_at", bounds.to)
    .order("starts_at")
    .limit(LIMIT);
  if (error) throw await readFailed("bookings", error, "Não foi possível ler a agenda.");
  return data as Booking[];
}

/** Nomes dos clientes citados na página, sem trazer a carteira inteira. */
export async function customerNames(tenant: string, ids: string[]): Promise<Map<string, string>> {
  await requireUser();
  if (ids.length === 0) return new Map();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("customers")
    .select("id,name")
    .eq("tenant_id", tenant)
    .in("id", [...new Set(ids)])
    .limit(LIMIT);
  if (error) throw await readFailed("customers", error, "Não foi possível ler os clientes.");
  return new Map((data as Person[]).map((p) => [p.id, p.name]));
}

/** Clientes ativos para escolher num agendamento: os primeiros por nome. */
export async function pickableCustomers(tenant: string): Promise<Person[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("customers")
    .select("id,name")
    .eq("tenant_id", tenant)
    .eq("status", "active")
    .is("merged_into", null)
    .order("name")
    .limit(LIMIT);
  if (error) throw await readFailed("customers", error, "Não foi possível ler os clientes.");
  return data as Person[];
}
