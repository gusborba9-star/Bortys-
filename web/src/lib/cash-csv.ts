import type { CashReport } from "@/lib/data/finance-views";

/** Só números e datas ISO entram no arquivo; mesmo assim, qualquer célula que comece com fórmula é neutralizada. */
const cell = (value: string | number): string => {
  const text = String(value);
  return /^[=+\-@\t\r]/.test(text) && !/^-?\d+(\.\d+)?$/.test(text) ? `'${text}` : text;
};
const cents = (value: number | string): string => (Number(value) / 100).toFixed(2);

export function cashCsv(report: CashReport): string {
  const rows: (string | number)[][] = [
    ["secao", "chave", "recebido", "estornado", "taxas", "previsto", "parcelas", "pago", "pago_estornado", "saldo"],
    ["total", `${report.period.from}..${report.period.to}`, cents(report.received_cents), cents(report.reversed_cents), cents(report.fees_cents), "", "", cents(report.paid_cents), cents(report.paid_reversed_cents), cents(report.net_cents)],
    ...report.by_method.map((m) => ["forma", m.method, cents(m.received_cents), cents(m.reversed_cents), "", "", "", "", "", ""]),
    ...report.by_day.map((d) => ["dia", d.day, cents(d.received_cents), cents(d.reversed_cents), "", "", "", "", "", ""]),
    ...report.paid_by_day.map((d) => ["dia_pago", d.day, "", "", "", "", "", cents(d.paid_cents), cents(d.reversed_cents), ""]),
    ...report.forecast.map((w) => ["semana", w.week_start, "", "", "", cents(w.cents), w.installments, "", "", ""]),
    ...report.outflow_forecast.map((w) => ["semana_saida", w.week_start, "", "", "", cents(w.cents), w.installments, "", "", ""]),
  ];
  return rows.map((r) => r.map(cell).join(";")).join("\r\n") + "\r\n";
}
