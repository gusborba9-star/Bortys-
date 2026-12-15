// Prévia sem banco: o Preview nunca se conecta ao banco, nem a um banco de Production por engano (docs/onda-1/adr/ADR-0013).
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { BackendDisabledError, backendDisabled, readEmailEnv, readPaymentsEnv, readSupabaseEnv } from "../src/lib/env";

const VARS = {
  SUPABASE_URL: "https://exemplo-oficial.supabase.co",
  SUPABASE_PUBLISHABLE_KEY: "sb_publishable_exemplo",
  BORTYS_WORKER_DATABASE_URL: "postgresql://x:y@host/db",
  CRON_SECRET: "segredo",
  RESEND_API_KEY: "re_x",
  EMAIL_SENDING: "on",
  PAYMENTS_PROCESSING: "on",
};

describe("modo sem banco", () => {
  it("liga em Preview e com BORTYS_BACKEND=off; desligado em Production, desenvolvimento e sem variável", () => {
    expect(backendDisabled({ VERCEL_ENV: "preview" })).toBe(true);
    expect(backendDisabled({ BORTYS_BACKEND: "off" })).toBe(true);
    expect(backendDisabled({ VERCEL_ENV: "production" })).toBe(false);
    expect(backendDisabled({ VERCEL_ENV: "development" })).toBe(false);
    expect(backendDisabled({})).toBe(false);
  });

  it("no Preview a configuração do Supabase é recusada MESMO com variáveis válidas (sem volta para Production)", () => {
    expect(() => readSupabaseEnv({ ...VARS, VERCEL_ENV: "preview" })).toThrow(BackendDisabledError);
    expect(() => readSupabaseEnv({ ...VARS, BORTYS_BACKEND: "off" })).toThrow(BackendDisabledError);
    try {
      readSupabaseEnv({ ...VARS, VERCEL_ENV: "preview" });
    } catch (e) {
      expect(String((e as Error).message)).not.toContain("supabase.co");
    }
  });

  it("em Production e no desenvolvimento a configuração continua valendo", () => {
    expect(readSupabaseEnv({ ...VARS, VERCEL_ENV: "production" }).url).toBe("https://exemplo-oficial.supabase.co");
    expect(readSupabaseEnv({ SUPABASE_URL: "http://127.0.0.1:54321", SUPABASE_PUBLISHABLE_KEY: "sb_publishable_local" }).url).toBe("http://127.0.0.1:54321");
  });

  it("e-mail e cobrança ficam desligados e sem endereço de banco no Preview", () => {
    const mail = readEmailEnv({ ...VARS, VERCEL_ENV: "preview" });
    expect(mail).toMatchObject({ enabled: false, workerDatabaseUrl: undefined, cronSecret: undefined, resendApiKey: undefined });
    const pay = readPaymentsEnv({ ...VARS, VERCEL_ENV: "preview" });
    expect(pay).toMatchObject({ enabled: false, workerDatabaseUrl: undefined, cronSecret: undefined });
    expect(readEmailEnv({ ...VARS, VERCEL_ENV: "production" }).enabled).toBe(true);
  });
});

describe("proxy com BORTYS_BACKEND=off (desligamento total)", () => {
  const createServerClient = vi.fn();
  beforeEach(() => {
    createServerClient.mockClear();
    vi.resetModules();
    vi.doMock("@supabase/ssr", () => ({ createServerClient }));
    vi.stubEnv("VERCEL_ENV", "preview");
    vi.stubEnv("BORTYS_BACKEND", "off");
    vi.stubEnv("SUPABASE_URL", VARS.SUPABASE_URL);
    vi.stubEnv("SUPABASE_PUBLISHABLE_KEY", VARS.SUPABASE_PUBLISHABLE_KEY);
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("rede proibida na prévia"))));
  });

  it("leitura mostra a página explicativa, sem criar cliente de banco e sem rede", async () => {
    const { NextRequest } = await import("next/server");
    const { proxy } = await import("../src/proxy");
    for (const path of ["/", "/login", "/empresas/abc", "/api/worker/email"]) {
      const res = await proxy(new NextRequest(`https://previa.vercel.app${path}`));
      expect(res.headers.get("x-middleware-rewrite")).toContain("/previa-sem-banco");
      expect(res.headers.get("cache-control")).toBe("private, no-store");
      expect(res.headers.get("x-robots-tag")).toContain("noindex");
    }
    expect(createServerClient).not.toHaveBeenCalled();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("qualquer envio (login, ação, webhook, worker) é recusado com 503", async () => {
    const { NextRequest } = await import("next/server");
    const { proxy } = await import("../src/proxy");
    for (const path of ["/login", "/empresas/abc/clientes", "/api/webhooks/payments/x", "/api/worker/payments"]) {
      const res = await proxy(new NextRequest(`https://previa.vercel.app${path}`, { method: "POST", body: "x" }));
      expect(res.status).toBe(503);
    }
    expect(createServerClient).not.toHaveBeenCalled();
  });
});

describe("contrato do código: um único ponto lê credenciais de banco", () => {
  const walk = (dir: string): string[] =>
    readdirSync(dir).flatMap((n) => {
      const p = join(dir, n);
      return statSync(p).isDirectory() ? walk(p) : /\.(ts|tsx)$/.test(n) ? [p] : [];
    });
  const files = walk(join(__dirname, "../src"));

  it("nenhum arquivo, além de lib/env.ts, nomeia as variáveis de banco", () => {
    const offenders = files.filter((f) => !f.endsWith("lib/env.ts") && /SUPABASE_URL|SUPABASE_PUBLISHABLE_KEY|BORTYS_WORKER_DATABASE_URL|DATABASE_URL/.test(readFileSync(f, "utf8")));
    expect(offenders).toEqual([]);
  });

  it("clientes de banco só são criados em proxy.ts e lib/supabase/*, todos passando por readSupabaseEnv", () => {
    const makers = files.filter((f) => /createServerClient|createBrowserClient|createClient\(\s*["'`]http|from "pg"/.test(readFileSync(f, "utf8")) && !/lib\/supabase\//.test(f) && !f.endsWith("src/proxy.ts"));
    const external = makers.filter((f) => !/(email|payments).*worker|lib\/(email|payments)\//.test(f));
    expect(external).toEqual([]);
    for (const f of [...files.filter((x) => /lib\/supabase\//.test(x)), files.find((x) => x.endsWith("src/proxy.ts"))!]) {
      expect(readFileSync(f, "utf8")).toContain("readSupabaseEnv");
      // e todos desviam para a API simulada no Preview, antes de ler qualquer variável
      if (/lib\/supabase\/(server|anon)\.ts$/.test(f)) expect(readFileSync(f, "utf8").indexOf("previewSimulated")).toBeLessThan(readFileSync(f, "utf8").indexOf("readSupabaseEnv(process.env)"));
    }
  });
});
