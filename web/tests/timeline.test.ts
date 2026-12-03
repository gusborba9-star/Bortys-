import { describe, expect, it } from "vitest";
import { kindLabel, money, readBefore, statusLabel } from "../src/lib/timeline";

describe("linha do tempo", () => {
  it("só entende cursor que é data e devolve em ISO", () => {
    expect(readBefore("2026-12-02T10:00:00Z")).toBe("2026-12-02T10:00:00.000Z");
    expect(readBefore(["2026-12-02T10:00:00Z", "x"])).toBe("2026-12-02T10:00:00.000Z");
    for (const bad of ["", "ontem", "1; drop table customers", undefined, null, 5, "9".repeat(60)]) expect(readBefore(bad)).toBeNull();
  });

  it("rótulos conhecidos traduzem e o resto cai no valor cru", () => {
    expect(kindLabel("quote")).toBe("Orçamento");
    expect(kindLabel("__proto__")).toBeNull();
    expect(statusLabel("draft")).toBe("rascunho");
    expect(statusLabel("constructor")).toBeNull();
  });

  it("moeda inválida volta ao real e o valor sai formatado", () => {
    expect(money("pt-BR", 12345, "BRL")).toContain("123,45");
    expect(money("pt-BR", 12345, "xx; drop")).toContain("123,45");
    expect(money("en", 12345, "USD")).toContain("123.45");
  });
});
