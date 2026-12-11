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
