/** Regras de leitura dos formulários de compartilhamento. Quem decide o que pode é o banco. */
import { isUuid } from "./invitations";
import type { Message } from "./i18n/translate";

export const SHARE_SECTIONS = ["requests", "quotes", "bookings", "work_orders"] as const;
export type ShareSection = (typeof SHARE_SECTIONS)[number];
export const SHARE_DAYS = [1, 7, 14, 30] as const;

export const SECTION_LABEL: Record<ShareSection, Message> = {
  requests: "Pedidos",
  quotes: "Orçamentos",
  bookings: "Agendamentos",
  work_orders: "Ordens de serviço",
};

export const sectionLabel = (section: string): Message | null =>
  Object.hasOwn(SECTION_LABEL, section) ? SECTION_LABEL[section as ShareSection] : null;

export type ShareRequest = { tenant: string; customer: string; email: string; sections: ShareSection[]; days: number };

export function readShare(form: FormData): ShareRequest | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const email = form.get("email");
  const days = Number(form.get("days"));
  if (!isUuid(tenant) || !isUuid(customer)) return null;
  if (typeof email !== "string" || email.trim() === "" || email.length > 254) return null;
  if (!SHARE_DAYS.some((allowed) => allowed === days)) return null;
  const picked = form.getAll("sections");
  // só as seções da lista; qualquer outra coisa recusa o formulário inteiro
  if (!picked.every((value) => SHARE_SECTIONS.some((allowed) => allowed === value))) return null;
  const sections = SHARE_SECTIONS.filter((allowed) => picked.includes(allowed));
  return { tenant, customer, email: email.trim().toLowerCase(), sections, days };
}

export function readRevoke(form: FormData): { tenant: string; customer: string; share: string } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const share = form.get("share");
  return isUuid(tenant) && isUuid(customer) && isUuid(share) ? { tenant, customer, share } : null;
}
