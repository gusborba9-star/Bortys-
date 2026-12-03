import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { sharedTimeline } from "@/lib/data/shares";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { kindLabel, money, PAGE, readBefore, statusLabel } from "@/lib/timeline";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Ficha compartilhada · Bortys") };
}

export default async function SharedCustomerPage({
  params,
  searchParams,
}: {
  params: Promise<{ share: string }>;
  searchParams: Promise<{ antes?: string | string[] }>;
}) {
  await requireUser();
  const { share } = await params;
  const t = await getT();
  if (!isUuid(share)) notFound();
  const before = readBefore((await searchParams).antes);
  const rows = await sharedTimeline(share, before, PAGE);
  // vencido, revogado, de outra pessoa e inexistente respondem igual
  if (rows.length === 0 && before === null) notFound();
  const name = rows.find((row) => row.kind === "customer")?.detail ?? null;
  return (
    <main>
      <p>
        <Link href="/compartilhados">{t("Voltar aos compartilhados")}</Link>
      </p>
      <h1>{name ?? t("Ficha compartilhada")}</h1>
      <p className="muted">{t("Somente leitura. Esta consulta fica registrada na empresa.")}</p>
      <section className="card" aria-label={t("Linha do tempo")}>
        <h2>{t("Linha do tempo")}</h2>
        {rows.length === 0 ? (
          <p className="muted">{t("Nada mais antigo.")}</p>
        ) : (
          <ol>
            {rows.map((event) => {
              const label = kindLabel(event.kind);
              const status = event.status ? statusLabel(event.status) : null;
              const detail = event.kind === "quote" || event.kind === "customer" ? null : event.detail;
              return (
                <li key={`${event.kind}-${event.ref_id}-${event.at}`}>
                  <span className="muted">{formatDate(t.locale, event.at)}</span> <strong>{label ? t(label) : event.kind}</strong>
                  {detail ? <> · {detail}</> : null}
                  {event.status ? <span className="muted"> · {status ? t(status) : event.status}</span> : null}
                  {event.amount_cents !== null ? <> · {money(t.locale, event.amount_cents, event.detail)}</> : null}
                </li>
              );
            })}
          </ol>
        )}
        {rows.length === PAGE ? (
          <p>
            <Link href={`/compartilhados/${share}?antes=${encodeURIComponent(rows[rows.length - 1]!.at)}`} prefetch={false}>
              {t("Ver mais antigos")}
            </Link>
          </p>
        ) : null}
      </section>
    </main>
  );
}
