import { describe, expect, it } from "vitest";
import { readRevoke, readShare, sectionLabel, SHARE_SECTIONS } from "../src/lib/shares";

const T = "11111111-1111-4111-8111-111111111111";
const C = "22222222-2222-4222-8222-222222222222";
const S = "33333333-3333-4333-8333-333333333333";
const form = (data: Record<string, string | string[]>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) for (const item of Array.isArray(v) ? v : [v]) f.append(k, item);
  return f;
};

describe("compartilhar a ficha", () => {
  it("lê só seções da lista e prazos permitidos", () => {
    expect(readShare(form({ tenant: T, customer: C, email: " Ana@Exemplo.test ", days: "7", sections: ["quotes", "requests"] }))).toEqual({
      tenant: T, customer: C, email: "ana@exemplo.test", sections: ["requests", "quotes"], days: 7 });
    expect(readShare(form({ tenant: T, customer: C, email: "a@b.c", days: "30" }))?.sections).toEqual([]);
    for (const bad of ["conversations", "consents", "*", "", "quotes; drop table x"]) {
      expect(readShare(form({ tenant: T, customer: C, email: "a@b.c", days: "7", sections: ["requests", bad] }))).toBeNull();
    }
    for (const days of ["0", "3", "31", "-1", "abc", ""]) {
      expect(readShare(form({ tenant: T, customer: C, email: "a@b.c", days }))).toBeNull();
    }
    expect(readShare(form({ tenant: T, customer: C, email: "", days: "7" }))).toBeNull();
    expect(readShare(form({ tenant: T, customer: C, email: "x".repeat(300), days: "7" }))).toBeNull();
    expect(readShare(form({ tenant: "x", customer: C, email: "a@b.c", days: "7" }))).toBeNull();
    expect(readShare(form({ tenant: T, customer: "x", email: "a@b.c", days: "7" }))).toBeNull();
  });

  it("revogar exige os três identificadores", () => {
    expect(readRevoke(form({ tenant: T, customer: C, share: S }))).toEqual({ tenant: T, customer: C, share: S });
    expect(readRevoke(form({ tenant: T, customer: C, share: "x" }))).toBeNull();
    expect(readRevoke(form({ tenant: T, share: S }))).toBeNull();
  });

  it("rótulos só para seções conhecidas", () => {
    for (const section of SHARE_SECTIONS) expect(sectionLabel(section)).not.toBeNull();
    expect(sectionLabel("__proto__")).toBeNull();
    expect(sectionLabel("toString")).toBeNull();
  });
});
