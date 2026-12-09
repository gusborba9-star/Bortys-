import { secretMatches } from "@/lib/email/secret";
import { readPaymentsEnv } from "@/lib/env";
import { withPgPaymentsDb } from "@/lib/payments/pg-db";
import { runPaymentsBatch } from "@/lib/payments/worker";
import { logLine } from "@/lib/log";

export const dynamic = "force-dynamic";
export const maxDuration = 30;

const json = (body: Record<string, unknown>, status: number) =>
  Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

async function handle(request: Request): Promise<Response> {
  const env = readPaymentsEnv(process.env);
  if (!env.cronSecret) return json({ error: "unavailable" }, 503);
  if (!secretMatches(request.headers.get("authorization"), env.cronSecret)) return json({ error: "unauthorized" }, 401);
  if (!env.enabled) return json({ disabled: true }, 200);
  if (!env.workerDatabaseUrl) return json({ error: "unavailable" }, 503);
  try {
    const r = await withPgPaymentsDb(env.workerDatabaseUrl, (db) => runPaymentsBatch({ db, env: process.env, limit: 20 }));
    return json({ ...r }, 200);
  } catch {
    console.error(logLine("worker_error", { operation: "payments_batch", route: "/api/worker/payments", method: request.method }));
    return json({ error: "failed" }, 500);
  }
}

export const GET = handle;
export const POST = handle;
