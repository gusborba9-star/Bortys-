import { secretMatches } from "@/lib/email/secret";
import { readEmailEnv } from "@/lib/env";
import { resendProvider } from "@/lib/email/provider";
import { withPgEmailDb } from "@/lib/email/pg-db";
import { runEmailBatch } from "@/lib/email/worker";
import { logLine } from "@/lib/log";

export const dynamic = "force-dynamic";
export const maxDuration = 30;

const MAX_BATCH = 20;

const json = (body: Record<string, unknown>, status: number) =>
  Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

async function handle(request: Request): Promise<Response> {
  const env = readEmailEnv(process.env);
  if (!env.cronSecret) return json({ error: "unavailable" }, 503);
  if (!secretMatches(request.headers.get("authorization"), env.cronSecret)) return json({ error: "unauthorized" }, 401);
  if (!env.enabled) return json({ sent: 0, disabled: true }, 200);
  if (!env.resendApiKey || !env.from || !env.workerDatabaseUrl) return json({ error: "unavailable" }, 503);
  try {
    const provider = resendProvider({ apiKey: env.resendApiKey, from: env.from });
    const r = await withPgEmailDb(env.workerDatabaseUrl, (db) =>
      runEmailBatch({ db, provider, limit: MAX_BATCH, appUrl: env.appUrl }),
    );
    return json({ sent: r.sent, failed: r.failed, claimed: r.claimed }, 200);
  } catch {
    // sem mensagem do erro: pode trazer endereço do banco ou e-mail
    console.error(logLine("worker_error", { operation: "email_batch", route: "/api/worker/email", method: request.method }));
    return json({ error: "failed" }, 500);
  }
}

export const GET = handle;
export const POST = handle;
