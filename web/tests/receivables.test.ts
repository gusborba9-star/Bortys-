import { describe, expect, it } from "vitest";
import {
  kindLabel,
  methodLabel,
  parseDate,
  readCancel,
  readOpen,
  readPay,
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
    expect(ok).toMatchObject({ sourceType: "manual", source: null, kind: "deposit", cents: 3050, due: "2026-12-20" });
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
    expect(readCancel(form({ ...base, receivable: R }))).not.toBeNull();
    expect(readCancel(form({ ...base, receivable: "x" }))).toBeNull();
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
