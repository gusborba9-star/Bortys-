import { describe, expect, it } from "vitest";
import {
  isLinkPath, KIND_LABEL, linkErrorCode, linkInviteText, linkNotice, linkUrl, ORDER_STATUS_LABEL, POWER_LABEL, readLinkKind, readLinkToken, readPublicLink,
} from "../src/lib/links";

const charge = {
  ok: true, kind: "charge_payment", company: "Oficina", expires_at: "2026-12-30T00:00:00Z", title: "Parcela 1", state: "open", currency: "BRL",
  due_on: "2026-12-20", total_cents: 5000, paid_cents: 0, balance_cents: 5000, pay_cents: 5000, partial: false, provider: "ready", attempt: null,
};

describe("Central de Links: leitura de entrada", () => {
  it("só /link/<um segmento> é rota pública", () => {
    expect(isLinkPath("/link/abc")).toBe(true);
    for (const bad of ["/link", "/link/", "/link/a/b", "/links/abc", "/aceite/abc", "/empresas/x/links"]) expect(isLinkPath(bad)).toBe(false);
  });
  it("o código tem 64 hexadecimais; tipos desconhecidos são recusados", () => {
    expect(readLinkToken("a".repeat(64))).not.toBeNull();
    for (const bad of ["", "A".repeat(64), "a".repeat(63), null, 5]) expect(readLinkToken(bad)).toBeNull();
    expect(readLinkKind("charge_payment")).toBe("charge_payment");
    expect(readLinkKind("order_tracking")).toBe("order_tracking");
    for (const bad of ["acceptance", "", null, "CHARGE_PAYMENT"]) expect(readLinkKind(bad)).toBeNull();
  });
  it("o endereço do link e o texto de convite não levam dado do cliente", () => {
    expect(linkUrl("https://app.example/", "a".repeat(64))).toBe(`https://app.example/link/${"a".repeat(64)}`);
    const text = linkInviteText("charge_payment", "Oficina", "https://x/y");
    expect(text).toContain("Oficina");
    expect(text).toContain("https://x/y");
    expect(linkInviteText("order_tracking", "Oficina", "https://x/y")).not.toBe(text);
  });
});

describe("Central de Links: o que o cliente vê", () => {
  it("cobrança: lê o formato esperado e só deixa passar endereço de pagamento https", () => {
    expect(readPublicLink(charge)?.kind).toBe("charge_payment");
    const ok = readPublicLink({ ...charge, attempt: { status: "pending", live: true, checkout_url: "https://pagamento.simulado.invalid/x", expires_at: null } });
    expect(ok?.kind === "charge_payment" && ok.attempt?.checkout_url).toBe("https://pagamento.simulado.invalid/x");
    for (const bad of ["javascript:alert(1)", "http://x.test/p", "data:text/html,x", "//x.test/p"]) {
      const r = readPublicLink({ ...charge, attempt: { status: "pending", live: true, checkout_url: bad, expires_at: null } });
      expect(r?.kind === "charge_payment" && r.attempt?.checkout_url).toBeNull();
    }
  });
  it("qualquer resposta fora do formato vira link indisponível", () => {
    for (const bad of [null, undefined, {}, { ok: false }, { ok: true }, { ok: true, kind: "other" }, { ok: true, kind: "charge_payment" },
      { ...charge, provider: "x" }, { ok: true, kind: "order_tracking" }, "texto", 5]) expect(readPublicLink(bad)).toBeNull();
    expect(readPublicLink({ ok: true, kind: "order_tracking", company: "Oficina", expires_at: "x", status: "open", created_at: "x", hired: null, lines: [], schedule: null, finance: null, messages: 0 })?.kind).toBe("order_tracking");
  });
  it("avisos: só códigos fixos; erro do banco vira código, nunca texto dele", () => {
    expect(linkNotice("pagar")?.failed).toBe(false);
    expect(linkNotice("sem_provedor")?.failed).toBe(true);
    for (const bad of ["<script>", "", "__proto__", "constructor", null, 3]) expect(linkNotice(bad)).toBeNull();
    expect(linkErrorCode("no_provider")).toBe("sem_provedor");
    expect(linkErrorCode("paid")).toBe("pago");
    expect(linkErrorCode("limit")).toBe("limite");
    expect(linkErrorCode("qualquer coisa")).toBe("invalido");
  });
  it("cada tipo declara o poder dele em palavras", () => {
    for (const kind of ["charge_payment", "order_tracking", "acceptance"]) expect(KIND_LABEL[kind]).toBeTruthy();
    expect(POWER_LABEL.view).toBe("Só leitura");
    expect(POWER_LABEL.pay).toBeTruthy();
    for (const s of ["open", "in_progress", "waiting", "done", "cancelled"]) expect(ORDER_STATUS_LABEL[s]).toBeTruthy();
  });
});
