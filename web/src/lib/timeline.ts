import type { Message } from "@/lib/i18n/translate";

export type TimelineEntry = {
  at: string;
  kind: string;
  ref_id: string;
  detail: string | null;
  status: string | null;
  amount_cents: number | null;
  unit_id: string | null;
};

export const PAGE = 50;

export const KIND_LABEL: Record<string, Message> = {
  customer: "Cadastro do cliente",
  responsible: "Responsável incluído",
  consent: "Consentimento",
  request: "Pedido",
  quote: "Orçamento",
  booking: "Agendamento",
  work_order: "Ordem de serviço",
  conversation: "Conversa",
};

const STATUS_LABEL: Record<string, Message> = {
  active: "ativo",
  inactive: "inativo",
  granted: "autorizou",
  denied: "não autorizou",
  new: "novo",
  draft: "rascunho",
  approved: "aprovado",
  confirmed: "confirmado",
  open: "aberto",
  closed: "encerrado",
  done: "concluído",
  cancelled: "cancelado",
  pending: "pendente",
};

export const kindLabel = (kind: string): Message | null => (Object.hasOwn(KIND_LABEL, kind) ? KIND_LABEL[kind]! : null);
export const statusLabel = (status: string): Message | null =>
  Object.hasOwn(STATUS_LABEL, status) ? STATUS_LABEL[status]! : null;

/** O cursor da página é só uma data; qualquer outra coisa volta à primeira página. */
export function readBefore(value: unknown): string | null {
  const raw = Array.isArray(value) ? value[0] : value;
  if (typeof raw !== "string" || raw.length > 40) return null;
  const time = Date.parse(raw);
  return Number.isNaN(time) ? null : new Date(time).toISOString();
}

export const money = (locale: string, cents: number, currency: string | null) => {
  const code = currency && /^[A-Z]{3}$/.test(currency) ? currency : "BRL";
  return new Intl.NumberFormat(locale, { style: "currency", currency: code }).format(cents / 100);
};
