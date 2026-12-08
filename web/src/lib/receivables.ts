/** Regras de leitura dos formulários de contas a receber. O banco decide o que pode. */
import type { Message } from "./i18n/translate";
import { isUuid } from "./invitations";
import { parseMoney } from "./operations";

const pick = (table: Record<string, Message>, key: string, fallback: Message): Message =>
  Object.hasOwn(table, key) ? table[key]! : fallback;

export const METHODS = ["pix", "cash", "card", "transfer", "other"] as const;
export const KINDS = ["charge", "deposit"] as const;

export const methodLabel = (m: string): Message =>
  pick({ pix: "Pix", cash: "Dinheiro", card: "Cartão", transfer: "Transferência", other: "Outro meio" }, m, "Outro meio");

export const kindLabel = (k: string): Message => pick({ charge: "Cobrança", deposit: "Sinal" }, k, "Cobrança");

export const statusLabel = (status: string, overdue: boolean): Message =>
  overdue
    ? "Atrasado"
    : pick({ open: "Em aberto", partial: "Parcial", paid: "Pago", cancelled: "Cancelado" }, status, "Em aberto");

export const STATUS_FILTERS = ["open", "partial", "overdue", "paid", "cancelled"] as const;
export const statusFilter = (v: unknown) => STATUS_FILTERS.find((s) => s === v) ?? null;

const DATE = /^(\d{4})-(\d{2})-(\d{2})$/;
/** Data válida no calendário (31/02 não existe), no formato do campo de data. */
export function parseDate(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const m = DATE.exec(value.trim());
  if (!m) return null;
  const [y, mo, d] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const at = new Date(Date.UTC(y, mo - 1, d));
  return at.getUTCFullYear() === y && at.getUTCMonth() === mo - 1 && at.getUTCDate() === d ? value.trim() : null;
}

const base = (form: FormData) => {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  return isUuid(tenant) && isUuid(unit) ? { tenant, unit } : null;
};

export type OpenInput = {
  tenant: string;
  unit: string;
  sourceType: "quote" | "manual";
  source: string | null;
  kind: "charge" | "deposit";
  title: string;
  cents: number | null;
  due: string;
};
export function readOpen(form: FormData): OpenInput | null {
  const b = base(form);
  const due = parseDate(form.get("due"));
  const kind = KINDS.find((k) => k === form.get("kind"));
  const title = typeof form.get("title") === "string" ? (form.get("title") as string).trim() : "";
  const amountRaw = typeof form.get("amount") === "string" ? (form.get("amount") as string).trim() : "";
  const cents = amountRaw ? parseMoney(amountRaw) : null;
  if (!b || !due || !kind || title.length < 2 || title.length > 120) return null;
  if (amountRaw && (cents === null || cents < 1)) return null;
  const quote = form.get("quote");
  if (quote) {
    // cobrança do orçamento: o valor, se não vier, é o que falta cobrar
    return isUuid(quote) ? { ...b, sourceType: "quote", source: quote, kind, title, cents, due } : null;
  }
  return cents === null ? null : { ...b, sourceType: "manual", source: null, kind, title, cents, due };
}

export type PayInput = { tenant: string; unit: string; receivable: string; cents: number; method: string; on: string; key: string; note: string | null };
export function readPay(form: FormData): PayInput | null {
  const b = base(form);
  const receivable = form.get("receivable");
  const key = form.get("key");
  const method = METHODS.find((m) => m === form.get("method"));
  const cents = parseMoney(form.get("amount"));
  const on = parseDate(form.get("on"));
  const note = typeof form.get("note") === "string" ? (form.get("note") as string).trim().slice(0, 200) : "";
  if (!b || !isUuid(receivable) || !isUuid(key) || !method || cents === null || cents < 1 || !on) return null;
  return { ...b, receivable, key, method, cents, on, note: note || null };
}

export type ReverseInput = { tenant: string; unit: string; payment: string; key: string };
export function readReverse(form: FormData): ReverseInput | null {
  const b = base(form);
  const payment = form.get("payment");
  const key = form.get("key");
  return b && isUuid(payment) && isUuid(key) ? { ...b, payment, key } : null;
}

export type CancelInput = { tenant: string; unit: string; receivable: string };
export function readCancel(form: FormData): CancelInput | null {
  const b = base(form);
  const receivable = form.get("receivable");
  return b && isUuid(receivable) ? { ...b, receivable } : null;
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  recusado: {
    text: "O banco recusou: o valor passa do saldo ou do total do orçamento, ou o recebível já está encerrado.",
    failed: true,
  },
  desligado: { text: "O financeiro não está ligado para esta empresa.", failed: true },
};
export const receivableNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

export function receivableNoticeFor(code: string | undefined, message = ""): string {
  if (code === "42501") return /module/.test(message) ? "desligado" : "negado";
  if (code === "23514") return "recusado";
  if (code === "22023" || code === "23502" || code === "23503" || code === "23505") return "invalido";
  return "falha";
}
