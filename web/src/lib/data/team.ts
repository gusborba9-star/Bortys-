import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type Person = {
  id: string;
  email: string | null;
  self: boolean;
  /** tem papel de proprietário: só outro proprietário altera o acesso dela */
  owner: boolean;
  status: string;
  /** validade do convite ainda não aceito */
  expires: string | null;
  /** quando o acesso vence (nulo = sem prazo) */
  until: string | null;
  /** `role` nulo e `unit` vazia são nomes que não vieram na leitura */
  grants: { id: string; role: string | null; unit: string | null }[];
};

export type Team = {
  people: Person[];
  roles: { id: string; name: string }[];
  /** quem lê é proprietário da conta */
  viewerOwns: boolean;
  truncated: boolean;
};

const LIMIT = 500;
/** quantas linhas a API de dados entrega por vez */
const PAGE = 1000;

type Directory = { member_id: string; member_email: string; expires: string | null }[];

/** E-mails dos convites. `null` quando o banco diz que a pessoa não administra os acessos da conta. */
async function directory(tenant: string): Promise<Directory | null> {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("invitation_directory", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("invitation_directory", error, "Não foi possível ler os convites.");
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
  const deadlines = await supabase.rpc("access_deadlines", { p_tenant: tenant });
  if (deadlines.error) throw await readFailed("access_deadlines", deadlines.error, "Não foi possível ler os acessos.");
  const untilBy = new Map((deadlines.data as { member_id: string; access_until: string }[]).map((d) => [d.member_id, d.access_until]));
  const [members, assignments, roles] = await Promise.all([
    supabase.from("memberships").select("id,user_id,status").eq("tenant_id", tenant).neq("status", "revoked")
      .order("created_at").limit(LIMIT),
    supabase.from("role_assignments").select("id,membership_id,role_id,unit_id").eq("tenant_id", tenant).limit(1000),
    supabase.from("roles").select("id,name,is_owner").eq("tenant_id", tenant).order("name").limit(LIMIT),
  ]);
  if (members.error || assignments.error || roles.error) {
    const failure = (members.error ?? assignments.error ?? roles.error)!;
    throw await readFailed("team", failure, "Não foi possível ler os acessos.");
  }
  const roleRows = roles.data as { id: string; name: string; is_owner: boolean }[];
  const granted = assignments.data as {
    id: string;
    membership_id: string;
    role_id: string;
    unit_id: string | null;
  }[];
  const rows = members.data as { id: string; user_id: string | null; status: string }[];
  const holdsOwner = (membership: string) =>
    granted.some((grant) => grant.membership_id === membership &&
      roleRows.find((role) => role.id === grant.role_id)?.is_owner === true && grant.unit_id === null);
  return {
    roles: roleRows.map(({ id, name }) => ({ id, name })),
    viewerOwns: rows.some((member) => member.user_id === user.id && holdsOwner(member.id)),
    truncated: rows.length === LIMIT || granted.length === 1000,
    people: rows.map((member) => {
      const entry = invited.find((item) => item.member_id === member.id);
      return {
        id: member.id,
        email: member.user_id === user.id ? user.email : (entry?.member_email ?? null),
        self: member.user_id === user.id,
        owner: holdsOwner(member.id),
        status: member.status,
        expires: entry?.expires ?? null,
        until: untilBy.get(member.id) ?? null,
        grants: granted
          .filter((grant) => grant.membership_id === member.id)
          .map((grant) => ({
            id: grant.id,
            role: roleRows.find((role) => role.id === grant.role_id)?.name ?? null,
            unit: grant.unit_id === null ? null : (units.find((u) => u.id === grant.unit_id)?.name ?? ""),
          })),
      };
    }),
  };
}

export type RoleBoard = {
  permissions: { code: string; description: string }[];
  roles: { id: string; name: string; owner: boolean; permissions: string[] }[];
  truncated: boolean;
};

/** Papéis da conta e o que cada um libera. `null` para quem não administra os acessos. */
export async function roleBoard(tenant: string): Promise<RoleBoard | null> {
  await requireUser();
  if ((await directory(tenant)) === null) return null;
  const supabase = await createClient();
  const [permissions, roles] = await Promise.all([
    supabase.from("permissions").select("code,description").order("code").limit(LIMIT),
    supabase.from("roles").select("id,name,is_owner").eq("tenant_id", tenant).order("name").limit(LIMIT),
  ]);
  if (permissions.error || roles.error) {
    throw await readFailed("roles", (permissions.error ?? roles.error)!, "Não foi possível ler os papéis.");
  }
  const roleRows = roles.data as { id: string; name: string; is_owner: boolean }[];
  // salvar um papel com a lista pela metade apagaria o resto: lê em partes até o fim
  const held: { role_id: string; permission_code: string }[] = [];
  for (let from = 0; ; from += PAGE) {
    const grants = await supabase.from("role_permissions").select("role_id,permission_code")
      .eq("tenant_id", tenant).order("role_id").order("permission_code").range(from, from + PAGE - 1);
    if (grants.error) throw await readFailed("role_permissions", grants.error, "Não foi possível ler os papéis.");
    held.push(...(grants.data as typeof held));
    if (grants.data.length < PAGE) break;
  }
  return {
    permissions: permissions.data as RoleBoard["permissions"],
    truncated: roleRows.length === LIMIT,
    roles: roleRows.map((role) => ({
      id: role.id,
      name: role.name,
      owner: role.is_owner,
      permissions: held.filter((grant) => grant.role_id === role.id).map((grant) => grant.permission_code),
    })),
  };
}
