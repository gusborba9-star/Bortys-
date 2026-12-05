import { describe, expect, it } from "vitest";
import { dayBounds, localToIso, operationsNoticeFor, parseMoney, readBooking, readDay, readItem } from "../src/lib/operations";

const id = "00000000-0000-4000-8000-000000000001";
const form = (o: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(o)) f.set(k, v);
  return f;
};
const SP = "America/Sao_Paulo";

describe("dinheiro", () => {
  it("lê reais com vírgula ou ponto, até duas casas", () => {
    expect(parseMoney("12,50")).toBe(1250);
    expect(parseMoney("12.5")).toBe(1250);
    expect(parseMoney("0")).toBe(0);
    expect(parseMoney("7")).toBe(700);
  });
  it("recusa sinal, três casas, texto e vazio", () => {
    for (const bad of ["-1", "1,234", "abc", "", "1e3", " ", "1,,5", "12 50"]) expect(parseMoney(bad), bad).toBeNull();
    expect(parseMoney(null)).toBeNull();
  });
});

describe("horário de parede", () => {
  it("converte para UTC pelo fuso da empresa", () => {
    expect(localToIso("2026-12-05T09:00", SP)).toBe("2026-12-05T12:00:00.000Z");
    expect(localToIso("2026-12-05T09:00", "UTC")).toBe("2026-12-05T09:00:00.000Z");
    expect(localToIso("2026-12-05T09:00", "Asia/Tokyo")).toBe("2026-12-05T00:00:00.000Z");
  });
  it("recusa data impossível e formato errado", () => {
    for (const bad of ["2026-02-30T09:00", "2026-12-05T25:00", "2026-12-05 09:00", "", "x", "2026-12-05T09:60"]) {
      expect(localToIso(bad, SP), bad).toBeNull();
    }
    expect(localToIso(5, SP)).toBeNull();
    expect(localToIso("2026-12-05T09:00", "Nao/Existe")).toBeNull();
  });
  it("horário que não existe na virada do horário de verão vira recusa", () => {
    // Nova York, 2026-03-08 02:30 não existe
    expect(localToIso("2026-03-08T02:30", "America/New_York")).toBeNull();
  });
  it("dia de parede tem 24 horas e valida o calendário", () => {
    expect(dayBounds("2026-12-05", SP)).toEqual({ from: "2026-12-05T03:00:00.000Z", to: "2026-12-06T03:00:00.000Z" });
    expect(readDay("2026-02-29")).toBeNull();
    expect(readDay("2028-02-29")).toBe("2028-02-29");
    expect(readDay("2026-1-1")).toBeNull();
  });
});

describe("item do catálogo", () => {
  const base = { tenant: id, name: "Banho", kind: "service", price: "50,00", duration: "60", before: "0", after: "10" };
  it("serviço pede duração; folga é lida", () => {
    expect(readItem(form(base))).toMatchObject({ price: 5000, duration: 60, after: 10 });
    expect(readItem(form({ ...base, duration: "" }))).toBeNull();
  });
  it("produto não leva duração nem folga", () => {
    expect(readItem(form({ ...base, kind: "product", duration: "", after: "0" }))).toMatchObject({ kind: "product", duration: null });
    expect(readItem(form({ ...base, kind: "product", duration: "30", after: "0" }))).toBeNull();
    expect(readItem(form({ ...base, kind: "product", duration: "", after: "5" }))).toBeNull();
  });
  it("recusa tipo estranho, nome vazio, duração fora do limite e empresa inválida", () => {
    for (const patch of [{ kind: "x" }, { name: " " }, { duration: "0" }, { duration: "10081" }, { tenant: "1" }, { after: "1441" }, { price: "-5" }]) {
      expect(readItem(form({ ...base, ...patch })), JSON.stringify(patch)).toBeNull();
    }
  });
});

describe("agendamento", () => {
  const ok = { tenant: id, unit: id, resource: id, customer: id, item: id, start: "2026-12-05T09:00" };
  it("lê o início no fuso da empresa e a reserva provisória", () => {
    expect(readBooking(form(ok), SP)).toMatchObject({ start: "2026-12-05T12:00:00.000Z", hold: false });
    expect(readBooking(form({ ...ok, hold: "on" }), SP)?.hold).toBe(true);
  });
  it("recusa identificador ou horário inválido", () => {
    expect(readBooking(form({ ...ok, resource: "x" }), SP)).toBeNull();
    expect(readBooking(form({ ...ok, start: "amanhã" }), SP)).toBeNull();
  });
});

describe("avisos", () => {
  it("conflito de horário, falta de permissão e passo inválido têm aviso próprio", () => {
    expect(operationsNoticeFor("23P01")).toBe("ocupado");
    expect(operationsNoticeFor("42501")).toBe("negado");
    expect(operationsNoticeFor("23514", "hold has expired")).toBe("vencida");
    expect(operationsNoticeFor("23514", "finished booking is frozen")).toBe("invalido");
    expect(operationsNoticeFor("XX000")).toBe("falha");
  });
});
