/** Regras de leitura dos formulários da carteira do cliente. O banco decide o que pode. */
import type { Message } from "./i18n/translate";
import { isUuid } from "./invitations";
import { parseMoney } from "./operations";
import { parseDate } from "./receivables";

const pick = (table: Record<string, Message>, key: string, fallback: Message): Message =>
  Object.hasOwn(table, key) ? table[key]! : fallback;

export const KINDS = ["credit", "voucher", "package"] as const;
export const kindLabel = (k: string): Message =>
  pick({ credit: "Crédito", voucher: "Vale", deposit: "Sinal", package: "Pacote" }, k, "Crédito");
export const situationLabel = (s: string): Message =>
  pick(
    { active: "Ativo", pending: "Aguardando pagamento", cancelled: "Cancelado", expired: "Vencido", exhausted: "Esgotado" },
    s,
    "Ativo",
  );
export const entryLabel = (k: string): Message =>
  pick(
    {
      grant: "Entrada",
      revoke: "Retirada",
      hold: "Reserva",
      release: "Reserva liberada",
      consume: "Uso",
      reverse: "Uso estornado",
      expire: "Vencimento",
      refund: "Devolução em dinheiro",
    },
    k,
    "Entrada",
  );
export const RESTRICTIONS = ["service", "product"] as const;
export const restrictionLabel = (r: string): Message => pick({ service: "Só serviços", product: "Só produtos" }, r, "Só serviços");

const base = (form: FormData) => {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const customer = form.get("customer");
  return isUuid(tenant) && isUuid(unit) && isUuid(customer) ? { tenant, unit, customer } : null;
};
const text = (form: FormData, name: string, min: number, max: number): string | null => {
  const raw = form.get(name);
  const v = typeof raw === "string" ? raw.trim() : "";
  return v.length >= min && v.length <= max ? v : null;
};

export type CreateInput = {
  tenant: string;
  unit: string;
  customer: string;
  kind: (typeof KINDS)[number];
  title: string;
  amount: number;
  key: string;
  validUntil: string | null;
  restrictedTo: string | null;
  catalogItem: string | null;
  reason: string;
};
/** Cortesia ou crédito de estorno: sempre com motivo. A compra com cobrança própria nasce no balcão, ligada ao recebível. */
export function readCreate(form: FormData): CreateInput | null {
  const b = base(form);
  const kind = KINDS.find((k) => k === form.get("kind"));
  const title = text(form, "title", 2, 120);
  const reason = text(form, "reason", 3, 200);
  const key = form.get("key");
  const rawAmount = typeof form.get("amount") === "string" ? (form.get("amount") as string).trim() : "";
  const amount = kind === "package" ? (/^\d{1,6}$/.test(rawAmount) ? Number(rawAmount) : null) : parseMoney(rawAmount);
  const until = form.get("valid_until") ? parseDate(form.get("valid_until")) : null;
  if (form.get("valid_until") && !until) return null;
  const restricted = RESTRICTIONS.find((r) => r === form.get("restricted_to")) ?? null;
  const item = form.get("catalog_item");
  if (!b || !kind || !title || !reason || !isUuid(key) || amount === null || amount < 1) return null;
  if (kind === "voucher" && !restricted) return null;
  if (kind === "package" && !isUuid(item)) return null;
  if (kind === "credit" && restricted) return null;
  return {
    ...b,
    kind,
    title,
    amount,
    key,
    validUntil: until,
    restrictedTo: kind === "voucher" ? restricted : null,
    catalogItem: kind === "package" ? (item as string) : null,
    reason,
  };
}

export type ApplyInput = { tenant: string; unit: string; customer: string; instrument: string; receivable: string; amount: number; key: string };
export function readApply(form: FormData): ApplyInput | null {
  const b = base(form);
  const instrument = form.get("instrument");
  const receivable = form.get("receivable");
  const key = form.get("key");
  const amount = parseMoney(form.get("amount"));
  return b && isUuid(instrument) && isUuid(receivable) && isUuid(key) && amount !== null && amount >= 1
    ? { ...b, instrument, receivable, key, amount }
    : null;
}

export type ConsumeInput = { tenant: string; unit: string; customer: string; instrument: string; units: number; key: string };
export function readConsume(form: FormData): ConsumeInput | null {
  const b = base(form);
  const instrument = form.get("instrument");
  const key = form.get("key");
  const raw = form.get("units");
  const units = typeof raw === "string" && /^\d{1,6}$/.test(raw.trim()) ? Number(raw.trim()) : 0;
  return b && isUuid(instrument) && isUuid(key) && units >= 1 ? { ...b, instrument, key, units } : null;
}

/** Estorno de uma baixa pela carteira (`payment`) ou de um uso de pacote (`entry`), sempre com motivo. */
export type UndoInput = { tenant: string; unit: string; customer: string; payment: string | null; entry: string | null; reason: string; key: string };
export function readUndo(form: FormData): UndoInput | null {
  const b = base(form);
  const payment = form.get("payment");
  const entry = form.get("entry");
  const reason = text(form, "reason", 3, 200);
  const key = form.get("key");
  if (!b || !reason || !isUuid(key) || (isUuid(payment) === isUuid(entry))) return null;
  return { ...b, reason, key, payment: isUuid(payment) ? payment : null, entry: isUuid(entry) ? entry : null };
}

export type CancelInput = { tenant: string; unit: string; customer: string; instrument: string; reason: string };
export function readCancel(form: FormData): CancelInput | null {
  const b = base(form);
  const instrument = form.get("instrument");
  const reason = text(form, "reason", 3, 200);
  return b && isUuid(instrument) && reason ? { ...b, instrument, reason } : null;
}

export type HoldInput = { tenant: string; unit: string; day: string | null; booking: string; instrument: string; key: string };
/** Reserva de uma unidade do pacote para um agendamento; a conclusão consome e o cancelamento segue a política. */
export function readHold(form: FormData): HoldInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const booking = form.get("booking");
  const instrument = form.get("instrument");
  const key = form.get("key");
  const day = typeof form.get("day") === "string" && /^\d{4}-\d{2}-\d{2}$/.test(form.get("day") as string) ? (form.get("day") as string) : null;
  return isUuid(tenant) && isUuid(unit) && isUuid(booking) && isUuid(instrument) && isUuid(key) ? { tenant, unit, day, booking, instrument, key } : null;
}

export type ServicesInput = { tenant: string; unit: string; day: string | null; booking: string; items: string[] };
/** Serviços de um agendamento aberto: de 1 a 10, só identificadores válidos e sem repetição. */
export function readServices(form: FormData): ServicesInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const booking = form.get("booking");
  const day = typeof form.get("day") === "string" && /^\d{4}-\d{2}-\d{2}$/.test(form.get("day") as string) ? (form.get("day") as string) : null;
  const items = [...new Set(form.getAll("item").filter((v): v is string => typeof v === "string"))];
  return isUuid(tenant) && isUuid(unit) && isUuid(booking) && items.length >= 1 && items.length <= 10 && items.every(isUuid)
    ? { tenant, unit, day, booking, items }
    : null;
}

export const SALE_KINDS = ["credit", "package"] as const;
export type SellInput = {
  tenant: string;
  unit: string;
  customer: string;
  kind: (typeof SALE_KINDS)[number];
  title: string;
  amount: number;
  total: number;
  due: string;
  catalogItem: string | null;
  validUntil: string | null;
  unitOnly: boolean;
  key: string;
};
/** Venda de crédito ou pacote pela cobrança: crédito vale o que se cobra; pacote tem unidades e preço próprio. */
export function readSell(form: FormData): SellInput | null {
  const b = base(form);
  const kind = SALE_KINDS.find((k) => k === form.get("kind"));
  const title = text(form, "title", 2, 120);
  const key = form.get("key");
  const due = parseDate(form.get("due"));
  const until = form.get("valid_until") ? parseDate(form.get("valid_until")) : null;
  if (form.get("valid_until") && !until) return null;
  const rawUnits = typeof form.get("amount") === "string" ? (form.get("amount") as string).trim() : "";
  const total = parseMoney(form.get("total"));
  const amount = kind === "package" ? (/^\d{1,6}$/.test(rawUnits) ? Number(rawUnits) : null) : total;
  const item = form.get("catalog_item");
  if (!b || !kind || !title || !isUuid(key) || !due || total === null || total < 1 || amount === null || amount < 1) return null;
  if (kind === "package" && !isUuid(item)) return null;
  return { ...b, kind, title, amount, total, due, catalogItem: kind === "package" ? (item as string) : null, validUntil: until, unitOnly: form.get("unit_only") === "on", key };
}

export type RefundInput = { tenant: string; unit: string; customer: string; instrument: string; payment: string; amount: number; cents: number; reason: string; key: string };
/** Devolução em dinheiro: explícita, com motivo, ligada à baixa da compra; nunca automática. */
export function readRefund(form: FormData): RefundInput | null {
  const b = base(form);
  const instrument = form.get("instrument");
  const payment = form.get("payment");
  const key = form.get("key");
  const reason = text(form, "reason", 3, 200);
  const measure = form.get("measure");
  const cents = parseMoney(form.get("cents"));
  const rawUnits = typeof form.get("units") === "string" ? (form.get("units") as string).trim() : "";
  const amount = measure === "units" ? (/^\d{1,6}$/.test(rawUnits) ? Number(rawUnits) : null) : cents;
  return b && isUuid(instrument) && isUuid(payment) && isUuid(key) && reason && cents !== null && cents >= 1 && amount !== null && amount >= 1
    ? { ...b, instrument, payment, key, reason, cents, amount }
    : null;
}

export type UndoRefundInput = { tenant: string; unit: string; customer: string; entry: string; reason: string; key: string };
export function readUndoRefund(form: FormData): UndoRefundInput | null {
  const b = base(form);
  const entry = form.get("entry");
  const key = form.get("key");
  const reason = text(form, "reason", 3, 200);
  return b && isUuid(entry) && isUuid(key) && reason ? { ...b, entry, key, reason } : null;
}

export const ACTIONS = ["consume", "release"] as const;
export const actionLabel = (a: string): Message => pick({ consume: "Consome a unidade", release: "Devolve a unidade ao saldo" }, a, "Consome a unidade");
export type PolicyInput = { tenant: string; unit: string; customer: string; catalogItem: string | null; notice: number; late: string; noShow: string; share: boolean };
/** Política de falta e cancelamento tardio (por empresa ou por serviço) e se o saldo vale entre as unidades da empresa. */
export function readPolicy(form: FormData): PolicyInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const item = form.get("catalog_item");
  const rawNotice = typeof form.get("notice_hours") === "string" ? (form.get("notice_hours") as string).trim() : "";
  const notice = /^\d{1,3}$/.test(rawNotice) ? Number(rawNotice) : -1;
  const late = ACTIONS.find((a) => a === form.get("late"));
  const noShow = ACTIONS.find((a) => a === form.get("no_show"));
  const catalogItem = isUuid(item) ? item : null;
  const share = catalogItem ? true : form.get("share_units") === "on";
  if (!isUuid(tenant) || !isUuid(unit) || notice < 0 || notice > 720 || !late || !noShow) return null;
  return { tenant, unit, customer: "", catalogItem, notice, late, noShow, share };
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  recusado: {
    text: "O banco recusou: saldo insuficiente, instrumento vencido ou já usado, ou a conta não é deste cliente.",
    failed: true,
  },
  desligado: { text: "O financeiro não está ligado para esta empresa.", failed: true },
};
export const walletNotice = (code: unknown) => (typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null);

export function walletNoticeFor(code: string | undefined, message = ""): string {
  if (code === "42501") return /module/.test(message) ? "desligado" : "negado";
  if (code === "23514") return "recusado";
  if (code === "22023" || code === "23502" || code === "23503" || code === "23505") return "invalido";
  return "falha";
}
