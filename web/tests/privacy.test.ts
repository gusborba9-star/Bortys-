import { describe, expect, it } from "vitest";
import {
  brasiliaToIso, clientIp, isCpf, isDate, privacyFailure, privacyNotice, readBasis, readErasure, readGuardianDeclaration,
  readIncidentOpen, readPatientRequest, readResolve, readContact, readRepresentation,
} from "../src/lib/privacy";

const T = "11111111-1111-4111-8111-111111111111";
const L = "22222222-2222-4222-8222-222222222222";
const form = (data: Record<string, string | string[]>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) for (const x of Array.isArray(v) ? v : [v]) f.append(k, x);
  return f;
};
const guardian = { link: L, name: "Maria Souza", cpf: "529.982.247-25", contact: "11 99999-0000", relation: "parent", declare: "on" };

describe("validações de privacidade", () => {
  it("CPF confere os dígitos e recusa repetidos", () => {
    expect(isCpf("529.982.247-25")).toBe(true);
    expect(isCpf("52998224726")).toBe(false);
    expect(isCpf("111.111.111-11")).toBe(false);
    expect(isCpf("123")).toBe(false);
  });
  it("data só vale se existir no calendário", () => {
    expect(isDate("2020-02-29")).toBe(true);
    expect(isDate("2021-02-29")).toBe(false);
    expect(isDate("1800-01-01")).toBe(false);
    expect(isDate("2020-2-9")).toBe(false);
    expect(isDate(null)).toBe(false);
  });
  it("o IP vem do primeiro endereço e recusa lixo", () => {
    expect(clientIp("203.0.113.9, 10.0.0.1")).toBe("203.0.113.9");
    expect(clientIp("2001:db8::1")).toBe("2001:db8::1");
    expect(clientIp("999.1.1.1")).toBeNull();
    expect(clientIp("abc")).toBeNull();
    expect(clientIp(null)).toBeNull();
    expect(clientIp("'; drop table x; --")).toBeNull();
  });
  it("horário de Brasília vira instante UTC e recusa data inexistente", () => {
    expect(brasiliaToIso("2026-12-04T21:00")).toBe("2026-12-05T00:00:00.000Z");
    expect(brasiliaToIso("2026-02-30T10:00")).toBeNull();
    expect(brasiliaToIso("2026-12-04T25:00")).toBeNull();
    expect(brasiliaToIso("2026-12-04")).toBeNull();
  });
  it("pedido do paciente: tipo fechado e observação limitada", () => {
    expect(readPatientRequest(form({ link: L, kind: "deletion", note: " " }))).toEqual({ link: L, kind: "deletion", note: null });
    expect(readPatientRequest(form({ link: L, kind: "hack" }))).toBeNull();
    expect(readPatientRequest(form({ link: L, kind: "access", note: "x".repeat(501) }))).toBeNull();
    expect(readPatientRequest(form({ link: "nao", kind: "access" }))).toBeNull();
  });
  it("consentimento só liga ou desliga", () => {
    expect(readBasis(form({ link: L, granted: "on" }))).toEqual({ link: L, granted: true });
    expect(readBasis(form({ link: L, granted: "talvez" }))).toBeNull();
  });
  it("declaração do responsável exige a caixa marcada, CPF válido e processo do curador", () => {
    expect(readGuardianDeclaration(form(guardian))?.cpf).toBe("52998224725");
    expect(readGuardianDeclaration(form({ ...guardian, declare: "" }))).toBeNull();
    expect(readGuardianDeclaration(form({ ...guardian, cpf: "111.111.111-11" }))).toBeNull();
    expect(readGuardianDeclaration(form({ ...guardian, relation: "curator" }))).toBeNull();
    expect(readGuardianDeclaration(form({ ...guardian, relation: "curator", case_ref: "1234567-89.2024" }))?.relation).toBe("curator");
    expect(readGuardianDeclaration(form({ ...guardian, birth: "2030-13-01" }))).toBeNull();
  });
  it("recusar um pedido exige explicação; atender não", () => {
    expect(readResolve(form({ tenant: T, request: L, outcome: "refused", reason: "no_data" }))).toBeNull();
    expect(readResolve(form({ tenant: T, request: L, outcome: "refused", reason: "no_data", note: "Sem cadastro" }))?.outcome).toBe("refused");
    expect(readResolve(form({ tenant: T, request: L, outcome: "done", reason: "answered" }))?.note).toBeNull();
    expect(readResolve(form({ tenant: T, request: L, outcome: "done", reason: "no_data" }))).toBeNull();
  });
  it("exclusão só com a confirmação marcada", () => {
    expect(readErasure(form({ tenant: T, request: L }))).toBeNull();
    expect(readErasure(form({ tenant: T, request: L, confirm: "on" }))).toEqual({ tenant: T, request: L });
  });
  it("contato do encarregado: e-mail válido ou vazio para limpar", () => {
    expect(readContact(form({ tenant: T, email: " DPO@Empresa.com " }))?.email).toBe("dpo@empresa.com");
    expect(readContact(form({ tenant: T, email: "" }))?.email).toBeNull();
    expect(readContact(form({ tenant: T, email: "sem-arroba" }))).toBeNull();
  });
  it("curatela liga ou desliga", () => {
    expect(readRepresentation(form({ tenant: T, customer: L, on: "off" }))?.on).toBe(false);
    expect(readRepresentation(form({ tenant: T, customer: L, on: "x" }))).toBeNull();
  });
  it("incidente: título, descrição, gravidade e ciência obrigatórios; tipos repetidos ou inventados somem", () => {
    const ok = { title: "Vazamento", description: "Planilha enviada ao destino errado", severity: "high", aware_at: "2026-12-04T10:00" };
    expect(readIncidentOpen(form({ ...ok, kinds: ["contact", "contact", "xyz"] }))?.kinds).toEqual(["contact"]);
    expect(readIncidentOpen(form({ ...ok, severity: "enorme" }))).toBeNull();
    expect(readIncidentOpen(form({ ...ok, aware_at: "ontem" }))).toBeNull();
    expect(readIncidentOpen(form({ ...ok, occurred_at: "lixo" }))).toBeNull();
  });
  it("avisos: só chaves conhecidas; erro do banco vira aviso sem vazar a mensagem", () => {
    expect(privacyNotice("pedido")?.failed).toBe(false);
    expect(privacyNotice("__proto__")).toBeNull();
    expect(privacyNotice(undefined)).toBeNull();
    expect(privacyFailure("42501")).toBe("negado");
    expect(privacyFailure("53400")).toBe("limite");
    expect(privacyFailure("XX000")).toBe("falha");
  });
});
