import type { Metadata } from "next";
import Link from "next/link";
import { requireStaff } from "@/lib/auth/staff";
import { companyPage } from "@/lib/data/modules";
import { accountStatusLabel } from "@/lib/labels";
import { staffNotice } from "@/lib/modules";

export const metadata: Metadata = { title: "Painel da Bortys" };

export default async function PlatformPage({
  searchParams,
}: {
  searchParams: Promise<{ busca?: string | string[]; depois?: string | string[]; aviso?: string | string[] }>;
}) {
  await requireStaff();
  const query = await searchParams;
  const search = typeof query.busca === "string" ? query.busca.slice(0, 200).replaceAll("\0", "") : "";
  const after = typeof query.depois === "string" && /^[a-z0-9-]{1,63}$/.test(query.depois) ? query.depois : null;
  const page = await companyPage(search || null, after);
  const message = staffNotice(query.aviso);
  return (
    <main>
      <p>
        <Link href="/">Voltar às contas</Link>
      </p>
      <h1>Painel da Bortys</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {message.text}
        </p>
      ) : null}
      <p className="card">
        <Link href="/plataforma/modulos" prefetch={false}>
          Catálogo de módulos
        </Link>
      </p>
      <p className="card">
        <Link href="/plataforma/fila" prefetch={false}>
          Fila de eventos
        </Link>
      </p>
      <h2>Contas</h2>
      <form method="get" className="stack">
        <label>
          Buscar por nome ou identificador
          <input name="busca" type="search" defaultValue={search} maxLength={200} />
        </label>
        <button type="submit">Buscar</button>
      </form>
      {page.companies.length === 0 ? (
        <p className="card">Nenhuma conta encontrada.</p>
      ) : (
        page.companies.map((company) => (
          <section key={company.id} className="card" aria-label={company.name}>
            <h3>
              <Link href={`/plataforma/empresas/${company.id}`} prefetch={false}>
                {company.name}
              </Link>
            </h3>
            <p className="muted">
              {company.slug} · {accountStatusLabel(company.status)} · pessoas: {company.members} · unidades:{" "}
              {company.units}
            </p>
          </section>
        ))
      )}
      {page.next ? (
        <p>
          <Link href={`/plataforma?${new URLSearchParams({ busca: search, depois: page.next })}`} prefetch={false}>
            Próximas contas
          </Link>
        </p>
      ) : null}
    </main>
  );
}
