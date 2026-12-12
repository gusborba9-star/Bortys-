import { describe, expect, it } from "vitest";
import { MAX_TRIES, waitMs, withRetry } from "../src/lib/retry";

const nap = async () => {};

describe("withRetry", () => {
  it("repete o impasse e devolve o primeiro sucesso", async () => {
    let calls = 0;
    const out = await withRetry(async () => (++calls < 3 ? { error: { code: "40P01" } } : { error: null }), nap);
    expect(calls).toBe(3);
    expect(out.error).toBeNull();
  });
  it("para no limite e devolve o último erro", async () => {
    let calls = 0;
    const out = await withRetry(async () => (++calls, { error: { code: "40P01" } }), nap);
    expect(calls).toBe(MAX_TRIES);
    expect(out.error?.code).toBe("40P01");
  });
  it("não repete erro de regra de negócio nem de permissão", async () => {
    for (const code of ["23514", "22023", "42501", "23505"]) {
      let calls = 0;
      await withRetry(async () => (++calls, { error: { code } }), nap);
      expect(calls).toBe(1);
    }
  });
  it("a espera cresce e é limitada", () => {
    expect(waitMs(1, () => 0)).toBe(50);
    expect(waitMs(3, () => 0)).toBe(200);
    expect(waitMs(3, () => 0.999)).toBeLessThan(260);
  });
});
