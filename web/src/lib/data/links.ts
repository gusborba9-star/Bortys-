import "server-only";

import { requireUser } from "@/lib/auth/session";
import type { DocLink, LinkKind, OverviewRow } from "@/lib/links";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type LinkEvent = { at: string; kind: string; actor: string; data: Record<string, unknown> | null };

/** A Central: todos os tipos que o acesso pode ler, mais novos primeiro. `null` quando nenhum tipo é permitido. */
export async function linksOverview(tenant: string, unit: string): Promise<OverviewRow[] | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("links_overview", { p_tenant: tenant, p_unit: unit, p_limit: 100 });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("links_overview", error, "Não foi possível ler os links.");
  return (data ?? []) as OverviewRow[];
}

/** Os links de um assunto (um recebível ou uma ordem). Sem permissão, lista vazia: a tela só não mostra o bloco. */
export async function linksOf(tenant: string, unit: string, kind: LinkKind, subject: string): Promise<DocLink[]> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("document_links_list", { p_tenant: tenant, p_unit: unit, p_kind: kind, p_subject: subject });
  if (error?.code === "42501") return [];
  if (error) throw await readFailed("document_links_list", error, "Não foi possível ler os links.");
  return (data ?? []) as DocLink[];
}

export async function linkTimeline(tenant: string, unit: string, link: string): Promise<LinkEvent[]> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("document_link_timeline", { p_tenant: tenant, p_unit: unit, p_link: link });
  if (error?.code === "42501" || error?.code === "22023") return [];
  if (error) throw await readFailed("document_link_timeline", error, "Não foi possível ler o histórico do link.");
  return (data ?? []) as LinkEvent[];
}
