import type { Metadata } from "next";
import Link from "next/link";
import { requireUser } from "@/lib/auth/session";
import { ADVISOR_DAYS, advisorCompanies } from "@/lib/data/advisor";
import { formatDate } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { money } from "@/lib/timeline";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Minhas empresas · Bortys") };
}

export default async function AdvisorPage({ searchParams }: { searchParams: Promise<{ dias?: string | string[] }> }) {
  await requireUser();
  const t = await getT();
  const raw = (await searchParams).dias;
  const asked = Number(Array.isArray(raw) ? raw[0] : raw);
  const days = ADVISOR_DAYS.find((allowed) => allowed === asked) ?? 30;
  const rows = await advisorCompanies(days);
  const companies = [...new Set(rows.map((row) => row.tenant))];
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar às contas")}</Link>
      </p>
      <h1>{t("Minhas empresas")}</h1>
      <p className="muted">
        {t("Todas as empresas em que você lê o financeiro, lado a lado. Cada uma só mostra o que o seu acesso permite.")}
      </p>
      <p className="actions">
        {ADVISOR_DAYS.map((option) => (
          <Link key={option} href={`/minhas-empresas?dias=${option}`} prefetch={false} aria-current={option === days ? "page" : undefined}>
            {t("{count} dias", { count: option })}
          </Link>
        ))}
      </p>
      {companies.length === 0 ? (
        <p className="card">{t("Nenhuma empresa com acesso ao financeiro.")}</p>
      ) : (
        companies.map((tenant) => {
          const own = rows.filter((row) => row.tenant === tenant);
          const first = own[0]!;
          return (
            <section key={tenant} className="card" aria-label={first.company}>
              <h2>{first.company}</h2>
              {first.until ? (
                <p className="muted">{t("Seu acesso vale até {date}", { date: formatDate(t.locale, first.until) })}</p>
              ) : null}
              {own.every((row) => row.currency === null) ? (
                <p>{t("Sem lançamentos neste período.")}</p>
              ) : (
                <ul>
                  {own.map((row) => (
                    <li key={row.currency ?? "-"}>
                      {t("Entradas {in} · Saídas {out} · {count} lançamentos", {
                        in: money(t.locale, row.inCents, row.currency),
                        out: money(t.locale, row.outCents, row.currency),
                        count: row.entries,
                      })}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          );
        })
      )}
    </main>
  );
}
