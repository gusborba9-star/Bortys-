import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { simulatorAdapter, signSimulatorBody, SIMULATOR_SIGNATURE_HEADER } from "@/lib/payments/simulator";
import { handleWebhook, MAX_BODY_BYTES, type PaymentsWebhookDb } from "@/lib/payments/webhook";
import { runPaymentsBatch, type PaymentsWorkerDb, type ClaimedCharge, type ClaimedDocument } from "@/lib/payments/worker";
import { adapterFor, resolveSecret } from "@/lib/payments/registry";
import { modeAllowed, safeCheckoutUrl } from "@/lib/payments/contract";

const SECRET = "segredo-de-teste";
const ENV = { PAYMENTS_SIMULATOR_SECRET: SECRET };
const ACC = "11111111-1111-4111-8111-111111111111";
const body = (over: Record<string, unknown> = {}) =>
  JSON.stringify({ id: "ev_1", type: "payment.confirmed", occurred_at: "2026-12-09T10:00:00Z", data: { attempt: "sim_x", amount_cents: 5000, fee_cents: 120 }, ...over });
const signed = (raw: string, secret = SECRET) => new Headers({ [SIMULATOR_SIGNATURE_HEADER]: signSimulatorBody(raw, secret) });

function webhookDb(over: Partial<{ mode: string; provider: string; accepted: boolean; duplicate: boolean }> = {}) {
  const calls: unknown[] = [];
  const db: PaymentsWebhookDb = {
    async account() {
      return { provider: over.provider ?? "simulador", channel: "payments", mode: over.mode ?? "simulator", secret_ref: "cofre/simulador" }; // gitleaks:allow (referência fictícia)
    },
    async ingest(_a, e) {
      calls.push(e);
      return { accepted: over.accepted ?? true, duplicate: over.duplicate ?? false };
    },
  };
  return { db, calls };
}

describe("retomada sem duplicar", () => {
  it("repetir a criação da mesma cobrança (queda antes de registrar) devolve o mesmo identificador externo", async () => {
    const req = { method: "pix" as const, amountCents: 1000, currency: "BRL", reference: "att-1", expiresAt: null };
    const a = await simulatorAdapter.createCharge!(SECRET, req);
    const b = await simulatorAdapter.createCharge!(SECRET, req);
    expect(b.externalId).toBe(a.externalId);
    expect((await simulatorAdapter.createCharge!(SECRET, { ...req, reference: "att-2" })).externalId).not.toBe(a.externalId);
  });
});

describe("adaptador simulador", () => {
  it("só aceita a assinatura exata do corpo cru", () => {
    const raw = body();
    expect(simulatorAdapter.verify(raw, signed(raw), SECRET)).toBe(true);
    expect(simulatorAdapter.verify(raw + " ", signed(raw), SECRET)).toBe(false);
    expect(simulatorAdapter.verify(raw, signed(raw, "outro"), SECRET)).toBe(false);
    expect(simulatorAdapter.verify(raw, new Headers(), SECRET)).toBe(false);
    expect(simulatorAdapter.verify(raw, signed(raw, ""), "")).toBe(false);
  });
  it("normaliza e descarta campos fora da lista (dados do pagador não atravessam)", () => {
    const e = simulatorAdapter.parse(body({ data: { attempt: "a", amount_cents: 10, payer_cpf: "000", email: "x@y.z", nested: { a: 1 } } }));
    expect(e.payload).toEqual({ attempt: "a", amount_cents: 10 });
    expect(e.type).toBe("payment.confirmed");
  });
  it("recusa tipo desconhecido, id vazio, hora inválida e json inválido", () => {
    expect(() => simulatorAdapter.parse(body({ type: "payment.exploded" }))).toThrow();
    expect(() => simulatorAdapter.parse(body({ id: "" }))).toThrow();
    expect(() => simulatorAdapter.parse(body({ occurred_at: "ontem" }))).toThrow();
    expect(() => simulatorAdapter.parse("{")).toThrow();
  });
});

describe("recebimento do aviso", () => {
  it("assinatura válida: guarda o evento normalizado", async () => {
    const { db, calls } = webhookDb();
    const raw = body();
    const r = await handleWebhook({ accountId: ACC, rawBody: raw, headers: signed(raw), db, env: ENV });
    expect(r).toEqual({ status: 200, body: { received: true, duplicate: false } });
    expect(calls).toHaveLength(1);
  });
  it("repetido responde sucesso", async () => {
    const { db } = webhookDb({ duplicate: true });
    const raw = body();
    expect((await handleWebhook({ accountId: ACC, rawBody: raw, headers: signed(raw), db, env: ENV })).body).toEqual({ received: true, duplicate: true });
  });
  it("assinatura errada, conta inexistente, id malformado, modo live e provedor desconhecido dão a mesma resposta 401 e nada é guardado", async () => {
    const raw = body();
    const cases: Array<[string, Headers, Partial<Parameters<typeof webhookDb>[0]>]> = [
      [ACC, signed(raw, "errado"), {}],
      [ACC, signed(raw), { mode: "live" }],
      [ACC, signed(raw), { provider: "desconhecido" }],
      ["não-é-uuid", signed(raw), {}],
    ];
    for (const [id, headers, over] of cases) {
      const { db, calls } = webhookDb(over);
      const r = await handleWebhook({ accountId: id, rawBody: raw, headers, db, env: ENV });
      expect(r).toEqual({ status: 401, body: { error: "unauthorized" } });
      expect(calls).toHaveLength(0);
    }
    const none: PaymentsWebhookDb = { account: async () => null, ingest: async () => ({ accepted: true }) };
    expect((await handleWebhook({ accountId: ACC, rawBody: raw, headers: signed(raw), db: none, env: ENV })).status).toBe(401);
  });
  it("sem o segredo configurado nada é aceito, mesmo com assinatura aparentemente certa", async () => {
    const { db, calls } = webhookDb();
    const raw = body();
    expect((await handleWebhook({ accountId: ACC, rawBody: raw, headers: signed(raw, ""), db, env: {} })).status).toBe(401);
    expect(calls).toHaveLength(0);
  });
  it("corpo grande demais e evento inválido (já assinado) são recusados", async () => {
    const { db } = webhookDb();
    const big = body({ data: { message: "x".repeat(MAX_BODY_BYTES) } });
    expect((await handleWebhook({ accountId: ACC, rawBody: big, headers: signed(big), db, env: ENV })).status).toBe(413);
    const bad = body({ type: "nada" });
    expect((await handleWebhook({ accountId: ACC, rawBody: bad, headers: signed(bad), db, env: ENV })).status).toBe(400);
  });
  it("o banco recusando devolve 422", async () => {
    const { db } = webhookDb({ accepted: false });
    const raw = body();
    expect((await handleWebhook({ accountId: ACC, rawBody: raw, headers: signed(raw), db, env: ENV })).status).toBe(422);
  });
});

describe("registro e modos", () => {
  it("só o modo simulador e sandbox passam; live nunca", () => {
    expect(modeAllowed("simulator")).toBe(true);
    expect(modeAllowed("sandbox")).toBe(true);
    expect(modeAllowed("live")).toBe(false);
    expect(modeAllowed("anything")).toBe(false);
  });
  it("o segredo vem de um nome fixo, não de algo escolhido pelo banco ou pela requisição", () => {
    expect(resolveSecret("cofre/simulador", ENV)).toBe(SECRET);
    expect(resolveSecret("PATH", { PATH: "/bin", ...ENV })).toBeUndefined();
    expect(resolveSecret("cofre/outro", ENV)).toBeUndefined();
    expect(adapterFor("__proto__")).toBeUndefined();
    expect(adapterFor("constructor")).toBeUndefined();
  });
});

describe("trabalhador", () => {
  const charge = (over: Partial<ClaimedCharge> = {}): ClaimedCharge => ({
    id: "c1", tenant_id: "t", unit_id: "u", account_id: ACC, provider: "simulador", mode: "simulator", secret_ref: "cofre/simulador", // gitleaks:allow (referência fictícia)
    method: "pix", amount_cents: "5000", currency: "BRL", expires_at: null, lease_token: "L1", ...over,
  });
  const doc = (over: Partial<ClaimedDocument> = {}): ClaimedDocument => ({
    id: "d1", tenant_id: "t", unit_id: "u", account_id: ACC, provider: "fiscal_sim", mode: "simulator", secret_ref: "cofre/simulador", // gitleaks:allow (referência fictícia)
    kind: "nfse", action: "emit", receivable_id: "r", external_id: null, cancel_reason: null, lease_token: "L2", ...over,
  });
  function fake(charges: ClaimedCharge[], docs: ClaimedDocument[]) {
    const log: string[] = [];
    const db: PaymentsWorkerDb = {
      claimCharges: async () => charges,
      chargeCreated: async (id, _l, ext, _e, url) => void log.push(`created:${id}:${ext}${url ? ":" + url : ""}`),
      chargeFailed: async (id, _l, e) => void log.push(`failed:${id}:${e}`),
      process: async () => ({ applied: 2, stale: 1, issue: 0, retry: 0, dead: 0 }),
      scan: async () => 3,
      claimDocuments: async () => docs,
      documentSubmitted: async (id, _l, ext) => void log.push(`submitted:${id}:${ext}`),
      documentFailed: async (id, _l, e) => void log.push(`docfailed:${id}:${e}`),
    };
    return { db, log };
  }
  it("cria a cobrança e envia o documento pelo adaptador, depois processa os eventos e varre o que não liquidou", async () => {
    const { db, log } = fake([charge()], [doc()]);
    const r = await runPaymentsBatch({ db, env: ENV, limit: 10 });
    expect(log).toEqual(["created:c1:sim_c1", "submitted:d1:simdoc_d1"]);
    expect(r).toMatchObject({ created: 1, submitted: 1, unsettled: 3, events: { applied: 2, stale: 1 } });
  });
  it("cobrança por link devolve o endereço https de pagamento; o que não é https nunca é repassado", async () => {
    const { db, log } = fake([charge({ method: "link" })], []);
    await runPaymentsBatch({ db, env: ENV, limit: 5 });
    expect(log).toEqual(["created:c1:sim_c1:https://pagamento.simulado.invalid/c1"]);
    for (const bad of ["http://x.example/p", "javascript:alert(1)", "https://x.example/ a", "https://x.example/\n", "https://" + "a".repeat(600), "", 5]) {
      expect(safeCheckoutUrl(bad)).toBeNull();
    }
    expect(safeCheckoutUrl("https://pagar.example/abc?x=1")).toBe("https://pagar.example/abc?x=1");
    const orig = simulatorAdapter.createCharge!;
    simulatorAdapter.createCharge = async () => ({ externalId: "e1", expiresAt: null, checkoutUrl: "http://inseguro.example/p" });
    try {
      const unsafe = fake([charge({ method: "link" })], []);
      await runPaymentsBatch({ db: unsafe.db, env: ENV, limit: 5 });
      expect(unsafe.log).toEqual(["created:c1:e1"]);
    } finally {
      simulatorAdapter.createCharge = orig;
    }
  });
  it("modo live, provedor desconhecido ou segredo ausente falham sem chamar o provedor", async () => {
    const { db, log } = fake([charge({ mode: "live" }), charge({ id: "c2", provider: "x" }), charge({ id: "c3" })], [doc({ mode: "live" })]);
    const r = await runPaymentsBatch({ db, env: {}, limit: 10 });
    expect(log.every((l) => l.startsWith("failed:") || l.startsWith("docfailed:"))).toBe(true);
    expect(r.chargeFailures).toBe(3);
    expect(r.documentFailures).toBe(1);
  });
  it("erro do provedor vira falha curta, sem carregar a mensagem original (nem endereços)", async () => {
    const { db, log } = fake([charge({ amount_cents: "0" })], []);
    await runPaymentsBatch({ db, env: ENV, limit: 5 });
    expect(log).toEqual(["failed:c1:invalid amount"]);
    const boom = fake([charge()], []);
    const orig = simulatorAdapter.createCharge!;
    simulatorAdapter.createCharge = async () => { throw new Error("falha com detalhes internos do provedor"); };
    try {
      await runPaymentsBatch({ db: boom.db, env: ENV, limit: 5 });
    } finally {
      simulatorAdapter.createCharge = orig;
    }
    expect(boom.log).toEqual(["failed:c1:adapter error"]);
  });
  it("limite zero não toca no banco", async () => {
    const { db, log } = fake([charge()], []);
    await runPaymentsBatch({ db, env: ENV, limit: 0 });
    expect(log).toEqual([]);
  });
});

describe("rotas fora da sessão", () => {
  it("o proxy libera só o worker de cobrança e o POST do aviso, e a rota do worker exige o segredo", () => {
    const proxy = readFileSync(new URL("../src/proxy.ts", import.meta.url), "utf8");
    expect(proxy).toContain('"/api/worker/payments"');
    expect(proxy).toContain('"/api/webhooks/payments/"');
    expect(proxy).toMatch(/startsWith\(WEBHOOK_PREFIX\) && request\.method === "POST"/);
    const route = readFileSync(new URL("../src/app/api/worker/payments/route.ts", import.meta.url), "utf8");
    expect(route).toContain("secretMatches");
    expect(route).toContain("readPaymentsEnv");
  });
});
