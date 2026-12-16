import { createHmac, timingSafeEqual } from "node:crypto";
import {
  AdapterError, EVENT_TYPES, PAYLOAD_FIELDS,
  type ChargeRequest, type ChargeResult, type DocumentRequest, type EventPayload, type EventType, type NormalizedEvent, type ProviderAdapter,
} from "./contract";

export const SIMULATOR_SIGNATURE_HEADER = "x-simulator-signature";

export function signSimulatorBody(rawBody: string, secret: string): string {
  return "sha256=" + createHmac("sha256", secret).update(rawBody, "utf8").digest("hex");
}

function pick(data: unknown): EventPayload {
  if (typeof data !== "object" || data === null || Array.isArray(data)) throw new AdapterError("invalid payload", false);
  const out: EventPayload = {};
  for (const key of PAYLOAD_FIELDS) {
    const v = (data as Record<string, unknown>)[key];
    if (typeof v === "string" || (typeof v === "number" && Number.isSafeInteger(v))) out[key] = v;
  }
  return out;
}

/** Provedor de mentira, determinístico: serve de referência do contrato e para testar tudo sem credencial nem dinheiro. */
export const simulatorAdapter: ProviderAdapter = {
  id: "simulador",
  verify(rawBody, headers, secret) {
    try {
      const given = Buffer.from(headers.get(SIMULATOR_SIGNATURE_HEADER) ?? "", "utf8");
      const want = Buffer.from(signSimulatorBody(rawBody, secret), "utf8");
      return secret.length > 0 && given.length === want.length && timingSafeEqual(given, want);
    } catch {
      return false;
    }
  },
  parse(rawBody) {
    let body: unknown;
    try {
      body = JSON.parse(rawBody);
    } catch {
      throw new AdapterError("invalid json", false);
    }
    const b = body as { id?: unknown; type?: unknown; occurred_at?: unknown; data?: unknown };
    if (typeof b?.id !== "string" || b.id.length < 1 || b.id.length > 200) throw new AdapterError("invalid event id", false);
    if (typeof b.type !== "string" || !(EVENT_TYPES as readonly string[]).includes(b.type)) throw new AdapterError("unknown event type", false);
    const at = typeof b.occurred_at === "string" ? new Date(b.occurred_at) : null;
    if (!at || Number.isNaN(at.getTime())) throw new AdapterError("invalid time", false);
    return { id: b.id, type: b.type as EventType, occurredAt: at, payload: pick(b.data) } satisfies NormalizedEvent;
  },
  async createCharge(_secret: string, request: ChargeRequest): Promise<ChargeResult> {
    if (request.amountCents <= 0) throw new AdapterError("invalid amount", false);
    // o simulador não tem página de pagamento: o endereço é de um domínio reservado (`.invalid`), que nunca resolve
    return { externalId: "sim_" + request.reference, expiresAt: request.expiresAt,
             checkoutUrl: request.method === "link" ? `https://pagamento.simulado.invalid/${encodeURIComponent(request.reference)}` : undefined };
  },
  async submitDocument(_secret: string, request: DocumentRequest) {
    return { externalId: request.externalId ?? "simdoc_" + request.reference };
  },
};
