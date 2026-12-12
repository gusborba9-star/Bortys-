import type { Metadata } from "next";
import { randomUUID } from "node:crypto";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { customerNames } from "@/lib/data/operations";
import { doneOrders, ledger, quoteTotals } from "@/lib/data/stock-finance";
import { receivablesView } from "@/lib/data/receivables";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { sourceLabel, stockNotice } from "@/lib/stock-finance";
import { addEntry, receiveOrder, reverseEntry } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Financeiro · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

export default async function FinancePage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const unit = account.units.find((u) => u.id === one(query.unidade)) ?? account.units[0];
  const message = stockNotice(one(query.aviso));
  if (!unit) {
    return (
      <main>
        <h1>{t("Financeiro")}</h1>
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const [entries, done] = await Promise.all([ledger(account.id, unit.id), doneOrders(account.id, unit.id)]);
  const received = new Set(entries.filter((e) => e.source_type === "work_order").map((e) => e.source_id));
  const reversed = new Set(entries.filter((e) => e.reverses_id).map((e) => e.reverses_id));
  // ordem cujo orçamento já virou conta a receber é recebida por lá: não se recebe duas vezes
  const billed = new Set(
    ((await receivablesView(account.id, unit.id, null))?.items ?? [])
      .filter((i) => i.source_type === "quote" && i.status !== "cancelled")
      .map((i) => i.source_id),
  );
  const pending = done.filter((o) => !received.has(o.id) && !(o.quote_id && billed.has(o.quote_id)));
  const [totals, names] = await Promise.all([
    quoteTotals(account.id, pending.flatMap((o) => (o.quote_id ? [o.quote_id] : []))),
    customerNames(account.id, pending.map((o) => o.customer_id)),
  ]);
  const balance = entries.reduce((sum, e) => sum + (e.direction === "in" ? 1 : -1) * Number(e.amount_cents), 0);
  const when = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
  return (
    <main>
      <h1>{t("Financeiro")}</h1>
      <p className="muted">
        {account.name} · {unit.name}
      </p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {account.units.length > 1 ? (
        <form method="get" className="stack">
          <label>
            {t("Unidade")}
            <select name="unidade" defaultValue={unit.id}>
              {account.units.map((u) => (
                <option key={u.id} value={u.id}>{u.name}</option>
              ))}
            </select>
          </label>
          <button type="submit">{t("Ver")}</button>
        </form>
      ) : null}
      <p>
        <Link href={`/empresas/${account.id}/financeiro/recebiveis?unidade=${unit.id}`}>{t("Contas a receber")}</Link>
        {" · "}
        <Link href={`/empresas/${account.id}/financeiro/carteira?unidade=${unit.id}`}>{t("Carteira do cliente")}</Link>
        {" · "}
        <Link href={`/empresas/${account.id}/financeiro/cobranca?unidade=${unit.id}`}>{t("Cobrança e conciliação")}</Link>
        {" · "}
        <Link href={`/empresas/${account.id}/financeiro/pagar?unidade=${unit.id}`}>{t("Contas a pagar")}</Link>
        {" · "}
        <Link href={`/empresas/${account.id}/financeiro/caixa?unidade=${unit.id}`}>{t("Caixa")}</Link>
      </p>
      <p>
        <strong>{t("Saldo da unidade")}: {formatMoney(balance)}</strong>
      </p>
      {pending.length > 0 ? (
        <section className="card" aria-label={t("Ordens concluídas a receber")}>
          <h2>{t("Ordens concluídas a receber")}</h2>
          <ul>
            {pending.map((o) => (
              <li key={o.id}>
                {names.get(o.customer_id) ?? t("Cliente")} ·{" "}
                {o.quote_id && totals.has(o.quote_id) ? formatMoney(totals.get(o.quote_id)!) : t("sem valor aprovado")}
                {o.quote_id && totals.has(o.quote_id) ? (
                  <form action={receiveOrder} className="inline">
                    <input type="hidden" name="tenant" value={account.id} />
                    <input type="hidden" name="unit" value={unit.id} />
                    <input type="hidden" name="order" value={o.id} />
                    <button type="submit">{t("Registrar recebimento")}</button>
                  </form>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <section className="card" aria-label={t("Lançamentos")}>
        <h2>{t("Lançamentos")}</h2>
        {entries.length === 0 ? (
          <p className="muted">{t("Nenhum lançamento ainda.")}</p>
        ) : (
          <ul>
            {entries.map((e) => (
              <li key={e.id}>
                {when.format(new Date(e.created_at))} · {e.direction === "in" ? t("Entrada") : t("Saída")} ·{" "}
                {formatMoney(e.amount_cents)} · {t(sourceLabel(e.source_type))}
                {!e.reverses_id && !reversed.has(e.id) && !e.source_type.startsWith("receivable_") ? (
                  <form action={reverseEntry} className="inline">
                    <input type="hidden" name="tenant" value={account.id} />
                    <input type="hidden" name="unit" value={unit.id} />
                    <input type="hidden" name="entry" value={e.id} />
                    <button type="submit">{t("Estornar")}</button>
                  </form>
                ) : null}
                {reversed.has(e.id) ? <> · {t("estornado")}</> : null}
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="card" aria-label={t("Novo lançamento")}>
        <h2>{t("Novo lançamento")}</h2>
        <form action={addEntry} className="stack">
          <input type="hidden" name="tenant" value={account.id} />
          <input type="hidden" name="unit" value={unit.id} />
          <input type="hidden" name="key" value={randomUUID()} />
          <label>
            {t("Sentido")}
            <select name="direction" defaultValue="in">
              <option value="in">{t("Entrada")}</option>
              <option value="out">{t("Saída")}</option>
            </select>
          </label>
          <label>
            {t("Valor (R$)")}
            <input name="amount" inputMode="decimal" required placeholder="0,00" />
          </label>
          <button type="submit">{t("Lançar")}</button>
        </form>
      </section>
    </main>
  );
}
