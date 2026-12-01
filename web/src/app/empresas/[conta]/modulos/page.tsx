import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { companyModules } from "@/lib/data/modules";
import { isUuid } from "@/lib/invitations";
import { companyNotice, companyStateLabel, formatDay, type ModuleRow } from "@/lib/modules";
import { toggleModule } from "./actions";

export const metadata: Metadata = { title: "Módulos · Bortys" };

function Toggle({ tenant, module, enabled, label }: { tenant: string; module: string; enabled: boolean; label: string }) {
  return (
    <form action={toggleModule}>
      <input type="hidden" name="tenant" value={tenant} />
      <input type="hidden" name="module" value={module} />
      <input type="hidden" name="enabled" value={String(enabled)} />
      <button type="submit">{label}</button>
    </form>
  );
}

function Choice({ tenant, row }: { tenant: string; row: ModuleRow }) {
  if (row.enabled) {
    if (row.required_by.length > 0) {
      return <p className="muted">Para desligar, desligue antes: {row.required_by.join(", ")}.</p>;
    }
    return (
      <details>
        <summary>Desligar</summary>
        <p>
          Os registros ficam guardados e quem tem permissão continua consultando. Novas inclusões e alterações param.
        </p>
        <Toggle tenant={tenant} module={row.module_key} enabled={false} label="Confirmar desligamento" />
      </details>
    );
  }
  if (row.state !== "disabled") return null;
  if (row.waiting_on.length > 0) return <p className="muted">Ligue antes: {row.waiting_on.join(", ")}.</p>;
  return <Toggle tenant={tenant} module={row.module_key} enabled label="Ligar" />;
}

export default async function ModulesPage({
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
  const modules = await companyModules(account.id);
  const message = companyNotice((await searchParams).aviso);
  return (
    <main>
      <p>
        <Link href="/">Voltar às contas</Link>
      </p>
      <h1>Módulos · {account.name}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {message.text}
        </p>
      ) : null}
      {modules === null ? (
        <p className="card">Você não administra os módulos desta conta.</p>
      ) : modules.length === 0 ? (
        <p className="card">Nenhum módulo está disponível para esta conta ainda.</p>
      ) : (
        modules.map((row) => (
          <section key={row.module_key} className="card" aria-label={row.name}>
            <h2>{row.name}</h2>
            <p>{companyStateLabel(row.state)}</p>
            {row.entitled && row.entitled_until ? (
              <p className="muted">Direito até {formatDay(row.entitled_until)}.</p>
            ) : null}
            <Choice tenant={account.id} row={row} />
          </section>
        ))
      )}
    </main>
  );
}
