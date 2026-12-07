import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type AttachmentRow = {
  id: string;
  subject_type: string;
  subject_id: string;
  kind: string;
  kind_name: string;
  file_name: string;
  mime: string;
  size_bytes: number;
  status: string;
  created_at: string;
  created_by: string;
  retain_until: string;
  removed_reason: string | null;
};

/** Os anexos desta ficha (sem a chave do armazenamento). `null` para quem não enxerga a ficha ou não tem o recurso à mão. */
export async function customerAttachments(tenant: string, customer: string): Promise<AttachmentRow[] | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("customer_attachments", { p_tenant: tenant, p_customer: customer });
  if (error && (error.code === "42501" || error.code === "22023")) return null;
  if (error) throw await readFailed("customer_attachments", error, "Não foi possível ler os anexos do cliente.");
  return data as AttachmentRow[];
}

export type VisitRow = {
  id: string;
  professional_id: string;
  scheduled_for: string;
  status: string;
  customer_answer: string | null;
  outcome: string | null;
  outcome_note: string | null;
  guidance: string | null;
  guidance_confirmed_at: string | null;
  with_location: boolean;
  followup_due: string | null;
  followup_done_at: string | null;
  address_note: string | null;
};

export async function customerFieldVisits(tenant: string, customer: string): Promise<VisitRow[] | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("customer_field_visits", { p_tenant: tenant, p_customer: customer });
  if (error && (error.code === "42501" || error.code === "22023")) return null;
  if (error) throw await readFailed("customer_field_visits", error, "Não foi possível ler as visitas do cliente.");
  return data as VisitRow[];
}

export type PendingVisit = { id: string; customer_id: string; scheduled_for: string; outcome: string | null; followup_due: string; overdue: boolean };

/** As pendências de visitas da pessoa (quem tem a guarda vê as da empresa). `null` quando falta a permissão da agenda. */
export async function fieldVisitsPending(tenant: string): Promise<PendingVisit[] | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("field_visits_pending", { p_tenant: tenant });
  if (error && error.code === "42501") return null;
  if (error) throw await readFailed("field_visits_pending", error, "Não foi possível ler as pendências de visita.");
  return data as PendingVisit[];
}

export type MyVisit = {
  id: string;
  scheduled_for: string;
  status: string;
  customer_answer: string | null;
  outcome: string | null;
  guidance: string | null;
  guidance_confirmed_at: string | null;
};

export async function myFieldVisits(link: string): Promise<MyVisit[]> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("my_field_visits", { p_link: link });
  // vínculo alheio, encerrado ou inexistente: sem visitas (a tela responde 404 pelas outras leituras)
  if (error?.code === "22023") return [];
  if (error) throw await readFailed("my_field_visits", error, "Não foi possível ler as suas visitas.");
  return data as MyVisit[];
}
