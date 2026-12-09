import { PAYLOAD_FIELDS, modeAllowed, type NormalizedEvent } from "./contract";
import { AdapterError } from "./contract";
import { adapterFor, resolveSecret } from "./registry";

export type AccountInfo = { provider: string; channel: string; mode: string; secret_ref: string };

/** Interface mínima do banco: quem implementa é o pacote pg (ou um falso, nos testes). */
export interface PaymentsWebhookDb {
  account(id: string): Promise<AccountInfo | null>;
  ingest(account: string, event: NormalizedEvent): Promise<{ accepted: boolean; duplicate?: boolean; reason?: string }>;
}

export type WebhookOutcome = { status: number; body: Record<string, unknown> };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export const MAX_BODY_BYTES = 16_384;

/**
 * Receber é só conferir, normalizar e guardar: nada é baixado aqui. A resposta não diz por que uma assinatura falhou
 * e é a mesma para conta inexistente, desligada ou de modo não permitido, para não revelar quais contas existem.
 */
export async function handleWebhook(opts: {
  accountId: string;
  rawBody: string;
  headers: Headers;
  db: PaymentsWebhookDb;
  env: Record<string, string | undefined>;
}): Promise<WebhookOutcome> {
  const denied: WebhookOutcome = { status: 401, body: { error: "unauthorized" } };
  if (!UUID.test(opts.accountId)) return denied;
  if (Buffer.byteLength(opts.rawBody, "utf8") > MAX_BODY_BYTES) return { status: 413, body: { error: "too_large" } };
  const account = await opts.db.account(opts.accountId);
  if (!account || !modeAllowed(account.mode)) return denied;
  const adapter = adapterFor(account.provider);
  const secret = resolveSecret(account.secret_ref, opts.env);
  if (!adapter || !secret || !adapter.verify(opts.rawBody, opts.headers, secret)) return denied;
  let event: NormalizedEvent;
  try {
    event = adapter.parse(opts.rawBody);
  } catch (e) {
    if (e instanceof AdapterError) return { status: 400, body: { error: "invalid" } };
    throw e;
  }
  for (const key of Object.keys(event.payload)) if (!(PAYLOAD_FIELDS as readonly string[]).includes(key)) return { status: 400, body: { error: "invalid" } };
  const r = await opts.db.ingest(opts.accountId, event);
  if (!r.accepted) return { status: 422, body: { error: "rejected" } };
  // repetido responde sucesso: o provedor não deve insistir num evento que já temos
  return { status: 200, body: { received: true, duplicate: r.duplicate === true } };
}
