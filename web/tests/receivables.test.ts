import { describe, expect, it } from "vitest";
import {
  kindLabel,
  methodLabel,
  parseDate,
  agingLabel,
  bpsPercent,
  eventLabel,
  planDues,
  readCancel,
  readOpen,
  readPay,
  readReschedule,
  readReverse,
  receivableNotice,
  receivableNoticeFor,
  statusFilter,
  statusLabel,
} from "../src/lib/receivables";

const T = "11111111-1111-4111-8111-111111111111";
const U = "22222222-2222-4222-8222-222222222222";
const R = "33333333-3333-4333-8333-333333333333";
const K = "44444444-4444-4444-8444-444444444444";
const form = (o: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(o)) f.set(k, v);
  return f;
};
const base = { tenant: T, unit: U };

describe("datas", () => {
  it("aceita só data que existe no calendário", () => {
    expect(parseDate("2026-12-31")).toBe("2026-12-31");
    for (const bad of ["2026-02-31", "2026-13-01", "31/12/2026", "", "2026-1-1", null, 5, "2026-12-31T00:00"]) {
      expect(parseDate(bad)).toBeNull();
    }
  });
});

describe("abrir conta", () => {
  it("avulsa exige valor, descrição e vencimento", () => {
    const ok = readOpen(form({ ...base, kind: "deposit", title: "Sinal da reserva", amount: "30,50", due: "2026-12-20" }));
    expect(ok).toMatchObject({ sourceType: "manual", source: null, kind: "deposit", cents: 3050, dues: ["2026-12-20"] });
    for (const bad of [{ amount: "" }, { amount: "0" }, { amount: "-1" }, { title: "x" }, { due: "2026-02-30" }, { kind: "x" }, { tenant: "x" }]) {
      expect(readOpen(form({ ...base, kind: "charge", title: "Cobrança", amount: "10", due: "2026-12-20", ...bad }))).toBeNull();
    }
  });

  it("do orçamento, o valor pode faltar (o banco usa o que falta cobrar), mas valor ruim reprova", () => {
    const q = { ...base, quote: R, kind: "charge", title: "Cobrança do orçamento", due: "2026-12-20" };
    expect(readOpen(form(q))).toMatchObject({ sourceType: "quote", source: R, cents: null });
    expect(readOpen(form({ ...q, amount: "20" }))).toMatchObject({ cents: 2000 });
    expect(readOpen(form({ ...q, amount: "abc" }))).toBeNull();
    expect(readOpen(form({ ...q, quote: "nao-e-uuid" }))).toBeNull();
  });
});

describe("baixa e estorno", () => {
  const pay = { ...base, receivable: R, key: K, method: "pix", amount: "12,34", on: "2026-12-08" };
  it("lê valor em centavos e limita a observação", () => {
    expect(readPay(form(pay))).toMatchObject({ cents: 1234, method: "pix", on: "2026-12-08", note: null });
    expect(readPay(form({ ...pay, note: "x".repeat(300) }))!.note).toHaveLength(200);
  });
  it("recusa meio desconhecido, valor zero, chave que não é uuid e data inválida", () => {
    for (const bad of [{ method: "boleto" }, { amount: "0" }, { amount: "1,234" }, { key: "abc" }, { on: "ontem" }, { receivable: "x" }]) {
      expect(readPay(form({ ...pay, ...bad }))).toBeNull();
    }
  });
  it("estorno e cancelamento pedem ids válidos", () => {
    expect(readReverse(form({ ...base, payment: R, key: K }))).not.toBeNull();
    expect(readReverse(form({ ...base, payment: R, key: "x" }))).toBeNull();
    expect(readCancel(form({ ...base, receivable: R, reason: "desistiu" }))).toMatchObject({ receivable: R, plan: null, reason: "desistiu" });
    expect(readCancel(form({ ...base, receivable: "x", reason: "desistiu" }))).toBeNull();
  });
  it("cancelamento exige motivo; com plano cancela todas as parcelas", () => {
    for (const reason of ["", "  ", "ab", "x".repeat(201)]) {
      expect(readCancel(form({ ...base, receivable: R, reason }))).toBeNull();
    }
    expect(readCancel(form({ ...base, plan: R, reason: "cliente desistiu" }))).toMatchObject({ plan: R, reason: "cliente desistiu" });
    expect(readCancel(form({ ...base, plan: "x", reason: "cliente desistiu" }))).toBeNull();
  });
  it("reagendar exige data válida e motivo", () => {
    expect(readReschedule(form({ ...base, receivable: R, due: "2027-01-10", reason: "pedido do cliente" }))).toMatchObject({ due: "2027-01-10" });
    for (const bad of [{ due: "2027-02-30" }, { reason: "x" }, { receivable: "x" }, { due: "" }]) {
      expect(readReschedule(form({ ...base, receivable: R, due: "2027-01-10", reason: "pedido do cliente", ...bad }))).toBeNull();
    }
  });
});

describe("parcelas", () => {
  it("mensal mantém o dia e usa o fim do mês quando ele não existe", () => {
    expect(planDues("2027-01-31", 4, "monthly")).toEqual(["2027-01-31", "2027-02-28", "2027-03-31", "2027-04-30"]);
    expect(planDues("2028-01-31", 2, "monthly")).toEqual(["2028-01-31", "2028-02-29"]);
    expect(planDues("2026-11-15", 3, "monthly")).toEqual(["2026-11-15", "2026-12-15", "2027-01-15"]);
  });
  it("semanal e quinzenal somam dias corridos, atravessando a virada do ano", () => {
    expect(planDues("2026-12-24", 3, "weekly")).toEqual(["2026-12-24", "2026-12-31", "2027-01-07"]);
    expect(planDues("2026-12-24", 2, "biweekly")).toEqual(["2026-12-24", "2027-01-08"]);
  });
  it("recusa quantidade fora de 1 a 60 e data inválida", () => {
    for (const n of [0, 61, -1, 1.5, Number.NaN]) expect(planDues("2026-12-24", n, "monthly")).toBeNull();
    expect(planDues("2026-02-30", 2, "monthly")).toBeNull();
    expect(planDues("2026-12-24", 60, "monthly")).toHaveLength(60);
  });
  it("a conta lê a quantidade e o intervalo; total menor que as parcelas reprova", () => {
    const o = { ...base, kind: "charge", title: "Parcelado", amount: "100", due: "2026-12-20" };
    expect(readOpen(form({ ...o, installments: "3", step: "weekly" }))).toMatchObject({ dues: ["2026-12-20", "2026-12-27", "2027-01-03"] });
    expect(readOpen(form(o))?.dues).toEqual(["2026-12-20"]);
    expect(readOpen(form({ ...o, installments: "x" }))).toBeNull();
    expect(readOpen(form({ ...o, installments: "61" }))).toBeNull();
    expect(readOpen(form({ ...o, installments: "0" }))).toBeNull();
    expect(readOpen(form({ ...o, amount: "0,02", installments: "3" }))).toBeNull();
    // intervalo desconhecido cai no mensal, não em data inventada
    expect(readOpen(form({ ...o, installments: "2", step: "constructor" }))?.dues).toEqual(["2026-12-20", "2027-01-20"]);
  });
});

describe("relatório", () => {
  it("formata inadimplência em pontos-base e rotula faixas e eventos", () => {
    expect(bpsPercent(4625)).toBe("46,25%");
    expect(bpsPercent(5)).toBe("0,05%");
    expect(bpsPercent(10000)).toBe("100,00%");
    for (const bad of [undefined, null, "x", Number.NaN, -3]) expect(bpsPercent(bad)).toBe("0,00%");
    expect(agingLabel("d90_plus")).toBe("Mais de 90 dias");
    expect(agingLabel("constructor")).toBe("A vencer");
    expect(eventLabel("rescheduled")).toBe("Vencimento alterado");
    expect(eventLabel("constructor")).toBe("Aberta");
  });
});

describe("avisos e rótulos", () => {
  it("traduz o erro do banco em aviso", () => {
    expect(receivableNoticeFor("42501", "permission finance.write required")).toBe("negado");
    expect(receivableNoticeFor("42501", "finance module is not enabled")).toBe("desligado");
    expect(receivableNoticeFor("23514")).toBe("recusado");
    expect(receivableNoticeFor("22023")).toBe("invalido");
    expect(receivableNoticeFor("XX000")).toBe("falha");
    expect(receivableNotice("recusado")?.failed).toBe(true);
    expect(receivableNotice("constructor")).toBeNull();
  });
  it("atrasado tem prioridade sobre o estado; valor desconhecido cai num padrão", () => {
    expect(statusLabel("partial", true)).toBe("Atrasado");
    expect(statusLabel("paid", false)).toBe("Pago");
    expect(statusLabel("constructor", false)).toBe("Em aberto");
    expect(methodLabel("constructor")).toBe("Outro meio");
    expect(kindLabel("deposit")).toBe("Sinal");
    expect(statusFilter("overdue")).toBe("overdue");
    expect(statusFilter("x")).toBeNull();
  });
});
