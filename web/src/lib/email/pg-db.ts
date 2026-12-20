import pg from "pg";
import { asWorker } from "../worker-role";
import type { ClaimedEmail, EmailDb } from "./worker";

/** Conexão curta, por execução: o trabalhador roda a cada 5 minutos, não precisa de pool longo. */
export async function withPgEmailDb<T>(url: string, fn: (db: EmailDb) => Promise<T>): Promise<T> {
  const client = new pg.Client({
    connectionString: url,
    ssl: /localhost|127\.0\.0\.1/.test(url) ? undefined : { rejectUnauthorized: true },
    connectionTimeoutMillis: 5000,
    statement_timeout: 10000,
  });
  await client.connect();
  const worker = asWorker(client);
  try {
    return await fn({
      async claim(limit) {
        const r = await worker.query<ClaimedEmail>("select * from public.worker_claim_emails($1::int, 120)", [limit]);
        return r.rows;
      },
      async finish(id, lease, ok, error) {
        await worker.query("select public.worker_finish_email($1::uuid, $2::uuid, $3::boolean, $4::text)", [id, lease, ok, error]);
      },
    });
  } finally {
    await client.end().catch(() => undefined);
  }
}
