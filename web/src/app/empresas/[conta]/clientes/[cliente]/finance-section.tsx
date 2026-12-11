import Link from "next/link";
import { customerFinance } from "@/lib/data/finance-views";
import type { Message } from "@/lib/i18n/translate";
import { formatMoney } from "@/lib/operations";
import { attemptMethodLabel, attemptStatusLabel, fiscalKindLabel, fiscalStatusLabel } from "@/lib/payments-ui";

const day = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "UTC" });
const MAX_UNITS = 5;

/** Financeiro do cliente por unidade. Só aparece para quem lê o financeiro da unidade; para os demais, nada (nem a existência). */
export async function CustomerFinanceSection({
  tenant,
  customer,
  units,
  t,
}: {
  tenant: string;
  customer: string;
  units: { id: string; name: string }[];
  t: (message: Message) => string;
}) {
  const views = (
    await Promise.all(units.slice(0, MAX_UNITS).map(async (u) => ({ unit: u, view: await customerFinance(tenant, u.id, customer) })))
  ).filter((v) => v.view !== null);
  if (views.length === 0) return null;
  // unidades sem nada para este cliente não entram na lista; se nenhuma tiver, mostra a primeira vazia
  const busy = views.filter((v) => v.view!.items.length + v.view!.attempts.length + v.view!.documents.length > 0);
  const shown = busy.length > 0 ? busy : views.slice(0, 1);
  return (
    <section className="card" aria-label={t("Financeiro do cliente")}>
      <h2>{t("Financeiro do cliente")}</h2>
      {shown.map(({ unit, view }) => (
        <div key={unit.id}>
          {shown.length > 1 ? <h3>{unit.name}</h3> : null}
          <p>
            {t("A receber")}: <strong>{formatMoney(view!.summary.to_receive_cents)}</strong> · {t("Em atraso")}:{" "}
            <strong>{formatMoney(view!.summary.overdue_cents)}</strong> · {t("Já pago")}: <strong>{formatMoney(view!.summary.paid_cents)}</strong>
            {view!.summary.last_payment_on ? ` · ${t("Último pagamento")}: ${day.format(new Date(`${view!.summary.last_payment_on}T00:00:00Z`))}` : ""}
          </p>
          {view!.items.length === 0 ? (
            <p className="muted">{t("Nenhuma conta a receber para este cliente.")}</p>
          ) : (
            <ul>
              {view!.items.map((r) => (
                <li key={r.id}>
                  {r.title} · {r.installment_no}/{r.installments} · {formatMoney(r.total_cents)} · {t("vence")} {day.format(new Date(`${r.due_on}T00:00:00Z`))} ·{" "}
                  <strong>{r.overdue ? t("Em atraso") : r.status === "paid" ? t("Pago") : r.status === "cancelled" ? t("Cancelada") : t("Em aberto")}</strong>
                </li>
              ))}
            </ul>
          )}
          {view!.attempts.length > 0 ? (
            <p className="muted">
              {t("Cobranças")}: {view!.attempts.map((a) => `${t(attemptMethodLabel(a.method))} ${formatMoney(a.amount_cents)} (${t(attemptStatusLabel(a.status))})`).join("; ")}
            </p>
          ) : null}
          {view!.documents.length > 0 ? (
            <p className="muted">
              {t("Notas fiscais")}: {view!.documents.map((d) => `${t(fiscalKindLabel(d.kind))}${d.number ? ` ${d.number}` : ""} (${t(fiscalStatusLabel(d.status))})`).join("; ")}
            </p>
          ) : null}
          <p>
            <Link href={`/empresas/${tenant}/financeiro/cobranca?unidade=${unit.id}`}>{t("Abrir cobrança e conciliação")}</Link>
            {" · "}
            <Link href={`/empresas/${tenant}/financeiro/carteira?unidade=${unit.id}&cliente=${customer}`}>{t("Abrir carteira do cliente")}</Link>
          </p>
        </div>
      ))}
    </section>
  );
}
