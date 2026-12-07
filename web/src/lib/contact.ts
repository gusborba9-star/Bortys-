/** Pedido de contato pelo perfil público: leitura do formulário. Quem decide o que vale é o banco; aqui só o que evita ida inútil. */
import { isUuid } from "./invitations";
import { readPhone } from "./profile";

export const CONTACT_KINDS = ["contact", "quote", "booking"] as const;
export type ContactKind = (typeof CONTACT_KINDS)[number];
/** Quem preenche em menos que isto é robô: o pedido é descartado em silêncio, com a mesma resposta de sucesso. */
export const MIN_FILL_MS = 3000;
/** Um formulário aberto há mais de um dia não vale (evita reaproveitar a página de ontem). */
export const MAX_FILL_MS = 24 * 60 * 60 * 1000;

export type ContactInput = {
  kind: ContactKind;
  name: string;
  phone: string | null;
  email: string | null;
  message: string;
  service: number | null;
  consent: boolean;
  trap: string;
  openedAt: number | null;
};

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const str = (form: FormData, key: string): string | undefined => {
  const raw = form.get(key);
  return raw === null ? "" : typeof raw === "string" ? raw.trim() : undefined;
};

/** O pedido válido ou `null`. Os limites espelham o banco (`public_contact_requests`). */
export function readContact(form: FormData): ContactInput | null {
  const kind = str(form, "kind");
  const name = str(form, "name");
  const message = str(form, "message");
  const email = str(form, "email");
  const serviceRaw = str(form, "service");
  const trap = str(form, "website");
  const opened = str(form, "opened");
  if (kind === undefined || name === undefined || message === undefined || email === undefined || serviceRaw === undefined || trap === undefined) return null;
  if (!(CONTACT_KINDS as readonly string[]).includes(kind)) return null;
  if (name.length < 2 || name.length > 80 || message.length < 2 || message.length > 600) return null;
  const phone = readPhone(form.get("phone"));
  if (!phone.ok) return null;
  const mail = email === "" ? null : email.toLowerCase();
  if (mail !== null && (mail.length > 254 || !EMAIL.test(mail))) return null;
  if (phone.value === null && mail === null) return null;
  let service: number | null = null;
  if (serviceRaw !== "") {
    service = Number(serviceRaw);
    if (!Number.isInteger(service) || service < 1 || service > 30) return null;
  }
  return {
    kind: kind as ContactKind, name, phone: phone.value, email: mail, message, service,
    consent: form.get("consent") === "on", trap,
    openedAt: opened && /^\d{10,15}$/.test(opened) ? Number(opened) : null,
  };
}

/** Preencheu depressa demais, ou o formulário não traz a hora de abertura (robô que monta o envio na mão). */
export const filledTooFast = (openedAt: number | null, now: number): boolean =>
  openedAt === null || now - openedAt < MIN_FILL_MS || now - openedAt > MAX_FILL_MS || openedAt > now;

export type ContactNotice = "ok" | "invalido" | "indisponivel" | "muitos" | "falha";
export const CONTACT_NOTICES: readonly ContactNotice[] = ["ok", "invalido", "indisponivel", "muitos", "falha"];
export const readContactNotice = (value: unknown): ContactNotice | null => {
  const v = Array.isArray(value) ? value[0] : value;
  return typeof v === "string" && (CONTACT_NOTICES as readonly string[]).includes(v) ? (v as ContactNotice) : null;
};

/** A hora em que o formulário foi montado, guardada num campo escondido (o servidor compara na hora do envio). */
export const openedStamp = (): string => String(Date.now());

export type Conversion = { tenant: string; id: string; unit: string; customer: string | null; isNew: boolean; quote: boolean };

/** A conversão do pedido: o cadastro existente escolhido, ou «novo» dito de propósito, ou nada (o banco recusa se houver parecido). */
export function readConversion(form: FormData): Conversion | null {
  const tenant = form.get("tenant");
  const id = form.get("id");
  const unit = form.get("unit");
  const pick = form.get("customer") ?? "";
  if (!isUuid(tenant) || !isUuid(id) || !isUuid(unit) || typeof pick !== "string") return null;
  if (pick !== "" && pick !== "new" && !isUuid(pick)) return null;
  return { tenant, id, unit, customer: isUuid(pick) ? pick : null, isNew: pick === "new", quote: form.get("quote") === "on" };
}

export type ConversionNotice = "convertido" | "escolha" | "invalido" | "sem_permissao";
/** Código do banco → aviso: 42501 sem acesso; 22023 com cadastro parecido pede escolha; o resto é pedido que não vale. */
export function conversionNotice(code: string | undefined, message: string | undefined): ConversionNotice {
  if (!code) return "convertido";
  if (code === "42501") return "sem_permissao";
  return code === "22023" && /matching customers exist/.test(message ?? "") ? "escolha" : "invalido";
}
