/** Regras de leitura e rótulos da tela de cobrança. O banco decide o que pode; aqui só se rejeita o que nem chega a ele. */
import type { Message } from "./i18n/translate";
import { isUuid } from "./invitations";
import { parseMoney } from "./operations";

const pick = (table: Record<string, Message>, key: string, fallback: Message): Message =>
  Object.hasOwn(table, key) ? table[key]! : fallback;

export const ATTEMPT_METHODS = ["pix", "boleto", "card", "link"] as const;
export const FISCAL_KINDS = ["nfse", "nfe", "nfce"] as const;
export const SIM_PAYMENT_EVENTS = ["confirm", "confirm_fee", "fail", "expire", "refund_partial", "refund_total", "dispute_open", "dispute_won", "dispute_lost"] as const;
export const SIM_FISCAL_EVENTS = ["authorize", "reject", "cancel_ok"] as const;
export const SIM_SETTLEMENTS = ["ok", "fee_differs"] as const;

export const attemptMethodLabel = (m: string): Message =>
  pick({ pix: "Pix", boleto: "Boleto", card: "Cartão", link: "Link de pagamento" }, m, "Pix");
export const attemptStatusLabel = (s: string): Message =>
  pick(
    {
      created: "Aguardando o provedor",
      pending: "Aguardando o pagamento",
      confirmed: "Pagamento confirmado",
      settled: "Repasse conciliado",
      failed: "Falhou",
      expired: "Expirou",
      cancelled: "Cancelada",
    },
    s,
    "Aguardando o provedor",
  );
export const fiscalKindLabel = (k: string): Message => pick({ nfse: "NFS-e", nfe: "NF-e", nfce: "NFC-e" }, k, "NFS-e");
export const fiscalStatusLabel = (s: string): Message =>
  pick(
    {
      queued: "Na fila",
      processing: "Em processamento",
      authorized: "Autorizada",
      rejected: "Rejeitada",
      contingency: "Em contingência",
      cancel_requested: "Cancelamento solicitado",
      cancelled: "Cancelada",
      substituted: "Substituída",
    },
    s,
    "Na fila",
  );
export const issueKindLabel = (k: string): Message =>
  pick(
    {
      amount_mismatch: "Valor ou taxa diferente do pedido",
      payment_not_applicable: "Pagamento sem parcela para receber",
      refund_exceeds_payment: "Reembolso maior que o pago",
      settlement_unmatched: "Repasse sem cobrança correspondente",
      settlement_amount: "Valor do repasse diferente",
      settlement_fee: "Taxa do repasse diferente",
      settlement_missing: "Pago e sem repasse no prazo",
      event_dead: "Evento do provedor não processado",
    },
    k,
    "Pendência de conciliação",
  );
export const simPaymentLabel = (e: string): Message =>
  pick(
    {
      confirm: "Pagamento confirmado",
      confirm_fee: "Pagamento confirmado (com taxa)",
      fail: "Pagamento recusado",
      expire: "Cobrança expirada",
      refund_partial: "Reembolso parcial",
      refund_total: "Reembolso total",
      dispute_open: "Contestação aberta",
      dispute_won: "Contestação ganha",
      dispute_lost: "Contestação perdida",
    },
    e,
    "Pagamento confirmado",
  );
export const simFiscalLabel = (e: string): Message =>
  pick({ authorize: "Nota autorizada", reject: "Nota rejeitada", cancel_ok: "Cancelamento aceito" }, e, "Nota autorizada");
export const simSettlementLabel = (e: string): Message =>
  pick({ ok: "Repasse correto", fee_differs: "Repasse com taxa diferente" }, e, "Repasse correto");

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  invalido: { text: "Confira os dados informados.", failed: true },
  negado: { text: "Você não tem permissão para isso.", failed: true },
  recusado: { text: "O banco recusou a operação.", failed: true },
  falha: { text: "Não foi possível concluir. Tente de novo.", failed: true },
  desligado: { text: "O financeiro não está ligado para esta empresa.", failed: true },
  simulado: { text: "Evento simulado aplicado.", failed: false },
  "sem-simulador": { text: "O simulador não está disponível neste ambiente.", failed: true },
};
export const paymentsNotice = (code: unknown) => (typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null);

export function paymentsNoticeFor(code: string | undefined, message = ""): string {
  if (code === "42501") return /module/.test(message) ? "desligado" : "negado";
  if (code === "23514") return "recusado";
  if (code === "22023" || code === "23502" || code === "23503" || code === "23505") return "invalido";
  return "falha";
}

const base = (form: FormData) => {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  return isUuid(tenant) && isUuid(unit) ? { tenant, unit } : null;
};
const text = (form: FormData, name: string, max: number) => {
  const v = form.get(name);
  const t = typeof v === "string" ? v.trim() : "";
  return t.length >= 1 && t.length <= max ? t : null;
};
const KEY = /^[A-Za-z0-9_-]{22,64}$/;
const oneOf = <T extends string>(list: readonly T[], v: unknown) => list.find((x) => x === v);

export type AccountInput = { tenant: string; unit: string; channel: "payments" | "fiscal" };
export function readAccount(form: FormData): AccountInput | null {
  const b = base(form);
  const channel = oneOf(["payments", "fiscal"] as const, form.get("channel"));
  return b && channel ? { ...b, channel } : null;
}
export function readAccountId(form: FormData) {
  const b = base(form);
  const account = form.get("account");
  return b && isUuid(account) ? { ...b, account } : null;
}
export function readAttempt(form: FormData) {
  const b = base(form);
  const receivable = form.get("receivable");
  const account = form.get("account");
  const method = oneOf(ATTEMPT_METHODS, form.get("method"));
  const key = form.get("key");
  if (!b || !isUuid(receivable) || !isUuid(account) || !method || typeof key !== "string" || !KEY.test(key)) return null;
  return { ...b, receivable, account, method, key };
}
export function readAttemptId(form: FormData) {
  const b = base(form);
  const attempt = form.get("attempt");
  return b && isUuid(attempt) ? { ...b, attempt } : null;
}
export function readFiscalRequest(form: FormData) {
  const b = base(form);
  const receivable = form.get("receivable");
  const account = form.get("account");
  const kind = oneOf(FISCAL_KINDS, form.get("kind"));
  const key = form.get("key");
  if (!b || !isUuid(receivable) || !isUuid(account) || !kind || typeof key !== "string" || !KEY.test(key)) return null;
  return { ...b, receivable, account, kind, key };
}
export function readFiscalCancel(form: FormData) {
  const b = base(form);
  const document = form.get("document");
  const reason = text(form, "reason", 255);
  return b && isUuid(document) && reason && reason.length >= 15 ? { ...b, document, reason } : null;
}
export function readIssueResolution(form: FormData) {
  const b = base(form);
  const issue = form.get("issue");
  const resolution = text(form, "resolution", 500);
  return b && isUuid(issue) && resolution ? { ...b, issue, resolution } : null;
}

export type SimPaymentInput = { tenant: string; unit: string; account: string; attempt: string; event: (typeof SIM_PAYMENT_EVENTS)[number]; cents: number | null };
export function readSimPayment(form: FormData): SimPaymentInput | null {
  const b = base(form);
  const account = form.get("account");
  const attempt = form.get("attempt");
  const event = oneOf(SIM_PAYMENT_EVENTS, form.get("event"));
  if (!b || !isUuid(account) || !isUuid(attempt) || !event) return null;
  const raw = typeof form.get("amount") === "string" ? (form.get("amount") as string).trim() : "";
  const cents = raw === "" ? null : parseMoney(raw);
  if (raw !== "" && (cents === null || cents <= 0)) return null;
  return { ...b, account, attempt, event, cents };
}
export function readSimFiscal(form: FormData) {
  const b = base(form);
  const account = form.get("account");
  const document = form.get("document");
  const event = oneOf(SIM_FISCAL_EVENTS, form.get("event"));
  return b && isUuid(account) && isUuid(document) && event ? { ...b, account, document, event } : null;
}
export function readSimSettlement(form: FormData) {
  const b = base(form);
  const account = form.get("account");
  const attempt = form.get("attempt");
  const event = oneOf(SIM_SETTLEMENTS, form.get("event"));
  return b && isUuid(account) && isUuid(attempt) && event ? { ...b, account, attempt, event } : null;
}
