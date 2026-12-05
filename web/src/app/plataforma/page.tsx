import type { Metadata } from "next";
import Link from "next/link";
import { requireStaff } from "@/lib/auth/staff";
import { companyPage } from "@/lib/data/modules";
import { accountStatusLabel } from "@/lib/labels";
import { staffNotice } from "@/lib/modules";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Painel da Bortys") };
}

export default async function PlatformPage({
  searchParams,
}: {
  searchParams: Promise<{ busca?: string | string[]; depois?: string | string[]; aviso?: string | string[] }>;
}) {
  await requireStaff();
  const t = await getT();
  const query = await searchParams;
  const search = typeof query.busca === "string" ? query.busca.slice(0, 200).replaceAll("\0", "") : "";
  const after = typeof query.depois === "string" && /^[a-z0-9-]{1,63}$/.test(query.depois) ? query.depois : null;
  const page = await companyPage(search || null, after);
  const message = staffNotice(query.aviso);
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar às contas")}</Link>
      </p>
      <h1>{t("Painel da Bortys")}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {t(message.text)}
        </p>
      ) : null}
      <p className="card">
        <Link href="/plataforma/modulos" prefetch={false}>
          {t("Catálogo de módulos")}
        </Link>
      </p>
      <p className="card">
        <Link href="/plataforma/fila" prefetch={false}>
          {t("Fila de eventos")}
        </Link>
      </p>
      <p className="card">
        <Link href="/plataforma/incidentes" prefetch={false}>
          {t("Incidentes de segurança")}
        </Link>
      </p>
      <h2>{t("Contas")}</h2>
      <form method="get" className="stack">
        <label>
          {t("Buscar por nome ou identificador")}
          <input name="busca" type="search" defaultValue={search} maxLength={200} />
        </label>
        <button type="submit">{t("Buscar")}</button>
      </form>
      {page.companies.length === 0 ? (
        <p className="card">{t("Nenhuma conta encontrada.")}</p>
      ) : (
        page.companies.map((company) => (
          <section key={company.id} className="card" aria-label={company.name}>
            <h3>
              <Link href={`/plataforma/empresas/${company.id}`} prefetch={false}>
                {company.name}
              </Link>
            </h3>
            <p className="muted">
              {company.slug} · {t(accountStatusLabel(company.status))} ·{" "}
              {t("pessoas: {count}", { count: company.members })} · {t("unidades: {count}", { count: company.units })}
            </p>
          </section>
        ))
      )}
      {page.next ? (
        <p>
          <Link href={`/plataforma?${new URLSearchParams({ busca: search, depois: page.next })}`} prefetch={false}>
            {t("Próximas contas")}
          </Link>
        </p>
      ) : null}
    </main>
  );
}
