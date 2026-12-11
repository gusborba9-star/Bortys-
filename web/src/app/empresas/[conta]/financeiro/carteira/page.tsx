import type { Metadata } from "next";
import { randomUUID } from "node:crypto";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { customers as customerList } from "@/lib/data/customers";
import { customerNames } from "@/lib/data/operations";
import { receivablePayments, receivablesView } from "@/lib/data/receivables";
import { customerWallet, serviceItems, walletAlerts, walletIntegrity } from "@/lib/data/wallet";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { entryLabel, kindLabel, KINDS, restrictionLabel, RESTRICTIONS, situationLabel, walletNotice } from "@/lib/wallet";
import { applyToReceivable, cancelInstrument, consumeUnits, createInstrument, undoMovement } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Carteira do cliente · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const day = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "UTC" });
const dateOnly = (iso: string) => day.format(new Date(`${iso}T00:00:00Z`));

export default async function WalletPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; aviso?: string | string[]; cliente?: string | string[]; busca?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const unit = account.units.find((u) => u.id === one(query.unidade)) ?? account.units[0];
  const message = walletNotice(one(query.aviso));
  if (!unit) {
    return (
      <main>
        <h1>{t("Carteira do cliente")}</h1>
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const alerts = await walletAlerts(account.id, unit.id);
  if (!alerts) {
    return (
      <main>
        <h1>{t("Carteira do cliente")}</h1>
        <p className="card">{t("Você não tem acesso ao financeiro desta unidade.")}</p>
      </main>
    );
  }
  const integrity = await walletIntegrity(account.id, unit.id);
  const customerId = isUuid(one(query.cliente)) ? (one(query.cliente) as string) : null;
  const wallet = customerId ? await customerWallet(account.id, unit.id, customerId) : null;
  const term = one(query.busca) ?? "";
  const found = customerId ? null : term ? await customerList(account.id, term) : null;
  const names = await customerNames(account.id, [
    ...(customerId ? [customerId] : []),
    ...alerts.expiring.map((x) => x.customer_id),
    ...alerts.low_balance.map((x) => x.customer_id),
    ...alerts.idle.map((x) => x.customer_id),
  ]);
  const hidden = (name: string, value: string) => <input type="hidden" name={name} value={value} />;
  const who = (id: string) => names.get(id) ?? t("Cliente");
  const receivables = customerId ? ((await receivablesView(account.id, unit.id, null))?.items ?? []).filter((r) => r.customer_id === customerId) : [];
  const payable = receivables.filter((r) => r.status === "open" || r.status === "partial");
  const appliedPayments = (
    await Promise.all(
      receivables
        .filter((r) => Number(r.paid_cents) > 0)
        .slice(0, 30)
        .map(async (r) => ({ receivable: r, payments: await receivablePayments(account.id, unit.id, r.id) })),
    )
  ).flatMap(({ receivable, payments }) => {
    const reversed = new Set(payments.filter((p) => p.reverses_id).map((p) => p.reverses_id));
    return payments.filter((p) => p.kind === "payment" && p.method === "wallet" && !reversed.has(p.id)).map((p) => ({ receivable, payment: p }));
  });
  const services = wallet ? await serviceItems(account.id) : [];
  const consumed = wallet
    ? wallet.entries.filter((e) => e.kind === "consume" && !wallet.entries.some((x) => x.kind === "reverse" && x.ref_id === e.id)).slice(0, 20)
    : [];
  const money = (i: { measure: string }, v: number | string) => (i.measure === "money" ? formatMoney(v) : `${v} ${t("unidades")}`);
  const measureOf = new Map((wallet?.instruments ?? []).map((i) => [i.id, i.measure] as const));
  const amountOf = (e: { instrument_id: string; amount: number | string }) => money({ measure: measureOf.get(e.instrument_id) ?? "units" }, e.amount);
  const back = `/empresas/${account.id}/financeiro?unidade=${unit.id}`;
  return (
    <main>
      <h1>{t("Carteira do cliente")}</h1>
      <p className="muted">
        {account.name} · {unit.name} · <Link href={back}>{t("Voltar ao financeiro")}</Link>
      </p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {!customerId ? (
        <>
          <form method="get" className="stack">
            {hidden("unidade", unit.id)}
            <label>
              {t("Buscar cliente")}
              <input name="busca" defaultValue={term} maxLength={80} />
            </label>
            <button type="submit">{t("Buscar")}</button>
          </form>
          {found ? (
            <ul>
              {found.rows
                .filter((c) => c.status !== "erased")
                .map((c) => (
                  <li key={c.id}>
                    <Link href={`/empresas/${account.id}/financeiro/carteira?unidade=${unit.id}&cliente=${c.id}`}>{c.name}</Link>
                  </li>
                ))}
            </ul>
          ) : null}
          <section className="card" aria-label={t("Sinais da carteira")}>
            <h2>{t("Sinais da carteira")}</h2>
            <h3>{t("Vencem em até 30 dias")}</h3>
            {alerts.expiring.length === 0 ? <p className="muted">{t("Nada por vencer.")}</p> : (
              <ul>
                {alerts.expiring.map((x) => (
                  <li key={x.id}>
                    <Link href={`/empresas/${account.id}/financeiro/carteira?unidade=${unit.id}&cliente=${x.customer_id}`}>{who(x.customer_id)}</Link> · {x.title} · {t("vence")} {dateOnly(x.valid_until)}
                  </li>
                ))}
              </ul>
            )}
            <h3>{t("Saldo baixo")}</h3>
            {alerts.low_balance.length === 0 ? <p className="muted">{t("Nenhum saldo baixo.")}</p> : (
              <ul>
                {alerts.low_balance.map((x) => (
                  <li key={x.id}>
                    <Link href={`/empresas/${account.id}/financeiro/carteira?unidade=${unit.id}&cliente=${x.customer_id}`}>{who(x.customer_id)}</Link> · {x.title}
                  </li>
                ))}
              </ul>
            )}
            <h3>{t("Saldo parado há mais de 90 dias")}</h3>
            {alerts.idle.length === 0 ? <p className="muted">{t("Nenhum saldo parado.")}</p> : (
              <ul>
                {alerts.idle.map((x) => (
                  <li key={x.id}>
                    <Link href={`/empresas/${account.id}/financeiro/carteira?unidade=${unit.id}&cliente=${x.customer_id}`}>{who(x.customer_id)}</Link> · {x.title}
                  </li>
                ))}
              </ul>
            )}
          </section>
          {integrity ? (
            <p role="status" className={integrity.inconsistent.length + integrity.payments_inconsistent.length === 0 ? "ok" : "error"}>
              {integrity.inconsistent.length + integrity.payments_inconsistent.length === 0
                ? `${t("Conferência interna: tudo confere")} (${integrity.checked})`
                : `${t("Conferência interna: divergências")} ${integrity.inconsistent.length + integrity.payments_inconsistent.length}/${integrity.checked}`}
            </p>
          ) : null}
        </>
      ) : !wallet ? (
        <p className="card">{t("Cliente não encontrado nesta empresa.")}</p>
      ) : (
        <>
          <p>
            <Link href={`/empresas/${account.id}/financeiro/carteira?unidade=${unit.id}`}>{t("Outro cliente")}</Link> · <strong>{who(customerId)}</strong>
          </p>
          <section className="card" aria-label={t("Saldos")}>
            <h2>{t("Saldos disponíveis")}</h2>
            <p>
              {t("Em dinheiro")}: <strong>{formatMoney(wallet.totals.money_available_cents)}</strong> · {t("Em unidades de pacote")}: <strong>{wallet.totals.units_available}</strong>
            </p>
            {wallet.instruments.length === 0 ? <p className="muted">{t("Este cliente não tem nada na carteira.")}</p> : (
              <ul>
                {wallet.instruments.map((i) => (
                  <li key={i.id}>
                    {t(kindLabel(i.kind))} · {i.title} · {t("disponível")} <strong>{money(i, i.available)}</strong> {t("de")} {money(i, i.initial_amount)}
                    {Number(i.held) > 0 ? ` · ${t("reservado")} ${money(i, i.held)}` : ""}
                    {i.valid_until ? ` · ${t("vence")} ${dateOnly(i.valid_until)}` : ""}
                    {i.restricted_to ? ` · ${t(restrictionLabel(i.restricted_to))}` : ""}
                    {i.service_name ? ` · ${i.service_name}` : ""} · <strong>{t(situationLabel(i.situation))}</strong>
                    {i.status === "active" && i.measure === "units" && Number(i.available) > 0 ? (
                      <form action={consumeUnits} className="stack">
                        {hidden("tenant", account.id)}{hidden("unit", unit.id)}{hidden("customer", customerId)}{hidden("instrument", i.id)}{hidden("key", randomUUID())}
                        <label>
                          {t("Unidades usadas")}
                          <input name="units" inputMode="numeric" defaultValue="1" required />
                        </label>
                        <button type="submit">{t("Usar do pacote")}</button>
                      </form>
                    ) : null}
                    {i.origin !== "purchase" && Number(i.balance) === Number(i.initial_amount) && i.status === "active" ? (
                      <form action={cancelInstrument} className="stack">
                        {hidden("tenant", account.id)}{hidden("unit", unit.id)}{hidden("customer", customerId)}{hidden("instrument", i.id)}
                        <label>
                          {t("Motivo")}
                          <input name="reason" minLength={3} maxLength={200} required />
                        </label>
                        <button type="submit">{t("Cancelar instrumento")}</button>
                      </form>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </section>
          {payable.length > 0 && wallet.instruments.some((i) => i.measure === "money" && i.situation === "active" && Number(i.available) > 0) ? (
            <section className="card" aria-label={t("Pagar com a carteira")}>
              <h2>{t("Pagar uma conta com a carteira")}</h2>
              <form action={applyToReceivable} className="stack">
                {hidden("tenant", account.id)}{hidden("unit", unit.id)}{hidden("customer", customerId)}{hidden("key", randomUUID())}
                <label>
                  {t("Saldo")}
                  <select name="instrument" required>
                    {wallet.instruments.filter((i) => i.measure === "money" && i.situation === "active" && Number(i.available) > 0).map((i) => (
                      <option key={i.id} value={i.id}>{t(kindLabel(i.kind))} · {i.title} · {formatMoney(i.available)}</option>
                    ))}
                  </select>
                </label>
                <label>
                  {t("Conta")}
                  <select name="receivable" required>
                    {payable.map((r) => (
                      <option key={r.id} value={r.id}>{r.title} · {formatMoney(Number(r.total_cents) - Number(r.paid_cents))}</option>
                    ))}
                  </select>
                </label>
                <label>
                  {t("Valor")}
                  <input name="amount" inputMode="decimal" required />
                </label>
                <button type="submit">{t("Usar saldo")}</button>
              </form>
            </section>
          ) : null}
          <section className="card" aria-label={t("Novo item")}>
            <h2>{t("Lançar na carteira")}</h2>
            <p className="muted">{t("Compras pagas (crédito, pacote, sinal) nascem na cobrança; aqui ficam as cortesias e os créditos de estorno, sempre com motivo.")}</p>
            <form action={createInstrument} className="stack">
              {hidden("tenant", account.id)}{hidden("unit", unit.id)}{hidden("customer", customerId)}{hidden("key", randomUUID())}
              <label>
                {t("Tipo")}
                <select name="kind" defaultValue="credit">
                  {KINDS.map((k) => (
                    <option key={k} value={k}>{t(kindLabel(k))}</option>
                  ))}
                </select>
              </label>
              <label>
                {t("Título")}
                <input name="title" minLength={2} maxLength={120} required />
              </label>
              <label>
                {t("Valor (ou unidades, no pacote)")}
                <input name="amount" inputMode="decimal" required />
              </label>
              <label>
                {t("O vale cobre")}
                <select name="restricted_to" defaultValue="">
                  <option value="">—</option>
                  {RESTRICTIONS.map((r) => (
                    <option key={r} value={r}>{t(restrictionLabel(r))}</option>
                  ))}
                </select>
              </label>
              <label>
                {t("Serviço do pacote")}
                <select name="catalog_item" defaultValue="">
                  <option value="">—</option>
                  {services.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              </label>
              <label>
                {t("Validade")}
                <input type="date" name="valid_until" />
              </label>
              <label>
                {t("Motivo")}
                <input name="reason" minLength={3} maxLength={200} required />
              </label>
              <button type="submit">{t("Lançar")}</button>
            </form>
          </section>
          {appliedPayments.length + consumed.length > 0 ? (
            <section className="card" aria-label={t("Desfazer usos")}>
              <h2>{t("Desfazer usos")}</h2>
              <ul>
                {appliedPayments.map(({ receivable, payment }) => (
                  <li key={payment.id}>
                    {receivable.title} · {formatMoney(payment.amount_cents)} · {dateOnly(payment.received_on)}
                    <form action={undoMovement} className="stack">
                      {hidden("tenant", account.id)}{hidden("unit", unit.id)}{hidden("customer", customerId)}{hidden("payment", payment.id)}{hidden("key", randomUUID())}
                      <label>
                        {t("Motivo")}
                        <input name="reason" minLength={3} maxLength={200} required />
                      </label>
                      <button type="submit">{t("Estornar uso")}</button>
                    </form>
                  </li>
                ))}
                {consumed.map((e) => (
                  <li key={e.id}>
                    {t(entryLabel(e.kind))} · {amountOf(e)} · {dateOnly(e.created_at.slice(0, 10))}
                    <form action={undoMovement} className="stack">
                      {hidden("tenant", account.id)}{hidden("unit", unit.id)}{hidden("customer", customerId)}{hidden("entry", e.id)}{hidden("key", randomUUID())}
                      <label>
                        {t("Motivo")}
                        <input name="reason" minLength={3} maxLength={200} required />
                      </label>
                      <button type="submit">{t("Estornar uso")}</button>
                    </form>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
          <section className="card" aria-label={t("Histórico")}>
            <h2>{t("Histórico de movimentos")}</h2>
            {wallet.entries.length === 0 ? <p className="muted">{t("Nenhum movimento.")}</p> : (
              <ul>
                {wallet.entries.map((e) => (
                  <li key={e.id}>
                    {dateOnly(e.created_at.slice(0, 10))} · {t(entryLabel(e.kind))} · {amountOf(e)}
                    {e.reason ? ` · ${e.reason}` : ""}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </main>
  );
}
