import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type LinkRow = {
  link_id: string;
  link_email: string;
  link_status: string;
  link_expires_at: string;
  link_accepted_at: string | null;
  link_ended_at: string | null;
};

/** Vínculos desta ficha. `null` para quem não gere o canal. */
export async function customerLinks(tenant: string, customer: string): Promise<LinkRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_links", { p_tenant: tenant, p_customer: customer });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("customer_links", error, "Não foi possível ler o canal do cliente.");
  return data as LinkRow[];
}

export type ClientReport = {
  report_id: string;
  report_kind: string;
  report_body: string;
  report_at: string;
  task_id: string | null;
  task_status: string | null;
  task_due: string | null;
  task_assignee: string | null;
};

/** Relatos do cliente nesta ficha. `null` para quem não trabalha com acompanhamento. */
export async function customerReports(tenant: string, customer: string): Promise<ClientReport[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_reports", { p_tenant: tenant, p_customer: customer });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("customer_reports", error, "Não foi possível ler o canal do cliente.");
  return data as ClientReport[];
}

export type Company = { link_id: string; company: string; customer_name: string; since: string };

export async function myChannelCompanies(): Promise<Company[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("my_channel_companies");
  if (error) throw await readFailed("my_channel_companies", error, "Não foi possível ler o canal do cliente.");
  return data as Company[];
}

export type MyReport = { report_id: string; report_kind: string; report_body: string; report_at: string; report_state: string };
export type MyConsent = { consent_purpose: string; consent_granted: boolean; consent_at: string | null };
export type MyEvent = { event_kind: string; event_detail: string | null; event_at: string };

/** Tudo da área do cliente num vínculo. Vínculo que não é dele ou foi encerrado responde `null`. */
export async function myChannel(link: string): Promise<{ reports: MyReport[]; consents: MyConsent[]; events: MyEvent[] } | null> {
  await requireUser();
  const supabase = await createClient();
  const [reports, consents, events] = await Promise.all([
    supabase.rpc("my_channel_reports", { p_link: link }),
    supabase.rpc("my_channel_consents", { p_link: link }),
    supabase.rpc("my_channel_events", { p_link: link }),
  ]);
  for (const [name, answer] of [["my_channel_reports", reports], ["my_channel_consents", consents], ["my_channel_events", events]] as const) {
    if (answer.error?.code === "22023") return null;
    if (answer.error) throw await readFailed(name, answer.error, "Não foi possível ler o canal do cliente.");
  }
  return { reports: reports.data as MyReport[], consents: consents.data as MyConsent[], events: events.data as MyEvent[] };
}
