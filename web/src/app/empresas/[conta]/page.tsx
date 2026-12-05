import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { companyModules } from "@/lib/data/modules";
import { canManageAccess } from "@/lib/data/team";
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
  const [managed, modules] = await Promise.all([canManageAccess(conta), companyModules(conta)]);
  const base = `/empresas/${conta}`;
  const cards = [
    { href: `${base}/clientes`, title: t("Clientes"), text: t("Cadastro, ficha, importação e carteira.") },
    { href: `${base}/acompanhamento`, title: t("Acompanhamento"), text: t("Tarefas e retornos depois do atendimento.") },
    { href: `${base}/canal`, title: t("Canal do cliente"), text: t("Conversas, fila e prazos com o cliente.") },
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
