/** Regras de leitura dos formulários de estoque e financeiro. O banco decide o que pode. */
import type { Message } from "./i18n/translate";
import { isUuid } from "./invitations";
import { parseMoney } from "./operations";

const pick = (table: Record<string, Message>, key: string, fallback: Message): Message =>
  Object.hasOwn(table, key) ? table[key]! : fallback;

/** Tipos de movimento oferecidos; o sinal sai do tipo, nunca do que a pessoa digita. */
export const MOVE_KINDS = ["receipt", "return", "consumption", "sale", "adjust_up", "adjust_down"] as const;
export type MoveKind = (typeof MOVE_KINDS)[number];

export const moveKindLabel = (kind: string): Message =>
  pick(
    {
      receipt: "Entrada (recebimento)",
      return: "Devolução ao estoque",
      consumption: "Saída por consumo",
      sale: "Saída por venda",
      adjust_up: "Ajuste para mais",
      adjust_down: "Ajuste para menos",
    },
    kind,
    "Outro movimento",
  );

export const reasonLabel = (reason: string): Message =>
  pick(
    {
      receipt: "Entrada (recebimento)",
      return: "Devolução ao estoque",
      consumption: "Saída por consumo",
      sale: "Saída por venda",
      adjustment: "Ajuste",
    },
    reason,
    "Outro movimento",
  );

export const sourceLabel = (source: string): Message =>
  pick(
    {
      manual: "Lançamento manual",
      work_order: "Recebimento de ordem de serviço",
      reversal: "Estorno",
      chargeback: "Contestação",
      dispute_won: "Contestação ganha",
      receivable_payment: "Baixa de conta a receber",
      receivable_reversal: "Estorno de baixa",
    },
    source,
    "Outra origem",
  );

/** Quantidade com até três casas e maior que zero, no limite da coluna numeric(14,3). */
export function parseAmount(value: unknown): number | null {
  if (typeof value !== "string") return null;
  const m = /^(\d{1,10})(?:[.,](\d{1,3}))?$/.exec(value.trim());
  if (!m) return null;
  const n = Number(`${m[1]}.${m[2] ?? "0"}`);
  return n > 0 ? n : null;
}

export type StockItemInput = { tenant: string; unit: string; item: string };
export function readStockItem(form: FormData): StockItemInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const item = form.get("item");
  return isUuid(tenant) && isUuid(unit) && isUuid(item) ? { tenant, unit, item } : null;
}

export type MoveInput = { tenant: string; unit: string; stock: string; reason: string; delta: number; key: string };
export function readMove(form: FormData): MoveInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const stock = form.get("stock");
  const key = form.get("key");
  const kind = MOVE_KINDS.find((k) => k === form.get("kind"));
  const quantity = parseAmount(form.get("quantity"));
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(stock) || !isUuid(key) || !kind || quantity === null) return null;
  const negative = kind === "consumption" || kind === "sale" || kind === "adjust_down";
  return { tenant, unit, stock, key, reason: kind.startsWith("adjust") ? "adjustment" : kind, delta: negative ? -quantity : quantity };
}

export type EntryInput = { tenant: string; unit: string; direction: "in" | "out"; cents: number; key: string };
export function readEntry(form: FormData): EntryInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const key = form.get("key");
  const direction = form.get("direction") === "in" ? "in" : form.get("direction") === "out" ? "out" : null;
  const cents = parseMoney(form.get("amount"));
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(key) || !direction || cents === null || cents < 1) return null;
  return { tenant, unit, direction, cents, key };
}

export type ReversalInput = { tenant: string; unit: string; entry: string };
export function readReversal(form: FormData): ReversalInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const entry = form.get("entry");
  return isUuid(tenant) && isUuid(unit) && isUuid(entry) ? { tenant, unit, entry } : null;
}

export type ReceiptInput = { tenant: string; unit: string; order: string };
export function readReceipt(form: FormData): ReceiptInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const order = form.get("order");
  return isUuid(tenant) && isUuid(unit) && isUuid(order) ? { tenant, unit, order } : null;
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  repetido: { text: "Este lançamento já foi registrado. Nada foi duplicado.", failed: true },
  saldo: { text: "Saldo insuficiente: a saída é maior que o que há no estoque.", failed: true },
  semvalor: { text: "Esta ordem não tem orçamento aprovado: lance o valor recebido manualmente.", failed: true },
  naoconcluida: { text: "Só se registra o recebimento de uma ordem concluída.", failed: true },
};
export const stockNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

export function stockNoticeFor(code: string | undefined, message = ""): string {
  if (code === "42501") return "negado";
  if (code === "23505") return "repetido";
  if (code === "23514") return /balance|on_hand|stock_items_on_hand/.test(message) ? "saldo" : "invalido";
  if (code === "22023" || code === "23502" || code === "23503") return "invalido";
  return "falha";
}
