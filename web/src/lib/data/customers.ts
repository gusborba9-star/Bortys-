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

export type AccessEntry = { at: string; user_id: string; membership_id: string | null; custody: boolean };
export type Orphan = { customer_id: string; name: string; former_membership_ids: string[] };
export type Load = { membership_id: string; customers: number };

/**
 * Registra que a pessoa abriu a ficha. Falha fechada: sem o registro a ficha não abre,
 * porque a consulta sem rastro é justamente o que o registro existe para impedir.
 */
export async function recordView(tenant: string, id: string): Promise<void> {
  const supabase = await createClient();
  const { error } = await supabase.rpc("record_customer_view", { p_tenant: tenant, p_customer: id });
  if (error) throw await readFailed("record_customer_view", error, "Não foi possível registrar a consulta.");
}

/** `null` quando a pessoa não tem a permissão de auditar. */
export async function accessLog(tenant: string, id: string): Promise<AccessEntry[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_access_log", { p_tenant: tenant, p_customer: id, p_limit: 50 });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("customer_access_log", error, "Não foi possível ler quem consultou.");
  return data as AccessEntry[];
}

/** `null` quando a pessoa não tem a guarda dos clientes. */
export async function custody(
  tenant: string,
): Promise<{ orphans: Orphan[]; loads: Load[]; emails: Map<string, string>; active: string[] } | null> {
  const user = await requireUser();
  const supabase = await createClient();
  const [orphans, loads, directory, members] = await Promise.all([
    supabase.rpc("orphan_customers", { p_tenant: tenant }),
    supabase.rpc("carteira_overview", { p_tenant: tenant }),
    supabase.rpc("invitation_directory", { p_tenant: tenant }),
    supabase.from("memberships").select("id,user_id").eq("tenant_id", tenant).eq("status", "active").limit(500),
  ]);
  if (orphans.error?.code === "42501") return null;
  const failure = orphans.error ?? members.error ?? (loads.error?.code === "42501" ? null : loads.error);
  if (failure) throw await readFailed("custody", failure, "Não foi possível ler a guarda dos clientes.");
  const emails = new Map<string, string>();
  // o diretório só vem para quem administra acessos; sem ele os nomes viram códigos curtos
  if (!directory.error) for (const d of directory.data as { member_id: string; member_email: string }[]) emails.set(d.member_id, d.member_email);
  const active = (members.data as { id: string; user_id: string | null }[]).filter((m) => m.user_id !== null);
  for (const member of active) if (member.user_id === user.id && user.email) emails.set(member.id, user.email);
  return {
    active: active.map((m) => m.id),
    orphans: orphans.data as Orphan[],
    loads: ((loads.data ?? []) as Load[]).map((l) => ({ membership_id: l.membership_id, customers: Number(l.customers) })),
    emails,
  };
}
