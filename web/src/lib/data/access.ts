import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type AccountAccess = {
  id: string;
  name: string;
  status: string;
  units: { id: string; name: string; state: string }[];
};

const LIMIT = 200;

/** As contas em que a pessoa tem vínculo ativo. Quem decide o que aparece é a RLS do banco. */
export async function myAccounts(): Promise<AccountAccess[]> {
  const user = await requireUser();
  const supabase = await createClient();
  // quem administra acessos enxerga vínculos alheios: filtra os próprios
  const memberships = await supabase
    .from("memberships")
    .select("tenant_id")
    .eq("user_id", user.id)
    .eq("status", "active")
    .limit(LIMIT);
  if (memberships.error) {
    throw await readFailed("memberships", memberships.error, "Não foi possível ler os vínculos.");
  }
  const ids = (memberships.data as { tenant_id: string }[]).map((m) => m.tenant_id);
  if (ids.length === 0) return [];
  const [tenants, units] = await Promise.all([
    supabase.from("tenants").select("id,name,status").in("id", ids).order("name").limit(LIMIT),
    supabase.from("units").select("id,tenant_id,name,state").in("tenant_id", ids).order("name").limit(LIMIT),
  ]);
  if (tenants.error || units.error) {
    throw await readFailed("accounts", (tenants.error ?? units.error)!, "Não foi possível ler as contas.");
  }
  const unitRows = units.data as { id: string; tenant_id: string; name: string; state: string }[];
  return (tenants.data as { id: string; name: string; status: string }[]).map((tenant) => ({
    ...tenant,
    units: unitRows
      .filter((unit) => unit.tenant_id === tenant.id)
      .map(({ id, name, state }) => ({ id, name, state })),
  }));
}
