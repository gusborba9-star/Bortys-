import type { EmailProvider } from "./provider";
import { renderEmail } from "./templates";

export type ClaimedEmail = {
  id: string;
  tenant_id: string;
  tenant_name: string | null;
  kind: string;
  stage: string;
  to_scope: string;
  to_email: string | null;
  lease_token: string;
};

/** Interface mínima do banco: quem implementa é o pacote pg (ou um falso, nos testes). */
export interface EmailDb {
  claim(limit: number): Promise<ClaimedEmail[]>;
  finish(id: string, lease: string, ok: boolean, error: string | null): Promise<void>;
}

export type BatchResult = { claimed: number; sent: number; failed: number };

export async function runEmailBatch(opts: {
  db: EmailDb;
  provider: EmailProvider;
  limit: number;
  appUrl?: string;
}): Promise<BatchResult> {
  const limit = Math.max(0, Math.min(Math.trunc(opts.limit) || 0, 20));
  const result: BatchResult = { claimed: 0, sent: 0, failed: 0 };
  if (limit === 0) return result;
  const items = await opts.db.claim(limit);
  result.claimed = items.length;
  for (const item of items) {
    let ok = false;
    let error: string | null = "internal error";
    try {
      const rendered = renderEmail(
        { kind: item.kind, stage: item.stage, tenantName: item.tenant_name ?? "" },
        { appUrl: opts.appUrl },
      );
      if (!rendered) error = "unknown template";
      else if (!item.to_email) error = "no recipient address";
      else {
        const r = await opts.provider.send({ to: item.to_email, ...rendered });
        if (r.ok) {
          ok = true;
          error = null;
        } else error = r.retry ? r.error : `permanent: ${r.error}`;
      }
    } catch {
      error = "internal error";
    }
    try {
      await opts.db.finish(item.id, item.lease_token, ok, ok ? null : (error ?? "error").slice(0, 200));
    } catch {
      // o aviso fica reservado e volta sozinho quando a concessão vencer
    }
    if (ok) result.sent++;
    else result.failed++;
  }
  return result;
}
