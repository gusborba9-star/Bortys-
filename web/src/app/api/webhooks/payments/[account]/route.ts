import { readPaymentsEnv } from "@/lib/env";
import { withPgWebhookDb } from "@/lib/payments/pg-db";
import { handleWebhook } from "@/lib/payments/webhook";
import { logLine } from "@/lib/log";

export const dynamic = "force-dynamic";
export const maxDuration = 15;

/** Recebe o aviso do provedor (cobrança ou nota fiscal). Só confere, normaliza e guarda; o processamento é do trabalhador. */
export async function POST(request: Request, ctx: { params: Promise<{ account: string }> }): Promise<Response> {
  const env = readPaymentsEnv(process.env);
  if (!env.workerDatabaseUrl) return Response.json({ error: "unavailable" }, { status: 503, headers: { "Cache-Control": "no-store" } });
  const { account } = await ctx.params;
  try {
    const raw = await request.text();
    const out = await withPgWebhookDb(env.workerDatabaseUrl, (db) =>
      handleWebhook({ accountId: account, rawBody: raw, headers: request.headers, db, env: process.env }),
    );
    return Response.json(out.body, { status: out.status, headers: { "Cache-Control": "no-store" } });
  } catch {
    // sem a mensagem do erro: pode trazer endereço do banco
    console.error(logLine("worker_error", { operation: "payments_webhook", route: "/api/webhooks/payments", method: request.method }));
    // erro nosso devolve 500: o provedor reenvia, e a chave de repetição impede efeito duplo
    return Response.json({ error: "failed" }, { status: 500, headers: { "Cache-Control": "no-store" } });
  }
}
