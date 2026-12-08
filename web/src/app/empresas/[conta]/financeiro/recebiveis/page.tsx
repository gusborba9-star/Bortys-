import type { Metadata } from "next";
import { randomUUID } from "node:crypto";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { customerNames } from "@/lib/data/operations";
import { approvedQuotes, receivablePayments, receivablesView } from "@/lib/data/receivables";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { kindLabel, METHODS, methodLabel, receivableNotice, STATUS_FILTERS, statusFilter, statusLabel } from "@/lib/receivables";
import { cancelReceivable, openReceivable, receivePayment, reversePayment } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Contas a receber · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const day = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "UTC" });
const dateOnly = (iso: string) => day.format(new Date(`${iso}T00:00:00Z`));

export default async function ReceivablesPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; aviso?: string | string[]; situacao?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const unit = account.units.find((u) => u.id === one(query.unidade)) ?? account.units[0];
  const message = receivableNotice(one(query.aviso));
  const filter = statusFilter(one(query.situacao));
  if (!unit) {
    return (
      <main>
        <h1>{t("Contas a receber")}</h1>
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const view = await receivablesView(account.id, unit.id, filter);
  if (!view) {
    return (
      <main>
        <h1>{t("Contas a receber")}</h1>
        <p className="card">{t("Você não tem acesso ao financeiro desta unidade.")}</p>
      </main>
    );
  }
  const quotes = await approvedQuotes(account.id, unit.id);
  const billedQuotes = new Set(view.items.filter((i) => i.source_type === "quote" && i.status !== "cancelled").map((i) => i.source_id));
  const toBill = quotes.filter((q) => !billedQuotes.has(q.id) || filter !== null);
  const names = await customerNames(account.id, [...view.items.flatMap((i) => (i.customer_id ? [i.customer_id] : [])), ...toBill.map((q) => q.customer_id)]);
  const withPayments = view.items.filter((i) => Number(i.paid_cents) > 0).slice(0, 50);
  const history = new Map(await Promise.all(withPayments.map(async (i) => [i.id, await receivablePayments(account.id, unit.id, i.id)] as const)));
  const today = view.today;
  const hidden = (name: string, value: string) => <input type="hidden" name={name} value={value} />;
  return (
    <main>
      <h1>{t("Contas a receber")}</h1>
      <p className="muted">
        {account.name} · {unit.name} · <Link href={`/empresas/${account.id}/financeiro?unidade=${unit.id}`}>{t("Voltar ao financeiro")}</Link>
      </p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      <form method="get" className="stack">
        {account.units.length > 1 ? (
          <label>
            {t("Unidade")}
            <select name="unidade" defaultValue={unit.id}>
              {account.units.map((u) => (
                <option key={u.id} value={u.id}>{u.name}</option>
              ))}
            </select>
          </label>
        ) : (
          hidden("unidade", unit.id)
        )}
        <label>
          {t("Situação")}
          <select name="situacao" defaultValue={filter ?? ""}>
            <option value="">{t("Todas")}</option>
            {STATUS_FILTERS.map((s) => (
              <option key={s} value={s}>{t(statusLabel(s, s === "overdue"))}</option>
            ))}
          </select>
        </label>
        <button type="submit">{t("Ver")}</button>
      </form>
      <section className="card" aria-label={t("Resumo")}>
        <p>{t("A receber")}: <strong>{formatMoney(view.summary.to_receive_cents)}</strong></p>
        <p>{t("Em atraso")}: <strong>{formatMoney(view.summary.overdue_cents)}</strong></p>
        <p>{t("Já recebido")}: <strong>{formatMoney(view.summary.received_cents)}</strong></p>
      </section>
      {toBill.length > 0 && filter === null ? (
        <section className="card" aria-label={t("Orçamentos aprovados sem cobrança")}>
          <h2>{t("Orçamentos aprovados sem cobrança")}</h2>
          <ul>
            {toBill.map((q) => (
              <li key={q.id}>
                {names.get(q.customer_id) ?? t("Cliente")} · {formatMoney(q.total_cents)}
                <form action={openReceivable} className="inline">
                  {hidden("tenant", account.id)}
                  {hidden("unit", unit.id)}
                  {hidden("quote", q.id)}
                  {hidden("kind", "charge")}
                  {hidden("title", t("Cobrança do orçamento"))}
                  <label>
                    {t("Vencimento")}
                    <input type="date" name="due" defaultValue={today} required />
                  </label>
                  <button type="submit">{t("Gerar cobrança")}</button>
                </form>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <section className="card" aria-label={t("Contas")}>
        <h2>{t("Contas")}</h2>
        {view.items.length === 0 ? (
          <p className="muted">{t("Nenhuma conta a receber.")}</p>
        ) : (
          <ul>
            {view.items.map((r) => {
              const balance = Number(r.total_cents) - Number(r.paid_cents);
              const rows = history.get(r.id) ?? [];
              const reversed = new Set(rows.filter((p) => p.reverses_id).map((p) => p.reverses_id));
              return (
                <li key={r.id}>
                  <strong>{r.title}</strong> · {t(kindLabel(r.kind))} · {r.customer_id ? (names.get(r.customer_id) ?? t("Cliente")) : t("Sem cliente")} ·{" "}
                  {t("Vence")} {dateOnly(r.due_on)} · {t(statusLabel(r.status, r.overdue))} · {formatMoney(r.paid_cents)} / {formatMoney(r.total_cents)}
                  {r.status === "open" || r.status === "partial" ? (
                    <form action={receivePayment} className="stack">
                      {hidden("tenant", account.id)}
                      {hidden("unit", unit.id)}
                      {hidden("receivable", r.id)}
                      {hidden("key", randomUUID())}
                      <label>
                        {t("Valor (R$)")}
                        <input name="amount" inputMode="decimal" required defaultValue={(balance / 100).toFixed(2).replace(".", ",")} />
                      </label>
                      <label>
                        {t("Meio")}
                        <select name="method" defaultValue="pix">
                          {METHODS.map((m) => (
                            <option key={m} value={m}>{t(methodLabel(m))}</option>
                          ))}
                        </select>
                      </label>
                      <label>
                        {t("Recebido em")}
                        <input type="date" name="on" defaultValue={today} max={today} required />
                      </label>
                      <button type="submit">{t("Registrar baixa")}</button>
                    </form>
                  ) : null}
                  {r.status === "open" ? (
                    <form action={cancelReceivable} className="inline">
                      {hidden("tenant", account.id)}
                      {hidden("unit", unit.id)}
                      {hidden("receivable", r.id)}
                      <button type="submit">{t("Cancelar cobrança")}</button>
                    </form>
                  ) : null}
                  {rows.length > 0 ? (
                    <ul>
                      {rows.map((p) => (
                        <li key={p.id}>
                          {dateOnly(p.received_on)} · {p.kind === "reversal" ? t("Estorno") : t("Baixa")} · {t(methodLabel(p.method))} · {formatMoney(p.amount_cents)}
                          {p.kind === "payment" && !reversed.has(p.id) ? (
                            <form action={reversePayment} className="inline">
                              {hidden("tenant", account.id)}
                              {hidden("unit", unit.id)}
                              {hidden("payment", p.id)}
                              {hidden("key", randomUUID())}
                              <button type="submit">{t("Estornar baixa")}</button>
                            </form>
                          ) : null}
                          {reversed.has(p.id) ? <> · {t("estornado")}</> : null}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </section>
      <section className="card" aria-label={t("Nova conta a receber")}>
        <h2>{t("Nova conta a receber")}</h2>
        <form action={openReceivable} className="stack">
          {hidden("tenant", account.id)}
          {hidden("unit", unit.id)}
          <label>
            {t("Descrição")}
            <input name="title" required minLength={2} maxLength={120} />
          </label>
          <label>
            {t("Tipo")}
            <select name="kind" defaultValue="charge">
              <option value="charge">{t("Cobrança")}</option>
              <option value="deposit">{t("Sinal")}</option>
            </select>
          </label>
          <label>
            {t("Valor (R$)")}
            <input name="amount" inputMode="decimal" required placeholder="0,00" />
          </label>
          <label>
            {t("Vencimento")}
            <input type="date" name="due" defaultValue={today} required />
          </label>
          <button type="submit">{t("Criar conta")}</button>
        </form>
      </section>
    </main>
  );
}
