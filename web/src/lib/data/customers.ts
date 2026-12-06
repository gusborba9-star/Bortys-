import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { searchTerm, type Named } from "@/lib/customers";
import { createClient } from "@/lib/supabase/server";
import { asTeamTerm, type TeamTerm } from "@/lib/team-term";
import { PAGE, type TimelineEntry } from "@/lib/timeline";

export type CustomerRow = { id: string; name: string; phone: string | null; email: string | null; status: string; merged_into?: string | null; source_system?: string | null; source_code?: string | null };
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
  const base = () => supabase.from("customers").select("id,name,phone,email,status").eq("tenant_id", tenant).is("merged_into", null);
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
    supabase.from("customers").select("id,name,phone,email,status,merged_into,source_system,source_code").eq("tenant_id", tenant).eq("id", id).maybeSingle(),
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
  await requireUser();
  const supabase = await createClient();
  const [orphans, loads, directory, members] = await Promise.all([
    supabase.rpc("orphan_customers", { p_tenant: tenant }),
    supabase.rpc("carteira_overview", { p_tenant: tenant }),
    supabase.rpc("invitation_directory", { p_tenant: tenant }),
    supabase.rpc("customer_workers", { p_tenant: tenant }),
  ]);
  if (orphans.error?.code === "42501") return null;
  const failure = orphans.error ?? members.error ?? (loads.error?.code === "42501" ? null : loads.error);
  if (failure) throw await readFailed("custody", failure, "Não foi possível ler a guarda dos clientes.");
  const emails = new Map<string, string>();
  // o diretório só vem para quem administra acessos; sem ele os nomes viram códigos curtos
  if (!directory.error) for (const d of directory.data as { member_id: string; member_email: string }[]) emails.set(d.member_id, d.member_email);
  const active = (members.data as { membership_id: string }[]).map((w) => w.membership_id);
  return {
    active,
    orphans: orphans.data as Orphan[],
    loads: ((loads.data ?? []) as Load[]).map((l) => ({ membership_id: l.membership_id, customers: Number(l.customers) })),
    emails,
  };
}

/** Nomes de exibição da equipe, quem saiu inclusive. */
export async function memberNames(tenant: string): Promise<Map<string, Named>> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("member_names", { p_tenant: tenant });
  if (error) throw await readFailed("member_names", error, "Não foi possível ler os nomes da equipe.");
  return new Map(
    (data as { membership_id: string; display_name: string | null; departed: boolean }[]).map((m) => [
      m.membership_id,
      { name: m.display_name, departed: m.departed },
    ]),
  );
}

/** Quem responde pelo cliente e quem mais poderia responder (pessoas ativas da empresa). */
export async function responsibles(tenant: string, id: string): Promise<{ current: string[]; active: string[]; self: string | null } | null> {
  const user = await requireUser();
  const supabase = await createClient();
  const [rel, workers, me] = await Promise.all([
    supabase.from("customer_relationships").select("membership_id").eq("tenant_id", tenant).eq("customer_id", id).limit(100),
    supabase.rpc("customer_workers", { p_tenant: tenant }),
    supabase.from("memberships").select("id").eq("tenant_id", tenant).eq("user_id", user.id).eq("status", "active").maybeSingle(),
  ]);
  const failure = rel.error ?? workers.error ?? me.error;
  if (failure) throw await readFailed("responsibles", failure, "Não foi possível ler os responsáveis.");
  const current = (rel.data as { membership_id: string }[]).map((r) => r.membership_id);
  if (current.length === 0) return null; // empresa que compartilha os clientes não tem responsável por cliente
  return {
    current,
    active: (workers.data as { membership_id: string }[]).map((w) => w.membership_id),
    self: (me.data as { id: string } | null)?.id ?? null,
  };
}

export type TransferRow = { from_membership: string; to_membership: string; reason: string; note: string | null; tasks_moved: number; created_at: string };

/** Histórico de transferências da ficha, da mais recente para a mais antiga. */
export async function transfers(tenant: string, id: string): Promise<TransferRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("customer_transfers")
    .select("from_membership,to_membership,reason,note,tasks_moved,created_at")
    .eq("tenant_id", tenant)
    .eq("customer_id", id)
    .order("created_at", { ascending: false })
    .limit(50);
  if (error) throw await readFailed("customer_transfers", error, "Não foi possível ler o histórico de transferências.");
  return data as TransferRow[];
}

/** O nome de exibição de quem está logado nesta empresa. */
export async function myName(tenant: string): Promise<string> {
  const user = await requireUser();
  const names = await memberNames(tenant);
  const supabase = await createClient();
  const { data, error } = await supabase.from("memberships").select("id").eq("tenant_id", tenant).eq("user_id", user.id).eq("status", "active").maybeSingle();
  if (error) throw await readFailed("memberships", error, "Não foi possível ler o seu acesso.");
  return (data ? names.get((data as { id: string }).id)?.name : null) ?? "";
}

export type ImportRow = {
  id: string;
  source_name: string;
  rows_total: number;
  rows_skipped: number;
  at: string;
  finished_at: string | null;
  undone_at: string | null;
  created: number;
};

/** `null` quando a pessoa não pode importar clientes. */
export async function importHistory(tenant: string): Promise<ImportRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const probe = await supabase.rpc("customer_match", { p_tenant: tenant, p_rows: [] });
  if (probe.error?.code === "42501") return null;
  if (probe.error) throw await readFailed("customer_match", probe.error, "Não foi possível conferir o acesso.");
  const { data, error } = await supabase
    .from("customer_imports")
    .select("id,source_name,rows_total,rows_skipped,at,finished_at,undone_at")
    .eq("tenant_id", tenant)
    .order("at", { ascending: false })
    .limit(20);
  if (error) throw await readFailed("customer_imports", error, "Não foi possível ler as importações.");
  // a importação fechada guarda quantas linhas ficaram de fora: o resto foi cadastrado
  return (data as Omit<ImportRow, "created">[]).map((i) => ({
    ...i,
    created: i.finished_at ? i.rows_total - i.rows_skipped : 0,
  }));
}

/** Como a empresa chama a equipe (rótulo das telas); qualquer integrante lê. */
export async function teamTerm(tenant: string): Promise<TeamTerm> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.from("tenants").select("team_term").eq("id", tenant).maybeSingle();
  if (error) throw await readFailed("team_term", error, "Não foi possível ler as configurações da empresa.");
  return asTeamTerm((data as { team_term?: string } | null)?.team_term);
}

/** Linha do tempo da ficha: só o que a pessoa pode ler aparece. `before` é o cursor de data. */
export async function timeline(tenant: string, id: string, before: string | null): Promise<TimelineEntry[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_timeline", {
    p_tenant: tenant,
    p_customer: id,
    p_before: before,
    p_limit: PAGE,
  });
  if (error) throw await readFailed("customer_timeline", error, "Não foi possível ler a linha do tempo.");
  return (data as TimelineEntry[]).map((row) => ({ ...row, amount_cents: row.amount_cents === null ? null : Number(row.amount_cents) }));
}

export type Candidate = { a_id: string; a_name: string; b_id: string; b_name: string; reason: string };

/** Pares prováveis de duplicados. `null` para quem não pode unir cadastros. */
export async function mergeCandidates(tenant: string): Promise<Candidate[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("merge_candidates", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("merge_candidates", error, "Não foi possível procurar duplicados.");
  return data as Candidate[];
}

export type MergedRecord = { id: string; name: string; merged_at: string };

export async function mergedRecords(tenant: string, customerId: string): Promise<MergedRecord[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_merged_records", { p_tenant: tenant, p_customer: customerId });
  if (error) throw await readFailed("customer_merged_records", error, "Não foi possível ler os cadastros unidos.");
  return data as MergedRecord[];
}
