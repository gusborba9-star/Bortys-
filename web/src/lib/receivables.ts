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

export const MAX_INSTALLMENTS = 60;
export const STEPS = ["monthly", "weekly", "biweekly"] as const;
export type Step = (typeof STEPS)[number];

/** Vencimentos de um plano: a primeira data e as seguintes de mês em mês (dia limitado ao fim do mês) ou de 7 em 7 / 15 em 15 dias. */
export function planDues(first: string, count: number, step: Step): string[] | null {
  const start = parseDate(first);
  if (!start || !Number.isInteger(count) || count < 1 || count > MAX_INSTALLMENTS) return null;
  const [y, m, d] = start.split("-").map(Number) as [number, number, number];
  const out: string[] = [];
  for (let i = 0; i < count; i++) {
    let at: Date;
    if (step === "monthly") {
      const last = new Date(Date.UTC(y, m - 1 + i + 1, 0)).getUTCDate();
      at = new Date(Date.UTC(y, m - 1 + i, Math.min(d, last)));
    } else {
      at = new Date(Date.UTC(y, m - 1, d + i * (step === "weekly" ? 7 : 15)));
    }
    out.push(at.toISOString().slice(0, 10));
  }
  return out;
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
  dues: string[];
  /** Só na conta avulsa: o cliente a quem se cobra (opcional). Na cobrança de orçamento vem do orçamento. */
  customer: string | null;
};
export function readOpen(form: FormData): OpenInput | null {
  const b = base(form);
  const due = parseDate(form.get("due"));
  const kind = KINDS.find((k) => k === form.get("kind"));
  const title = typeof form.get("title") === "string" ? (form.get("title") as string).trim() : "";
  const amountRaw = typeof form.get("amount") === "string" ? (form.get("amount") as string).trim() : "";
  const cents = amountRaw ? parseMoney(amountRaw) : null;
  const countRaw = typeof form.get("installments") === "string" ? (form.get("installments") as string).trim() : "1";
  const count = /^\d{1,2}$/.test(countRaw) ? Number(countRaw) : NaN;
  const step = STEPS.find((x) => x === form.get("step")) ?? "monthly";
  const dues = due ? planDues(due, count, step) : null;
  if (!b || !dues || !kind || title.length < 2 || title.length > 120) return null;
  if (amountRaw && (cents === null || cents < 1)) return null;
  // o total precisa caber em uma parcela de pelo menos um centavo
  if (cents !== null && cents < dues.length) return null;
  const quote = form.get("quote");
  if (quote) {
    // cobrança do orçamento: o valor, se não vier, é o que falta cobrar
    return isUuid(quote) ? { ...b, sourceType: "quote", source: quote, kind, title, cents, dues, customer: null } : null;
  }
  const customerRaw = form.get("customer");
  if (customerRaw && !isUuid(customerRaw)) return null;
  return cents === null ? null : { ...b, sourceType: "manual", source: null, kind, title, cents, dues, customer: customerRaw ? (customerRaw as string) : null };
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

const reasonOf = (form: FormData): string | null => {
  const raw = form.get("reason");
  const reason = typeof raw === "string" ? raw.trim() : "";
  return reason.length >= 3 && reason.length <= 200 ? reason : null;
};

export type CancelInput = { tenant: string; unit: string; receivable: string; plan: string | null; reason: string };
/** Cancelamento sempre com motivo; com `plan` cancela todas as parcelas do plano, senão só a parcela. */
export function readCancel(form: FormData): CancelInput | null {
  const b = base(form);
  const receivable = form.get("receivable");
  const plan = form.get("plan");
  const reason = reasonOf(form);
  if (!b || !reason) return null;
  if (plan) return isUuid(plan) ? { ...b, receivable: "", plan, reason } : null;
  return isUuid(receivable) ? { ...b, receivable, plan: null, reason } : null;
}

export type RescheduleInput = { tenant: string; unit: string; receivable: string; due: string; reason: string };
export function readReschedule(form: FormData): RescheduleInput | null {
  const b = base(form);
  const receivable = form.get("receivable");
  const due = parseDate(form.get("due"));
  const reason = reasonOf(form);
  return b && isUuid(receivable) && due && reason ? { ...b, receivable, due, reason } : null;
}

export const eventLabel = (k: string): Message =>
  pick(
    { opened: "Aberta", paid: "Recebimento", payment_reversed: "Baixa estornada", rescheduled: "Vencimento alterado", cancelled: "Cancelada" },
    k,
    "Aberta",
  );

/** Faixas do envelhecimento, na ordem em que aparecem no relatório. */
export const AGING = ["current", "d1_30", "d31_60", "d61_90", "d90_plus"] as const;
export const agingLabel = (k: string): Message =>
  pick(
    { current: "A vencer", d1_30: "1 a 30 dias", d31_60: "31 a 60 dias", d61_90: "61 a 90 dias", d90_plus: "Mais de 90 dias" },
    k,
    "A vencer",
  );

/** Pontos-base como percentual legível: 4625 → "46,25%". */
export const bpsPercent = (bps: unknown): string => {
  const n = typeof bps === "number" && Number.isFinite(bps) ? Math.max(0, Math.round(bps)) : 0;
  return `${Math.floor(n / 100)},${String(n % 100).padStart(2, "0")}%`;
};

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  recusado: {
    text: "O banco recusou: o valor passa do saldo ou do total do orçamento, o recebível já está encerrado ou ainda há baixas a estornar.",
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
