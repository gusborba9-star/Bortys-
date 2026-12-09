import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { cashReport } from "@/lib/data/finance-views";
import { isUuid } from "@/lib/invitations";
import { formatMoney, readDay } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Caixa · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const METHODS: Record<string, string> = { cash: "Dinheiro", pix: "Pix", card: "Cartão", transfer: "Transferência", other: "Outro" };
const day = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "UTC" });
const fmt = (iso: string) => day.format(new Date(`${iso}T00:00:00Z`));

export default async function CashPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; de?: string | string[]; ate?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const unit = account.units.find((u) => u.id === one(query.unidade)) ?? account.units[0];
  const heading = <h1>{t("Caixa")}</h1>;
  if (!unit) {
    return (
      <main>
        {heading}
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const from = one(query.de) ? readDay(one(query.de)) : null;
  const to = one(query.ate) ? readDay(one(query.ate)) : null;
  const badInput = Boolean((one(query.de) && !from) || (one(query.ate) && !to));
  const report = badInput ? "invalid" : await cashReport(account.id, unit.id, from, to);
  if (report === null) {
    return (
      <main>
        {heading}
        <p className="card">{t("Você não tem acesso ao financeiro desta unidade.")}</p>
      </main>
    );
  }
  const base = `/empresas/${account.id}/financeiro`;
  return (
    <main>
      {heading}
      <p className="muted">
        {account.name} · {unit.name} · <Link href={`${base}?unidade=${unit.id}`}>{t("Voltar ao financeiro")}</Link>
      </p>
      <form method="get" className="card" aria-label={t("Período")}>
        <input type="hidden" name="unidade" value={unit.id} />
        <label>
          {t("De")}
          <input type="date" name="de" defaultValue={from ?? (report === "invalid" ? "" : report.period.from)} />
        </label>
        <label>
          {t("Até")}
          <input type="date" name="ate" defaultValue={to ?? (report === "invalid" ? "" : report.period.to)} />
        </label>
        <button type="submit">{t("Ver caixa")}</button>
      </form>
      {report === "invalid" ? (
        <p role="alert" className="error">{t("Período inválido (máximo de um ano).")}</p>
      ) : (
        <>
          <section className="card" aria-label={t("Resumo do período")}>
            <h2>{t("Resumo do período")}</h2>
            <p>{t("Recebido")}: <strong>{formatMoney(report.received_cents)}</strong></p>
            <p>{t("Estornado")}: <strong>{formatMoney(report.reversed_cents)}</strong></p>
            <p>{t("Taxas do provedor")}: <strong>{formatMoney(report.fees_cents)}</strong></p>
            <p>{t("Líquido do período")}: <strong>{formatMoney(Number(report.received_cents) - Number(report.reversed_cents) - Number(report.fees_cents))}</strong></p>
            <p>{t("Pago a fornecedores e contas")}: <strong>{formatMoney(Number(report.paid_cents) - Number(report.paid_reversed_cents))}</strong></p>
            <p>{t("Saldo do período (entradas menos saídas)")}: <strong>{formatMoney(report.net_cents)}</strong></p>
            <p>{t("Em atraso hoje")}: <strong>{formatMoney(report.overdue_cents)}</strong> · {t("Contas a pagar em atraso")}: <strong>{formatMoney(report.payables_overdue_cents)}</strong></p>
            <a href={`${base}/caixa/csv?unidade=${unit.id}&de=${report.period.from}&ate=${report.period.to}`}>{t("Baixar CSV")}</a>
          </section>
          <section className="card" aria-label={t("Por forma de pagamento")}>
            <h2>{t("Por forma de pagamento")}</h2>
            {report.by_method.length === 0 ? <p className="muted">{t("Nenhum recebimento no período.")}</p> : (
              <ul>
                {report.by_method.map((m) => (
                  <li key={m.method}>{t((METHODS[m.method] ?? "Outro") as "Outro")} · {formatMoney(m.received_cents)}{Number(m.reversed_cents) > 0 ? ` · ${t("Estornado")} ${formatMoney(m.reversed_cents)}` : ""}</li>
                ))}
              </ul>
            )}
          </section>
          <section className="card" aria-label={t("Por dia")}>
            <h2>{t("Por dia")}</h2>
            {report.by_day.length === 0 ? <p className="muted">{t("Nenhum recebimento no período.")}</p> : (
              <ul>
                {report.by_day.map((d) => (
                  <li key={d.day}>{fmt(d.day)} · {formatMoney(d.received_cents)}{Number(d.reversed_cents) > 0 ? ` · ${t("Estornado")} ${formatMoney(d.reversed_cents)}` : ""}</li>
                ))}
              </ul>
            )}
          </section>
          <section className="card" aria-label={t("Previsão das próximas 8 semanas")}>
            <h2>{t("Previsão das próximas 8 semanas")}</h2>
            {report.forecast.length === 0 ? <p className="muted">{t("Nada a receber nas próximas semanas.")}</p> : (
              <ul>
                {report.forecast.map((w) => (
                  <li key={w.week_start}>{t("Semana de")} {fmt(w.week_start)} · {formatMoney(w.cents)} · {w.installments} {t("parcela(s)")}</li>
                ))}
              </ul>
            )}
          </section>
          <section className="card" aria-label={t("Saídas previstas nas próximas 8 semanas")}>
            <h2>{t("Saídas previstas nas próximas 8 semanas")}</h2>
            {report.outflow_forecast.length === 0 ? <p className="muted">{t("Nada a pagar nas próximas semanas.")}</p> : (
              <ul>
                {report.outflow_forecast.map((w) => (
                  <li key={w.week_start}>{t("Semana de")} {fmt(w.week_start)} · {formatMoney(w.cents)} · {w.installments} {t("parcela(s)")}</li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </main>
  );
}
