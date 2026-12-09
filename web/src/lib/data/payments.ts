import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type ProviderAccount = { id: string; provider: string; channel: "payments" | "fiscal"; mode: string; status: string };
export type AttemptRow = {
  id: string;
  receivable_id: string;
  method: string;
  amount_cents: number | string;
  currency: string;
  status: string;
  fee_cents: number | string;
  refunded_cents: number | string;
  net_cents: number | string;
  expires_at: string | null;
  confirmed_at: string | null;
  settled_at: string | null;
  created_at: string;
  disputes: { external: string; status: string; amount_cents: number | string }[];
};
export type ReconciliationView = {
  confirmed_unsettled_cents: number | string;
  settled_net_cents: number | string;
  dead_events: number | string;
  open_issues: { id: string; kind: string; attempt: string | null; settlement: string | null; detail: string; created_at: string }[];
};
export type FiscalRow = {
  id: string;
  receivable_id: string;
  kind: string;
  status: string;
  number: string | null;
  series: string | null;
  access_key: string | null;
  reject_code: string | null;
  reject_message: string | null;
  authorized_at: string | null;
  created_at: string;
  history: { kind: string; to: string; at: string }[];
};

type Reply = { data: unknown; error: { code: string; message: string } | null };

/** Leituras do ciclo de cobrança. `null` para quem não lê o financeiro ou não o tem ligado. */
async function read<T>(name: string, call: (db: Awaited<ReturnType<typeof createClient>>) => PromiseLike<Reply>, empty: T): Promise<T | null> {
  await requireUser();
  const { data, error } = await call(await createClient());
  if (error && error.code === "42501") return null;
  if (error) throw await readFailed(name, error, "Não foi possível ler a cobrança.");
  return (data ?? empty) as T;
}

export const providerAccounts = (tenant: string, unit: string) =>
  read<ProviderAccount[]>("provider_accounts_list", (db) => db.rpc("provider_accounts_list", { p_tenant: tenant, p_unit: unit }), []);
export const paymentAttempts = (tenant: string, unit: string) =>
  read<AttemptRow[]>("payment_attempts_list", (db) => db.rpc("payment_attempts_list", { p_tenant: tenant, p_unit: unit, p_receivable: null }), []);
export const reconciliation = (tenant: string, unit: string) =>
  read<ReconciliationView>("payments_reconciliation", (db) => db.rpc("payments_reconciliation", { p_tenant: tenant, p_unit: unit }), {
    confirmed_unsettled_cents: 0,
    settled_net_cents: 0,
    dead_events: 0,
    open_issues: [],
  });
export const fiscalDocuments = (tenant: string, unit: string) =>
  read<FiscalRow[]>("fiscal_documents_list", (db) => db.rpc("fiscal_documents_list", { p_tenant: tenant, p_unit: unit, p_receivable: null }), []);
