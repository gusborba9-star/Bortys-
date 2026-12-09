/** Regras de leitura dos formulários de compras e contas a pagar. O banco decide o que pode. */
import type { Message } from "./i18n/translate";
import { isUuid } from "./invitations";
import { parseMoney } from "./operations";
import { parseDate } from "./receivables";

const pick = (table: Record<string, Message>, key: string, fallback: Message): Message =>
  Object.hasOwn(table, key) ? table[key]! : fallback;

export const PAY_METHODS = ["pix", "boleto", "transfer", "cash", "card", "other"] as const;
export const payMethodLabel = (m: string): Message =>
  pick({ pix: "Pix", boleto: "Boleto", transfer: "Transferência", cash: "Dinheiro", card: "Cartão", other: "Outro meio" }, m, "Outro meio");

export const orderStatusLabel = (s: string): Message =>
  pick(
    {
      pending_approval: "Aguardando aprovação",
      approved: "Aprovado",
      sent: "Enviado ao fornecedor",
      partial: "Recebido em parte",
      received: "Recebido",
      cancelled: "Cancelado",
      closed: "Encerrado",
    },
    s,
    "Aprovado",
  );

export const payableStatusLabel = (status: string, overdue: boolean): Message =>
  overdue ? "Atrasado" : pick({ open: "Em aberto", partial: "Parcial", paid: "Pago", cancelled: "Cancelado" }, status, "Em aberto");

export const needStatusLabel = (s: string): Message => pick({ needs: "Comprar", excess: "Excesso", ok: "Em dia" }, s, "Em dia");

/** Quantidade positiva com até 3 casas (vírgula ou ponto); devolve o texto com ponto. */
export function parseQty(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const m = /^(\d{1,9})(?:[.,](\d{1,3}))?$/.exec(value.trim());
  if (!m) return null;
  const text = m[2] ? `${m[1]}.${m[2]}` : m[1]!;
  return Number(text) > 0 ? text : null;
}

const base = (form: FormData) => {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  return isUuid(tenant) && isUuid(unit) ? { tenant, unit } : null;
};
const text = (v: FormDataEntryValue | null, max: number): string => (typeof v === "string" ? v.trim().slice(0, max) : "");
const int = (v: FormDataEntryValue | null, min: number, max: number): number | null => {
  if (typeof v !== "string" || !/^\d{1,3}$/.test(v.trim())) return null;
  const n = Number(v.trim());
  return n >= min && n <= max ? n : null;
};
const key = (form: FormData): string | null => {
  const k = form.get("key");
  return isUuid(k) ? k : null;
};

export type SupplierInput = { tenant: string; unit: string; id: string | null; name: string; document: string | null; contact: string | null; terms: number; lead: number; active: boolean };
export function readSupplier(form: FormData): SupplierInput | null {
  const b = base(form);
  const name = text(form.get("name"), 120);
  const id = form.get("id");
  const terms = int(form.get("terms") ?? "30", 0, 180);
  const lead = int(form.get("lead") ?? "7", 0, 120);
  if (!b || name.length < 2 || terms === null || lead === null || (id && !isUuid(id))) return null;
  const document = text(form.get("document"), 20);
  if (document && document.length < 5) return null;
  return { ...b, id: id ? (id as string) : null, name, document: document || null, contact: text(form.get("contact"), 200) || null, terms, lead, active: form.get("active") !== "off" };
}

export type PriceInput = { tenant: string; unit: string; supplier: string; item: string; cents: number | null; minQty: string; lead: number | null };
export function readPrice(form: FormData): PriceInput | null {
  const b = base(form);
  const supplier = form.get("supplier");
  const item = form.get("item");
  const raw = text(form.get("cost"), 20);
  const cents = raw ? parseMoney(raw) : null;
  const minQty = parseQty(form.get("min_qty") || "1");
  const leadRaw = text(form.get("lead"), 3);
  const lead = leadRaw ? int(leadRaw, 0, 120) : null;
  if (!b || !isUuid(supplier) || !isUuid(item) || minQty === null || (raw && (cents === null || cents < 1)) || (leadRaw && lead === null)) return null;
  return { ...b, supplier, item, cents, minQty, lead };
}

export type RuleInput = { tenant: string; unit: string; item: string; min: string; max: string | null };
export function readRule(form: FormData): RuleInput | null {
  const b = base(form);
  const item = form.get("item");
  const minRaw = text(form.get("min"), 14) || "0";
  const maxRaw = text(form.get("max"), 14);
  const min = minRaw === "0" ? "0" : parseQty(minRaw);
  const max = maxRaw ? parseQty(maxRaw) : null;
  if (!b || !isUuid(item) || min === null || (maxRaw && max === null) || (max !== null && Number(max) < Number(min))) return null;
  return { ...b, item, min, max };
}

export type SettingsInput = { tenant: string; unit: string; cents: number | null };
export function readSettings(form: FormData): SettingsInput | null {
  const b = base(form);
  const raw = text(form.get("threshold"), 20);
  const cents = raw ? parseMoney(raw) : null;
  return b && (!raw || cents !== null) ? { ...b, cents } : null;
}

export type RequestInput = { tenant: string; unit: string; key: string; note: string | null; items: { stock_item: string; qty: string }[] };
/** Pedido de cotação a partir das linhas marcadas (`pick` = id do item, `qty_<id>` = quantidade). */
export function readRequest(form: FormData): RequestInput | null {
  const b = base(form);
  const k = key(form);
  const picks = [...new Set(form.getAll("pick").filter((v): v is string => typeof v === "string" && isUuid(v)))];
  const items = picks.map((id) => ({ stock_item: id, qty: parseQty(form.get(`qty_${id}`)) }));
  if (!b || !k || items.length < 1 || items.length > 100 || items.some((i) => i.qty === null)) return null;
  return { ...b, key: k, note: text(form.get("note"), 300) || null, items: items as { stock_item: string; qty: string }[] };
}

export type QuoteInput = { tenant: string; unit: string; request: string; supplier: string; lead: number; items: { request_item: string; unit_cost_cents: string }[] };
/** Cotação de um fornecedor: `cost_<id do item do pedido>` em reais; item sem preço fica de fora. */
export function readQuote(form: FormData): QuoteInput | null {
  const b = base(form);
  const request = form.get("request");
  const supplier = form.get("supplier");
  const lead = int(form.get("lead") ?? "0", 0, 120);
  if (!b || !isUuid(request) || !isUuid(supplier) || lead === null) return null;
  const items: { request_item: string; unit_cost_cents: string }[] = [];
  for (const [name, value] of form.entries()) {
    if (!name.startsWith("cost_")) continue;
    const id = name.slice(5);
    const raw = typeof value === "string" ? value.trim() : "";
    if (!raw) continue;
    const cents = parseMoney(raw);
    if (!isUuid(id) || cents === null || cents < 1) return null;
    items.push({ request_item: id, unit_cost_cents: String(cents) });
  }
  return items.length > 0 && items.length <= 100 ? { ...b, request, supplier, lead, items } : null;
}

export type IdInput = { tenant: string; unit: string; id: string };
export function readId(form: FormData, field: string): IdInput | null {
  const b = base(form);
  const id = form.get(field);
  return b && isUuid(id) ? { ...b, id } : null;
}

export type ReasonInput = IdInput & { reason: string };
export function readReason(form: FormData, field: string): ReasonInput | null {
  const i = readId(form, field);
  const reason = text(form.get("reason"), 200);
  return i && reason.length >= 3 ? { ...i, reason } : null;
}

export type DirectOrderInput = { tenant: string; unit: string; supplier: string; key: string; item: string; qty: string; cents: number };
export function readDirectOrder(form: FormData): DirectOrderInput | null {
  const b = base(form);
  const supplier = form.get("supplier");
  const item = form.get("item");
  const qty = parseQty(form.get("qty"));
  const cents = parseMoney(form.get("cost"));
  const k = key(form);
  return b && k && isUuid(supplier) && isUuid(item) && qty && cents !== null && cents >= 1 ? { ...b, supplier, key: k, item, qty, cents } : null;
}

export type ReceiveInput = { tenant: string; unit: string; order: string; key: string; on: string; invoice: string | null; invoiceCents: number | null; items: { order_item: string; qty: string }[] };
/** Recebimento: `qty_<id do item do pedido>` com o que chegou; linha vazia não entra. */
export function readReceive(form: FormData): ReceiveInput | null {
  const b = base(form);
  const order = form.get("order");
  const k = key(form);
  const on = parseDate(form.get("on"));
  const invoiceRaw = text(form.get("invoice_total"), 20);
  const invoiceCents = invoiceRaw ? parseMoney(invoiceRaw) : null;
  if (!b || !isUuid(order) || !k || !on || (invoiceRaw && (invoiceCents === null || invoiceCents < 1))) return null;
  const items: { order_item: string; qty: string }[] = [];
  for (const [name, value] of form.entries()) {
    if (!name.startsWith("qty_")) continue;
    const raw = typeof value === "string" ? value.trim() : "";
    if (!raw) continue;
    const qty = parseQty(raw);
    const id = name.slice(4);
    if (!isUuid(id) || qty === null) return null;
    items.push({ order_item: id, qty });
  }
  const invoice = text(form.get("invoice"), 60);
  return items.length > 0 ? { ...b, order, key: k, on, invoice: invoice || null, invoiceCents, items } : null;
}

export type BillInput = { tenant: string; unit: string; receipt: string; installments: number; first: string | null };
export function readBill(form: FormData): BillInput | null {
  const b = base(form);
  const receipt = form.get("receipt");
  const n = int(form.get("installments") ?? "1", 1, 12);
  const firstRaw = text(form.get("first"), 10);
  const first = firstRaw ? parseDate(firstRaw) : null;
  return b && isUuid(receipt) && n !== null && (!firstRaw || first) ? { ...b, receipt, installments: n, first } : null;
}

export type ManualPayableInput = { tenant: string; unit: string; supplier: string | null; title: string; cents: number; due: string };
export function readManualPayable(form: FormData): ManualPayableInput | null {
  const b = base(form);
  const title = text(form.get("title"), 120);
  const cents = parseMoney(form.get("amount"));
  const due = parseDate(form.get("due"));
  const supplier = form.get("supplier");
  if (!b || title.length < 2 || cents === null || cents < 1 || !due || (supplier && !isUuid(supplier))) return null;
  return { ...b, supplier: supplier ? (supplier as string) : null, title, cents, due };
}

export type PayInput = { tenant: string; unit: string; payable: string; cents: number; method: string; on: string; key: string; note: string | null };
export function readPay(form: FormData): PayInput | null {
  const b = base(form);
  const payable = form.get("payable");
  const k = key(form);
  const method = PAY_METHODS.find((m) => m === form.get("method"));
  const cents = parseMoney(form.get("amount"));
  const on = parseDate(form.get("on"));
  return b && isUuid(payable) && k && method && cents !== null && cents >= 1 && on
    ? { ...b, payable, key: k, method, cents, on, note: text(form.get("note"), 200) || null }
    : null;
}

export type ReversePayInput = { tenant: string; unit: string; payment: string; key: string };
export function readReversePay(form: FormData): ReversePayInput | null {
  const b = base(form);
  const payment = form.get("payment");
  const k = key(form);
  return b && isUuid(payment) && k ? { ...b, payment, key: k } : null;
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  recusado: { text: "O banco recusou: confira saldo, quantidade, situação do pedido ou da conta.", failed: true },
  segunda_pessoa: { text: "Acima da alçada, outra pessoa precisa aprovar este pedido.", failed: true },
  excedente: { text: "A quantidade passa do que ainda falta receber ou o valor passa do saldo.", failed: true },
  desligado: { text: "O módulo necessário não está ligado para esta empresa.", failed: true },
};
export const purchasingNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

export function purchasingNoticeFor(code: string | undefined, message = ""): string {
  if (code === "42501") return /module/.test(message) ? "desligado" : "negado";
  if (code === "23514") return /second person/.test(message) ? "segunda_pessoa" : /exceed/.test(message) ? "excedente" : "recusado";
  if (code === "22023" || code === "23502" || code === "23503" || code === "23505") return "invalido";
  return "falha";
}
