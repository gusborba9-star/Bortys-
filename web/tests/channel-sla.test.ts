import { describe, expect, it } from "vitest";
import {
  channelNotice, holdReasonLabel, levelLabel, readGuidanceConfirm, readHold, readMute, readPolicy, readTransfer, replyKindLabel,
} from "../src/lib/channel";

const T = "11111111-1111-4111-8111-111111111111";
const L = "22222222-2222-4222-8222-222222222222";
const M = "33333333-3333-4333-8333-333333333333";
const form = (data: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) f.append(k, v);
  return f;
};

describe("política do canal", () => {
  it("aceita só os prazos oferecidos e textos dentro do limite", () => {
    expect(readPolicy(form({ tenant: T, hours: "24", hours_text: " Seg a sex ", urgency: "" }))).toEqual({ tenant: T, hours: 24, hoursText: "Seg a sex", urgency: null });
    for (const hours of ["0", "3", "169", "abc", ""]) expect(readPolicy(form({ tenant: T, hours }))).toBeNull();
    expect(readPolicy(form({ tenant: T, hours: "8", hours_text: "x".repeat(201) }))).toBeNull();
    expect(readPolicy(form({ tenant: T, hours: "8", urgency: "x".repeat(301) }))).toBeNull();
    expect(readPolicy(form({ tenant: "nao", hours: "8" }))).toBeNull();
  });
});

describe("silenciar, pausar e passar a conversa", () => {
  it("silenciar exige sim ou não", () => {
    expect(readMute(form({ tenant: T, link: L, muted: "yes" }))?.muted).toBe(true);
    expect(readMute(form({ tenant: T, link: L, muted: "no" }))?.muted).toBe(false);
    expect(readMute(form({ tenant: T, link: L, muted: "talvez" }))).toBeNull();
    expect(readMute(form({ tenant: T, link: "x", muted: "yes" }))).toBeNull();
  });

  it("pausar exige motivo da lista e dias da lista; zero retoma", () => {
    expect(readHold(form({ tenant: T, link: L, reason: "awaiting_exam", days: "3" }))).toEqual({ tenant: T, link: L, reason: "awaiting_exam", days: 3 });
    expect(readHold(form({ tenant: T, link: L, days: "0" }))).toEqual({ tenant: T, link: L, reason: null, days: 0 });
    expect(readHold(form({ tenant: T, link: L, reason: "porque sim", days: "3" }))).toBeNull();
    expect(readHold(form({ tenant: T, link: L, reason: "other", days: "8" }))).toBeNull();
    expect(readHold(form({ tenant: T, link: L, reason: "other", days: "4" }))).toBeNull();
    expect(readHold(form({ tenant: T, link: L, reason: "other" }))).toBeNull();
  });

  it("passar exige pessoa e motivo da lista", () => {
    expect(readTransfer(form({ tenant: T, link: L, to: M, reason: "absence" }))).toEqual({ tenant: T, link: L, to: M, reason: "absence" });
    expect(readTransfer(form({ tenant: T, link: L, to: "x", reason: "absence" }))).toBeNull();
    expect(readTransfer(form({ tenant: T, link: L, to: M, reason: "gosto" }))).toBeNull();
    expect(readTransfer(form({ tenant: T, link: L, to: M }))).toBeNull();
  });
});

describe("orientação e rótulos", () => {
  it("confirmar exige vínculo e mensagem", () => {
    expect(readGuidanceConfirm(form({ link: L, reply: M }))).toEqual({ link: L, reply: M });
    expect(readGuidanceConfirm(form({ link: L, reply: "x" }))).toBeNull();
    expect(readGuidanceConfirm(form({ reply: M }))).toBeNull();
  });

  it("rótulos desconhecidos caem num padrão neutro e os avisos novos existem", () => {
    expect(replyKindLabel("guidance")).toBe("Orientação da equipe");
    expect(replyKindLabel("qualquer")).toBe("Resposta da equipe");
    expect(levelLabel("escalated")).toBe("Muito atrasada");
    expect(levelLabel("x")).toBe("No prazo");
    expect(holdReasonLabel("awaiting_patient")).toBe("Aguardando o paciente");
    expect(holdReasonLabel("x")).toBeNull();
    expect(holdReasonLabel(null)).toBeNull();
    for (const code of ["politica", "pausado", "retomado", "transferido", "silenciado", "reativado"]) {
      expect(channelNotice(code)?.failed).toBe(false);
    }
  });
});
