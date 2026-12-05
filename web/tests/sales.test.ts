import { describe, expect, it } from "vitest";
import { ORDER_STEPS, QUOTE_STEPS, REQUEST_STEPS, parseQuantity, readLine, readOrder, readSend, readStep, salesNoticeFor } from "../src/lib/sales";

const id = "00000000-0000-4000-8000-000000000001";
const form = (o: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(o)) f.set(k, v);
  return f;
};

describe("quantidade", () => {
  it("aceita até três casas e recusa zero, sinal e texto", () => {
    expect(parseQuantity("1")).toBe(1);
    expect(parseQuantity("2,5")).toBe(2.5);
    expect(parseQuantity("0.001")).toBe(0.001);
    for (const bad of ["0", "0,000", "-1", "1,2345", "abc", "", "1e2", "1000000000"]) expect(parseQuantity(bad), bad).toBeNull();
    expect(parseQuantity(undefined)).toBeNull();
  });
});

describe("linha do orçamento", () => {
  const base = { tenant: id, unit: id, quote: id, quantity: "2" };
  it("do catálogo: o preço vem do servidor (sinal -1), não do formulário", () => {
    expect(readLine(form({ ...base, item: id, price: "0,01", description: "x" }))).toMatchObject({ item: id, price: -1 });
  });
  it("avulsa: pede descrição e preço", () => {
    expect(readLine(form({ ...base, item: "", description: "Taxa", price: "10,5" }))).toMatchObject({ item: null, price: 1050 });
    expect(readLine(form({ ...base, item: "", description: "Taxa", price: "" }))).toBeNull();
    expect(readLine(form({ ...base, item: "", description: " ", price: "1" }))).toBeNull();
    expect(readLine(form({ ...base, item: "", description: "Taxa", price: "-1" }))).toBeNull();
  });
  it("recusa item que não é identificador e quantidade inválida", () => {
    expect(readLine(form({ ...base, item: "x'; drop" }))).toBeNull();
    expect(readLine(form({ ...base, quantity: "0", item: id }))).toBeNull();
  });
});

describe("envio e passos", () => {
  it("validade de 1 a 90 dias", () => {
    expect(readSend(form({ tenant: id, id, days: "7" }))?.days).toBe(7);
    for (const days of ["0", "91", "-1", "1.5", "", "abc"]) expect(readSend(form({ tenant: id, id, days })), days).toBeNull();
  });
  it("só aceita passo que a tela oferece para aquela máquina", () => {
    expect(readStep(form({ tenant: id, id, to: "approved" }), QUOTE_STEPS)?.to).toBe("approved");
    expect(readStep(form({ tenant: id, id, to: "done" }), QUOTE_STEPS)).toBeNull();
    expect(readStep(form({ tenant: id, id, to: "done" }), ORDER_STEPS)?.to).toBe("done");
    expect(readStep(form({ tenant: id, id, to: "triaged" }), REQUEST_STEPS)?.to).toBe("triaged");
    expect(readStep(form({ tenant: "x", id, to: "triaged" }), REQUEST_STEPS)).toBeNull();
  });
  it("ordem pode ou não vir de orçamento", () => {
    expect(readOrder(form({ tenant: id, unit: id, customer: id, quote: "" }))?.quote).toBeNull();
    expect(readOrder(form({ tenant: id, unit: id, customer: id, quote: id }))?.quote).toBe(id);
    expect(readOrder(form({ tenant: id, unit: id, customer: id, quote: "x" }))).toBeNull();
  });
});

describe("avisos", () => {
  it("cada recusa do banco tem aviso próprio", () => {
    expect(salesNoticeFor("42501")).toBe("negado");
    expect(salesNoticeFor("23505")).toBe("duplicada");
    expect(salesNoticeFor("23514", "quote without lines cannot be sent")).toBe("semlinhas");
    expect(salesNoticeFor("23514", "expired quote cannot be approved")).toBe("vencido");
    expect(salesNoticeFor("23514", "lines can only change while the quote is a draft")).toBe("congelado");
    expect(salesNoticeFor("23514", "outra")).toBe("invalido");
    expect(salesNoticeFor("XX000")).toBe("falha");
  });
});
