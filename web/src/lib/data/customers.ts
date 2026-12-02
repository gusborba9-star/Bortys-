import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { searchTerm } from "@/lib/customers";
import { createClient } from "@/lib/supabase/server";

export type CustomerRow = { id: string; name: string; phone: string | null; email: string | null; status: string };
export type Entity = { id: string; name: string };
export type Asset = { id: string; kind: string; label: string };
export type Consent = {
  id: string;
  purpose: string;
  channel: string;
  granted: boolean;
  recorded_at: string;
};

const LIMIT = 100;

/** Quem decide quais clientes aparecem é a RLS do banco, não esta consulta. */
export async function customers(tenant: string, query: unknown): Promise<{ rows: CustomerRow[]; more: boolean }> {
  await requireUser();
  const supabase = await createClient();
  const term = searchTerm(query);
  const base = () => supabase.from("customers").select("id,name,phone,email,status").eq("tenant_id", tenant);
  // um filtro por coluna, sem montar texto de filtro: o termo só entra como valor
  const searches = term
    ? [
        base().ilike("name", `%${term}%`).order("name").limit(LIMIT + 1),
        base().ilike("email", `%${term}%`).order("name").limit(LIMIT + 1),
        base().ilike("phone", `%${term}%`).order("name").limit(LIMIT + 1),
      ]
    : [base().order("name").limit(LIMIT + 1)];
  const answers = await Promise.all(searches);
  const failure = answers.find((answer) => answer.error)?.error;
  if (failure) throw await readFailed("customers", failure, "Não foi possível ler os clientes.");
  const merged = new Map<string, CustomerRow>();
  for (const answer of answers) for (const row of answer.data as CustomerRow[]) merged.set(row.id, row);
  const rows = [...merged.values()].sort((a, b) => a.name.localeCompare(b.name));
  return { rows: rows.slice(0, LIMIT), more: rows.length > LIMIT };
}

export async function entities(tenant: string): Promise<Entity[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("legal_entities")
    .select("id,name")
    .eq("tenant_id", tenant)
    .eq("active", true)
    .order("name")
    .limit(200);
  if (error) throw await readFailed("legal_entities", error, "Não foi possível ler as empresas.");
  return data as Entity[];
}

export async function customer(tenant: string, id: string) {
  await requireUser();
  const supabase = await createClient();
  const [one, assets, consents] = await Promise.all([
    supabase.from("customers").select("id,name,phone,email,status").eq("tenant_id", tenant).eq("id", id).maybeSingle(),
    supabase.from("customer_assets").select("id,kind,label").eq("tenant_id", tenant).eq("customer_id", id).order("label").limit(200),
    supabase
      .from("consent_records")
      .select("id,purpose,channel,granted,recorded_at")
      .eq("tenant_id", tenant)
      .eq("customer_id", id)
      .order("recorded_at", { ascending: false })
      .limit(200),
  ]);
  const failure = one.error ?? assets.error ?? consents.error;
  if (failure) throw await readFailed("customer", failure, "Não foi possível ler o cliente.");
  if (!one.data) return null;
  return { customer: one.data as CustomerRow, assets: assets.data as Asset[], consents: consents.data as Consent[] };
}
