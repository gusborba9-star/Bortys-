import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readResult, type BoardRow, type ClosingResult, type ClosingStatus, type LinkRow } from "@/lib/closing";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type TimelineEvent = { at: string; kind: string; actor: string; data: Record<string, unknown> | null };
export type ClosingTerms = { id: string; version: number; title: string; body: string; active: boolean; created_at: string };
export type ClosingPolicy = { require_acceptance: boolean; require_formalization: boolean; require_deposit: boolean; auto_effectuate: boolean; link_days: number };

/** O Fechamento de um orçamento: fase de cada etapa, links, histórico. Quem não tem permissão ou o módulo recebe `null` (a tela esconde a seção). */
export async function closingOf(
  tenant: string,
  unit: string,
  quote: string,
): Promise<{ status: ClosingStatus; links: LinkRow[]; timeline: TimelineEvent[] } | null> {
  await requireUser();
  const supabase = await createClient();
  const args = { p_tenant: tenant, p_unit: unit, p_quote: quote };
  const [status, links, timeline] = await Promise.all([
    supabase.rpc("closing_status", args),
    supabase.rpc("closing_links", args),
    supabase.rpc("closing_timeline", args),
  ]);
  // sem permissão (42501) ou módulo desligado: a seção some, a página do orçamento segue
  const denied = [status, links, timeline].find((r) => r.error?.code === "42501");
  if (denied) return null;
  const failure = status.error ?? links.error ?? timeline.error;
  if (failure) throw await readFailed("closing_of", failure, "Não foi possível ler o fechamento.");
  return {
    status: status.data as ClosingStatus,
    links: (links.data ?? []) as LinkRow[],
    timeline: (timeline.data ?? []) as TimelineEvent[],
  };
}

export async function closingBoard(tenant: string, unit: string): Promise<BoardRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("closing_board", { p_tenant: tenant, p_unit: unit, p_limit: 200 });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("closing_board", error, "Não foi possível ler o quadro de fechamentos.");
  return (data ?? []) as BoardRow[];
}

/** Regras e modelos de termos da empresa. `null` quando o acesso não permite ler. */
export async function closingSettings(tenant: string): Promise<{ policy: ClosingPolicy; terms: ClosingTerms[]; can_edit: boolean } | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("closing_settings", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("closing_settings", error, "Não foi possível ler as regras de fechamento.");
  return data as { policy: ClosingPolicy; terms: ClosingTerms[]; can_edit: boolean };
}

/** Resultado do orçamento. Exige permissão financeira: sem ela (ou com o financeiro desligado) devolve `null` e a tela não mostra o bloco. */
export async function closingResult(tenant: string, unit: string, quote: string): Promise<ClosingResult | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("closing_result", { p_tenant: tenant, p_unit: unit, p_quote: quote });
  if (error?.code === "42501" || error?.code === "22023") return null;
  if (error) throw await readFailed("closing_result", error, "Não foi possível ler o resultado do orçamento.");
  return readResult(data);
}
