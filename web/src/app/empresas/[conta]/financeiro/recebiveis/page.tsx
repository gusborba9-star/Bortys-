import type { Metadata } from "next";
import { randomUUID } from "node:crypto";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { customers as customerList } from "@/lib/data/customers";
import { customerNames } from "@/lib/data/operations";
import { approvedQuotes, receivableHistory, receivablePayments, receivablesIntegrity, receivablesReport, receivablesView } from "@/lib/data/receivables";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import {
  AGING,
  agingLabel,
  bpsPercent,
  eventLabel,
  kindLabel,
  MAX_INSTALLMENTS,
  METHODS,
  methodLabel,
  receivableNotice,
  STATUS_FILTERS,
  statusFilter,
  statusLabel,
  STEPS,
} from "@/lib/receivables";
import { LinkMaker } from "../../links/link-maker";
import { cancelReceivable, openReceivable, receivePayment, rescheduleReceivable, reversePayment } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Contas a receber · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const day = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "UTC" });
const dateOnly = (iso: string) => day.format(new Date(`${iso}T00:00:00Z`));
const stepLabel = (s: string) => (s === "weekly" ? "A cada 7 dias" : s === "biweekly" ? "A cada 15 dias" : "Todo mês");

export default async function ReceivablesPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; aviso?: string | string[]; situacao?: string | string[]; cliente?: string | string[] }>;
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
  const report = await receivablesReport(account.id, unit.id);
  const integrity = await receivablesIntegrity(account.id, unit.id);
  const names = await customerNames(account.id, [...report.top_overdue.map((c) => c.customer_id), ...view.items.flatMap((i) => (i.customer_id ? [i.customer_id] : [])), ...toBill.map((q) => q.customer_id)]);
  // lista para a conta avulsa: busca por nome, e-mail ou telefone (até 100 por vez)
  const customerTerm = one(query.cliente) ?? "";
  const picked = await customerList(account.id, customerTerm);
  const pickable = picked.rows.filter((c) => c.status !== "erased");
  const withPayments = view.items.filter((i) => Number(i.paid_cents) > 0).slice(0, 50);
  const history = new Map(await Promise.all(withPayments.map(async (i) => [i.id, await receivablePayments(account.id, unit.id, i.id)] as const)));
  const shown = view.items.slice(0, 30);
  const events = new Map(await Promise.all(shown.map(async (i) => [i.id, await receivableHistory(account.id, unit.id, i.id)] as const)));
  const today = view.today;
  const hidden = (name: string, value: string) => <input type="hidden" name={name} value={value} />;
  return (
    <main>
      <h1>{t("Contas a receber")}</h1>
      <p><Link href={`/empresas/${account.id}/links?unidade=${unit.id}`}>{t("Links e documentos")}</Link></p>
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
      <section className="card" aria-label={t("Relatório de recebíveis")}>
        <h2>{t("Relatório de recebíveis")}</h2>
        <p>{t("Inadimplência")}: <strong>{bpsPercent(report.overdue_bps)}</strong> · {t("Em aberto")}: {formatMoney(report.open_cents)}</p>
        <ul>
          {AGING.map((k) => (
            <li key={k}>{t(agingLabel(k))}: {formatMoney(report.aging[k] ?? 0)}</li>
          ))}
        </ul>
        <p>{t("Recebido nos últimos 30 dias")}: <strong>{formatMoney(report.received_cents)}</strong></p>
        <ul>
          {METHODS.filter((m) => report.received_by_method[m] !== undefined).map((m) => (
            <li key={m}>{t(methodLabel(m))}: {formatMoney(report.received_by_method[m] ?? 0)}</li>
          ))}
        </ul>
        <p role="status" className={integrity.inconsistent.length === 0 ? "ok" : "error"}>
          {integrity.inconsistent.length === 0
            ? `${t("Conferência interna: tudo confere")} (${integrity.checked})`
            : `${t("Conferência interna: parcelas com divergência")} ${integrity.inconsistent.length}/${integrity.checked}`}
        </p>
        {report.top_overdue.length > 0 ? (
          <>
            <h3>{t("Maiores valores em atraso")}</h3>
            <ul>
              {report.top_overdue.map((c) => (
                <li key={c.customer_id}>{names.get(c.customer_id) ?? t("Cliente")}: {formatMoney(c.cents)} · {c.installments} {t("parcelas")}</li>
              ))}
            </ul>
          </>
        ) : null}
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
                  <label>
                    {t("Parcelas")}
                    <input type="number" name="installments" min={1} max={MAX_INSTALLMENTS} defaultValue={1} required />
                  </label>
                  <label>
                    {t("Intervalo")}
                    <select name="step" defaultValue="monthly">
                      {STEPS.map((x) => (
                        <option key={x} value={x}>{t(stepLabel(x))}</option>
                      ))}
                    </select>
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
                  <strong>{r.title}</strong>
                  {r.installments > 1 ? <> · {t("Parcela")} {r.installment_no}/{r.installments}</> : null} · {t(kindLabel(r.kind))} · {r.customer_id ? (names.get(r.customer_id) ?? t("Cliente")) : t("Sem cliente")} ·{" "}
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
                  {r.status === "open" || r.status === "partial" ? (
                    <details>
                      <summary>{t("Link de cobrança")}</summary>
                      <LinkMaker tenant={account.id} unit={unit.id} subject={r.id} kind="charge_payment" company={account.name} days={7} partial customer={r.customer_id} />
                    </details>
                  ) : null}
                  {r.status === "open" || r.status === "partial" ? (
                    <form action={rescheduleReceivable} className="inline">
                      {hidden("tenant", account.id)}
                      {hidden("unit", unit.id)}
                      {hidden("receivable", r.id)}
                      <label>
                        {t("Novo vencimento")}
                        <input type="date" name="due" defaultValue={r.due_on} required />
                      </label>
                      <label>
                        {t("Motivo")}
                        <input name="reason" required minLength={3} maxLength={200} />
                      </label>
                      <button type="submit">{t("Alterar vencimento")}</button>
                    </form>
                  ) : null}
                  {r.status === "open" ? (
                    <form action={cancelReceivable} className="inline">
                      {hidden("tenant", account.id)}
                      {hidden("unit", unit.id)}
                      {hidden("receivable", r.id)}
                      <label>
                        {t("Motivo")}
                        <input name="reason" required minLength={3} maxLength={200} />
                      </label>
                      <button type="submit">{t("Cancelar cobrança")}</button>
                    </form>
                  ) : null}
                  {r.status === "open" && r.installments > 1 ? (
                    <form action={cancelReceivable} className="inline">
                      {hidden("tenant", account.id)}
                      {hidden("unit", unit.id)}
                      {hidden("plan", r.plan_id)}
                      <label>
                        {t("Motivo")}
                        <input name="reason" required minLength={3} maxLength={200} />
                      </label>
                      <button type="submit">{t("Cancelar todas as parcelas")}</button>
                    </form>
                  ) : null}
                  {r.status === "cancelled" && r.cancel_reason ? <p className="muted">{t("Motivo")}: {r.cancel_reason}</p> : null}
                  {rows.length > 0 ? (
                    <ul>
                      {rows.map((p) => (
                        <li key={p.id}>
                          {dateOnly(p.received_on)} · {p.kind === "reversal" ? t("Estorno") : t("Recebimento")} · {t(methodLabel(p.method))} · {formatMoney(p.amount_cents)}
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
                  {(events.get(r.id) ?? []).length > 0 ? (
                    <details>
                      <summary>{t("Histórico")}</summary>
                      <ol>
                        {(events.get(r.id) ?? []).map((e, n) => (
                          <li key={n}>
                            {dateOnly(e.created_at.slice(0, 10))} · {t(eventLabel(e.kind))}
                            {e.amount_cents !== null ? <> · {formatMoney(e.amount_cents)}</> : null}
                            {e.due_before && e.due_after ? <> · {dateOnly(e.due_before)} → {dateOnly(e.due_after)}</> : null}
                            {e.reason ? <> · {e.reason}</> : null}
                          </li>
                        ))}
                      </ol>
                    </details>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </section>
      <section className="card" aria-label={t("Nova conta a receber")}>
        <h2>{t("Nova conta a receber")}</h2>
        <form method="get" className="row" role="search" aria-label={t("Buscar cliente")}>
          {hidden("unidade", unit.id)}
          {query.situacao ? hidden("situacao", one(query.situacao) ?? "") : null}
          <input name="cliente" defaultValue={customerTerm} maxLength={80} placeholder={t("Buscar cliente")} aria-label={t("Buscar cliente")} />
          <button type="submit">{t("Buscar")}</button>
        </form>
        <form action={openReceivable} className="stack">
          {hidden("tenant", account.id)}
          {hidden("unit", unit.id)}
          <label>
            {t("Descrição")}
            <input name="title" required minLength={2} maxLength={120} />
          </label>
          <label>
            {t("Cliente (opcional)")}
            <select name="customer" defaultValue="">
              <option value="">{t("Sem cliente")}</option>
              {pickable.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
            {picked.more ? <small>{t("Há mais clientes; refine a busca.")}</small> : null}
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
            {t("Primeiro vencimento")}
            <input type="date" name="due" defaultValue={today} required />
          </label>
          <label>
            {t("Parcelas")}
            <input type="number" name="installments" min={1} max={MAX_INSTALLMENTS} defaultValue={1} required />
          </label>
          <label>
            {t("Intervalo")}
            <select name="step" defaultValue="monthly">
              {STEPS.map((x) => (
                <option key={x} value={x}>{t(stepLabel(x))}</option>
              ))}
            </select>
          </label>
          <button type="submit">{t("Criar conta")}</button>
        </form>
      </section>
    </main>
  );
}
