import { describe, expect, it } from "vitest";
import { cashCsv } from "../src/lib/cash-csv";

const report = {
  period: { from: "2026-12-01", to: "2026-12-09" },
  today: "2026-12-09",
  received_cents: 12345,
  reversed_cents: 100,
  fees_cents: 50,
  overdue_cents: 0,
  paid_cents: 2000,
  paid_reversed_cents: 500,
  net_cents: 10745,
  payables_overdue_cents: 0,
  paid_by_day: [{ day: "2026-12-09", paid_cents: 2000, reversed_cents: 500 }],
  outflow_forecast: [{ week_start: "2026-12-21", cents: 7000, installments: 1 }],
  by_day: [{ day: "2026-12-09", received_cents: 12345, reversed_cents: 100 }],
  by_method: [{ method: "=cmd|' /C calc'!A0", received_cents: 1, reversed_cents: 0 }],
  forecast: [{ week_start: "2026-12-14", cents: 5000, installments: 2 }],
};

describe("cashCsv", () => {
  it("writes reais with two decimals, semicolons and CRLF", () => {
    const lines = cashCsv(report).trimEnd().split("\r\n");
    expect(lines[0]).toBe("secao;chave;recebido;estornado;taxas;previsto;parcelas;pago;pago_estornado;saldo");
    expect(lines[1]).toBe("total;2026-12-01..2026-12-09;123.45;1.00;0.50;;;20.00;5.00;107.45");
    expect(lines).toContain("semana;2026-12-14;;;;50.00;2;;;");
    expect(lines).toContain("dia_pago;2026-12-09;;;;;;20.00;5.00;");
    expect(lines.at(-1)).toBe("semana_saida;2026-12-21;;;;70.00;1;;;");
  });
  it("neutralizes spreadsheet formulas in any cell", () => {
    const line = cashCsv(report).split("\r\n").find((l) => l.startsWith("forma;"))!;
    expect(line.startsWith("forma;'=")).toBe(true);
  });
  it("keeps negative numbers numeric", () => {
    expect(cashCsv({ ...report, by_method: [], by_day: [{ day: "2026-12-09", received_cents: -500, reversed_cents: 0 }] })).toContain("dia;2026-12-09;-5.00;0.00");
  });
});
