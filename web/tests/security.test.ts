import { describe, expect, it } from "vitest";
import { authCookieOptions } from "@/lib/auth/cookies";
import { LOGIN_REFUSED, LOGIN_THROTTLED, LOGIN_UNAVAILABLE, loginError, readCredentials } from "@/lib/auth/credentials";
import { readSupabaseEnv } from "@/lib/env";
import { accountStatusLabel, unitStateLabel } from "@/lib/labels";
import { contentSecurityPolicy } from "@/lib/security/headers";
import { safeNextPath } from "@/lib/security/redirect";

describe("destino depois do login", () => {
  it.each(["/", "/?aba=1", "/contas/abc", "/contas?q=a%20b"])("mantém %s", (value) => {
    expect(safeNextPath(value)).toBe(value);
  });

  it.each([
    undefined, null, 1, ["/a"], "", "a", "https://exemplo.invalid", "//exemplo.invalid", "///exemplo.invalid",
    "/\\exemplo.invalid", "\\\\exemplo.invalid", "/\texemplo.invalid", "/\n/exemplo.invalid", "/a\u0000",
    "javascript:alert(1)", " /a", "/..//exemplo.invalid", "/.//exemplo.invalid", "/%2e%2e//exemplo.invalid",
    "/login", "/login?next=//x", "/" + "a".repeat(600),
  ])("recusa %j", (value) => {
    expect(safeNextPath(value)).toBe("/");
  });

  it("nunca produz um endereço de outro site", () => {
    const pieces = ["/", "\\", ".", "..", "%2f", "%5c", "@", ":", "x", "?", "#", " ", "\t"];
    for (const a of pieces) {
      for (const b of pieces) {
        for (const c of pieces) {
          for (const d of pieces) {
            const result = safeNextPath(`/${a}${b}${c}${d}exemplo.invalid`);
            expect(new URL(result, "https://site.invalid").origin).toBe("https://site.invalid");
            expect(result.startsWith("//")).toBe(false);
          }
        }
      }
    }
  });
});

const jwt = (payload: object) => `a.${Buffer.from(JSON.stringify(payload)).toString("base64url")}.c`;
const env = (url: string, key: string) => () => readSupabaseEnv({ SUPABASE_URL: url, SUPABASE_PUBLISHABLE_KEY: key });

describe("configuração", () => {
  it("aceita chave publicável e anon", () => {
    expect(env("https://x.supabase.co/qualquer", "sb_publishable_abc")()).toEqual({
      url: "https://x.supabase.co",
      publishableKey: "sb_publishable_abc",
    });
    expect(env("http://localhost:54321", jwt({ role: "anon" }))).not.toThrow();
    expect(env("http://127.0.0.1:54321", jwt({ role: "anon" }))).not.toThrow();
  });

  it.each(["sb_secret_abc", jwt({ role: "service_role" }), jwt({}), "qualquer", "a.%%%.c"])(
    "recusa a chave %s sem repetir o valor",
    (key) => {
      expect(env("https://x.supabase.co", key)).toThrowError(/publicável/);
      try {
        env("https://x.supabase.co", key)();
      } catch (error) {
        expect(String(error)).not.toContain(key);
      }
    },
  );

  it.each(["http://x.supabase.co", "ftp://x", "x.supabase.co", "http://localhost.exemplo.invalid"])(
    "recusa o endereço %s",
    (url) => {
      expect(env(url, "sb_publishable_abc")).toThrow();
    },
  );

  it("falha sem configuração", () => {
    expect(() => readSupabaseEnv({})).toThrow();
    expect(env(" ", "sb_publishable_abc")).toThrow();
  });
});

describe("cookies", () => {
  it("em produção são protegidos e presos a este endereço", () => {
    expect(authCookieOptions(true)).toEqual({
      name: "__Host-bortys-auth", path: "/", httpOnly: true, secure: true, sameSite: "lax",
    });
    expect(authCookieOptions(false).httpOnly).toBe(true);
  });
});

describe("política de conteúdo", () => {
  const production = contentSecurityPolicy("abc", { dev: false, https: true });

  it("só roda o que o servidor assinou", () => {
    expect(production).toContain("script-src 'self' 'nonce-abc' 'strict-dynamic';");
    expect(production).not.toMatch(/unsafe|\*|https:/);
    expect(production).toContain("upgrade-insecure-requests");
  });

  it("afrouxa apenas no desenvolvimento", () => {
    expect(contentSecurityPolicy("abc", { dev: true, https: false })).toContain("'unsafe-eval'");
    expect(contentSecurityPolicy("abc", { dev: false, https: false })).not.toContain("upgrade-insecure-requests");
  });
});

const form = (entries: Record<string, string | Blob>) => {
  const data = new FormData();
  for (const [key, value] of Object.entries(entries)) data.set(key, value);
  return data;
};

describe("credenciais", () => {
  it("limpa o e-mail e não mexe na senha", () => {
    expect(readCredentials(form({ email: " a@b.co ", password: " s " }))).toEqual({ email: "a@b.co", password: " s " });
  });

  it.each<Record<string, string | Blob>>([
    {}, { email: "a@b.co" }, { password: "x" }, { email: "sem-arroba", password: "x" },
    { email: "a b@c", password: "x" }, { email: "a@" + "b".repeat(300), password: "x" },
    { email: "a@b.co", password: "" }, { email: "a@b.co", password: "x".repeat(73) },
    { email: "a@b.co", password: "é".repeat(37) }, { email: "a@b.co", password: new Blob(["x"]) },
  ])("recusa entrada inválida %#", (entries) => {
    expect(readCredentials(form(entries))).toBeNull();
  });

  it("não distingue os motivos da recusa", () => {
    for (const status of [400, 401, 403, 404, 422]) expect(loginError(status)).toBe(LOGIN_REFUSED);
    expect(loginError(429)).toBe(LOGIN_THROTTLED);
    for (const status of [undefined, 0, 500, 503]) expect(loginError(status)).toBe(LOGIN_UNAVAILABLE);
  });
});

describe("rótulos", () => {
  it("não mostra código interno desconhecido", () => {
    expect(accountStatusLabel("active")).toBe("Conta ativa");
    expect(accountStatusLabel("novo_estado")).toBe("Situação desconhecida");
    expect(unitStateLabel("novo_estado")).toBe("situação desconhecida");
  });
});
