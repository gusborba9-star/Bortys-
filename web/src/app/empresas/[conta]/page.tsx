import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { companyModules } from "@/lib/data/modules";
import { activityPresets } from "@/lib/data/activity-presets";
import { myMenu } from "@/lib/data/menu";
import { canManageAccess } from "@/lib/data/team";
import { visibleMenu } from "@/lib/menu";
import { unitStateLabel } from "@/lib/labels";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Início · Bortys") };
}

/** A porta de entrada da empresa: o que a pessoa pode abrir e as unidades. */
export default async function CompanyHome({ params }: { params: Promise<{ conta: string }> }) {
  const { conta } = await params;
  await requireUser();
  const account = (await myAccounts()).find((a) => a.id === conta);
  if (!account) notFound();
  const t = await getT();
  const [managed, modules, allowed, presets] = await Promise.all([canManageAccess(conta), companyModules(conta), myMenu(conta), activityPresets(conta)]);
  const initialSetup = Boolean(presets?.length && presets.some((preset) => preset.can_apply) && presets.every((preset) => preset.applied_version === 0));
  const base = `/empresas/${conta}`;
  const cards = [
    ...visibleMenu(allowed).map((entry) => ({ href: `${base}/${entry.path}`, title: t(entry.title), text: t(entry.text) })),
    ...(visibleMenu(allowed).some((entry) => entry.path === "catalogo")
      ? [{ href: `${base}/configuracao/atividade`, title: t(initialSetup ? "Configuração inicial" : "Modelo de atividade"), text: t(initialSetup ? "Escolha um modelo para iniciar a configuração de campos e serviços. A aplicação preserva seus dados e você pode adaptar tudo depois." : "Adapte campos e serviços ao segmento da empresa.") }, { href: `${base}/automacoes`, title: t("Automações"), text: t("Crie acompanhamentos e notificações a partir de eventos.") }]
      : []),
    ...(managed ? [{ href: `${base}/acessos`, title: t("Gerir acessos"), text: t("Convites, papéis e quem pode o quê.") }] : []),
    ...(modules !== null ? [{ href: `${base}/modulos`, title: t("Módulos"), text: t("O que está ligado na sua empresa.") }] : []),
  ];
  return (
    <main>
      <h1>{account.name}</h1>
      <div className="tiles">
        {cards.map((card) => (
          <Link key={card.href} href={card.href} prefetch={false} className="tile">
            <strong>{card.title}</strong>
            <span className="muted">{card.text}</span>
          </Link>
        ))}
      </div>
      <section className="card" aria-label={t("Unidades")}>
        <h2>{t("Unidades")}</h2>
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
    </main>
  );
}
