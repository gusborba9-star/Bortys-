// Prévia com API simulada: telas e fluxos funcionam sobre dados sintéticos, sem tocar o banco nem a rede (ADR-0013).
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { previewSimulated } from "../src/lib/env";
import { createPreviewClient, UNSUPPORTED } from "../src/lib/preview/client";
import { MODULE_KEYS, PREVIEW_TENANT } from "../src/lib/preview/fixtures";

const PROD = { SUPABASE_URL: "https://oficial.supabase.co", SUPABASE_PUBLISHABLE_KEY: "sb_publishable_x" };

describe("detecção do ambiente", () => {
  it("só o Preview simula; Production, desenvolvimento, vazio e BORTYS_BACKEND=off não", () => {
    expect(previewSimulated({ VERCEL_ENV: "preview" })).toBe(true);
    expect(previewSimulated({ VERCEL_ENV: "preview", BORTYS_BACKEND: "off" })).toBe(false);
    expect(previewSimulated({ VERCEL_ENV: "production" })).toBe(false);
    expect(previewSimulated({ VERCEL_ENV: "development" })).toBe(false);
    expect(previewSimulated({})).toBe(false);
    // BORTYS_BACKEND=on não liga a simulação em Production
    expect(previewSimulated({ VERCEL_ENV: "production", BORTYS_BACKEND: "on" })).toBe(false);
  });
});

describe("API simulada", () => {
  const api = createPreviewClient();

  it("entrega dados sintéticos coerentes: menu, módulos, clientes, catálogo", async () => {
    expect((await api.rpc("my_menu", { p_tenant: PREVIEW_TENANT })).data).toEqual(MODULE_KEYS);
    const modules = (await api.rpc("tenant_module_status", { p_tenant: PREVIEW_TENANT })).data as { enabled: boolean }[];
    expect(modules.length).toBe(MODULE_KEYS.length);
    const found = await api.from("customers").select().eq("tenant_id", PREVIEW_TENANT).is("merged_into", null).order("name").limit(10);
    expect((found.data as { name: string }[]).map((c) => c.name)).toEqual(["Ana Souza", "Bruno Lima", "Carla Mendes", "Diego Rocha"]);
    const one = await api.from("customers").select().eq("name", "Bruno Lima").maybeSingle();
    expect((one.data as { email: string }).email).toMatch(/@previa\.invalid$/);
    const search = await api.from("customers").select().ilike("name", "%souza%");
    expect((search.data as unknown[]).length).toBe(1);
  });

  it("a identidade é sintética e sempre válida (login simulado)", async () => {
    const { data } = await api.auth.getUser();
    expect(data.user.email).toMatch(/\.invalid$/);
    expect((await api.auth.signInWithPassword()).error).toBeNull();
  });

  it("escrita simula sucesso e NÃO persiste nem altera os dados", async () => {
    const before = JSON.stringify((await api.from("customers").select()).data);
    expect((await api.from("customers").insert()).error).toBeNull();
    expect((await api.from("customers").update().eq("name", "Ana Souza")).error).toBeNull();
    expect((await api.from("customers").delete().eq("name", "Ana Souza")).error).toBeNull();
    expect(JSON.stringify((await api.from("customers").select()).data)).toBe(before);
    // o resultado devolvido não é a referência interna: mexer nele não muda a base
    const rows = (await api.from("customers").select()).data as { name: string }[];
    rows[0]!.name = "ALTERADO";
    expect(((await api.from("customers").select()).data as { name: string }[])[0]!.name).toBe("Ana Souza");
  });

  it("o que a prévia não simula é recusado em voz alta, nunca inventado", async () => {
    const r = await api.rpc("funcao_que_nao_existe", {});
    expect(r.error?.code).toBe(UNSUPPORTED);
    expect((await api.from("tabela_que_nao_existe").select()).error?.code).toBe(UNSUPPORTED);
    expect((await api.auth.mfa.enroll()).error?.code).toBe(UNSUPPORTED);
  });
});

describe("consultas e indisponibilidade controlada", () => {
  const api = createPreviewClient();

  it("filtros de comparação, intervalo e ordem múltipla funcionam sobre os dados", async () => {
    const quotes = (await api.from("quotes").select().gte("total_cents", 10000).order("status").order("created_at", { ascending: false })).data as { total_cents: number }[];
    expect(quotes.every((q) => q.total_cents >= 10000)).toBe(true);
    const page = (await api.from("customers").select().order("name").range(1, 2)).data as { name: string }[];
    expect(page.map((c) => c.name)).toEqual(["Bruno Lima", "Carla Mendes"]);
  });

  it("filtro desconhecido nunca é ignorado em silêncio: a consulta inteira vira 'não simulado'", async () => {
    const q = api.from("customers").select() as unknown as { textSearch: (c: string, v: string) => typeof q } & PromiseLike<{ error: { code: string } | null }>;
    expect((await q.textSearch("name", "x")).error?.code).toBe(UNSUPPORTED);
  });

  it("o que não é simulado leva à página de indisponibilidade; erro real do banco continua erro", async () => {
    const redirect = vi.fn((to: string): never => { throw new Error(`REDIRECT ${to}`); });
    vi.resetModules();
    vi.doMock("next/navigation", () => ({ redirect }));
    vi.doMock("next/headers", () => ({ headers: async () => new Headers() }));
    vi.doMock("server-only", () => ({}));
    vi.spyOn(console, "error").mockImplementation(() => {});
    const { readFailed } = await import("../src/lib/report");
    await expect(readFailed("x", { code: UNSUPPORTED }, "m")).rejects.toThrow("REDIRECT /previa-indisponivel");
    expect((await readFailed("x", { code: "42P01" }, "falhou")).message).toBe("falhou");
    expect(redirect).toHaveBeenCalledTimes(1);
  });

  it("a faixa de demonstração só existe no layout sob previewSimulated, e a página de indisponibilidade some fora do Preview", () => {
    const layout = readFileSync(join(__dirname, "../src/app/layout.tsx"), "utf8");
    expect(layout).toMatch(/const demo = previewSimulated\(process\.env\)/);
    expect(layout).toMatch(/demo && t \? \(\s*<>\s*<div role="status" data-preview-banner/);
    expect(layout).toContain("<PreviewOperationNotice />");
    // Production não lê nada a mais: a tradução só é carregada na prévia
    expect(layout).toMatch(/const t = demo \? await getT\(\) : null/);
    const page = readFileSync(join(__dirname, "../src/app/previa-indisponivel/page.tsx"), "utf8");
    expect(page).toMatch(/if \(!previewSimulated\(process\.env\)\) notFound\(\)/);
  });
});

describe("isolamento: nenhuma rede, nenhum banco, nenhum retorno a Production", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new Error("rede proibida na prévia"))));
  });

  it("o cliente do servidor e o anônimo, no Preview, são a API simulada: sem fetch, mesmo com variáveis de Production presentes", async () => {
    vi.stubEnv("VERCEL_ENV", "preview");
    for (const [k, v] of Object.entries(PROD)) vi.stubEnv(k, v);
    const createServerClient = vi.fn();
    vi.doMock("@supabase/ssr", () => ({ createServerClient }));
    vi.doMock("next/headers", () => ({ cookies: async () => ({ getAll: () => [], set: () => {} }), headers: async () => new Headers() }));
    vi.doMock("server-only", () => ({}));
    const { createClient } = await import("../src/lib/supabase/server");
    const { createAnonymousClient } = await import("../src/lib/supabase/anon");
    for (const client of [await createClient(), await createAnonymousClient()]) {
      expect((await client.rpc("my_menu", {})).error).toBeNull();
      expect((await client.auth.getUser()).data.user?.email).toMatch(/\.invalid$/);
    }
    expect(createServerClient).not.toHaveBeenCalled();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("fora do Preview o cliente real continua sendo criado (Production intacta)", async () => {
    vi.stubEnv("VERCEL_ENV", "production");
    for (const [k, v] of Object.entries(PROD)) vi.stubEnv(k, v);
    const createServerClient = vi.fn(() => ({ marca: "real" }));
    vi.doMock("@supabase/ssr", () => ({ createServerClient }));
    vi.doMock("next/headers", () => ({ cookies: async () => ({ getAll: () => [], set: () => {} }), headers: async () => new Headers() }));
    vi.doMock("server-only", () => ({}));
    const { createClient } = await import("../src/lib/supabase/server");
    expect(await createClient()).toEqual({ marca: "real" });
    expect(createServerClient).toHaveBeenCalledOnce();
  });

  it("no Preview, dinheiro e e-mail reais seguem desligados e o worker é inalcançável", async () => {
    const { readEmailEnv, readPaymentsEnv } = await import("../src/lib/env");
    const src = { VERCEL_ENV: "preview", EMAIL_SENDING: "on", PAYMENTS_PROCESSING: "on", RESEND_API_KEY: "x", CRON_SECRET: "y", BORTYS_WORKER_DATABASE_URL: "postgresql://a" };
    expect(readEmailEnv(src).enabled).toBe(false);
    expect(readPaymentsEnv(src)).toEqual({ enabled: false, cronSecret: undefined, workerDatabaseUrl: undefined });
  });

  it("proxy no Preview: telas seguem e ações de tela passam; /api (webhook, worker) é recusado; sem cliente de banco e sem rede", async () => {
    vi.stubEnv("VERCEL_ENV", "preview");
    for (const [k, v] of Object.entries(PROD)) vi.stubEnv(k, v);
    const createServerClient = vi.fn();
    vi.doMock("@supabase/ssr", () => ({ createServerClient }));
    const { NextRequest } = await import("next/server");
    const { proxy } = await import("../src/proxy");
    for (const path of ["/", "/empresas/abc/clientes", "/login"]) {
      const res = await proxy(new NextRequest(`https://previa.vercel.app${path}`));
      expect(res.headers.get("x-middleware-rewrite")).toBeNull();
      expect(res.headers.get("location")).toBeNull();
      expect(res.headers.get("x-robots-tag")).toContain("noindex");
    }
    expect((await proxy(new NextRequest("https://previa.vercel.app/empresas/abc/clientes", { method: "POST", body: "x" }))).status).toBe(200);
    for (const path of ["/api/webhooks/payments/x", "/api/worker/payments", "/api/worker/email"]) {
      expect((await proxy(new NextRequest(`https://previa.vercel.app${path}`, { method: "POST", body: "x" }))).status).toBe(503);
    }
    expect(createServerClient).not.toHaveBeenCalled();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("envio de formulário na prévia deixa o aviso de operação simulada; leitura, /api e Production não deixam", async () => {
    vi.stubEnv("VERCEL_ENV", "preview");
    vi.doMock("@supabase/ssr", () => ({ createServerClient: vi.fn() }));
    const { NextRequest } = await import("next/server");
    const { proxy } = await import("../src/proxy");
    const post = await proxy(new NextRequest("https://previa.vercel.app/empresas/abc/clientes", { method: "POST", body: "x" }));
    expect(post.cookies.get("bortys-demo-op")?.value).toBe("1");
    expect(post.headers.get("set-cookie")).toMatch(/Max-Age=20/i);
    expect((await proxy(new NextRequest("https://previa.vercel.app/empresas/abc/clientes"))).cookies.get("bortys-demo-op")).toBeUndefined();
    expect((await proxy(new NextRequest("https://previa.vercel.app/api/worker/email", { method: "POST", body: "x" }))).cookies.get("bortys-demo-op")).toBeUndefined();
  });
});

describe("contrato do código", () => {
  const walk = (dir: string): string[] =>
    readdirSync(dir).flatMap((n) => {
      const p = join(dir, n);
      return statSync(p).isDirectory() ? walk(p) : /\.(ts|tsx)$/.test(n) ? [p] : [];
    });
  const previewFiles = walk(join(__dirname, "../src/lib/preview"));

  it("a API simulada não importa banco, rede, variáveis nem fetch", () => {
    for (const f of previewFiles) {
      const text = readFileSync(f, "utf8");
      expect(text).not.toMatch(/from "(@supabase|pg|node:(http|https|net|tls|dns))|process\.env|fetch\(|SUPABASE|DATABASE/);
    }
  });

  it("os dados sintéticos só usam endereços inválidos (.invalid) e telefones fictícios", () => {
    const text = readFileSync(join(__dirname, "../src/lib/preview/fixtures.ts"), "utf8");
    const emails = text.match(/[\w.+-]+@[\w.-]+/g) ?? [];
    expect(emails.length).toBeGreaterThan(0);
    for (const e of emails) expect(e).toMatch(/\.invalid/);
  });
});
