/** Regras de leitura dos formulários de solicitações, orçamentos e ordens de serviço. O banco decide o que pode. */
import type { Message } from "./i18n/translate";
import { isUuid } from "./invitations";
import { parseMoney } from "./operations";

const pick = (table: Record<string, Message>, key: string, fallback: Message): Message =>
  Object.hasOwn(table, key) ? table[key]! : fallback;

export const requestStatusLabel = (s: string): Message =>
  pick({ new: "Nova", triaged: "Triada", converted: "Virou orçamento", cancelled: "Cancelada" }, s, "Situação desconhecida");

export const quoteStatusLabel = (s: string): Message =>
  pick(
    {
      draft: "Rascunho",
      sent: "Enviado ao cliente",
      approved: "Aprovado",
      rejected: "Recusado",
      expired: "Vencido",
      cancelled: "Cancelado",
    },
    s,
    "Situação desconhecida",
  );

export const orderStatusLabel = (s: string): Message =>
  pick(
    { open: "Aberta", in_progress: "Em execução", waiting: "Aguardando", done: "Concluída", cancelled: "Cancelada" },
    s,
    "Situação desconhecida",
  );

type Step = { to: string; label: Message };

/** Passos mostrados por situação; o banco confere de novo, por permissão. */
export const REQUEST_STEPS: Record<string, Step[]> = {
  new: [
    { to: "triaged", label: "Triar" },
    { to: "cancelled", label: "Cancelar" },
  ],
  triaged: [
    { to: "converted", label: "Gerar orçamento" },
    { to: "cancelled", label: "Cancelar" },
  ],
};
export const QUOTE_STEPS: Record<string, Step[]> = {
  sent: [
    { to: "approved", label: "Registrar aprovação" },
    { to: "rejected", label: "Registrar recusa" },
    { to: "cancelled", label: "Cancelar" },
  ],
  draft: [{ to: "cancelled", label: "Cancelar" }],
};
export const ORDER_STEPS: Record<string, Step[]> = {
  open: [
    { to: "in_progress", label: "Iniciar" },
    { to: "cancelled", label: "Cancelar" },
  ],
  in_progress: [
    { to: "waiting", label: "Pôr em espera" },
    { to: "done", label: "Concluir" },
    { to: "cancelled", label: "Cancelar" },
  ],
  waiting: [
    { to: "in_progress", label: "Retomar" },
    { to: "cancelled", label: "Cancelar" },
  ],
};

const text = (value: unknown, max: number): string | null =>
  typeof value === "string" && value.trim().length <= max ? value.trim() : null;

export type RequestInput = { tenant: string; unit: string; customer: string; summary: string };
export function readRequest(form: FormData): RequestInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const customer = form.get("customer");
  const summary = text(form.get("summary"), 2000);
  return isUuid(tenant) && isUuid(unit) && isUuid(customer) && summary ? { tenant, unit, customer, summary } : null;
}

export type QuoteInput = { tenant: string; unit: string; customer: string };
export function readQuote(form: FormData): QuoteInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const customer = form.get("customer");
  return isUuid(tenant) && isUuid(unit) && isUuid(customer) ? { tenant, unit, customer } : null;
}

/** Quantidade com até três casas, maior que zero (a coluna é numeric(12,3)). */
export function parseQuantity(value: unknown): number | null {
  if (typeof value !== "string") return null;
  const m = /^(\d{1,9})(?:[.,](\d{1,3}))?$/.exec(value.trim());
  if (!m) return null;
  const n = Number(`${m[1]}.${m[2] ?? "0"}`);
  return n > 0 ? n : null;
}

export type LineInput = {
  tenant: string;
  unit: string;
  quote: string;
  item: string | null;
  description: string;
  quantity: number;
  price: number;
};
/** Linha do orçamento: do catálogo (preço e descrição vêm do catálogo no servidor) ou avulsa. */
export function readLine(form: FormData): LineInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const quote = form.get("quote");
  const itemRaw = form.get("item");
  const quantity = parseQuantity(form.get("quantity"));
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(quote) || quantity === null) return null;
  if (typeof itemRaw === "string" && itemRaw !== "") {
    return isUuid(itemRaw) ? { tenant, unit, quote, item: itemRaw, description: "", quantity, price: -1 } : null;
  }
  const description = text(form.get("description"), 500);
  const price = parseMoney(form.get("price"));
  return description && price !== null ? { tenant, unit, quote, item: null, description, quantity, price } : null;
}

export type Pointer = { tenant: string; id: string };
export function readPointer(form: FormData, field = "id"): Pointer | null {
  const tenant = form.get("tenant");
  const id = form.get(field);
  return isUuid(tenant) && isUuid(id) ? { tenant, id } : null;
}

export type StepInput = Pointer & { to: string };
export function readStep(form: FormData, steps: Record<string, Step[]>): StepInput | null {
  const p = readPointer(form);
  const to = form.get("to");
  const allowed = new Set(Object.values(steps).flatMap((list) => list.map((s) => s.to)));
  return p && typeof to === "string" && allowed.has(to) ? { ...p, to } : null;
}

export type SendInput = Pointer & { days: number };
/** Validade do orçamento, de 1 a 90 dias. */
export function readSend(form: FormData): SendInput | null {
  const p = readPointer(form);
  const raw = form.get("days");
  if (!p || typeof raw !== "string" || !/^\d{1,3}$/.test(raw.trim())) return null;
  const days = Number(raw);
  return days >= 1 && days <= 90 ? { ...p, days } : null;
}

export type OrderInput = { tenant: string; unit: string; customer: string; quote: string | null };
export function readOrder(form: FormData): OrderInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const customer = form.get("customer");
  const quote = form.get("quote");
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(customer)) return null;
  if (quote !== null && quote !== "" && !isUuid(quote)) return null;
  return { tenant, unit, customer, quote: typeof quote === "string" && quote !== "" ? quote : null };
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  congelado: { text: "Depois de enviado, o orçamento não muda. Cancele e faça outro, se precisar.", failed: true },
  semlinhas: { text: "Inclua ao menos uma linha antes de enviar.", failed: true },
  vencido: { text: "A validade do orçamento já passou.", failed: true },
  duplicada: { text: "Este orçamento já virou ordem de serviço.", failed: true },
  passou: { text: "Esse passo não é permitido para a situação atual.", failed: true },
  semitem: { text: "Esse item não está no catálogo ou está inativo.", failed: true },
};
export const salesNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

export function salesNoticeFor(code: string | undefined, message = ""): string {
  if (code === "42501") return "negado";
  if (code === "23505") return "duplicada";
  if (code === "23514") {
    if (/without lines/.test(message)) return "semlinhas";
    if (/validity|expired/.test(message)) return "vencido";
    if (/frozen|can only change while/.test(message)) return "congelado";
    return "invalido";
  }
  if (code === "22023" || code === "23502" || code === "23503") return "invalido";
  return "falha";
}
