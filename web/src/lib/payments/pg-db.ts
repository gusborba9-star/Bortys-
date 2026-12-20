import pg from "pg";
import type { NormalizedEvent } from "./contract";
import type { AccountInfo, PaymentsWebhookDb } from "./webhook";
import { asWorker, type WorkerClient } from "../worker-role";
import type { ClaimedCharge, ClaimedDocument, PaymentsWorkerDb } from "./worker";

/** Conexão curta, por chamada: o papel do trabalhador só executa as funções worker_*. */
async function withClient<T>(url: string, fn: (c: WorkerClient) => Promise<T>): Promise<T> {
  const client = new pg.Client({
    connectionString: url,
    ssl: /localhost|127\.0\.0\.1|[?&]host=\//.test(url) ? undefined : { rejectUnauthorized: true },
    connectionTimeoutMillis: 5000,
    statement_timeout: 15000,
  });
  await client.connect();
  try {
    return await fn(asWorker(client));
  } finally {
    await client.end().catch(() => undefined);
  }
}

export function withPgWebhookDb<T>(url: string, fn: (db: PaymentsWebhookDb) => Promise<T>): Promise<T> {
  return withClient(url, (c) =>
    fn({
      async account(id): Promise<AccountInfo | null> {
        const r = await c.query<AccountInfo>("select * from public.worker_payments_account($1::uuid)", [id]);
        return r.rows[0] ?? null;
      },
      async ingest(account, event: NormalizedEvent) {
        // a assinatura já foi conferida pelo adaptador: o banco recebe só o resultado
        const r = await c.query<{ r: { accepted: boolean; duplicate?: boolean; reason?: string } }>(
          "select public.worker_payments_ingest($1::uuid, $2::text, $3::text, $4::timestamptz, $5::jsonb, true) as r",
          [account, event.id, event.type, event.occurredAt.toISOString(), JSON.stringify(event.payload)],
        );
        return r.rows[0]!.r;
      },
    }),
  );
}

export function withPgPaymentsDb<T>(url: string, fn: (db: PaymentsWorkerDb) => Promise<T>): Promise<T> {
  return withClient(url, (c) =>
    fn({
      async claimCharges(limit) {
        return (await c.query<ClaimedCharge>("select * from public.worker_payments_claim($1::int, 120)", [limit])).rows;
      },
      async chargeCreated(id, lease, externalId, expiresAt, checkoutUrl) {
        // o endereço vai antes: `created` encerra a concessão
        if (checkoutUrl) await c.query("select public.worker_payments_checkout($1::uuid, $2::uuid, $3::text)", [id, lease, checkoutUrl]);
        await c.query("select public.worker_payments_created($1::uuid, $2::uuid, $3::text, $4::timestamptz)", [id, lease, externalId, expiresAt]);
      },
      async chargeFailed(id, lease, error) {
        await c.query("select public.worker_payments_failed($1::uuid, $2::uuid, $3::text)", [id, lease, error]);
      },
      async process(limit) {
        return (await c.query<{ r: Awaited<ReturnType<PaymentsWorkerDb["process"]>> }>("select public.worker_payments_process($1::int, 120) as r", [limit])).rows[0]!.r;
      },
      async scan(days) {
        return Number((await c.query<{ n: number }>("select public.worker_payments_scan($1::int) as n", [days])).rows[0]!.n);
      },
      async claimDocuments(limit) {
        return (await c.query<ClaimedDocument>("select * from public.worker_fiscal_claim($1::int, 120)", [limit])).rows;
      },
      async documentSubmitted(id, lease, externalId) {
        await c.query("select public.worker_fiscal_submitted($1::uuid, $2::uuid, $3::text)", [id, lease, externalId]);
      },
      async documentFailed(id, lease, error) {
        await c.query("select public.worker_fiscal_failed($1::uuid, $2::uuid, $3::text)", [id, lease, error]);
      },
    }),
  );
}

/** Repasse de mentira de uma cobrança, só pelo simulador. */
export function withPgSettlement(url: string, account: string, external: string, item: { attempt: string; amount_cents: number; fee_cents: number }): Promise<void> {
  return withClient(url, async (c) => {
    await c.query("select public.worker_payments_settlement($1::uuid, $2::text, current_date, $3::bigint, $4::bigint, $5::jsonb)", [
      account,
      external,
      item.amount_cents,
      item.fee_cents,
      JSON.stringify([item]),
    ]);
  });
}
