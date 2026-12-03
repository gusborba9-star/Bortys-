/** Regras de leitura dos formulários do canal do cliente. Quem decide o que pode é o banco. */
import { isUuid, tokenFrom } from "./invitations";
import type { Message } from "./i18n/translate";

export const REPORT_KINDS = ["question", "report", "request"] as const;
export type ReportKind = (typeof REPORT_KINDS)[number];
export const REPORT_MAX = 1000;
export const LINK_DAYS = [1, 7, 14, 30] as const;
export const COUNTER_MINUTES = [15, 60, 120, 480, 1440] as const;
/** O acompanhamento do atendimento não depende de consentimento; só o que é extra. */
export const CONSENT_PURPOSES = ["marketing", "survey"] as const;

export const KIND_LABEL: Record<ReportKind, Message> = {
  question: "Pergunta",
  report: "Relato",
  request: "Pedido",
};
export const kindLabel = (kind: string): Message =>
  Object.hasOwn(KIND_LABEL, kind) ? KIND_LABEL[kind as ReportKind] : "Relato";

export const PURPOSE_LABEL: Record<(typeof CONSENT_PURPOSES)[number], Message> = {
  marketing: "Novidades e ofertas",
  survey: "Pesquisa de satisfação opcional",
};
export const purposeLabel = (purpose: string): Message | null =>
  Object.hasOwn(PURPOSE_LABEL, purpose) ? PURPOSE_LABEL[purpose as keyof typeof PURPOSE_LABEL] : null;

export const EVENT_LABEL: Record<string, Message> = {
  linked: "Vínculo criado",
  report: "Mensagem enviada à empresa",
  consent: "Permissão alterada",
  unlinked: "Vínculo encerrado por você",
  revoked: "Vínculo encerrado pela empresa",
};
export const eventLabel = (kind: string): Message => (Object.hasOwn(EVENT_LABEL, kind) ? EVENT_LABEL[kind]! : "Vínculo criado");

export function readLinkRequest(form: FormData): { tenant: string; customer: string; email: string; days: number } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const email = form.get("email");
  const days = Number(form.get("days"));
  if (!isUuid(tenant) || !isUuid(customer)) return null;
  if (typeof email !== "string" || email.trim() === "" || email.length > 254) return null;
  if (!LINK_DAYS.some((allowed) => allowed === days)) return null;
  return { tenant, customer, email: email.trim().toLowerCase(), days };
}

export function readCounterRequest(form: FormData): { tenant: string; customer: string; minutes: number } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const minutes = Number(form.get("minutes"));
  if (!isUuid(tenant) || !isUuid(customer)) return null;
  if (!COUNTER_MINUTES.some((allowed) => allowed === minutes)) return null;
  return { tenant, customer, minutes };
}

export function readLinkRevoke(form: FormData): { tenant: string; customer: string; link: string } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const link = form.get("link");
  return isUuid(tenant) && isUuid(customer) && isUuid(link) ? { tenant, customer, link } : null;
}

export function readReport(form: FormData): { link: string; kind: ReportKind; body: string } | null {
  const link = form.get("link");
  const kind = REPORT_KINDS.find((allowed) => allowed === form.get("kind"));
  const body = form.get("body");
  if (!isUuid(link) || !kind || typeof body !== "string") return null;
  const text = body.trim();
  return text === "" || text.length > REPORT_MAX ? null : { link, kind, body: text };
}

export function readConsentToggle(form: FormData): { link: string; purpose: string; granted: boolean } | null {
  const link = form.get("link");
  const purpose = CONSENT_PURPOSES.find((allowed) => allowed === form.get("purpose"));
  const granted = form.get("granted");
  if (!isUuid(link) || !purpose || (granted !== "yes" && granted !== "no")) return null;
  return { link, purpose, granted: granted === "yes" };
}

export const readLinkId = (form: FormData): string | null => {
  const link = form.get("link");
  return isUuid(link) ? link : null;
};

export const readLinkToken = (form: FormData): string | null => tokenFrom(form.get("token"));
