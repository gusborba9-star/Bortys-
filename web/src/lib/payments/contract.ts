/**
 * Contrato dos adaptadores de provedor (cobrança e nota fiscal). O núcleo do Bortys só conhece este contrato:
 * nenhum provedor é citado fora do próprio adaptador. Cobrança aprovada não é repasse liquidado, e nota fiscal
 * não é pagamento: são três vocabulários separados, que chegam ao banco como eventos normalizados.
 */

export const PAYMENT_EVENT_TYPES = [
  "payment.pending", "payment.confirmed", "payment.failed", "payment.expired", "payment.cancelled",
  "refund.created", "dispute.opened", "dispute.won", "dispute.lost",
] as const;
export const FISCAL_EVENT_TYPES = [
  "fiscal.processing", "fiscal.authorized", "fiscal.rejected", "fiscal.contingency",
  "fiscal.cancelled", "fiscal.cancel_rejected", "fiscal.substituted",
] as const;
export const EVENT_TYPES = [...PAYMENT_EVENT_TYPES, ...FISCAL_EVENT_TYPES] as const;
export type EventType = (typeof EVENT_TYPES)[number];

/** Só estes campos chegam ao banco; dados pessoais do pagador nunca atravessam (o banco também recusa). */
export const PAYLOAD_FIELDS = [
  "attempt", "refund", "dispute", "document", "amount_cents", "fee_cents", "received_on",
  "number", "series", "access_key", "code", "message", "replaced_by",
] as const;
export type PayloadField = (typeof PAYLOAD_FIELDS)[number];
export type EventPayload = Partial<Record<PayloadField, string | number>>;

export type NormalizedEvent = {
  /** Identificador do evento no provedor: com a conta, é a chave de repetição. */
  id: string;
  type: EventType;
  occurredAt: Date;
  payload: EventPayload;
};

/** `reference` é estável por tentativa: adaptador real DEVE usá-la como chave de idempotência do provedor, para que repetir a chamada (queda entre criar e registrar) não gere segunda cobrança. */
export type ChargeRequest = { method: "pix" | "boleto" | "card" | "link"; amountCents: number; currency: string; reference: string; expiresAt: Date | null };
/** `checkoutUrl`: onde o provedor recebe o pagamento (só https). Voltar de lá NUNCA prova pagamento: só o evento assinado prova. */
export type ChargeResult = { externalId: string; expiresAt: Date | null; checkoutUrl?: string };

/** Só endereço https, sem espaço nem controle e de tamanho limitado, chega ao banco e à página do cliente. */
export function safeCheckoutUrl(value: unknown): string | null {
  if (typeof value !== "string" || value.length > 500 || !/^https:\/\/[^\s\u0000-\u001f\u007f]+$/.test(value)) return null;
  try {
    const u = new URL(value);
    return u.protocol === "https:" && u.hostname.length > 0 ? value : null;
  } catch {
    return null;
  }
}
export type DocumentRequest = { kind: "nfse" | "nfe" | "nfce"; action: "emit" | "cancel"; reference: string; externalId: string | null; cancelReason: string | null };

export class AdapterError extends Error {
  constructor(message: string, readonly retryable: boolean) {
    super(message);
  }
}

export interface ProviderAdapter {
  readonly id: string;
  /** Confere a assinatura sobre o corpo cru. Nunca lança: qualquer dúvida é falso. */
  verify(rawBody: string, headers: Headers, secret: string): boolean;
  /** Traduz o corpo do provedor para o evento normalizado; recusa o que não reconhece. */
  parse(rawBody: string): NormalizedEvent;
  createCharge?(secret: string, request: ChargeRequest): Promise<ChargeResult>;
  submitDocument?(secret: string, request: DocumentRequest): Promise<{ externalId: string }>;
}

export type AccountMode = "simulator" | "sandbox" | "live";

/** O modo "live" é recusado de forma estrutural: nenhum caminho do código fala com dinheiro ou nota reais. */
export function modeAllowed(mode: string): mode is "simulator" | "sandbox" {
  return mode === "simulator" || mode === "sandbox";
}
