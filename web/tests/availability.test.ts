import { describe, expect, it } from "vitest";
import { WEEKDAYS, readAbsence, readHours, readPolicy, readResourceBooking, readServiceMode } from "../src/lib/availability";

const form = (fields: Record<string, string | string[]>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(fields)) for (const x of Array.isArray(v) ? v : [v]) f.append(k, x);
  return f;
};
const U1 = "11111111-1111-4111-8111-111111111111";
const U2 = "22222222-2222-4222-8222-222222222222";
const week = (patch: Record<string, string> = {}) => {
  const f: Record<string, string> = {};
  for (let d = 0; d < 7; d += 1) { f[`h${d}_open`] = ""; f[`h${d}_close`] = ""; }
  return form({ ...f, ...patch });
};

describe("configuração da disponibilidade", () => {
  it("horários: janela por dia, vazio é fechado, inválido derruba tudo", () => {
    expect(WEEKDAYS).toHaveLength(7);
    expect(readHours(week())).toEqual([]);
    expect(readHours(week({ h1_open: "09:00", h1_close: "18:00" }))).toEqual([{ weekday: 1, opens: "09:00", closes: "18:00" }]);
    for (const patch of <Record<string, string>[]>[{ h1_open: "18:00", h1_close: "09:00" }, { h1_open: "09:00", h1_close: "09:00" }, { h1_open: "9:00", h1_close: "18:00" },
      { h1_open: "24:00", h1_close: "25:00" }, { h1_open: "09:00" }]) {
      expect(readHours(week(patch)), JSON.stringify(patch)).toBeNull();
    }
    expect(readHours(form({}))).toBeNull();
  });

  it("política: modo e limites iguais aos do banco", () => {
    const ok = { unit: U1, mode: "book", hold: "120", notice: "60", advance: "60", step: "30" };
    expect(readPolicy(form(ok))).toEqual({ unit: U1, mode: "book", hold: 120, notice: 60, advance: 60, step: 30 });
    for (const patch of [{ mode: "auto" }, { unit: "x" }, { hold: "4" }, { hold: "1441" }, { notice: "-1" }, { notice: "20161" }, { advance: "0" },
      { advance: "366" }, { step: "4" }, { step: "241" }, { step: "1.5" }]) {
      expect(readPolicy(form({ ...ok, ...patch })), JSON.stringify(patch)).toBeNull();
    }
  });

  it("modo do serviço: vazio herda, desconhecido é recusado", () => {
    expect(readServiceMode(form({ item: U1, mode: "" }))).toEqual({ item: U1, mode: null });
    expect(readServiceMode(form({ item: U1, mode: "book" }))).toEqual({ item: U1, mode: "book" });
    expect(readServiceMode(form({ item: U1, mode: "off" }))?.mode).toBe("off");
    expect(readServiceMode(form({ item: U1, mode: "auto" }))).toBeNull();
    expect(readServiceMode(form({ item: "x", mode: "book" }))).toBeNull();
  });

  it("profissional: nome público, serviços sem repetição", () => {
    expect(readResourceBooking(form({ unit: U1, resource: U2, label: " Dra. Ana ", items: [U1, U2] }))).toEqual({ unit: U1, resource: U2, label: "Dra. Ana", items: [U1, U2] });
    expect(readResourceBooking(form({ unit: U1, resource: U2, label: "", items: [] }))?.label).toBe("");
    for (const bad of [{ label: "A" }, { label: "x".repeat(61) }, { items: [U1, U1] }, { items: ["x"] }, { resource: "x" }]) {
      expect(readResourceBooking(form({ unit: U1, resource: U2, label: "Ana", items: [], ...bad })), JSON.stringify(bad)).toBeNull();
    }
  });

  it("ausência: dias inteiros no fuso da empresa e limites", () => {
    const got = readAbsence(form({ unit: U1, resource: "", from: "2026-12-10", until: "2026-12-11", reason: " férias " }), "America/Sao_Paulo");
    expect(got).toEqual({ unit: U1, resource: null, from: "2026-12-10T03:00:00.000Z", to: "2026-12-12T03:00:00.000Z", reason: "férias" });
    expect(readAbsence(form({ unit: U1, resource: U2, from: "2026-12-10", until: "2026-12-10" }), "America/Sao_Paulo")?.resource).toBe(U2);
    for (const bad of <Record<string, string>[]>[{ until: "2026-12-09" }, { reason: "r".repeat(121) }, { from: "ontem" }, { resource: "x" }, { unit: "x" }]) {
      expect(readAbsence(form({ unit: U1, resource: "", from: "2026-12-10", until: "2026-12-11", ...bad }), "America/Sao_Paulo"), JSON.stringify(bad)).toBeNull();
    }
  });
});
