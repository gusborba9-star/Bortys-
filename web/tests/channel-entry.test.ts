import { describe, expect, it } from "vitest";
import {
  channelNotice, entryCodeFrom, readEntryCreate, readEntryRequest, readEntryRevoke, readRequestDecision, readRequestId,
} from "../src/lib/channel";

const T = "11111111-1111-4111-8111-111111111111";
const U = "22222222-2222-4222-8222-222222222222";
const R = "33333333-3333-4333-8333-333333333333";
const CODE = "0123456789abcdef0123456789abcdef";
const form = (data: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) f.append(k, v);
  return f;
};

describe("QR fixo da recepção", () => {
  it("o código aceita o link inteiro e recusa o que não tem 32 letras e números", () => {
    expect(entryCodeFrom(CODE)).toBe(CODE);
    expect(entryCodeFrom(` https://x.test/canal/entrada#${CODE.toUpperCase()} `)).toBe(CODE);
    expect(entryCodeFrom("abc")).toBeNull();
    expect(entryCodeFrom(null)).toBeNull();
    expect(entryCodeFrom("a".repeat(3000))).toBeNull();
  });

  it("criar QR: nome obrigatório até 80, unidade e profissional opcionais mas válidos", () => {
    expect(readEntryCreate(form({ tenant: T, label: " Recepção ", unit: "", member: "" }))).toEqual({ tenant: T, label: "Recepção", unit: null, member: null });
    expect(readEntryCreate(form({ tenant: T, label: "A", unit: U, member: U }))).toEqual({ tenant: T, label: "A", unit: U, member: U });
    expect(readEntryCreate(form({ tenant: T, label: "", unit: "", member: "" }))).toBeNull();
    expect(readEntryCreate(form({ tenant: T, label: "x".repeat(81), unit: "", member: "" }))).toBeNull();
    expect(readEntryCreate(form({ tenant: T, label: "A", unit: "nao", member: "" }))).toBeNull();
    expect(readEntryCreate(form({ tenant: "nao", label: "A" }))).toBeNull();
  });

  it("encerrar QR e decidir pedido exigem identificadores válidos", () => {
    expect(readEntryRevoke(form({ tenant: T, entry: U }))).toEqual({ tenant: T, entry: U });
    expect(readEntryRevoke(form({ tenant: T, entry: "x" }))).toBeNull();
    expect(readRequestDecision(form({ tenant: T, request: R, decision: "approve", customer: U }))).toEqual({ tenant: T, request: R, customer: U, approve: true });
    expect(readRequestDecision(form({ tenant: T, request: R, decision: "approve" }))).toEqual({ tenant: T, request: R, customer: null, approve: true });
    expect(readRequestDecision(form({ tenant: T, request: R, decision: "reject", customer: U }))).toEqual({ tenant: T, request: R, customer: null, approve: false });
    expect(readRequestDecision(form({ tenant: T, request: R, decision: "talvez" }))).toBeNull();
    expect(readRequestDecision(form({ tenant: T, request: R, decision: "approve", customer: "x" }))).toBeNull();
    expect(readRequestId(form({ request: R }))).toBe(R);
    expect(readRequestId(form({ request: "x" }))).toBeNull();
  });

  it("pedido do paciente: nome até 120, telefone opcional até 40, código obrigatório", () => {
    expect(readEntryRequest(form({ code: CODE, name: " Joana ", phone: " 11 9 " }))).toEqual({ code: CODE, name: "Joana", phone: "11 9" });
    expect(readEntryRequest(form({ code: CODE, name: "Joana", phone: "" }))).toEqual({ code: CODE, name: "Joana", phone: null });
    expect(readEntryRequest(form({ code: CODE, name: "", phone: "" }))).toBeNull();
    expect(readEntryRequest(form({ code: CODE, name: "x".repeat(121) }))).toBeNull();
    expect(readEntryRequest(form({ code: CODE, name: "J", phone: "1".repeat(41) }))).toBeNull();
    expect(readEntryRequest(form({ code: "curto", name: "J" }))).toBeNull();
  });

  it("avisos só existem para códigos conhecidos", () => {
    expect(channelNotice("criado")?.failed).toBe(false);
    expect(channelNotice("limite")?.failed).toBe(true);
    expect(channelNotice("__proto__")).toBeNull();
    expect(channelNotice(["criado"])).toBeNull();
  });
});

describe("resposta da equipe", () => {
  const L = "44444444-4444-4444-8444-444444444444";
  it("exige identificadores, texto de 1 a 1000 e o marcador de manter a tarefa", async () => {
    const { readReply } = await import("../src/lib/channel");
    expect(readReply(form({ tenant: T, customer: U, link: L, body: " Pode vir " }))).toEqual({ tenant: T, customer: U, link: L, body: "Pode vir", close: true, kind: "answer" });
    expect(readReply(form({ tenant: T, customer: U, link: L, body: "ok", keep: "yes" }))?.close).toBe(false);
    expect(readReply(form({ tenant: T, customer: U, link: L, body: "ok", keep: "talvez" }))).toBeNull();
    expect(readReply(form({ tenant: T, customer: U, link: L, body: "  " }))).toBeNull();
    expect(readReply(form({ tenant: T, customer: U, link: L, body: "x".repeat(1001) }))).toBeNull();
    expect(readReply(form({ tenant: T, customer: U, link: "x", body: "ok" }))).toBeNull();
  });

  it("aceita só os três tipos de mensagem da equipe", async () => {
    const { readReply } = await import("../src/lib/channel");
    for (const kind of ["answer", "guidance", "confirmation"]) {
      expect(readReply(form({ tenant: T, customer: U, link: L, body: "ok", kind }))?.kind).toBe(kind);
    }
    for (const kind of ["diagnosis", "prescription", "", "ANSWER"]) {
      expect(readReply(form({ tenant: T, customer: U, link: L, body: "ok", kind }))).toBeNull();
    }
  });
});
