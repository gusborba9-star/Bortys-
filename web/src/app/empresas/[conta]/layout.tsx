import Link from "next/link";
import { NavLinks, type NavItem } from "@/components/nav-links";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { companyModules } from "@/lib/data/modules";
import { myMenu } from "@/lib/data/menu";
import { mySupportAccess } from "@/lib/data/support";
import { canManageAccess } from "@/lib/data/team";
import { visibleMenu } from "@/lib/menu";
import { getT } from "@/lib/preferences.server";

/**
 * A casca da empresa: marca, empresa atual e os atalhos do que a pessoa pode abrir. Só mostra
 * atalho; quem decide o acesso continua sendo o banco, em cada tela.
 */
export default async function CompanyLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ conta: string }>;
}) {
  const { conta } = await params;
  await requireUser();
  const accounts = await myAccounts();
  const account = accounts.find((a) => a.id === conta);
  // empresa que a pessoa não enxerga: a própria página responde com 404, sem casca
  if (!account) return children;
  const t = await getT();
  const [managed, modules, allowed] = await Promise.all([canManageAccess(conta), companyModules(conta), myMenu(conta)]);
  // o atalho do suporte só aparece para quem é proprietária (a leitura devolve nulo para as demais)
  const owner = managed && (await mySupportAccess(conta)) !== null;
  const base = `/empresas/${conta}`;
  const items: NavItem[] = [
    { href: base, label: t("Início"), exact: true },
    ...visibleMenu(allowed).map((entry) => ({ href: `${base}/${entry.path}`, label: t(entry.title) })),
    ...(visibleMenu(allowed).some((entry) => entry.path === "catalogo")
      ? [{ href: `${base}/configuracao/atividade`, label: t("Modelo de atividade") }, { href: `${base}/automacoes`, label: t("Automações") }]
      : []),
    ...(managed ? [{ href: `${base}/acessos`, label: t("Gerir acessos") }] : []),
    ...(modules !== null ? [{ href: `${base}/modulos`, label: t("Módulos") }] : []),
    ...(owner ? [{ href: `${base}/suporte`, label: t("Suporte") }] : []),
    ...(owner ? [{ href: `${base}/exportar`, label: t("Cópia dos dados") }] : []),
  ];
  return (
    <div className="shell">
      <div className="topbar">
        <Link href="/" className="brand" prefetch={false}>
          Bortys
        </Link>
        <span className="company" title={account.name}>
          {account.name}
        </span>
        {accounts.length > 1 ? (
          <Link href="/" prefetch={false}>
            {t("Trocar de empresa")}
          </Link>
        ) : null}
        <Link href="/preferencias" prefetch={false}>
          {t("Idioma e tema")}
        </Link>
      </div>
      <nav aria-label={t("Menu da empresa")} className="sidenav">
        <NavLinks items={items} />
      </nav>
      <div className="shell-content">{children}</div>
    </div>
  );
}
