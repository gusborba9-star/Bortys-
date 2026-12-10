import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { renderEmail, escapeHtml } from "../src/lib/email/templates";
import { resendProvider, type EmailProvider } from "../src/lib/email/provider";
import { recipientsOf, runEmailBatch, type ClaimedEmail, type EmailDb } from "../src/lib/email/worker";
import { secretMatches } from "../src/lib/email/secret";
import { GET, POST } from "../src/app/api/worker/email/route";

const item = (n: number, over: Partial<ClaimedEmail> = {}): ClaimedEmail => ({
  id: `id${n}`, tenant_id: "t", tenant_name: "Loja <b>X</b>", kind: "privacy_due", stage: "soon",
  to_scope: "contact", to_email: `pessoa${n}@exemplo.invalid`, lease_token: `l${n}`,
  starts_at: null, recipients: [`pessoa${n}@exemplo.invalid`], tenant_timezone: null, ...over,
});
function fakeDb(items: ClaimedEmail[]) {
  const finished: Array<[string, string, boolean, string | null]> = [];
  const db: EmailDb = {
    claim: vi.fn(async (n: number) => items.slice(0, n)),
    finish: vi.fn(async (id, l, ok, e) => { finished.push([id, l, ok, e]); }),
  };
  return { db, finished };
}
const okProvider: EmailProvider = { send: vi.fn(async () => ({ ok: true as const })) };

describe("lote de envio", () => {
  it("lote feliz: conclui cada item com a própria concessão", async () => {
    const { db, finished } = fakeDb([item(1), item(2)]);
    const r = await runEmailBatch({ db, provider: okProvider, limit: 20 });
    expect(r).toEqual({ claimed: 2, sent: 2, failed: 0 });
    expect(finished).toEqual([["id1", "l1", true, null], ["id2", "l2", true, null]]);
  });

  it("falha ou exceção de um item não derruba os outros; erro permanente e repetível", async () => {
    const send = vi.fn()
      .mockResolvedValueOnce({ ok: false, error: "provider http 422", retry: false })
      .mockRejectedValueOnce(new Error("boom pessoa2@exemplo.invalid"))
      .mockResolvedValueOnce({ ok: false, error: "provider http 503", retry: true })
      .mockResolvedValueOnce({ ok: true });
    const { db, finished } = fakeDb([item(1), item(2), item(3), item(4)]);
    const r = await runEmailBatch({ db, provider: { send }, limit: 20 });
    expect(r).toEqual({ claimed: 4, sent: 1, failed: 3 });
    expect(finished.map((f) => f[2])).toEqual([false, false, false, true]);
    expect(finished[0]![3]).toBe("permanent: provider http 422");
    expect(finished[1]![3]).toBe("internal error");
    expect(finished[2]![3]).toBe("provider http 503");
    expect(JSON.stringify(finished)).not.toContain("exemplo.invalid");
  });

  it("kind desconhecido, etapa desconhecida e destinatário ausente falham sem enviar", async () => {
    const send = vi.fn(async () => ({ ok: true as const }));
    const { db, finished } = fakeDb([item(1, { kind: "x" }), item(2, { stage: "toString" }), item(3, { to_scope: "owners", to_email: null, recipients: null })]);
    const r = await runEmailBatch({ db, provider: { send }, limit: 20 });
    expect(send).not.toHaveBeenCalled();
    expect(r.failed).toBe(3);
    expect(finished.every((f) => f[2] === false)).toBe(true);
  });

  it("falha ao concluir não derruba o lote; limite é travado em 20", async () => {
    const { db } = fakeDb([item(1), item(2)]);
    (db.finish as ReturnType<typeof vi.fn>).mockRejectedValueOnce(new Error("db"));
    await expect(runEmailBatch({ db, provider: okProvider, limit: 500 })).resolves.toMatchObject({ sent: 2 });
    expect(db.claim).toHaveBeenCalledWith(20);
  });
});

describe("envio sem duplicidade", () => {
  it("o mesmo item usa sempre a mesma chave, mesmo depois de a baixa falhar e a concessão vencer", async () => {
    const keys: Array<string | undefined> = [];
    const send = vi.fn(async (m: { idempotencyKey?: string }) => { keys.push(m.idempotencyKey); return { ok: true as const }; });
    const a = fakeDb([item(1)]);
    (a.db.finish as ReturnType<typeof vi.fn>).mockRejectedValueOnce(new Error("db"));
    await runEmailBatch({ db: a.db, provider: { send }, limit: 20 });
    await runEmailBatch({ db: fakeDb([item(1, { lease_token: "outra" })]).db, provider: { send }, limit: 20 });
    expect(keys).toEqual(["bortys-email-id1", "bortys-email-id1"]);
  });

  it("itens diferentes usam chaves diferentes", async () => {
    const keys: Array<string | undefined> = [];
    const send = vi.fn(async (m: { idempotencyKey?: string }) => { keys.push(m.idempotencyKey); return { ok: true as const }; });
    await runEmailBatch({ db: fakeDb([item(1), item(2)]).db, provider: { send }, limit: 20 });
    expect(new Set(keys).size).toBe(2);
  });

  it("a Resend recebe a chave no cabeçalho de idempotência e nada sem ela", async () => {
    const calls: Array<Record<string, string>> = [];
    const fetchImpl = (async (_u: string, init: RequestInit) => { calls.push(init.headers as Record<string, string>); return new Response("{}", { status: 200 }); }) as unknown as typeof fetch;
    const p = resendProvider({ apiKey: "k", from: "a@b.invalid", fetchImpl });
    await p.send({ to: "x@y.invalid", subject: "s", html: "h", text: "t", idempotencyKey: "bortys-email-abc" });
    await p.send({ to: "x@y.invalid", subject: "s", html: "h", text: "t" });
    expect(calls[0]!["Idempotency-Key"]).toBe("bortys-email-abc");
    expect(calls[1]!["Idempotency-Key"]).toBeUndefined();
  });
});

describe("modelos", () => {
  it("escapa HTML e não carrega dado do titular", () => {
    const r = renderEmail({ kind: "privacy_due", stage: "overdue", tenantName: '<img src=x onerror="a()">' }, { appUrl: "https://app.exemplo.invalid" })!;
    expect(r.html).not.toContain("<img");
    expect(r.html).toContain("&lt;img");
    expect(r.html).toContain("https://app.exemplo.invalid/login");
    expect(r.text.length).toBeGreaterThan(20);
    expect(escapeHtml(`&<>"'`)).toBe("&amp;&lt;&gt;&quot;&#39;");
  });
  it("cada etapa tem texto próprio; desconhecido é null", () => {
    const subjects = ["soon", "urgent", "overdue"].map((stage) => renderEmail({ kind: "privacy_due", stage, tenantName: "A" })!.subject);
    expect(new Set(subjects).size).toBe(3);
    expect(renderEmail({ kind: "outro", stage: "soon", tenantName: "A" })).toBeNull();
    expect(renderEmail({ kind: "privacy_due", stage: "constructor", tenantName: "A" })).toBeNull();
  });
});

describe("Resend", () => {
  const msg = { to: "a@exemplo.invalid", subject: "s", html: "h", text: "t" };
  const run = (status: number | Error) =>
    resendProvider({ apiKey: "chave-secreta", from: "x@exemplo.invalid", fetchImpl: (async () => {
      if (status instanceof Error) throw status;
      return new Response("corpo com a@exemplo.invalid", { status });
    }) as typeof fetch }).send(msg);
  it("classifica respostas", async () => {
    expect(await run(200)).toEqual({ ok: true });
    expect(await run(422)).toMatchObject({ ok: false, retry: false });
    expect(await run(429)).toMatchObject({ retry: true });
    expect(await run(500)).toMatchObject({ retry: true });
    const net = await run(new Error("chave-secreta a@exemplo.invalid"));
    expect(net).toEqual({ ok: false, error: "provider unreachable", retry: true });
    expect(JSON.stringify(await run(400))).not.toContain("exemplo.invalid");
  });
  it("usa Bearer e o endereço da Resend", async () => {
    const f = vi.fn(async () => new Response("{}", { status: 200 }));
    await resendProvider({ apiKey: "k", from: "f", fetchImpl: f as unknown as typeof fetch }).send(msg);
    const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("https://api.resend.com/emails");
    expect((init.headers as Record<string, string>).Authorization).toBe("Bearer k");
  });
});

describe("rota", () => {
  afterEach(() => { vi.unstubAllEnvs(); vi.restoreAllMocks(); });
  const req = (auth?: string, method = "GET") =>
    new Request("http://x/api/worker/email", { method, headers: auth ? { authorization: auth } : {} });

  it("sem CRON_SECRET: 503", async () => {
    vi.stubEnv("CRON_SECRET", "");
    expect((await GET(req("Bearer x"))).status).toBe(503);
  });
  it("sem segredo ou com segredo errado: 401", async () => {
    vi.stubEnv("CRON_SECRET", "segredo-certo");
    expect((await GET(req())).status).toBe(401);
    expect((await POST(req("Bearer errado", "POST"))).status).toBe(401);
    expect((await GET(req("segredo-certo"))).status).toBe(401);
    expect((await GET(req("Bearer segredo-certo2"))).status).toBe(401);
  });
  it("flag desligada: 200 sem tocar na fila", async () => {
    vi.stubEnv("CRON_SECRET", "segredo-certo");
    vi.stubEnv("EMAIL_SENDING", "off");
    vi.stubEnv("BORTYS_WORKER_DATABASE_URL", "postgres://u:p@127.0.0.1:1/db");
    const res = await POST(req("Bearer segredo-certo", "POST"));
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ sent: 0, disabled: true });
  });
  it("ligada sem configuração completa: 503 sem conectar", async () => {
    vi.stubEnv("CRON_SECRET", "segredo-certo");
    vi.stubEnv("EMAIL_SENDING", "on");
    vi.stubEnv("RESEND_API_KEY", "");
    expect((await GET(req("Bearer segredo-certo"))).status).toBe(503);
  });
  it("erro interno: 500 e nenhum segredo ou e-mail no registro", async () => {
    vi.stubEnv("CRON_SECRET", "segredo-certo");
    vi.stubEnv("EMAIL_SENDING", "on");
    vi.stubEnv("RESEND_API_KEY", "re_chave");
    vi.stubEnv("EMAIL_FROM", "x@exemplo.invalid");
    vi.stubEnv("BORTYS_WORKER_DATABASE_URL", ["postgres", "://", "usuario", ":", "senhaboa", "@127.0.0.1:1/db"].join(""));
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const res = await GET(req("Bearer segredo-certo"));
    expect(res.status).toBe(500);
    const logged = JSON.stringify(spy.mock.calls);
    for (const s of ["senhaboa", "segredo-certo", "re_chave", "exemplo.invalid", "usuario"]) expect(logged).not.toContain(s);
  });
  it("comparação: aceita só o segredo exato e usa tempo constante", () => {
    expect(secretMatches("Bearer abc", "abc")).toBe(true);
    expect(secretMatches("Bearer abd", "abc")).toBe(false);
    expect(secretMatches("Bearer ", "abc")).toBe(false);
    expect(secretMatches(null, "abc")).toBe(false);
    expect(readFileSync(new URL("../src/lib/email/secret.ts", import.meta.url), "utf8")).toContain("timingSafeEqual");
  });
});

describe("agendamento", () => {
  it("a hospedagem não agenda o trabalhador (plano gratuito só aceita diário; quem chama é o banco) e o proxy o deixa passar", () => {
    const cfg = JSON.parse(readFileSync(new URL("../vercel.json", import.meta.url), "utf8")) as { crons?: unknown };
    expect(cfg.crons).toBeUndefined();
    expect(readFileSync(new URL("../src/proxy.ts", import.meta.url), "utf8")).toContain('"/api/worker/email"');
  });
});

describe("lembrete de agendamento e destinatários", () => {
  it("renderiza o lembrete no fuso da empresa, escapando o nome", () => {
    const r = renderEmail({ kind: "booking_reminder", stage: "day_before", tenantName: "<b>Clínica</b>", startsAt: "2026-12-06T15:30:00Z", timezone: "America/Sao_Paulo" })!;
    expect(r.text).toContain("12:30");
    expect(r.html).not.toContain("<b>");
    expect(r.subject).toContain("Lembrete");
  });
  it("sem horário válido ou etapa errada não há lembrete", () => {
    expect(renderEmail({ kind: "booking_reminder", stage: "day_before", tenantName: "A", startsAt: null })).toBeNull();
    expect(renderEmail({ kind: "booking_reminder", stage: "soon", tenantName: "A", startsAt: "2026-12-06T15:30:00Z" })).toBeNull();
    expect(renderEmail({ kind: "booking_reminder", stage: "day_before", tenantName: "A", startsAt: "lixo" })).toBeNull();
  });
  it("fuso inválido cai no de Brasília", () => {
    const r = renderEmail({ kind: "booking_reminder", stage: "day_before", tenantName: "A", startsAt: "2026-12-06T15:30:00Z", timezone: "Lugar/Nenhum" })!;
    expect(r.text).toContain("12:30");
  });
  it("destinatários: únicos, minúsculos, só endereços válidos e no máximo dez", () => {
    expect(recipientsOf({ recipients: ["A@x.com", "a@x.com", "lixo", "b@x.com, c@x.com"], to_email: null })).toEqual(["a@x.com"]);
    expect(recipientsOf({ recipients: null, to_email: "d@x.com" })).toEqual(["d@x.com"]);
    expect(recipientsOf({ recipients: [], to_email: "d@x.com" })).toEqual([]);
    expect(recipientsOf({ recipients: Array.from({ length: 15 }, (_, i) => `p${i}@x.com`), to_email: null })).toHaveLength(10);
  });
});
