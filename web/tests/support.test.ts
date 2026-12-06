import { describe, expect, it } from "vitest";
import { readDecision, readGrant, supportFailure, supportNotice, supportStatusLabel } from "../src/lib/support";

const TENANT = "11111111-1111-4111-8111-111111111111";
const REQ = "22222222-2222-4222-8222-222222222222";
const form = (fields: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(fields)) f.set(k, v);
  return f;
};

describe("support grant form", () => {
  it("accepts a proactive grant with a reason and a period", () => {
    expect(readGrant(form({ tenant: TENANT, hours: "4", reason: "  Erro ao enviar lembretes  " }))).toEqual({
      tenant: TENANT, hours: 4, reason: "Erro ao enviar lembretes", request: null,
    });
  });
  it("accepts the answer to a request without a typed reason, and drops any reason sent along", () => {
    expect(readGrant(form({ tenant: TENANT, hours: "24", request: REQ, reason: "ignorado" }))).toEqual({
      tenant: TENANT, hours: 24, reason: null, request: REQ,
    });
  });
  it("refuses periods outside 1 to 72 hours and non-integers", () => {
    for (const hours of ["0", "73", "-1", "1.5", "abc", ""]) {
      expect(readGrant(form({ tenant: TENANT, hours, reason: "Motivo suficiente" })), hours).toBeNull();
    }
    expect(readGrant(form({ tenant: TENANT, hours: "72", reason: "Motivo suficiente" }))).not.toBeNull();
  });
  it("refuses a proactive grant with a short, long or missing reason", () => {
    expect(readGrant(form({ tenant: TENANT, hours: "4" }))).toBeNull();
    expect(readGrant(form({ tenant: TENANT, hours: "4", reason: "curto" }))).toBeNull();
    expect(readGrant(form({ tenant: TENANT, hours: "4", reason: "x".repeat(501) }))).toBeNull();
    expect(readGrant(form({ tenant: TENANT, hours: "4", reason: "x".repeat(500) }))).not.toBeNull();
  });
  it("refuses a malformed company or request id", () => {
    expect(readGrant(form({ tenant: "x", hours: "4", reason: "Motivo suficiente" }))).toBeNull();
    expect(readGrant(form({ tenant: TENANT, hours: "4", request: "nao-e-uuid", reason: "Motivo suficiente" }))).toBeNull();
  });
});

describe("support decisions and notices", () => {
  it("reads the request or access id by field", () => {
    expect(readDecision(form({ tenant: TENANT, request: REQ }), "request")).toEqual({ tenant: TENANT, id: REQ });
    expect(readDecision(form({ tenant: TENANT, access: REQ }), "access")).toEqual({ tenant: TENANT, id: REQ });
    expect(readDecision(form({ tenant: TENANT, access: REQ }), "request")).toBeNull();
    expect(readDecision(form({ tenant: TENANT, request: "x" }), "request")).toBeNull();
  });
  it("maps database errors to notices", () => {
    expect(supportFailure("42501")).toBe("negado");
    expect(supportFailure("22023", "already granted")).toBe("ja_liberado");
    expect(supportFailure("22023", "unknown request")).toBe("desatualizado");
    expect(supportFailure("22023", "invalid period")).toBe("invalido");
    expect(supportFailure("23514")).toBe("invalido");
    expect(supportFailure("XX000")).toBe("falha");
    for (const key of ["negado", "ja_liberado", "desatualizado", "invalido", "falha"]) expect(supportNotice(key)?.failed).toBe(true);
    for (const key of ["liberado", "recusado", "revogado"]) expect(supportNotice(key)?.failed).toBe(false);
    expect(supportNotice("__proto__")).toBeNull();
  });
  it("labels an expired grant as ended, not as granted", () => {
    expect(supportStatusLabel("granted", true)).toBe("Liberado");
    expect(supportStatusLabel("granted", false)).toBe("Prazo encerrado");
    expect(supportStatusLabel("requested", false)).toBe("Pedido aguardando sua resposta");
  });
});
