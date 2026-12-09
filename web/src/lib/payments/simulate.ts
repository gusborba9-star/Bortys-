import "server-only";

import { randomUUID } from "node:crypto";
import { readPaymentsEnv } from "@/lib/env";
import { withPgSettlement, withPgPaymentsDb, withPgWebhookDb } from "./pg-db";
import { signSimulatorBody, SIMULATOR_SIGNATURE_HEADER } from "./simulator";
import { handleWebhook } from "./webhook";
import { runPaymentsBatch } from "./worker";

/**
 * O simulador usa o mesmo caminho do aviso real (assinatura, normalização, caixa de eventos, aplicação): só a origem do
 * evento muda. Fica desligado fora de teste: exige a variável PAYMENTS_SIMULATOR_UI=on, o segredo de teste e a conexão do
 * trabalhador. Quem pode usar é decidido pelo banco (`payments_simulator_gate`), antes de chegar aqui.
 */
export function simulatorAvailable(env: Record<string, string | undefined> = process.env): boolean {
  const p = readPaymentsEnv(env);
  return env.PAYMENTS_SIMULATOR_UI?.trim() === "on" && Boolean(p.workerDatabaseUrl) && Boolean(env.PAYMENTS_SIMULATOR_SECRET?.trim());
}

export type SimEvent = { type: string; data: Record<string, string | number> };

export async function deliverSimulatedEvent(accountId: string, event: SimEvent): Promise<boolean> {
  const env = readPaymentsEnv(process.env);
  if (!simulatorAvailable() || !env.workerDatabaseUrl) return false;
  const raw = JSON.stringify({ id: `sim-${randomUUID()}`, type: event.type, occurred_at: new Date().toISOString(), data: event.data });
  const headers = new Headers({ [SIMULATOR_SIGNATURE_HEADER]: signSimulatorBody(raw, process.env.PAYMENTS_SIMULATOR_SECRET!.trim()) });
  const out = await withPgWebhookDb(env.workerDatabaseUrl, (db) => handleWebhook({ accountId, rawBody: raw, headers, db, env: process.env }));
  if (out.status !== 200) return false;
  await processNow();
  return true;
}

/** Roda um lote do trabalhador agora (em produção quem faz isso é o agendamento). */
export async function processNow(): Promise<boolean> {
  const env = readPaymentsEnv(process.env);
  if (!simulatorAvailable() || !env.workerDatabaseUrl) return false;
  await withPgPaymentsDb(env.workerDatabaseUrl, (db) => runPaymentsBatch({ db, env: process.env, limit: 20 }));
  return true;
}

export async function deliverSimulatedSettlement(
  accountId: string,
  item: { attempt: string; amount_cents: number; fee_cents: number },
): Promise<boolean> {
  const env = readPaymentsEnv(process.env);
  if (!simulatorAvailable() || !env.workerDatabaseUrl) return false;
  await withPgSettlement(env.workerDatabaseUrl, accountId, `sim-rep-${randomUUID()}`, item);
  return true;
}
