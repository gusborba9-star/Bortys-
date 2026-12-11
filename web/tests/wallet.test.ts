import { describe, expect, it } from "vitest";
import { readApply, readCancel, readConsume, readCreate, readUndo, walletNoticeFor } from "../src/lib/wallet";

const id = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
const form = (o: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(o)) f.set(k, v);
  return f;
};
const base = { tenant: id(1), unit: id(2), customer: id(3), key: id(9) };

describe("carteira: leitura dos formulários", () => {
  it("crédito de cortesia exige motivo, valor e chave", () => {
    const ok = { ...base, kind: "credit", title: "Crédito", amount: "50,00", reason: "cortesia" };
    expect(readCreate(form(ok))?.amount).toBe(5000);
    expect(readCreate(form({ ...ok, reason: "" }))).toBeNull();
    expect(readCreate(form({ ...ok, amount: "0" }))).toBeNull();
    expect(readCreate(form({ ...ok, key: "x" }))).toBeNull();
    expect(readCreate(form({ ...ok, restricted_to: "service" }))).toBeNull();
  });
  it("vale exige restrição e pacote exige serviço e unidades inteiras", () => {
    const v = { ...base, kind: "voucher", title: "Vale", amount: "30,00", reason: "campanha" };
    expect(readCreate(form(v))).toBeNull();
    expect(readCreate(form({ ...v, restricted_to: "product" }))?.restrictedTo).toBe("product");
    const p = { ...base, kind: "package", title: "5 banhos", amount: "5", reason: "venda", catalog_item: id(5) };
    expect(readCreate(form(p))?.amount).toBe(5);
    expect(readCreate(form({ ...p, amount: "2,5" }))).toBeNull();
    expect(readCreate(form({ ...p, catalog_item: "" }))).toBeNull();
    expect(readCreate(form({ ...v, restricted_to: "product", valid_until: "2026-02-31" }))).toBeNull();
  });
  it("baixa, uso, estorno e cancelamento", () => {
    expect(readApply(form({ ...base, instrument: id(4), receivable: id(5), amount: "10,00" }))?.amount).toBe(1000);
    expect(readApply(form({ ...base, instrument: id(4), receivable: "x", amount: "10,00" }))).toBeNull();
    expect(readConsume(form({ ...base, instrument: id(4), units: "2" }))?.units).toBe(2);
    expect(readConsume(form({ ...base, instrument: id(4), units: "0" }))).toBeNull();
    expect(readUndo(form({ ...base, payment: id(6), reason: "erro" }))?.payment).toBe(id(6));
    expect(readUndo(form({ ...base, payment: id(6), entry: id(7), reason: "erro" }))).toBeNull();
    expect(readUndo(form({ ...base, reason: "erro" }))).toBeNull();
    expect(readCancel(form({ ...base, instrument: id(4), reason: "ab" }))).toBeNull();
  });
  it("traduz a recusa do banco", () => {
    expect(walletNoticeFor("42501", "module disabled")).toBe("desligado");
    expect(walletNoticeFor("42501")).toBe("negado");
    expect(walletNoticeFor("23514")).toBe("recusado");
    expect(walletNoticeFor("22023")).toBe("invalido");
    expect(walletNoticeFor("XX000")).toBe("falha");
  });
});
