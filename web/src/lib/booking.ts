/** Reserva de horário pelo perfil público: leitura do formulário e dos estados. Quem decide o que vale é o banco. */
import { isUuid } from "./invitations";
import { readPhone } from "./profile";

export const BOOKING_KEY = /^[A-Za-z0-9_-]{22,64}$/;
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export type BookingInput = {
  service: number;
  resource: string | null;
  startsAt: string;
  name: string;
  phone: string | null;
  email: string | null;
  message: string;
  consent: boolean;
  trap: string;
  key: string;
  openedAt: number | null;
};

const text = (form: FormData, field: string): string | undefined => {
  const raw = form.get(field);
  return raw === null ? "" : typeof raw === "string" ? raw.trim() : undefined;
};

/** O pedido de reserva válido ou `null`. Os limites espelham `request_public_booking`. */
export function readBooking(form: FormData): BookingInput | null {
  const serviceRaw = text(form, "service");
  const resource = text(form, "resource");
  const startsAt = text(form, "starts_at");
  const name = text(form, "name");
  const email = text(form, "email");
  const message = text(form, "message");
  const trap = text(form, "website");
  const key = text(form, "key");
  const opened = text(form, "opened");
  if ([serviceRaw, resource, startsAt, name, email, message, trap, key].some((v) => v === undefined)) return null;
  const service = Number(serviceRaw);
  if (!Number.isInteger(service) || service < 1 || service > 30) return null;
  if (resource !== "" && !isUuid(resource)) return null;
  if (!startsAt || Number.isNaN(Date.parse(startsAt))) return null;
  if (!name || name.length < 2 || name.length > 80 || (message ?? "").length > 600) return null;
  if (!key || !BOOKING_KEY.test(key)) return null;
  const phone = readPhone(form.get("phone"));
  if (!phone.ok) return null;
  const mail = !email ? null : email.toLowerCase();
  if (mail !== null && (mail.length > 254 || !EMAIL.test(mail))) return null;
  if (phone.value === null && mail === null) return null;
  return {
    service, resource: resource || null, startsAt: new Date(startsAt).toISOString(), name, phone: phone.value, email: mail,
    message: message ?? "", consent: form.get("consent") === "on", trap: trap ?? "", key,
    openedAt: opened && /^\d{10,15}$/.test(opened) ? Number(opened) : null,
  };
}

export type BookingState = "held" | "confirmed" | "cancelled" | "expired" | "review" | "declined";
export const BOOKING_STATES: readonly BookingState[] = ["held", "confirmed", "cancelled", "expired", "review", "declined"];

export type BookingNotice = "invalido" | "indisponivel" | "ocupado" | "tomado" | "muitos" | "falha" | "analise";
export const BOOKING_NOTICES: readonly BookingNotice[] = ["invalido", "indisponivel", "ocupado", "tomado", "muitos", "falha", "analise"];
export const readBookingNotice = (value: unknown): BookingNotice | null => {
  const v = Array.isArray(value) ? value[0] : value;
  return typeof v === "string" && (BOOKING_NOTICES as readonly string[]).includes(v) ? (v as BookingNotice) : null;
};

/** O resultado de `request_public_booking` → o aviso mostrado de volta na página. */
export function bookingNotice(result: { ok?: boolean; error?: string; state?: string } | null): BookingNotice | null {
  if (result?.ok === true) return result.state === "review" ? "analise" : null;
  switch (result?.error) {
    case "unavailable":
      return "indisponivel";
    case "busy":
      return "ocupado";
    case "taken":
      return "tomado";
    default:
      return "invalido";
  }
}

/** Dia pedido na página (AAAA-MM-DD) ou `null`. */
export const readDay = (value: unknown): string | null => {
  const v = Array.isArray(value) ? value[0] : value;
  return typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(Date.parse(v)) ? v : null;
};
export const readPosition = (value: unknown): number | null => {
  const v = Array.isArray(value) ? value[0] : value;
  const n = typeof v === "string" && /^\d{1,2}$/.test(v) ? Number(v) : NaN;
  return Number.isInteger(n) && n >= 1 && n <= 30 ? n : null;
};

export type BookingDecision = { tenant: string; id: string; decision: "confirm" | "refuse"; customer: string | null; isNew: boolean };
/** Decisão da equipe sobre uma reserva: confirmar (com o cadastro escolhido ou «novo» dito de propósito) ou recusar. */
export function readDecision(form: FormData): BookingDecision | null {
  const tenant = form.get("tenant");
  const id = form.get("id");
  const decision = form.get("decision");
  const pick = form.get("customer") ?? "";
  if (!isUuid(tenant) || !isUuid(id) || (decision !== "confirm" && decision !== "refuse") || typeof pick !== "string") return null;
  if (pick !== "" && pick !== "new" && !isUuid(pick)) return null;
  return { tenant, id, decision, customer: isUuid(pick) ? pick : null, isNew: pick === "new" };
}
