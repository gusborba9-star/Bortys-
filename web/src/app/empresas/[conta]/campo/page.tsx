import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { fieldVisitsPending } from "@/lib/data/field";
import { outcomeLabel } from "@/lib/field";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Atendimento em campo · Bortys") };
}

export default async function FieldPage({ params }: { params: Promise<{ conta: string }> }) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const pending = await fieldVisitsPending(account.id);
  // sem a permissão da agenda a página não existe para a pessoa
  if (pending === null) notFound();
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar")}</Link>
      </p>
      <h1>{t("Atendimento em campo")}</h1>
      <p className="muted">{account.name}</p>
      <section className="card" aria-label={t("Pendências de visita")}>
        <h2>{t("Pendências de visita")}</h2>
        {pending.length === 0 ? (
          <p className="muted">{t("Nenhuma visita aguarda retorno.")}</p>
        ) : (
          <ul>
            {pending.map((row) => {
              const outcome = outcomeLabel(row.outcome);
              return (
                <li key={row.id}>
                  <Link href={`/empresas/${account.id}/clientes/${row.customer_id}`}>{formatDate(t.locale, row.scheduled_for)}</Link>
                  {outcome ? <> · {t(outcome)}</> : null}{" "}
                  <span className={row.overdue ? "error" : "muted"}>
                    · {row.overdue ? t("Retorno atrasado") : t("Retorno até")} {formatDate(t.locale, row.followup_due)}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </main>
  );
}
