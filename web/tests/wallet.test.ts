import { describe, expect, it } from "vitest";
import { readApply, readCancel, readConsume, readCreate, readHold, readPolicy, readServices, readRefund, readSell, readUndo, readUndoRefund, walletNoticeFor } from "../src/lib/wallet";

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

describe("carteira: agenda, venda, política e devolução", () => {
  it("reserva do pacote pede agendamento, pacote e chave", () => {
    const ok = { tenant: id(1), unit: id(2), booking: id(3), instrument: id(4), key: id(9), day: "2031-03-01" };
    expect(readHold(form(ok))?.booking).toBe(id(3));
    expect(readHold(form({ ...ok, booking: "x" }))).toBeNull();
    expect(readHold(form({ ...ok, day: "ontem" }))?.day).toBeNull();
  });
  it("venda pela cobrança: crédito vale o que se cobra, pacote exige serviço e unidades inteiras", () => {
    const credit = { ...base, kind: "credit", title: "Crédito", total: "80,00", due: "2031-04-01" };
    expect(readSell(form(credit))).toMatchObject({ amount: 8000, total: 8000, catalogItem: null });
    expect(readSell(form({ ...credit, kind: "voucher" }))).toBeNull();
    expect(readSell(form({ ...credit, due: "" }))).toBeNull();
    const pack = { ...base, kind: "package", title: "5 banhos", amount: "5", total: "180,00", due: "2031-04-01", catalog_item: id(5), unit_only: "on" };
    expect(readSell(form(pack))).toMatchObject({ amount: 5, total: 18000, unitOnly: true });
    expect(readSell(form({ ...pack, catalog_item: "" }))).toBeNull();
    expect(readSell(form({ ...pack, amount: "2,5" }))).toBeNull();
  });
  it("política: horas de 0 a 720, ações conhecidas; restrição de unidade só no padrão", () => {
    const ok = { tenant: id(1), unit: id(2), notice_hours: "24", late: "consume", no_show: "release", share_units: "on" };
    expect(readPolicy(form(ok))).toMatchObject({ notice: 24, late: "consume", noShow: "release", share: true, catalogItem: null });
    expect(readPolicy(form({ ...ok, share_units: "", catalog_item: id(5) }))?.share).toBe(true);
    expect(readPolicy(form({ ...ok, notice_hours: "721" }))).toBeNull();
    expect(readPolicy(form({ ...ok, late: "x" }))).toBeNull();
    expect(readPolicy(form({ ...ok, notice_hours: "-1" }))).toBeNull();
  });
  it("devolução exige baixa, motivo e valor; em pacote, unidades inteiras", () => {
    const ok = { ...base, instrument: id(4), payment: id(6), measure: "money", cents: "30,00", reason: "cliente pediu" };
    expect(readRefund(form(ok))).toMatchObject({ amount: 3000, cents: 3000 });
    expect(readRefund(form({ ...ok, reason: "" }))).toBeNull();
    expect(readRefund(form({ ...ok, payment: "" }))).toBeNull();
    expect(readRefund(form({ ...ok, measure: "units", units: "2", cents: "80,00" }))).toMatchObject({ amount: 2, cents: 8000 });
    expect(readRefund(form({ ...ok, measure: "units", units: "0,5" }))).toBeNull();
    expect(readUndoRefund(form({ ...base, entry: id(7), reason: "engano" }))?.entry).toBe(id(7));
    expect(readUndoRefund(form({ ...base, entry: id(7), reason: "" }))).toBeNull();
  });
});

describe("agendamento: serviços", () => {
  const build = (items: string[], extra: Record<string, string> = {}) => {
    const f = form({ tenant: id(1), unit: id(2), booking: id(3), day: "2031-03-10", ...extra });
    for (const i of items) f.append("item", i);
    return f;
  };
  it("aceita de 1 a 10 serviços e tira repetidos", () => {
    expect(readServices(build([id(4)]))?.items).toEqual([id(4)]);
    expect(readServices(build([id(4), id(4), id(5)]))?.items).toEqual([id(4), id(5)]);
    expect(readServices(build(Array.from({ length: 10 }, (_, n) => id(10 + n))))?.items).toHaveLength(10);
  });
  it("recusa vazio, mais de 10, identificador inválido e agendamento inválido", () => {
    expect(readServices(build([]))).toBeNull();
    expect(readServices(build(Array.from({ length: 11 }, (_, n) => id(10 + n))))).toBeNull();
    expect(readServices(build([id(4), "x"]))).toBeNull();
    expect(readServices(build([id(4)], { booking: "x" }))).toBeNull();
  });
  it("o dia só vale se for uma data", () => {
    expect(readServices(build([id(4)], { day: "amanhã" }))?.day).toBeNull();
  });
});
