import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type SupportAccess = {
  id: string;
  status: "requested" | "granted" | "denied" | "revoked";
  reason: string;
  requested_at: string | null;
  decided_at: string | null;
  expires_at: string | null;
  active: boolean;
  uses: number;
  last_use: string | null;
};

/** `null` quando a pessoa não é proprietária da empresa: a tela responde 404. */
export async function mySupportAccess(tenant: string): Promise<SupportAccess[] | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("my_support_access", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("my_support_access", error, "Não foi possível ler o acesso do suporte.");
  return (data ?? []) as SupportAccess[];
}
