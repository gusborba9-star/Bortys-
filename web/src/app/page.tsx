import Link from "next/link";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { advisorCompanies } from "@/lib/data/advisor";
import { myChannelCompanies } from "@/lib/data/channel";
import { sharedWithMe } from "@/lib/data/shares";
import { companyModules } from "@/lib/data/modules";
import { platformRole } from "@/lib/data/security";
import { canManageAccess } from "@/lib/data/team";
import { accountStatusLabel, unitStateLabel } from "@/lib/labels";
import { signOut } from "./actions";
import { getT } from "@/lib/preferences.server";

export default async function HomePage() {
  const user = await requireUser();
  const t = await getT();
  const [accounts, staff] = await Promise.all([myAccounts(), platformRole()]);
  const [managed, modules] = await Promise.all([
    Promise.all(accounts.map((account) => canManageAccess(account.id))),
    Promise.all(accounts.map(async (account) => (await companyModules(account.id)) !== null)),
  ]);
  // quem lê o financeiro de mais de uma empresa ganha a visão lado a lado
  const sharedCount = (await sharedWithMe()).length;
  const channelCount = (await myChannelCompanies()).length;
  const advisor = new Set((await advisorCompanies(30)).map((row) => row.tenant)).size > 1;
  return (
    <main>
      <header>
        <div>
          <h1>Bortys</h1>
          <p className="muted">{user.email}</p>
        </div>
        <Link href="/preferencias" prefetch={false}>
          {t("Idioma e tema")}
        </Link>
        <form action={signOut}>
          <button type="submit">{t("Sair")}</button>
        </form>
      </header>
      {staff === null ? null : (
        <p className="card actions">
          <Link href="/plataforma" prefetch={false}>
            {t("Painel da Bortys")}
          </Link>
          <Link href="/seguranca" prefetch={false}>
            {t("Segundo fator da equipe Bortys")}
          </Link>
        </p>
      )}
      {sharedCount > 0 ? (
        <p className="card">
          <Link href="/compartilhados" prefetch={false}>
            {t("Compartilhados comigo")}
          </Link>
        </p>
      ) : null}
      {channelCount > 0 ? (
        <p className="card">
          <Link href="/canal" prefetch={false}>
            {t("Meu canal com a empresa")}
          </Link>
        </p>
      ) : null}
      {advisor ? (
        <p className="card">
          <Link href="/minhas-empresas" prefetch={false}>
            {t("Minhas empresas: financeiro lado a lado")}
          </Link>
        </p>
      ) : null}
      {accounts.length === 0 ? (
        <p className="card">{t("Você ainda não tem acesso ativo a nenhuma conta. Peça um convite ao responsável.")}</p>
      ) : (
        accounts.map((account, index) => (
          <section key={account.id} className="card" aria-label={account.name}>
            <h2>{account.name}</h2>
            <p className="muted">{t(accountStatusLabel(account.status))}</p>
            <p>
              <Link href={`/empresas/${account.id}`} prefetch={false}>
                {t("Abrir a empresa")}
              </Link>
            </p>
            {managed[index] ? (
              <p>
                <Link href={`/empresas/${account.id}/acessos`} prefetch={false}>
                  {t("Gerir acessos")}
                </Link>
              </p>
            ) : null}
            {modules[index] ? (
              <p>
                <Link href={`/empresas/${account.id}/modulos`} prefetch={false}>
                  {t("Módulos")}
                </Link>
              </p>
            ) : null}
            <p>
              <Link href={`/empresas/${account.id}/clientes`} prefetch={false}>
                {t("Clientes")}
              </Link>
            </p>
            <p>
              <Link href={`/empresas/${account.id}/acompanhamento`} prefetch={false}>
                {t("Acompanhamento")}
              </Link>
            </p>
            <p>
              <Link href={`/empresas/${account.id}/canal`} prefetch={false}>
                {t("Canal do cliente")}
              </Link>
            </p>
            {!managed[index] && !modules[index] ? (
              <p className="muted">{t("Seu acesso está ativo. Ainda não há módulos liberados para o seu papel.")}</p>
            ) : null}
            {account.units.length === 0 ? (
              <p>{t("Nenhuma unidade cadastrada.")}</p>
            ) : (
              <ul>
                {account.units.map((unit) => (
                  <li key={unit.id}>
                    {unit.name} <span className="muted">· {t(unitStateLabel(unit.state))}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        ))
      )}
    </main>
  );
}
