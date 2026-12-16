import { describe, expect, it } from "vitest";
import { clientIp, declaredEvidence } from "../src/lib/client-evidence";

const from = (h: Record<string, string>) => (name: string) => h[name] ?? null;

describe("evidência de rede declarada pelo app", () => {
  it("só confia no endereço da borda quando roda na hospedagem que a sobrescreve", () => {
    const h = from({ "x-forwarded-for": "203.0.113.9", "x-vercel-forwarded-for": "198.51.100.7" });
    expect(clientIp(h, true)).toBe("198.51.100.7");
    expect(clientIp(h, false)).toBeNull(); // fora da Vercel o cabeçalho é do cliente
    expect(declaredEvidence(h, {})["x-bortys-client-ip"]).toBeUndefined();
    expect(declaredEvidence(h, { VERCEL: "0" })["x-bortys-client-ip"]).toBeUndefined();
    expect(declaredEvidence(h, { VERCEL: "1" })["x-bortys-client-ip"]).toBe("198.51.100.7");
  });
  it("usa o primeiro da lista e descarta o que não é endereço", () => {
    expect(clientIp(from({ "x-forwarded-for": "203.0.113.9, 10.0.0.1" }), true)).toBe("203.0.113.9");
    expect(clientIp(from({ "x-forwarded-for": "2001:db8::1" }), true)).toBe("2001:db8::1");
    for (const bad of ["", "abc", "1.2.3.4; drop table", "<script>", "a".repeat(80), "123", "deadbeef"]) {
      expect(clientIp(from({ "x-forwarded-for": bad }), true)).toBeNull();
    }
  });
  it("nunca repassa cabeçalho x-bortys que veio de fora", () => {
    const out = declaredEvidence(from({ "x-bortys-client-ip": "6.6.6.6", "x-bortys-client-ua": "forjado" }), { VERCEL: "1" });
    expect(out).toEqual({});
  });
  it("limpa e limita o navegador declarado", () => {
    const ua = declaredEvidence(from({ "user-agent": `Mozilla\u0000\n/5.0 ${"x".repeat(900)}` }), {})["x-bortys-client-ua"]!;
    expect(ua.startsWith("Mozilla/5.0 x")).toBe(true);
    expect(ua.length).toBe(300);
    expect(/[^\x20-\x7e]/.test(ua)).toBe(false);
  });
});
