import "server-only";

import { cache } from "react";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import { createAnonymousClient } from "@/lib/supabase/anon";

export type PublicService = { position: number; name: string; duration_min: number | null; price_cents: number | null };
export type PublicProfile = {
  slug: string;
  display_name: string;
  tagline: string | null;
  about: string | null;
  phone: string | null;
  whatsapp: string | null;
  email: string | null;
  city: string | null;
  state: string | null;
  address_line: string | null;
  hours: string | null;
  policy: string | null;
  searchable: boolean;
  accent: string;
  contact_form: boolean;
  services: PublicService[];
};

/** A página no ar, ou `null` para qualquer coisa que não esteja (não existe, rascunho, suspensa, sem o direito). Uma consulta por pedido: os metadados e a página dividem o resultado. */
export const publicProfile = cache(async (slug: string): Promise<PublicProfile | null> => {
  const { data, error } = await (await createAnonymousClient()).rpc("public_profile", { p_slug: slug });
  if (error) throw await readFailed("public_profile", error, "Não foi possível ler a página pública.");
  return (data as PublicProfile | null) ?? null;
});

export type ProfileDraft = Omit<PublicProfile, "services" | "contact_form"> & {
  show_prices: boolean;
  published: boolean;
  published_at: string | null;
  updated_at: string;
  services: string[];
};

/** O cadastro para edição. `undefined`: sem permissão; `null`: ainda não existe. */
export async function myPublicProfile(tenant: string): Promise<ProfileDraft | null | undefined> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("my_public_profile", { p_tenant: tenant });
  if (error && error.code === "42501") return undefined;
  if (error) throw await readFailed("my_public_profile", error, "Não foi possível ler o perfil público.");
  return (data as ProfileDraft | null) ?? null;
}

export type CatalogService = { id: string; name: string; price_cents: number; active: boolean };

export async function catalogServices(tenant: string): Promise<CatalogService[]> {
  await requireUser();
  const { data, error } = await (await createClient())
    .from("catalog_items")
    .select("id,name,price_cents,active")
    .eq("tenant_id", tenant)
    .eq("kind", "service")
    .order("name")
    .limit(200);
  if (error) throw await readFailed("catalog_items", error, "Não foi possível ler os serviços.");
  return data as CatalogService[];
}

export type ContactStatus = "new" | "quarantine" | "accepted" | "dismissed";
export type ContactRequest = {
  id: string;
  kind: "contact" | "quote" | "booking";
  name: string;
  phone: string | null;
  email: string | null;
  message: string;
  service: string | null;
  status: ContactStatus;
  reason: "link" | "repeat" | null;
  created_at: string;
  handled_at: string | null;
  customer_id: string | null;
  quote_id: string | null;
  matches: number;
};

export type ContactMatch = { customer_id: string; name: string; phone: string | null; email: string | null; matched_by: "phone" | "email" };

/** Os cadastros que já batem com o pedido (só os que quem consulta pode ver). */
export async function contactMatches(tenant: string, id: string): Promise<ContactMatch[]> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("public_contact_matches", { p_tenant: tenant, p_id: id });
  if (error && (error.code === "42501" || error.code === "22023")) return [];
  if (error) throw await readFailed("public_contact_matches", error, "Não foi possível ler os cadastros parecidos.");
  return data as ContactMatch[];
}

/** A caixa de entrada dos pedidos do perfil público. `undefined`: sem permissão. */
export async function contactInbox(tenant: string, status: ContactStatus): Promise<ContactRequest[] | undefined> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("public_contact_inbox", { p_tenant: tenant, p_status: status });
  if (error && error.code === "42501") return undefined;
  if (error) throw await readFailed("public_contact_inbox", error, "Não foi possível ler os pedidos de contato.");
  return data as ContactRequest[];
}

/** Quantos pedidos esperam resposta; `0` se não há permissão (o aviso é só um atalho). */
export async function contactPending(tenant: string): Promise<number> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("public_contact_pending", { p_tenant: tenant });
  if (error && error.code === "42501") return 0;
  if (error) throw await readFailed("public_contact_pending", error, "Não foi possível contar os pedidos de contato.");
  return typeof data === "number" ? data : 0;
}

export type BookingMode = "request" | "book";
export type BookingOptions =
  | { ok: true; services: { position: number; mode: BookingMode }[] }
  | {
      ok: true;
      mode: BookingMode;
      timezone: string;
      duration_min: number | null;
      resources: { id: string; label: string }[];
      slots: { starts_at: string; resource_id: string | null }[];
    }
  | { ok: false; error: string };

/** Quais serviços aceitam reserva (sem `service`) ou os profissionais e horários livres de um serviço. Só dado público. */
export const publicBooking = cache(
  async (slug: string, service: number | null, resource: string | null, from: string | null): Promise<BookingOptions> => {
    const { data, error } = await (await createAnonymousClient()).rpc("public_booking_slots", {
      p_slug: slug, p_service: service, p_resource: resource, p_from: from, p_days: 1,
    });
    if (error) {
      if (error.code === "53400") return { ok: false, error: "busy" };
      throw await readFailed("public_booking_slots", error, "Não foi possível ler os horários.");
    }
    return data as BookingOptions;
  },
);

export type BookingStatus = { ok: boolean; state?: string; starts_at?: string; ends_at?: string; hold_expires_at?: string };
/** O estado de uma reserva pela chave secreta guardada na própria página da visitante. */
export async function publicBookingStatus(slug: string, key: string): Promise<BookingStatus> {
  const { data, error } = await (await createAnonymousClient()).rpc("public_booking_status", { p_slug: slug, p_key: key });
  if (error) {
    if (error.code === "53400") return { ok: false };
    throw await readFailed("public_booking_status", error, "Não foi possível ler a reserva.");
  }
  return data as BookingStatus;
}

export type BookingRequest = {
  contact_id: string;
  booking_id: string;
  unit_id: string;
  name: string;
  phone: string | null;
  email: string | null;
  message: string;
  service: string | null;
  resource_name: string;
  starts_at: string;
  ends_at: string;
  hold_expires_at: string | null;
  booking_status: "held" | "confirmed" | "cancelled" | "expired" | "in_progress" | "completed" | "no_show";
  contact_status: ContactStatus;
  customer_id: string | null;
  matches: number;
  created_at: string;
};

/** As reservas do perfil público (provisórias, confirmadas e as recentes). `undefined`: sem permissão. */
export async function bookingRequests(tenant: string): Promise<BookingRequest[] | undefined> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("public_booking_requests", { p_tenant: tenant });
  if (error && error.code === "42501") return undefined;
  if (error) throw await readFailed("public_booking_requests", error, "Não foi possível ler as reservas.");
  return data as BookingRequest[];
}

export type AgendaSetup = {
  policy: { unit_id: string; default_mode: BookingMode; hold_minutes: number; min_notice_min: number; max_advance_days: number; slot_step_min: number } | null;
  unit_hours: { weekday: number; opens: string; closes: string }[];
  services: { id: string; name: string; duration_min: number | null; mode: "off" | "request" | "book" | null }[];
  resources: {
    id: string;
    name: string;
    public_label: string | null;
    active: boolean;
    items: string[];
    hours: { weekday: number; opens: string; closes: string }[];
  }[];
  absences: { id: string; resource_id: string | null; starts_at: string; ends_at: string; reason: string | null }[];
};

/** O que a tela de disponibilidade mostra. `undefined`: sem permissão de leitura da agenda. */
export async function agendaSetup(tenant: string, unit: string): Promise<AgendaSetup | undefined> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("agenda_setup", { p_tenant: tenant, p_unit: unit });
  if (error && error.code === "42501") return undefined;
  if (error) throw await readFailed("agenda_setup", error, "Não foi possível ler a disponibilidade.");
  return data as AgendaSetup;
}
