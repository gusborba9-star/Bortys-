import { describe, expect, it } from "vitest";
import {
  attemptStatusLabel,
  paymentsNotice,
  paymentsNoticeFor,
  readAccount,
  readAttempt,
  readFiscalCancel,
  readIssueResolution,
  readSimFiscal,
  readSimPayment,
  readSimSettlement,
} from "../src/lib/payments-ui";

const U1 = "11111111-1111-4111-8111-111111111111";
const U2 = "22222222-2222-4222-8222-222222222222";
const U3 = "33333333-3333-4333-8333-333333333333";
const KEY = "a".repeat(22);
const form = (o: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(o)) f.set(k, v);
  return f;
};
const scope = { tenant: U1, unit: U2 };

describe("payments-ui readers", () => {
  it("readAccount accepts only the two channels", () => {
    expect(readAccount(form({ ...scope, channel: "payments" }))).toEqual({ ...scope, channel: "payments" });
    expect(readAccount(form({ ...scope, channel: "fiscal" }))?.channel).toBe("fiscal");
    expect(readAccount(form({ ...scope, channel: "other" }))).toBeNull();
    expect(readAccount(form({ tenant: "x", unit: U2, channel: "payments" }))).toBeNull();
  });
  it("readAttempt requires uuids, a known method and a well-formed key", () => {
    const ok = { ...scope, receivable: U3, account: U3, method: "pix", key: KEY };
    expect(readAttempt(form(ok))?.method).toBe("pix");
    expect(readAttempt(form({ ...ok, method: "cash" }))).toBeNull();
    expect(readAttempt(form({ ...ok, key: "curta" }))).toBeNull();
    expect(readAttempt(form({ ...ok, key: "a b".padEnd(30, "c") }))).toBeNull();
    expect(readAttempt(form({ ...ok, receivable: "x" }))).toBeNull();
  });
  it("readFiscalCancel needs a reason of at least 15 characters", () => {
    const ok = { ...scope, document: U3, reason: "x".repeat(15) };
    expect(readFiscalCancel(form(ok))).not.toBeNull();
    expect(readFiscalCancel(form({ ...ok, reason: "x".repeat(14) }))).toBeNull();
    expect(readFiscalCancel(form({ ...ok, reason: "x".repeat(256) }))).toBeNull();
  });
  it("readIssueResolution needs a non-empty resolution", () => {
    expect(readIssueResolution(form({ ...scope, issue: U3, resolution: "  " }))).toBeNull();
    expect(readIssueResolution(form({ ...scope, issue: U3, resolution: "conferido" }))?.resolution).toBe("conferido");
  });
  it("readSimPayment validates event and optional amount", () => {
    const ok = { ...scope, account: U3, attempt: U3, event: "refund_partial" };
    expect(readSimPayment(form(ok))?.cents).toBeNull();
    expect(readSimPayment(form({ ...ok, amount: "10,50" }))?.cents).toBe(1050);
    expect(readSimPayment(form({ ...ok, amount: "0" }))).toBeNull();
    expect(readSimPayment(form({ ...ok, amount: "abc" }))).toBeNull();
    expect(readSimPayment(form({ ...ok, event: "__proto__" }))).toBeNull();
  });
  it("simulator readers reject unknown events", () => {
    expect(readSimFiscal(form({ ...scope, account: U3, document: U3, event: "authorize" }))).not.toBeNull();
    expect(readSimFiscal(form({ ...scope, account: U3, document: U3, event: "x" }))).toBeNull();
    expect(readSimSettlement(form({ ...scope, account: U3, attempt: U3, event: "fee_differs" }))).not.toBeNull();
    expect(readSimSettlement(form({ ...scope, account: U3, attempt: U3, event: "x" }))).toBeNull();
  });
  it("labels and notices never throw on unknown keys", () => {
    expect(attemptStatusLabel("toString")).toBe("Aguardando o provedor");
    expect(paymentsNotice("constructor")).toBeNull();
    expect(paymentsNotice("simulado")?.failed).toBe(false);
    expect(paymentsNoticeFor("42501", "module off")).toBe("desligado");
    expect(paymentsNoticeFor("42501", "denied")).toBe("negado");
    expect(paymentsNoticeFor("23514")).toBe("recusado");
    expect(paymentsNoticeFor("22023")).toBe("invalido");
    expect(paymentsNoticeFor("XX000")).toBe("falha");
  });
});
