import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { customerNames, pickableCustomers } from "@/lib/data/operations";
import { quotes } from "@/lib/data/sales";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { quoteStatusLabel, salesNotice } from "@/lib/sales";
import { createQuote } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Orçamentos · Bortys") };
}

export default async function QuotesPage({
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
  if (!account) notFound();
  const { aviso } = await searchParams;
  const [rows, people] = await Promise.all([quotes(account.id), pickableCustomers(account.id)]);
  const names = await customerNames(account.id, rows.map((r) => r.customer_id));
  const unitName = (id: string) => account.units.find((u) => u.id === id)?.name ?? "";
  const message = salesNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  return (
    <main>
      <h1>{t("Orçamentos")}</h1>
      <p>
        <Link href={`/empresas/${account.id}/orcamentos/fechamentos`}>{t("Ver o quadro de fechamentos")}</Link>
        {" · "}
        <Link href={`/empresas/${account.id}/links`}>{t("Links e documentos")}</Link>
      </p>
      <p className="muted">{account.name}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {rows.length === 0 ? (
        <p className="card">{t("Nenhum orçamento ainda.")}</p>
      ) : (
        <ul className="card">
          {rows.map((r) => (
            <li key={r.id}>
              <Link href={`/empresas/${account.id}/orcamentos/${r.id}`} prefetch={false}>
                {names.get(r.customer_id) ?? t("Cliente")}
              </Link>{" "}
              · {unitName(r.unit_id)} · {formatMoney(r.total_cents)} · {t(quoteStatusLabel(r.status))}
            </li>
          ))}
        </ul>
      )}
      <section className="card" aria-label={t("Novo orçamento")}>
        <h2>{t("Novo orçamento")}</h2>
        {account.units.length === 0 || people.length === 0 ? (
          <p className="muted">{t("É preciso ter uma unidade e um cliente ativo.")}</p>
        ) : (
          <form action={createQuote} className="stack">
            <input type="hidden" name="tenant" value={account.id} />
            <label>
              {t("Unidade")}
              <select name="unit" required>
                {account.units.map((u) => (
                  <option key={u.id} value={u.id}>{u.name}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Cliente")}
              <select name="customer" required>
                {people.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </label>
            <button type="submit">{t("Criar orçamento")}</button>
          </form>
        )}
      </section>
    </main>
  );
}
