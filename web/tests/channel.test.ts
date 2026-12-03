import { describe, expect, it } from "vitest";
import { readConsentToggle, readCounterRequest, readLinkRequest, readLinkRevoke, readReport, REPORT_MAX } from "../src/lib/channel";

const T = "11111111-1111-4111-8111-111111111111";
const C = "22222222-2222-4222-8222-222222222222";
const L = "33333333-3333-4333-8333-333333333333";
const form = (data: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) f.append(k, v);
  return f;
};

describe("canal do cliente", () => {
  it("convite: normaliza o e-mail e só aceita prazos da lista", () => {
    expect(readLinkRequest(form({ tenant: T, customer: C, email: " Maria@Exemplo.com ", days: "7" }))).toEqual({
      tenant: T, customer: C, email: "maria@exemplo.com", days: 7,
    });
    expect(readLinkRequest(form({ tenant: T, customer: C, email: "a@b.co", days: "31" }))).toBeNull();
    expect(readLinkRequest(form({ tenant: T, customer: "x", email: "a@b.co", days: "7" }))).toBeNull();
    expect(readLinkRequest(form({ tenant: T, customer: C, email: "", days: "7" }))).toBeNull();
    expect(readLinkRequest(form({ tenant: T, customer: C, email: "a".repeat(255), days: "7" }))).toBeNull();
  });
  it("convite de balcão: só prazos da lista e ids válidos", () => {
    expect(readCounterRequest(form({ tenant: T, customer: C, minutes: "120" }))).toEqual({ tenant: T, customer: C, minutes: 120 });
    for (const minutes of ["0", "5", "1441", "abc", ""]) expect(readCounterRequest(form({ tenant: T, customer: C, minutes }))).toBeNull();
    expect(readCounterRequest(form({ tenant: "x", customer: C, minutes: "60" }))).toBeNull();
  });
  it("revogar exige os três ids", () => {
    expect(readLinkRevoke(form({ tenant: T, customer: C, link: L }))?.link).toBe(L);
    expect(readLinkRevoke(form({ tenant: T, customer: C, link: "../" }))).toBeNull();
  });
  it("mensagem: tipo da lista e texto de 1 a 1000 caracteres", () => {
    expect(readReport(form({ link: L, kind: "report", body: "  oi  " }))).toEqual({ link: L, kind: "report", body: "oi" });
    expect(readReport(form({ link: L, kind: "diagnosis", body: "oi" }))).toBeNull();
    expect(readReport(form({ link: L, kind: "report", body: "   " }))).toBeNull();
    expect(readReport(form({ link: L, kind: "report", body: "x".repeat(REPORT_MAX + 1) }))).toBeNull();
    expect(readReport(form({ link: L, kind: "report", body: "x".repeat(REPORT_MAX) }))).not.toBeNull();
  });
  it("o acompanhamento do atendimento não é uma finalidade de consentimento", () => {
    expect(readConsentToggle(form({ link: L, purpose: "service_updates", granted: "yes" }))).toBeNull();
    expect(readConsentToggle(form({ link: L, purpose: "survey", granted: "no" }))?.purpose).toBe("survey");
  });
  it("consentimento: só as finalidades conhecidas e sim ou não", () => {
    expect(readConsentToggle(form({ link: L, purpose: "marketing", granted: "yes" }))).toEqual({ link: L, purpose: "marketing", granted: true });
    expect(readConsentToggle(form({ link: L, purpose: "tudo", granted: "yes" }))).toBeNull();
    expect(readConsentToggle(form({ link: L, purpose: "marketing", granted: "talvez" }))).toBeNull();
  });
});
