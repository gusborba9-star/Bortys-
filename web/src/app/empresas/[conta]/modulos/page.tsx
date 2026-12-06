import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { companyFeatures, companyModules } from "@/lib/data/modules";
import { isUuid } from "@/lib/invitations";
import { companyNotice, companyStateLabel, formatDay, type ModuleRow } from "@/lib/modules";
import { toggleModule } from "./actions";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Módulos · Bortys") };
}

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

async function Choice({ tenant, row }: { tenant: string; row: ModuleRow }) {
  const t = await getT();
  if (row.enabled) {
    if (row.required_by.length > 0) {
      const modules = row.required_by.map((name) => t.system(name)).join(", ");
      return <p className="muted">{t("Para desligar, desligue antes: {modules}.", { modules })}</p>;
    }
    return (
      <details>
        <summary>{t("Desligar")}</summary>
        <p>
          {t("Os registros ficam guardados e quem tem permissão continua consultando. Novas inclusões e alterações param.")}
        </p>
        <Toggle tenant={tenant} module={row.module_key} enabled={false} label={t("Confirmar desligamento")} />
      </details>
    );
  }
  if (row.state !== "disabled") return null;
  if (row.waiting_on.length > 0) {
    const modules = row.waiting_on.map((name) => t.system(name)).join(", ");
    return <p className="muted">{t("Ligue antes: {modules}.", { modules })}</p>;
  }
  return <Toggle tenant={tenant} module={row.module_key} enabled label={t("Ligar")} />;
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
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  // conta alheia e conta que não existe respondem igual
  if (!account) notFound();
  const modules = await companyModules(account.id);
  const features = await companyFeatures(account.id);
  const message = companyNotice((await searchParams).aviso);
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar às contas")}</Link>
      </p>
      <h1>{t("Módulos · {name}", { name: account.name })}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {t(message.text)}
        </p>
      ) : null}
      {modules === null ? (
        <p className="card">{t("Você não administra os módulos desta conta.")}</p>
      ) : modules.length === 0 ? (
        <p className="card">{t("Nenhum módulo está disponível para esta conta ainda.")}</p>
      ) : (
        modules.map((row) => (
          <section key={row.module_key} className="card" aria-label={t.system(row.name)}>
            <h2>{t.system(row.name)}</h2>
            <p>{t(companyStateLabel(row.state))}</p>
            {row.entitled && row.entitled_until ? (
              <p className="muted">{t("Direito até {date}.", { date: formatDay(t.locale, row.entitled_until) })}</p>
            ) : null}
            <Choice tenant={account.id} row={row} />
          </section>
        ))
      )}
      {features && features.length > 0 ? (
        <>
          <h2>{t("Recursos")}</h2>
          {features.map((f) => (
            <section key={f.feature_key} className="card" aria-label={t.system(f.name)}>
              <h3>{t.system(f.name)}</h3>
              <p>{f.available ? t("Incluído na sua empresa.") : t("Não incluído na sua empresa.")}</p>
              <p className="muted">{t.system(f.description)}</p>
              {f.available && f.valid_until ? (
                <p className="muted">{t("Até {date}.", { date: formatDay(t.locale, f.valid_until) })}</p>
              ) : null}
            </section>
          ))}
        </>
      ) : null}
    </main>
  );
}
