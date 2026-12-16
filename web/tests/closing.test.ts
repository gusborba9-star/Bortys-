import { describe, expect, it } from "vitest";
import {
  acceptanceUrl, closingNotice, closingNoticeFor, inviteText, mailtoHref, publicErrorCode, publicNotice, rankBoard, readAssisted, readChange, readDeposit, readResult, resultReading,
  readKey, readPolicy, readShareHow, readSignerName, readTerms, readToken, safeOrigin, stageStates, whatsappHref, type BoardRow, type ClosingStatus,
} from "../src/lib/closing";

const U = "11111111-1111-4111-8111-111111111111";
const form = (o: Record<string, string>) => { const f = new FormData(); for (const [k, v] of Object.entries(o)) f.set(k, v); return f; };

describe("Link de Aceite: leitura de entrada", () => {
  it("o código tem 64 hexadecimais minúsculos; o resto é recusado antes de ir ao banco", () => {
    expect(readToken("a".repeat(64))).toBe("a".repeat(64));
    for (const bad of ["", "A".repeat(64), "a".repeat(63), "a".repeat(65), "g".repeat(64), null, 5, "a".repeat(64) + "\n"]) expect(readToken(bad)).toBeNull();
  });
  it("chave de idempotência e pedidos do cliente", () => {
    expect(readKey("a".repeat(22))).not.toBeNull();
    expect(readKey("a".repeat(21))).toBeNull();
    expect(readKey("a b".padEnd(30, "x"))).toBeNull();
    expect(readChange("  ok  ")).toBeNull();
    expect(readChange("Pode incluir a limpeza?")).toBe("Pode incluir a limpeza?");
    expect(readChange("a\u0007bc")).toBe("abc");
    expect(readChange("x".repeat(900))!.length).toBe(500);
    expect(readSignerName(" Maria   Souza ")).toBe("Maria Souza");
    expect(readSignerName("M")).toBeNull();
  });
  it("termos, regras e aceite assistido", () => {
    expect(readTerms(form({ tenant: U, title: "Termos", body: "Corpo dos termos." }))).toEqual({ tenant: U, title: "Termos", body: "Corpo dos termos." });
    expect(readTerms(form({ tenant: "x", title: "Termos", body: "Corpo dos termos." }))).toBeNull();
    expect(readTerms(form({ tenant: U, title: "T", body: "Corpo dos termos." }))).toBeNull();
    expect(readPolicy(form({ tenant: U, days: "7", acceptance: "on", auto: "on" }))).toEqual({ tenant: U, acceptance: true, formalization: false, deposit: false, auto: true, days: 7 });
    for (const d of ["0", "31", "x", "-1", "7.5", ""]) expect(readPolicy(form({ tenant: U, days: d }))).toBeNull();
    const base = { tenant: U, unit: U, quote: U, proposal: U, signer: "Maria Souza", via: "telefone" };
    expect(readAssisted(form(base))?.via).toBe("telefone");
    expect(readAssisted(form({ ...base, via: "hack" }))).toBeNull();
    expect(readAssisted(form({ ...base, signer: "M" }))).toBeNull();
    expect(readShareHow("whatsapp_link")).toBe("whatsapp_link");
    expect(readShareHow("sent")).toBeNull();
  });
});

describe("Link de Aceite: compartilhar sem simular envio", () => {
  const url = acceptanceUrl("https://app.exemplo.com/", "a".repeat(64));
  it("monta o endereço sem barra dupla e só aceita origem simples", () => {
    expect(url).toBe(`https://app.exemplo.com/aceite/${"a".repeat(64)}`);
    expect(safeOrigin("https://app.exemplo.com")).toBe("https://app.exemplo.com");
    expect(safeOrigin("http://localhost:3000")).toBe("http://localhost:3000");
    expect(safeOrigin("http://127.0.0.1:3000")).toBe("http://127.0.0.1:3000");
    expect(safeOrigin("http://app.exemplo.com")).toBeNull();
    for (const bad of ["https://u:p@app.exemplo.com", "https://app.exemplo.com/x", "https://app.exemplo.com/?a=1", "javascript:alert(1)", "", null]) expect(safeOrigin(bad as string)).toBeNull();
  });
  it("o convite não leva valor, item nem nome do cliente", () => {
    const text = inviteText("Oficina Silva", url);
    expect(text).toContain("Oficina Silva");
    expect(text).toContain(url);
    expect(whatsappHref(text).startsWith("https://wa.me/?text=")).toBe(true);
    expect(decodeURIComponent(whatsappHref(text).split("text=")[1]!)).toBe(text);
    expect(mailtoHref("Proposta", text).startsWith("mailto:?subject=")).toBe(true);
  });
});

const status = (over: Partial<ClosingStatus> = {}): ClosingStatus => ({
  proposal: { state: "current", id: U, version: 1, issued_at: null, quote_status: "sent", total_cents: 100, valid_until: null },
  link: { active: true, expires_at: null, opened_at: null, views: 0 },
  acceptance: { done: false, at: null, channel: null, signer: null },
  formalization: { done: false, at: null, source: null },
  payment: { total_cents: 0, paid_cents: 0, requested: false },
  effectuation: { done: false, at: null, work_order_id: null, work_order_status: null },
  conclusion: { done: false },
  requirements: { required: { acceptance: true, formalization: false, deposit: false }, met: { acceptance: false, formalization: false, deposit: false },
    unmet: ["acceptance"], ready: false, unmet_for_order: [], ready_for_order: true },
  ...over,
});

describe("fases do Fechamento", () => {
  it("indica de quem é a vez sem inventar ordem", () => {
    expect(stageStates(status())).toEqual({ proposal: "done", acceptance: "now", formalization: "skip", payment: "skip", effectuation: "todo", conclusion: "todo" });
    expect(stageStates(status({ proposal: { ...status().proposal, state: "none", id: null } })).proposal).toBe("now");
    const accepted = status({ acceptance: { done: true, at: "x", channel: "link", signer: "Maria" } });
    expect(stageStates(accepted)).toMatchObject({ acceptance: "done", effectuation: "now" });
    const deposit = status({ acceptance: accepted.acceptance, effectuation: { done: true, at: "x", work_order_id: null, work_order_status: null },
      requirements: { ...status().requirements, required: { acceptance: true, formalization: true, deposit: true } } });
    expect(stageStates(deposit)).toMatchObject({ formalization: "now", payment: "now", effectuation: "done", conclusion: "now" });
  });
});

const row = (id: string, attention: string | null): BoardRow => ({ quote_id: id, customer_id: U, status: "sent", total_cents: 1, valid_until: null, created_at: "", proposed: true, accepted: false,
  accepted_at: null, formalized: false, effectuated: false, has_order: false, concluded: false, views: 0, link_active: true, blocked_attempts: 0, waiting_on: "acceptance",
  change_requested: false, opened_at: null, attention });

describe("quadro e avisos", () => {
  it("o que pede ação sobe, do mais urgente ao menos, e o resto mantém a ordem", () => {
    const ranked = rankBoard([row("a", null), row("b", "expiring"), row("c", "change_requested"), row("d", null), row("e", "accepted_waiting")]);
    expect(ranked.map((r) => r.quote_id)).toEqual(["c", "e", "b", "a", "d"]);
  });
  it("avisos conhecidos; o desconhecido não vira texto", () => {
    expect(closingNotice("compartilhado")?.text).toContain("não enviou");
    expect(closingNotice("<b>x</b>")).toBeNull();
    expect(closingNotice("toString")).toBeNull();
    expect([closingNoticeFor("42501"), closingNoticeFor("22023"), closingNoticeFor("55000"), closingNoticeFor("53400"), closingNoticeFor("XX000")]).toEqual(["negado", "invalido", "estado", "muitos", "falha"]);
    expect(publicErrorCode("changed")).toBe("mudou");
    expect(publicErrorCode("whatever")).toBe("invalido");
  });
});

describe("sinal pelo link", () => {
  it("lê o sinal sem aceitar estado desconhecido e descarta endereço que não seja https", () => {
    expect(readDeposit(null)).toBeNull();
    expect(readDeposit({ ok: false })).toBeNull();
    expect(readDeposit({ ok: true, state: "qualquer" })).toBeNull();
    expect(readDeposit({ ok: true, state: "none" })?.state).toBe("none");
    const bad = readDeposit({ ok: true, state: "open", attempt: { status: "pending", live: true, checkout_url: "javascript:alert(1)", expires_at: null } });
    expect(bad?.attempt?.checkout_url).toBeNull();
    const good = readDeposit({ ok: true, state: "open", attempt: { status: "pending", live: true, checkout_url: "https://pagar.example/a", expires_at: null } });
    expect(good?.attempt?.checkout_url).toBe("https://pagar.example/a");
  });
  it("os erros do banco viram avisos fixos, e nenhum texto livre volta para a URL", () => {
    expect(publicErrorCode("no_provider")).toBe("sem_provedor");
    expect(publicErrorCode("paid")).toBe("pago");
    expect(publicErrorCode("no_deposit")).toBe("sem_sinal");
    expect(publicNotice("pagar")?.failed).toBe(false);
    expect(publicNotice("sem_provedor")?.failed).toBe(true);
    expect(publicNotice("<script>")).toBeNull();
  });
});

describe("resultado do orçamento", () => {
  const base = { quote_status: "approved", order_status: null, concluded: false, revenue_cents: 10000, billed_cents: 4000, paid_cents: 3000, open_cents: 1000, cost_cents: null, margin_cents: null, margin_pct: null };
  it("só lê o que tem forma de resultado", () => {
    expect(readResult(null)).toBeNull();
    expect(readResult({})).toBeNull();
    expect(readResult({ quote_status: "approved" })).toBeNull();
    expect(readResult(base)?.paid_cents).toBe(3000);
  });
  it("ordem em andamento é resultado parcial, e margem só existe quando o banco a devolve", () => {
    expect(resultReading(base)).toEqual({ partial: true, hasMargin: false, collectedPct: 75 });
    expect(resultReading({ ...base, concluded: true, cost_cents: 2000, margin_cents: 8000, margin_pct: 80 })).toMatchObject({ partial: false, hasMargin: true });
    expect(resultReading({ ...base, billed_cents: 0, paid_cents: 0 }).collectedPct).toBeNull();
    expect(resultReading({ ...base, billed_cents: 100, paid_cents: 500 }).collectedPct).toBe(100);
  });
});
