import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { roleBoard, type RoleBoard } from "@/lib/data/team";
import { isUuid } from "@/lib/invitations";
import { roleNotice } from "@/lib/roles";
import { saveRole } from "./actions";

export const metadata: Metadata = { title: "Papéis · Bortys" };

function RoleForm({
  tenant,
  role,
  permissions,
  label,
}: {
  tenant: string;
  role?: RoleBoard["roles"][number];
  permissions: RoleBoard["permissions"];
  label: string;
}) {
  return (
    <form action={saveRole} className="stack">
      <input type="hidden" name="tenant" value={tenant} />
      <input type="hidden" name="role" value={role?.id ?? ""} />
      <label>
        Nome do papel
        <input name="name" defaultValue={role?.name} maxLength={120} autoComplete="off" required />
      </label>
      <fieldset>
        <legend>O que libera</legend>
        {permissions.map((permission) => (
          <label key={permission.code} className="check">
            <input
              type="checkbox"
              name="permission"
              value={permission.code}
              defaultChecked={role?.permissions.includes(permission.code)}
            />
            {permission.description}
          </label>
        ))}
      </fieldset>
      <button type="submit">{label}</button>
    </form>
  );
}

export default async function RolesPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  // conta alheia e conta que não existe respondem igual
  if (!account) notFound();
  const board = await roleBoard(account.id);
  const message = roleNotice((await searchParams).aviso);
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/acessos`} prefetch={false}>
          Voltar aos acessos
        </Link>
      </p>
      <h1>Papéis · {account.name}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {message.text}
        </p>
      ) : null}
      {board === null ? (
        <p className="card">Você não administra os acessos desta conta.</p>
      ) : board.truncated ? (
        <p className="card error">Há papéis demais para editar nesta tela. Fale com a Bortys.</p>
      ) : (
        <>
          <section className="card" aria-label="Criar papel">
            <h2>Criar papel</h2>
            <p className="muted">Você só concede o que você mesmo tem em todas as unidades.</p>
            <RoleForm tenant={account.id} permissions={board.permissions} label="Criar papel" />
          </section>
          <h2>Papéis da conta</h2>
          {board.roles.map((role) => (
            <section key={role.id} className="card" aria-label={role.name}>
              <h3>{role.name}</h3>
              {role.owner ? (
                <p className="muted">Libera tudo e não se altera.</p>
              ) : (
                <>
                  <p className="muted">
                    {board.permissions
                      .filter((permission) => role.permissions.includes(permission.code))
                      .map((permission) => permission.description)
                      .join(" · ") || "Não libera nada."}
                  </p>
                  <details>
                    <summary className="neutral">Editar</summary>
                    <p className="muted">A mudança vale na hora para quem tem este papel.</p>
                    <RoleForm tenant={account.id} role={role} permissions={board.permissions} label="Salvar papel" />
                  </details>
                </>
              )}
            </section>
          ))}
        </>
      )}
    </main>
  );
}
