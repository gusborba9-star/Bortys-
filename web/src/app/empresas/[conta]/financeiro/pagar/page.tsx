import type { Metadata } from "next";
import Link from "next/link";
import { randomUUID } from "node:crypto";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { payablesIntegrity, payablesReport, payablesView, purchasingOverview } from "@/lib/data/purchasing";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { PAY_METHODS, payMethodLabel, payableStatusLabel, purchasingNotice } from "@/lib/purchasing";
import { statusFilter } from "@/lib/receivables";
import { billReceipt, cancelPayable, openManualPayable, payPayable, reversePayablePayment } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Contas a pagar · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const day = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "UTC" });
const fmt = (iso: string) => day.format(new Date(`${iso}T00:00:00Z`));
const AGING = ["not_due", "d1_30", "d31_60", "d61_90", "d90_plus"] as const;

export default async function PayablesPage({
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
  const message = purchasingNotice(one(query.aviso));
  const filter = statusFilter(one(query.situacao));
  const heading = <h1>{t("Contas a pagar")}</h1>;
  if (!unit) {
    return (
      <main>
        {heading}
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const view = await payablesView(account.id, unit.id, filter);
  if (!view) {
    return (
      <main>
        {heading}
        <p className="card">{t("Você não tem acesso ao financeiro desta unidade.")}</p>
      </main>
    );
  }
  const [report, integrity, purchasing] = await Promise.all([
    payablesReport(account.id, unit.id),
    payablesIntegrity(account.id, unit.id),
    purchasingOverview(account.id, unit.id),
  ]);
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={account.id} />
      <input type="hidden" name="unit" value={unit.id} />
    </>
  );
  const suppliers = purchasing?.suppliers ?? [];
  const today = view.today;
  const base = `/empresas/${account.id}`;
  const broken = integrity.balance_mismatches + integrity.ledger_mismatches + integrity.stock_mismatches;
  return (
    <main>
      {heading}
      <p className="muted">
        {account.name} · {unit.name} · <Link href={`${base}/financeiro?unidade=${unit.id}`}>{t("Voltar ao financeiro")}</Link> ·{" "}
        <Link href={`${base}/estoque/compras?unidade=${unit.id}`}>{t("Compras")}</Link> ·{" "}
        <Link href={`${base}/financeiro/caixa?unidade=${unit.id}`}>{t("Caixa")}</Link>
      </p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {broken > 0 ? <p role="alert" className="error">{t("A conferência encontrou divergência entre contas, lançamentos e estoque.")}</p> : null}
      <section className="card" aria-label={t("Resumo das contas a pagar")}>
        <h2>{t("Resumo")}</h2>
        <p>{t("A pagar")}: <strong>{formatMoney(view.summary.to_pay_cents)}</strong></p>
        <p>{t("Em atraso")}: <strong>{formatMoney(view.summary.overdue_cents)}</strong></p>
        <p>{t("Vence em 7 dias")}: <strong>{formatMoney(view.summary.due_7_cents)}</strong> · {t("em 30 dias")}: <strong>{formatMoney(view.summary.due_30_cents)}</strong></p>
        <p>{t("Pago")}: <strong>{formatMoney(view.summary.paid_cents)}</strong></p>
      </section>

      {view.unbilled.length > 0 ? (
        <section className="card" aria-label={t("Recebido sem conta a pagar")}>
          <h2>{t("Recebido sem conta a pagar")}</h2>
          {view.unbilled.map((r) => {
            const total = r.invoice_total_cents ?? r.goods_cents;
            return (
              <form key={r.id} action={billReceipt} className="stack" aria-label={`${r.supplier_name} ${formatMoney(total)}`}>
                {hidden}
                <input type="hidden" name="receipt" value={r.id} />
                <p>
                  <strong>{r.supplier_name}</strong> · {fmt(r.received_on)} {r.invoice_number ? `· ${t("NF")} ${r.invoice_number}` : ""} ·{" "}
                  {formatMoney(total)}
                  {r.invoice_total_cents !== null && Number(r.invoice_total_cents) !== Number(r.goods_cents) ? (
                    <> · {t("nota difere das mercadorias em")} {formatMoney(Number(r.invoice_total_cents) - Number(r.goods_cents))}</>
                  ) : null}
                  {Number(r.variance_cents) !== 0 ? <> · {t("variação de preço")} {formatMoney(r.variance_cents)}</> : null}
                </p>
                <label>
                  {t("Parcelas")}
                  <input name="installments" inputMode="numeric" defaultValue="1" />
                </label>
                <label>
                  {t("Primeiro vencimento")}
                  <input type="date" name="first" />
                </label>
                <button type="submit">{t("Lançar contas a pagar")}</button>
              </form>
            );
          })}
        </section>
      ) : null}

      <section className="card" aria-label={t("Contas")}>
        <h2>{t("Contas")}</h2>
        <form method="get" className="stack">
          <input type="hidden" name="unidade" value={unit.id} />
          <label>
            {t("Situação")}
            <select name="situacao" defaultValue={filter ?? ""}>
              <option value="">{t("Todas")}</option>
              {["open", "partial", "overdue", "paid", "cancelled"].map((s) => (
                <option key={s} value={s}>{t(payableStatusLabel(s === "overdue" ? "open" : s, s === "overdue"))}</option>
              ))}
            </select>
          </label>
          <button type="submit">{t("Filtrar")}</button>
        </form>
        {view.items.length === 0 ? <p className="muted">{t("Nenhuma conta a pagar.")}</p> : null}
        <ul>
          {view.items.map((p) => {
            const balance = Number(p.total_cents) - Number(p.paid_cents);
            const live = p.status === "open" || p.status === "partial";
            return (
              <li key={p.id}>
                <strong>{p.title}</strong>
                {p.installments > 1 ? ` ${p.installment_no}/${p.installments}` : ""} · {fmt(p.due_on)} · {formatMoney(p.total_cents)} ·{" "}
                {t(payableStatusLabel(p.status, p.overdue))}
                {Number(p.paid_cents) > 0 ? <> · {t("pago")} {formatMoney(p.paid_cents)}</> : null}
                {live ? (
                  <form action={payPayable} className="stack" aria-label={t("Registrar pagamento")}>
                    {hidden}
                    <input type="hidden" name="payable" value={p.id} />
                    <input type="hidden" name="key" value={randomUUID()} />
                    <label>
                      {t("Valor (R$)")}
                      <input name="amount" inputMode="decimal" defaultValue={(balance / 100).toFixed(2).replace(".", ",")} required />
                    </label>
                    <label>
                      {t("Forma")}
                      <select name="method" defaultValue="pix">
                        {PAY_METHODS.map((m) => (
                          <option key={m} value={m}>{t(payMethodLabel(m))}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      {t("Data do pagamento")}
                      <input type="date" name="on" defaultValue={today} max={today} required />
                    </label>
                    <button type="submit">{t("Registrar pagamento")}</button>
                  </form>
                ) : null}
                {p.payments.map((pp) => (
                  <div key={pp.id}>
                    {pp.kind === "payment" ? t("Pagamento") : t("Estorno")} · {formatMoney(pp.amount_cents)} · {fmt(pp.paid_on)} · {t(payMethodLabel(pp.method))}
                    {pp.kind === "payment" && !p.payments.some((x) => x.reverses_id === pp.id) ? (
                      <form action={reversePayablePayment}>
                        {hidden}
                        <input type="hidden" name="payment" value={pp.id} />
                        <input type="hidden" name="key" value={randomUUID()} />
                        <button type="submit">{t("Estornar pagamento")}</button>
                      </form>
                    ) : null}
                  </div>
                ))}
                {live && Number(p.paid_cents) === 0 ? (
                  <form action={cancelPayable} className="stack">
                    {hidden}
                    <input type="hidden" name="payable" value={p.id} />
                    <label>
                      {t("Motivo")}
                      <input name="reason" minLength={3} maxLength={200} required />
                    </label>
                    <button type="submit">{t("Cancelar conta")}</button>
                  </form>
                ) : null}
              </li>
            );
          })}
        </ul>
        <form action={openManualPayable} className="stack" aria-label={t("Nova conta a pagar")}>
          <h3>{t("Nova conta a pagar")}</h3>
          {hidden}
          <label>
            {t("Descrição")}
            <input name="title" minLength={2} maxLength={120} required />
          </label>
          <label>
            {t("Valor (R$)")}
            <input name="amount" inputMode="decimal" required />
          </label>
          <label>
            {t("Vencimento")}
            <input type="date" name="due" defaultValue={today} required />
          </label>
          {suppliers.length > 0 ? (
            <label>
              {t("Fornecedor (opcional)")}
              <select name="supplier" defaultValue="">
                <option value="">—</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </label>
          ) : null}
          <button type="submit">{t("Criar conta a pagar")}</button>
        </form>
      </section>

      <section className="card" aria-label={t("Envelhecimento das contas a pagar")}>
        <h2>{t("Envelhecimento")}</h2>
        <ul>
          {AGING.map((k) => (
            <li key={k}>
              {{ not_due: t("A vencer"), d1_30: t("1 a 30 dias"), d31_60: t("31 a 60 dias"), d61_90: t("61 a 90 dias"), d90_plus: t("Mais de 90 dias") }[k]}:{" "}
              {formatMoney(report.aging[k])}
            </li>
          ))}
        </ul>
        {report.by_supplier.length > 0 ? (
          <>
            <h3>{t("Por fornecedor")}</h3>
            <ul>
              {report.by_supplier.map((s) => (
                <li key={s.supplier}>{s.supplier} · {formatMoney(s.open_cents)}</li>
              ))}
            </ul>
          </>
        ) : null}
      </section>
    </main>
  );
}
