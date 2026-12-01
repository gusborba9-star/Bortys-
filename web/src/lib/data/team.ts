import "server-only";

import { requireUser } from "@/lib/auth/session";
import { createClient } from "@/lib/supabase/server";

export type Person = {
  id: string;
  email: string | null;
  self: boolean;
  status: string;
  /** validade do convite ainda não aceito */
  expires: string | null;
  grants: { role: string; unit: string | null }[];
};

export type Team = { people: Person[]; roles: { id: string; name: string }[]; truncated: boolean };

const LIMIT = 500;

type Directory = { member_id: string; member_email: string; expires: string | null }[];

/** E-mails dos convites. `null` quando o banco diz que a pessoa não administra os acessos da conta. */
async function directory(tenant: string): Promise<Directory | null> {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("invitation_directory", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw new Error("Não foi possível ler os convites.");
  return data as Directory;
}

export async function canManageAccess(tenant: string): Promise<boolean> {
  await requireUser();
  return (await directory(tenant)) !== null;
}

/** Quem tem ou está para ter acesso à conta. */
export async function team(tenant: string, units: { id: string; name: string }[]): Promise<Team | null> {
  const user = await requireUser();
  const invited = await directory(tenant);
  if (invited === null) return null;
  const supabase = await createClient();
  const [members, assignments, roles] = await Promise.all([
    supabase.from("memberships").select("id,user_id,status").eq("tenant_id", tenant).neq("status", "revoked")
      .order("created_at").limit(LIMIT),
    supabase.from("role_assignments").select("membership_id,role_id,unit_id").eq("tenant_id", tenant).limit(1000),
    supabase.from("roles").select("id,name").eq("tenant_id", tenant).order("name").limit(LIMIT),
  ]);
  if (members.error || assignments.error || roles.error) throw new Error("Não foi possível ler os acessos.");
  const roleRows = roles.data as { id: string; name: string }[];
  const granted = assignments.data as { membership_id: string; role_id: string; unit_id: string | null }[];
  const rows = members.data as { id: string; user_id: string | null; status: string }[];
  return {
    roles: roleRows,
    truncated: rows.length === LIMIT || granted.length === 1000,
    people: rows.map((member) => {
      const entry = invited.find((item) => item.member_id === member.id);
      return {
        id: member.id,
        email: member.user_id === user.id ? user.email : (entry?.member_email ?? null),
        self: member.user_id === user.id,
        status: member.status,
        expires: entry?.expires ?? null,
        grants: granted
          .filter((grant) => grant.membership_id === member.id)
          .map((grant) => ({
            role: roleRows.find((role) => role.id === grant.role_id)?.name ?? "papel desconhecido",
            unit: grant.unit_id === null ? null : (units.find((u) => u.id === grant.unit_id)?.name ?? "uma unidade"),
          })),
      };
    }),
  };
}
