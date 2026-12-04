import { describe, expect, it } from "vitest";
import {
  channelNotice, closureReasonLabel, INDICATOR_LABEL, INDICATOR_ORDER, readClosureAction, readClosureAnnounce, readWindow,
} from "../src/lib/channel";

const T = "11111111-1111-4111-8111-111111111111";
const L = "22222222-2222-4222-8222-222222222222";
const C = "33333333-3333-4333-8333-333333333333";
const K = "44444444-4444-4444-8444-444444444444";
const form = (data: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) f.append(k, v);
  return f;
};
const base = { tenant: T, link: L, customer: C, reason: "care_completed", days: "7", continuity: "" };

describe("encerramento", () => {
  it("alta e pedido da pessoa aceitam aviso curto e sem plano", () => {
    expect(readClosureAnnounce(form(base))).toEqual({ tenant: T, link: L, customer: C, reason: "care_completed", days: 7, continuity: null });
    expect(readClosureAnnounce(form({ ...base, reason: "patient_request", days: "0" }))?.days).toBe(0);
  });
  it("decisão da empresa pede 30 dias e plano de continuidade", () => {
    for (const reason of ["moved_away", "company_closing", "team_change"]) {
      expect(readClosureAnnounce(form({ ...base, reason, days: "15", continuity: "Procure a unidade" }))).toBeNull();
      expect(readClosureAnnounce(form({ ...base, reason, days: "30", continuity: "" }))).toBeNull();
      expect(readClosureAnnounce(form({ ...base, reason, days: "30", continuity: "   " }))).toBeNull();
      expect(readClosureAnnounce(form({ ...base, reason, days: "30", continuity: "Procure a unidade" }))?.continuity).toBe("Procure a unidade");
    }
  });
  it("recusa motivo, prazo, ids e texto fora do combinado", () => {
    expect(readClosureAnnounce(form({ ...base, reason: "outro" }))).toBeNull();
    expect(readClosureAnnounce(form({ ...base, days: "31" }))).toBeNull();
    expect(readClosureAnnounce(form({ ...base, days: "abc" }))).toBeNull();
    expect(readClosureAnnounce(form({ ...base, link: "x" }))).toBeNull();
    expect(readClosureAnnounce(form({ ...base, continuity: "a".repeat(301) }))).toBeNull();
    expect(readClosureAnnounce(form({ ...base, continuity: "a".repeat(300) }))?.continuity).toHaveLength(300);
  });
  it("concluir e cancelar exigem os três ids", () => {
    expect(readClosureAction(form({ tenant: T, customer: C, closure: K }))).toEqual({ tenant: T, customer: C, closure: K });
    expect(readClosureAction(form({ tenant: T, customer: C, closure: "x" }))).toBeNull();
    expect(readClosureAction(form({ tenant: T, customer: C }))).toBeNull();
  });
  it("rótulos e avisos existem", () => {
    expect(closureReasonLabel("company_closing")).toBe("A empresa encerra o atendimento");
    expect(closureReasonLabel("nada")).toBeNull();
    for (const code of ["anunciado", "cancelado", "concluido", "aviso"]) expect(channelNotice(code)).not.toBeUndefined();
  });
});

describe("indicadores", () => {
  it("a janela só aceita 7, 30 ou 90 dias e cai em 30", () => {
    expect(readWindow("7")).toBe(7);
    expect(readWindow("90")).toBe(90);
    expect(readWindow(["7", "90"])).toBe(7);
    for (const bad of [undefined, "", "0", "9999", "-1", "7; drop", "1e1"]) expect(readWindow(bad)).toBe(30);
  });
  it("todo indicador da ordem tem rótulo", () => {
    for (const key of INDICATOR_ORDER) expect(INDICATOR_LABEL[key]).toBeTruthy();
  });
});
