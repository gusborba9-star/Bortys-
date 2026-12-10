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
  starts_at: string | Date | null;
  recipients: string[] | null;
  tenant_timezone: string | null;
};

/** Interface mínima do banco: quem implementa é o pacote pg (ou um falso, nos testes). */
export interface EmailDb {
  claim(limit: number): Promise<ClaimedEmail[]>;
  finish(id: string, lease: string, ok: boolean, error: string | null): Promise<void>;
}

/** Endereços do aviso: os do banco (proprietários ou único), sem repetir e sem texto que não pareça endereço. */
export function recipientsOf(item: Pick<ClaimedEmail, "recipients" | "to_email">): string[] {
  const list = item.recipients ?? (item.to_email ? [item.to_email] : []);
  const ok = list.filter((a) => typeof a === "string" && a.length <= 254 && /^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$/.test(a));
  return [...new Set(ok.map((a) => a.toLowerCase()))].slice(0, 10);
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
        { kind: item.kind, stage: item.stage, tenantName: item.tenant_name ?? "", startsAt: item.starts_at, timezone: item.tenant_timezone },
        { appUrl: opts.appUrl },
      );
      if (!rendered) error = "unknown template";
      else if (recipientsOf(item).length === 0) error = "no recipient address";
      else {
        const [first, ...rest] = recipientsOf(item);
        const r = await opts.provider.send({ to: first!, bcc: rest, ...rendered, idempotencyKey: `bortys-email-${item.id}` });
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
