import { describe, expect, it } from "vitest";
import { parseAmount, readEntry, readMove, readReceipt, readReversal, stockNoticeFor } from "../src/lib/stock-finance";

const id = "00000000-0000-4000-8000-000000000001";
const form = (o: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(o)) f.set(k, v);
  return f;
};

describe("quantidade de estoque", () => {
  it("aceita até três casas, maior que zero", () => {
    expect(parseAmount("10")).toBe(10);
    expect(parseAmount("0,5")).toBe(0.5);
    for (const bad of ["0", "-1", "1,2345", "", "x", "12345678901"]) expect(parseAmount(bad), bad).toBeNull();
  });
});

describe("movimento", () => {
  const base = { tenant: id, unit: id, stock: id, key: id, quantity: "3" };
  it("o sinal sai do tipo, nunca do que se digita", () => {
    expect(readMove(form({ ...base, kind: "receipt" }))).toMatchObject({ reason: "receipt", delta: 3 });
    expect(readMove(form({ ...base, kind: "sale" }))).toMatchObject({ reason: "sale", delta: -3 });
    expect(readMove(form({ ...base, kind: "consumption" }))).toMatchObject({ delta: -3 });
    expect(readMove(form({ ...base, kind: "adjust_down" }))).toMatchObject({ reason: "adjustment", delta: -3 });
    expect(readMove(form({ ...base, kind: "adjust_up" }))).toMatchObject({ reason: "adjustment", delta: 3 });
    expect(readMove(form({ ...base, kind: "sale", quantity: "-3" }))).toBeNull();
  });
  it("recusa tipo estranho e chave que não é identificador", () => {
    expect(readMove(form({ ...base, kind: "roubo" }))).toBeNull();
    expect(readMove(form({ ...base, kind: "sale", key: "abc" }))).toBeNull();
  });
});

describe("lançamento", () => {
  const base = { tenant: id, unit: id, key: id, direction: "in", amount: "10,50" };
  it("lê valor em centavos e sentido", () => {
    expect(readEntry(form(base))).toMatchObject({ cents: 1050, direction: "in" });
    expect(readEntry(form({ ...base, direction: "out" }))?.direction).toBe("out");
  });
  it("recusa zero, negativo, sentido estranho", () => {
    for (const patch of [{ amount: "0" }, { amount: "0,00" }, { amount: "-1" }, { direction: "x" }, { key: "k" }]) {
      expect(readEntry(form({ ...base, ...patch })), JSON.stringify(patch)).toBeNull();
    }
  });
  it("estorno e recebimento pedem identificadores", () => {
    expect(readReversal(form({ tenant: id, unit: id, entry: id }))).not.toBeNull();
    expect(readReversal(form({ tenant: id, unit: id, entry: "x" }))).toBeNull();
    expect(readReceipt(form({ tenant: id, unit: id, order: id }))).not.toBeNull();
  });
});

describe("avisos", () => {
  it("origem repetida, saldo e permissão", () => {
    expect(stockNoticeFor("23505")).toBe("repetido");
    expect(stockNoticeFor("42501")).toBe("negado");
    expect(stockNoticeFor("23514", 'violates check constraint "stock_items_on_hand_check"')).toBe("saldo");
    expect(stockNoticeFor("23514", "x")).toBe("invalido");
  });
});
