import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { roleBoard, type RoleBoard } from "@/lib/data/team";
import { isUuid } from "@/lib/invitations";
import { roleName, roleNotice } from "@/lib/roles";
import { saveRole } from "./actions";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Papéis · Bortys") };
}

async function RoleForm({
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
  const t = await getT();
  return (
    <form action={saveRole} className="stack">
      <input type="hidden" name="tenant" value={tenant} />
      <input type="hidden" name="role" value={role?.id ?? ""} />
      <label>
        {t("Nome do papel")}
        <input name="name" defaultValue={role?.name} maxLength={120} autoComplete="off" required />
      </label>
      <fieldset>
        <legend>{t("O que libera")}</legend>
        {permissions.map((permission) => (
          <label key={permission.code} className="check">
            <input
              type="checkbox"
              name="permission"
              value={permission.code}
              defaultChecked={role?.permissions.includes(permission.code)}
            />
            {t.system(permission.description)}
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
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  // conta alheia e conta que não existe respondem igual
  if (!account) notFound();
  const board = await roleBoard(account.id);
  const message = roleNotice((await searchParams).aviso);
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/acessos`} prefetch={false}>
          {t("Voltar aos acessos")}
        </Link>
      </p>
      <h1>{t("Papéis · {name}", { name: account.name })}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {t(message.text)}
        </p>
      ) : null}
      {board === null ? (
        <p className="card">{t("Você não administra os acessos desta conta.")}</p>
      ) : board.truncated ? (
        <p className="card error">{t("Há papéis demais para editar nesta tela. Fale com a Bortys.")}</p>
      ) : (
        <>
          <section className="card" aria-label={t("Criar papel")}>
            <h2>{t("Criar papel")}</h2>
            <p className="muted">{t("Você só concede o que você mesmo tem em todas as unidades.")}</p>
            <RoleForm tenant={account.id} permissions={board.permissions} label={t("Criar papel")} />
          </section>
          <h2>{t("Papéis da conta")}</h2>
          {board.roles.map((role) => (
            <section key={role.id} className="card" aria-label={roleName(t, role.name)}>
              <h3>{roleName(t, role.name)}</h3>
              {role.owner ? (
                <p className="muted">{t("Libera tudo e não se altera.")}</p>
              ) : (
                <>
                  <p className="muted">
                    {board.permissions
                      .filter((permission) => role.permissions.includes(permission.code))
                      .map((permission) => t.system(permission.description))
                      .join(" · ") || t("Não libera nada.")}
                  </p>
                  <details>
                    <summary className="neutral">{t("Editar")}</summary>
                    <p className="muted">{t("A mudança vale na hora para quem tem este papel.")}</p>
                    <RoleForm tenant={account.id} role={role} permissions={board.permissions} label={t("Salvar papel")} />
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
