import type { Metadata } from "next";
import { randomBytes } from "node:crypto";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { fiscalDocuments, paymentAttempts, providerAccounts, reconciliation } from "@/lib/data/payments";
import { receivablesView } from "@/lib/data/receivables";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import {
  ATTEMPT_METHODS,
  attemptMethodLabel,
  attemptStatusLabel,
  FISCAL_KINDS,
  fiscalKindLabel,
  fiscalStatusLabel,
  issueKindLabel,
  paymentsNotice,
  SIM_FISCAL_EVENTS,
  SIM_PAYMENT_EVENTS,
  SIM_SETTLEMENTS,
  simFiscalLabel,
  simPaymentLabel,
  simSettlementLabel,
} from "@/lib/payments-ui";
import { simulatorAvailable } from "@/lib/payments/simulate";
import { getT } from "@/lib/preferences.server";
import {
  cancelAttempt,
  cancelFiscal,
  createAttempt,
  disableAccount,
  registerSimulatorAccount,
  requestFiscal,
  resolveIssue,
  runSimulatorQueue,
  simulateFiscal,
  simulatePayment,
  simulateSettlement,
} from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Cobrança e conciliação · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const newKey = () => randomBytes(18).toString("base64url");
const when = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "UTC" });

export default async function CollectionPage({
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
  const message = paymentsNotice(one(query.aviso));
  if (!unit) {
    return (
      <main>
        <h1>{t("Cobrança e conciliação")}</h1>
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const accounts = await providerAccounts(account.id, unit.id);
  if (!accounts) {
    return (
      <main>
        <h1>{t("Cobrança e conciliação")}</h1>
        <p className="card">{t("Você não tem acesso ao financeiro desta unidade.")}</p>
      </main>
    );
  }
  const [attempts, recon, fiscal, receivables] = await Promise.all([
    paymentAttempts(account.id, unit.id),
    reconciliation(account.id, unit.id),
    fiscalDocuments(account.id, unit.id),
    receivablesView(account.id, unit.id, null),
  ]);
  const payAccount = accounts.find((a) => a.channel === "payments" && a.status === "active");
  const fiscalAccount = accounts.find((a) => a.channel === "fiscal" && a.status === "active");
  const sim = simulatorAvailable();
  const open = (receivables?.items ?? []).filter((r) => r.status === "open" || r.status === "partial").slice(0, 30);
  const hidden = (name: string, value: string) => <input type="hidden" name={name} value={value} />;
  const scope = (
    <>
      {hidden("tenant", account.id)}
      {hidden("unit", unit.id)}
    </>
  );
  const simPayAccount = sim && payAccount?.mode === "simulator" ? payAccount : undefined;
  const simFiscalAccount = sim && fiscalAccount?.mode === "simulator" ? fiscalAccount : undefined;
  return (
    <main>
      <h1>{t("Cobrança e conciliação")}</h1>
      <p className="muted">
        {account.name} · {unit.name} · <Link href={`/empresas/${account.id}/financeiro?unidade=${unit.id}`}>{t("Voltar ao financeiro")}</Link>
      </p>
      <p className="muted">{t("Ambiente de teste: nenhuma cobrança ou nota é real.")}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}

      <section className="card" aria-label={t("Contas de provedor")}>
        <h2>{t("Contas de provedor")}</h2>
        {accounts.length === 0 ? <p className="muted">{t("Nenhuma conta cadastrada.")}</p> : null}
        <ul>
          {accounts.map((a) => (
            <li key={a.id}>
              {a.channel === "payments" ? t("Pagamentos") : t("Fiscal")} · {a.provider} · {a.mode} · {a.status === "active" ? t("Ativa") : t("Desativada")}
              {a.status === "active" ? (
                <form action={disableAccount} className="inline">
                  {scope}
                  {hidden("account", a.id)}
                  <button type="submit">{t("Desativar")}</button>
                </form>
              ) : null}
            </li>
          ))}
        </ul>
        {(["payments", "fiscal"] as const).map((channel) => (
          <form key={channel} action={registerSimulatorAccount} className="inline">
            {scope}
            {hidden("channel", channel)}
            <button type="submit">{channel === "payments" ? t("Cadastrar simulador de pagamentos") : t("Cadastrar simulador fiscal")}</button>
          </form>
        ))}
      </section>

      <section className="card" aria-label={t("Cobranças")}>
        <h2>{t("Cobranças")}</h2>
        {payAccount && open.length > 0 ? (
          <ul>
            {open.map((r) => (
              <li key={r.id}>
                {r.title} · {r.installment_no}/{r.installments} · {formatMoney(Number(r.total_cents) - Number(r.paid_cents))}
                <form action={createAttempt} className="inline">
                  {scope}
                  {hidden("receivable", r.id)}
                  {hidden("account", payAccount.id)}
                  {hidden("key", newKey())}
                  <label>
                    {t("Forma")}
                    <select name="method" defaultValue="pix">
                      {ATTEMPT_METHODS.map((m) => (
                        <option key={m} value={m}>{t(attemptMethodLabel(m))}</option>
                      ))}
                    </select>
                  </label>
                  <button type="submit">{t("Gerar cobrança")}</button>
                </form>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">{payAccount ? t("Nenhuma parcela em aberto.") : t("Cadastre uma conta de pagamentos para cobrar.")}</p>
        )}
        {(attempts ?? []).length === 0 ? (
          <p className="muted">{t("Nenhuma cobrança gerada.")}</p>
        ) : (
          <ul>
            {(attempts ?? []).map((a) => (
              <li key={a.id}>
                {t(attemptMethodLabel(a.method))} · {formatMoney(a.amount_cents)} · <strong>{t(attemptStatusLabel(a.status))}</strong>
                {Number(a.fee_cents) > 0 ? ` · ${t("Taxa")} ${formatMoney(a.fee_cents)}` : ""}
                {Number(a.refunded_cents) > 0 ? ` · ${t("Reembolsado")} ${formatMoney(a.refunded_cents)}` : ""}
                {a.status === "confirmed" || a.status === "settled" ? ` · ${t("Líquido")} ${formatMoney(a.net_cents)}` : ""}
                {a.disputes.map((d) => (
                  <span key={d.external}> · {t("Contestação")} {d.status}</span>
                ))}
                {a.status === "created" || a.status === "pending" ? (
                  <form action={cancelAttempt} className="inline">
                    {scope}
                    {hidden("attempt", a.id)}
                    <button type="submit">{t("Cancelar cobrança")}</button>
                  </form>
                ) : null}
                {simPayAccount ? (
                  <form action={simulatePayment} className="inline">
                    {scope}
                    {hidden("account", simPayAccount.id)}
                    {hidden("attempt", a.id)}
                    <label>
                      {t("Simular")}
                      <select name="event" defaultValue="confirm">
                        {SIM_PAYMENT_EVENTS.map((e) => (
                          <option key={e} value={e}>{t(simPaymentLabel(e))}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      {t("Valor (opcional)")}
                      <input name="amount" inputMode="decimal" />
                    </label>
                    <button type="submit">{t("Aplicar")}</button>
                  </form>
                ) : null}
                {simPayAccount && a.status === "confirmed" ? (
                  <form action={simulateSettlement} className="inline">
                    {scope}
                    {hidden("account", simPayAccount.id)}
                    {hidden("attempt", a.id)}
                    <label>
                      {t("Repasse")}
                      <select name="event" defaultValue="ok">
                        {SIM_SETTLEMENTS.map((e) => (
                          <option key={e} value={e}>{t(simSettlementLabel(e))}</option>
                        ))}
                      </select>
                    </label>
                    <button type="submit">{t("Simular repasse")}</button>
                  </form>
                ) : null}
              </li>
            ))}
          </ul>
        )}
        {simPayAccount ? (
          <form action={runSimulatorQueue}>
            {scope}
            {hidden("account", simPayAccount.id)}
            <button type="submit">{t("Processar fila agora")}</button>
          </form>
        ) : null}
      </section>

      <section className="card" aria-label={t("Conciliação")}>
        <h2>{t("Conciliação")}</h2>
        <p>{t("Confirmado e sem repasse")}: <strong>{formatMoney(recon?.confirmed_unsettled_cents ?? 0)}</strong></p>
        <p>{t("Repassado (líquido)")}: <strong>{formatMoney(recon?.settled_net_cents ?? 0)}</strong></p>
        <p>{t("Eventos não processados")}: <strong>{Number(recon?.dead_events ?? 0)}</strong></p>
        {(recon?.open_issues ?? []).length === 0 ? (
          <p role="status" className="ok">{t("Nenhuma pendência de conciliação.")}</p>
        ) : (
          <ul>
            {(recon?.open_issues ?? []).map((i) => (
              <li key={i.id}>
                <strong>{t(issueKindLabel(i.kind))}</strong> · {when.format(new Date(i.created_at))}
                <form action={resolveIssue} className="inline">
                  {scope}
                  {hidden("issue", i.id)}
                  <label>
                    {t("Como foi resolvido")}
                    <input name="resolution" maxLength={500} required />
                  </label>
                  <button type="submit">{t("Resolver")}</button>
                </form>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card" aria-label={t("Notas fiscais")}>
        <h2>{t("Notas fiscais")}</h2>
        {fiscalAccount && open.length > 0 ? (
          <ul>
            {open.map((r) => (
              <li key={r.id}>
                {r.title} · {r.installment_no}/{r.installments}
                <form action={requestFiscal} className="inline">
                  {scope}
                  {hidden("receivable", r.id)}
                  {hidden("account", fiscalAccount.id)}
                  {hidden("key", newKey())}
                  <label>
                    {t("Tipo")}
                    <select name="kind" defaultValue="nfse">
                      {FISCAL_KINDS.map((k) => (
                        <option key={k} value={k}>{t(fiscalKindLabel(k))}</option>
                      ))}
                    </select>
                  </label>
                  <button type="submit">{t("Emitir nota")}</button>
                </form>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">{fiscalAccount ? t("Nenhuma parcela em aberto.") : t("Cadastre uma conta fiscal para emitir notas.")}</p>
        )}
        {(fiscal ?? []).length === 0 ? (
          <p className="muted">{t("Nenhuma nota emitida.")}</p>
        ) : (
          <ul>
            {(fiscal ?? []).map((d) => (
              <li key={d.id}>
                {t(fiscalKindLabel(d.kind))} · <strong>{t(fiscalStatusLabel(d.status))}</strong>
                {d.number ? ` · ${t("Número")} ${d.number}/${d.series ?? ""}` : ""}
                {d.reject_message ? ` · ${d.reject_message}` : ""}
                <ul>
                  {d.history.map((h, n) => (
                    <li key={n}>{t(fiscalStatusLabel(h.to))} · {when.format(new Date(h.at))}</li>
                  ))}
                </ul>
                {d.status === "authorized" ? (
                  <form action={cancelFiscal} className="inline">
                    {scope}
                    {hidden("document", d.id)}
                    <label>
                      {t("Motivo do cancelamento (mín. 15 caracteres)")}
                      <input name="reason" minLength={15} maxLength={255} required />
                    </label>
                    <button type="submit">{t("Cancelar nota")}</button>
                  </form>
                ) : null}
                {simFiscalAccount ? (
                  <form action={simulateFiscal} className="inline">
                    {scope}
                    {hidden("account", simFiscalAccount.id)}
                    {hidden("document", d.id)}
                    <label>
                      {t("Simular")}
                      <select name="event" defaultValue="authorize">
                        {SIM_FISCAL_EVENTS.map((e) => (
                          <option key={e} value={e}>{t(simFiscalLabel(e))}</option>
                        ))}
                      </select>
                    </label>
                    <button type="submit">{t("Aplicar")}</button>
                  </form>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
