import { describe, expect, it } from "vitest";
import { purchasingNoticeFor, parseQty, readPay, readQuote, readReceive, readRequest, readRule } from "../src/lib/purchasing";

const U = "11111111-1111-4111-8111-111111111111";
const T = "22222222-2222-4222-8222-222222222222";
const K = "33333333-3333-4333-8333-333333333333";
const I1 = "44444444-4444-4444-8444-444444444444";
const I2 = "55555555-5555-4555-8555-555555555555";

const form = (entries: [string, string][]) => {
  const f = new FormData();
  for (const [k, v] of entries) f.append(k, v);
  return f;
};
const base: [string, string][] = [["tenant", T], ["unit", U]];

describe("parseQty", () => {
  it("accepts up to three decimals with comma or dot and refuses zero and junk", () => {
    expect(parseQty("2,5")).toBe("2.5");
    expect(parseQty("10")).toBe("10");
    expect(parseQty("0,001")).toBe("0.001");
    for (const bad of ["0", "0,0", "-1", "1,2345", "abc", "", "1e3", " ", "1.", ".5"]) expect(parseQty(bad)).toBeNull();
    expect(parseQty(5)).toBeNull();
  });
});

describe("readRequest", () => {
  it("builds items from checked rows and refuses missing or bad quantities", () => {
    const ok = readRequest(form([...base, ["key", K], ["pick", I1], ["qty_" + I1, "3,5"]]));
    expect(ok?.items).toEqual([{ stock_item: I1, qty: "3.5" }]);
    expect(readRequest(form([...base, ["key", K]]))).toBeNull();
    expect(readRequest(form([...base, ["key", K], ["pick", I1], ["qty_" + I1, "0"]]))).toBeNull();
    expect(readRequest(form([...base, ["key", "x"], ["pick", I1], ["qty_" + I1, "1"]]))).toBeNull();
    expect(readRequest(form([...base, ["key", K], ["pick", "not-a-uuid"], ["qty_not-a-uuid", "1"]]))).toBeNull();
  });
  it("deduplicates the same item", () => {
    const r = readRequest(form([...base, ["key", K], ["pick", I1], ["pick", I1], ["qty_" + I1, "1"]]));
    expect(r?.items).toHaveLength(1);
  });
});

describe("readQuote and readReceive", () => {
  it("quote keeps only priced lines, in cents", () => {
    const q = readQuote(form([...base, ["request", K], ["supplier", I1], ["lead", "3"], ["cost_" + I1, "8,50"], ["cost_" + I2, ""]]));
    expect(q?.items).toEqual([{ request_item: I1, unit_cost_cents: "850" }]);
    expect(readQuote(form([...base, ["request", K], ["supplier", I1], ["lead", "3"]]))).toBeNull();
    expect(readQuote(form([...base, ["request", K], ["supplier", I1], ["lead", "3"], ["cost_" + I1, "0"]]))).toBeNull();
    expect(readQuote(form([...base, ["request", K], ["supplier", I1], ["lead", "999"], ["cost_" + I1, "1"]]))).toBeNull();
  });
  it("receipt needs a valid date, key and at least one quantity", () => {
    const f = [...base, ["order", K], ["key", K], ["on", "2026-12-09"], ["qty_" + I1, "4"], ["qty_" + I2, ""], ["invoice_total", "49,00"], ["invoice", " NF1 "]] as [string, string][];
    const r = readReceive(form(f));
    expect(r).toMatchObject({ invoiceCents: 4900, invoice: "NF1", items: [{ order_item: I1, qty: "4" }] });
    expect(readReceive(form(f.map(([k, v]) => (k === "on" ? [k, "2026-02-31"] : [k, v]) as [string, string])))).toBeNull();
    expect(readReceive(form([...base, ["order", K], ["key", K], ["on", "2026-12-09"]]))).toBeNull();
    expect(readReceive(form([...base, ["order", K], ["key", K], ["on", "2026-12-09"], ["qty_" + I1, "x"]]))).toBeNull();
  });
});

describe("readPay, readRule and notices", () => {
  it("payment takes a method from the list and a positive amount", () => {
    const ok = readPay(form([...base, ["payable", I1], ["key", K], ["method", "boleto"], ["amount", "10,00"], ["on", "2026-12-09"]]));
    expect(ok).toMatchObject({ cents: 1000, method: "boleto" });
    expect(readPay(form([...base, ["payable", I1], ["key", K], ["method", "bitcoin"], ["amount", "10"], ["on", "2026-12-09"]]))).toBeNull();
    expect(readPay(form([...base, ["payable", I1], ["key", K], ["method", "pix"], ["amount", "0"], ["on", "2026-12-09"]]))).toBeNull();
  });
  it("rule refuses a maximum below the minimum", () => {
    expect(readRule(form([...base, ["item", I1], ["min", "5"], ["max", "3"]]))).toBeNull();
    expect(readRule(form([...base, ["item", I1], ["min", "0"], ["max", ""]]))).toMatchObject({ min: "0", max: null });
  });
  it("maps database errors to notices", () => {
    expect(purchasingNoticeFor("42501", "inventory module is not enabled")).toBe("desligado");
    expect(purchasingNoticeFor("42501", "x")).toBe("negado");
    expect(purchasingNoticeFor("23514", "a second person must approve this order")).toBe("segunda_pessoa");
    expect(purchasingNoticeFor("23514", "amount exceeds the balance")).toBe("excedente");
    expect(purchasingNoticeFor("23514", "order is not waiting")).toBe("recusado");
    expect(purchasingNoticeFor("22023")).toBe("invalido");
    expect(purchasingNoticeFor("XX000")).toBe("falha");
  });
});
