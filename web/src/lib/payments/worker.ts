import { AdapterError, modeAllowed, safeCheckoutUrl } from "./contract";
import { adapterFor, resolveSecret } from "./registry";

export type ClaimedCharge = {
  id: string; tenant_id: string; unit_id: string; account_id: string; provider: string; mode: string; secret_ref: string;
  method: "pix" | "boleto" | "card" | "link"; amount_cents: string | number; currency: string; expires_at: string | Date | null; lease_token: string;
};
export type ClaimedDocument = {
  id: string; tenant_id: string; unit_id: string; account_id: string; provider: string; mode: string; secret_ref: string;
  kind: "nfse" | "nfe" | "nfce"; action: "emit" | "cancel"; receivable_id: string; external_id: string | null; cancel_reason: string | null; lease_token: string;
};

/** Interface mínima do banco: quem implementa é o pacote pg (ou um falso, nos testes). */
export interface PaymentsWorkerDb {
  claimCharges(limit: number): Promise<ClaimedCharge[]>;
  chargeCreated(id: string, lease: string, externalId: string, expiresAt: Date | null, checkoutUrl?: string | null): Promise<void>;
  chargeFailed(id: string, lease: string, error: string): Promise<void>;
  process(limit: number): Promise<{ applied: number; stale: number; issue: number; retry: number; dead: number }>;
  scan(days: number): Promise<number>;
  claimDocuments(limit: number): Promise<ClaimedDocument[]>;
  documentSubmitted(id: string, lease: string, externalId: string): Promise<void>;
  documentFailed(id: string, lease: string, error: string): Promise<void>;
}

export type PaymentsBatch = {
  charges: number; created: number; chargeFailures: number; documents: number; submitted: number; documentFailures: number;
  events: { applied: number; stale: number; issue: number; retry: number; dead: number }; unsettled: number;
};

/** Mensagem curta e sem dado do provedor: o que vai para o banco nunca carrega segredo, corpo de resposta nem endereço. */
const reason = (e: unknown) => (e instanceof AdapterError ? e.message : "adapter error").slice(0, 200);

export async function runPaymentsBatch(opts: { db: PaymentsWorkerDb; env: Record<string, string | undefined>; limit: number }): Promise<PaymentsBatch> {
  const limit = Math.max(0, Math.min(Math.trunc(opts.limit) || 0, 20));
  const r: PaymentsBatch = { charges: 0, created: 0, chargeFailures: 0, documents: 0, submitted: 0, documentFailures: 0,
    events: { applied: 0, stale: 0, issue: 0, retry: 0, dead: 0 }, unsettled: 0 };
  if (limit === 0) return r;

  for (const c of await opts.db.claimCharges(limit)) {
    r.charges += 1;
    const adapter = adapterFor(c.provider);
    const secret = resolveSecret(c.secret_ref, opts.env);
    if (!modeAllowed(c.mode) || !adapter?.createCharge || !secret) {
      await opts.db.chargeFailed(c.id, c.lease_token, "provider unavailable");
      r.chargeFailures += 1;
      continue;
    }
    try {
      const out = await adapter.createCharge(secret, {
        method: c.method, amountCents: Number(c.amount_cents), currency: c.currency, reference: c.id,
        expiresAt: c.expires_at ? new Date(c.expires_at) : null,
      });
      // o endereço de pagamento é validado aqui e de novo no banco; um endereço recusado não derruba a cobrança já criada no provedor
      await opts.db.chargeCreated(c.id, c.lease_token, out.externalId, out.expiresAt, safeCheckoutUrl(out.checkoutUrl));
      r.created += 1;
    } catch (e) {
      await opts.db.chargeFailed(c.id, c.lease_token, reason(e));
      r.chargeFailures += 1;
    }
  }

  for (const d of await opts.db.claimDocuments(limit)) {
    r.documents += 1;
    const adapter = adapterFor(d.provider);
    const secret = resolveSecret(d.secret_ref, opts.env);
    if (!modeAllowed(d.mode) || !adapter?.submitDocument || !secret) {
      await opts.db.documentFailed(d.id, d.lease_token, "provider unavailable");
      r.documentFailures += 1;
      continue;
    }
    try {
      const out = await adapter.submitDocument(secret, { kind: d.kind, action: d.action, reference: d.id, externalId: d.external_id, cancelReason: d.cancel_reason });
      await opts.db.documentSubmitted(d.id, d.lease_token, out.externalId);
      r.submitted += 1;
    } catch (e) {
      await opts.db.documentFailed(d.id, d.lease_token, reason(e));
      r.documentFailures += 1;
    }
  }

  r.events = await opts.db.process(50);
  r.unsettled = await opts.db.scan(5);
  return r;
}
