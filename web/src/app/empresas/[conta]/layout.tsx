import Link from "next/link";
import { NavLinks, type NavItem } from "@/components/nav-links";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { companyModules } from "@/lib/data/modules";
import { canManageAccess } from "@/lib/data/team";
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
  const [managed, modules] = await Promise.all([canManageAccess(conta), companyModules(conta)]);
  const base = `/empresas/${conta}`;
  const items: NavItem[] = [
    { href: base, label: t("Início"), exact: true },
    { href: `${base}/clientes`, label: t("Clientes") },
    { href: `${base}/catalogo`, label: t("Catálogo") },
    { href: `${base}/agenda`, label: t("Agenda") },
    { href: `${base}/solicitacoes`, label: t("Solicitações") },
    { href: `${base}/orcamentos`, label: t("Orçamentos") },
    { href: `${base}/ordens`, label: t("Ordens de serviço") },
    { href: `${base}/estoque`, label: t("Estoque") },
    { href: `${base}/financeiro`, label: t("Financeiro") },
    { href: `${base}/acompanhamento`, label: t("Acompanhamento") },
    { href: `${base}/canal`, label: t("Canal do cliente") },
    ...(managed ? [{ href: `${base}/acessos`, label: t("Gerir acessos") }] : []),
    ...(modules !== null ? [{ href: `${base}/modulos`, label: t("Módulos") }] : []),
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
