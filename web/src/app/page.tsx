import Link from "next/link";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { platformRole } from "@/lib/data/security";
import { canManageAccess } from "@/lib/data/team";
import { accountStatusLabel, unitStateLabel } from "@/lib/labels";
import { signOut } from "./actions";

export default async function HomePage() {
  const user = await requireUser();
  const [accounts, staff] = await Promise.all([myAccounts(), platformRole()]);
  const managed = await Promise.all(accounts.map((account) => canManageAccess(account.id)));
  return (
    <main>
      <header>
        <div>
          <h1>Bortys</h1>
          <p className="muted">{user.email}</p>
        </div>
        <form action={signOut}>
          <button type="submit">Sair</button>
        </form>
      </header>
      {staff === null ? null : (
        <p className="card">
          <Link href="/seguranca" prefetch={false}>
            Segundo fator da equipe Bortys
          </Link>
        </p>
      )}
      {accounts.length === 0 ? (
        <p className="card">Você ainda não tem acesso ativo a nenhuma conta. Peça um convite ao responsável.</p>
      ) : (
        accounts.map((account, index) => (
          <section key={account.id} className="card" aria-label={account.name}>
            <h2>{account.name}</h2>
            <p className="muted">{accountStatusLabel(account.status)}</p>
            {managed[index] ? (
              <p>
                <Link href={`/empresas/${account.id}/acessos`} prefetch={false}>
                  Gerir acessos
                </Link>
              </p>
            ) : null}
            {account.units.length === 0 ? (
              <p>Nenhuma unidade cadastrada.</p>
            ) : (
              <ul>
                {account.units.map((unit) => (
                  <li key={unit.id}>
                    {unit.name} <span className="muted">· {unitStateLabel(unit.state)}</span>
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
