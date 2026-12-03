import { describe, expect, it } from "vitest";
import { readMerge, readUnmerge } from "../src/lib/customers";

const T = "11111111-1111-4111-8111-111111111111";
const A = "22222222-2222-4222-8222-222222222222";
const B = "33333333-3333-4333-8333-333333333333";
const form = (data: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) f.append(k, v);
  return f;
};

describe("unir cadastros", () => {
  it("lê três ids distintos e nada mais", () => {
    expect(readMerge(form({ tenant: T, survivor: A, duplicate: B }))).toEqual({ tenant: T, survivor: A, duplicate: B });
    expect(readMerge(form({ tenant: T, survivor: A, duplicate: A }))).toBeNull();
    expect(readMerge(form({ tenant: T, survivor: A, duplicate: "x" }))).toBeNull();
    expect(readMerge(form({ tenant: T, survivor: A }))).toBeNull();
  });
  it("desfazer aceita o retorno só se for id", () => {
    expect(readUnmerge(form({ tenant: T, duplicate: B, back: A }))?.back).toBe(A);
    expect(readUnmerge(form({ tenant: T, duplicate: B }))?.back).toBeNull();
    expect(readUnmerge(form({ tenant: T, duplicate: B, back: "../x" }))).toBeNull();
  });
});
