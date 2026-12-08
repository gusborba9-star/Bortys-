import { describe, expect, it } from "vitest";
import { bookingNotice, readBooking, readBookingNotice, readDay, readDecision, readPosition } from "../src/lib/booking";

const form = (fields: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(fields)) f.set(k, v);
  return f;
};
const KEY = "a".repeat(22);
const ok = { service: "2", resource: "", starts_at: "2026-12-10T13:00:00.000Z", name: "Maria Souza", phone: "(11) 97777-6666", message: "", consent: "on", key: KEY, opened: "1796672000000" };
const U1 = "11111111-1111-4111-8111-111111111111";
const U2 = "22222222-2222-4222-8222-222222222222";

describe("reserva de horário pelo perfil público", () => {
  it("aceita o pedido completo, normaliza e aceita profissional escolhido", () => {
    expect(readBooking(form(ok))).toMatchObject({ service: 2, resource: null, name: "Maria Souza", phone: "11977776666", consent: true, key: KEY, startsAt: "2026-12-10T13:00:00.000Z" });
    expect(readBooking(form({ ...ok, resource: U1, phone: "", email: " A@B.co " }))).toMatchObject({ resource: U1, phone: null, email: "a@b.co" });
  });

  it("recusa o que o banco recusaria", () => {
    const bad: Record<string, string>[] = [
      { service: "0" }, { service: "31" }, { service: "x" }, { resource: "nao-uuid" }, { starts_at: "" }, { starts_at: "ontem" },
      { name: "x" }, { name: "n".repeat(81) }, { message: "m".repeat(601) }, { key: "curta" }, { key: "k".repeat(65) }, { key: "a b".repeat(10) },
      { phone: "", email: "" }, { phone: "123" }, { phone: "", email: "sem-arroba" },
    ];
    for (const patch of bad) expect(readBooking(form({ ...ok, ...patch })), JSON.stringify(patch)).toBeNull();
  });

  it("não aceita arquivo no lugar de texto e trata a ausência de consentimento", () => {
    const f = form(ok);
    f.set("name", new File(["x"], "x.txt"));
    expect(readBooking(f)).toBeNull();
    const rest: Record<string, string> = { ...ok };
    delete rest.consent;
    expect(readBooking(form(rest))?.consent).toBe(false);
  });

  it("traduz o resultado do banco em aviso", () => {
    expect(bookingNotice({ ok: true, state: "held" })).toBeNull();
    expect(bookingNotice({ ok: true, state: "review" })).toBe("analise");
    expect(bookingNotice({ ok: false, error: "unavailable" })).toBe("indisponivel");
    expect(bookingNotice({ ok: false, error: "busy" })).toBe("ocupado");
    expect(bookingNotice({ ok: false, error: "taken" })).toBe("tomado");
    expect(bookingNotice({ ok: false, error: "outro" })).toBe("invalido");
    expect(bookingNotice(null)).toBe("invalido");
  });

  it("lê só avisos, dias e posições conhecidos", () => {
    expect(readBookingNotice("tomado")).toBe("tomado");
    expect(readBookingNotice(["ocupado", "x"])).toBe("ocupado");
    expect(readBookingNotice("<script>")).toBeNull();
    expect(readDay("2026-12-10")).toBe("2026-12-10");
    expect(readDay("2026-13-45")).toBeNull();
    expect(readDay("10/12/2026")).toBeNull();
    expect(readPosition("3")).toBe(3);
    expect(readPosition("0")).toBeNull();
    expect(readPosition("31")).toBeNull();
    expect(readPosition("1e1")).toBeNull();
  });

  it("decisão da equipe: confirmar com cadastro, com «novo» dito de propósito, ou recusar", () => {
    expect(readDecision(form({ tenant: U1, id: U2, decision: "confirm", customer: U2 }))).toMatchObject({ decision: "confirm", customer: U2, isNew: false });
    expect(readDecision(form({ tenant: U1, id: U2, decision: "confirm", customer: "new" }))).toMatchObject({ customer: null, isNew: true });
    expect(readDecision(form({ tenant: U1, id: U2, decision: "refuse" }))).toMatchObject({ decision: "refuse", customer: null, isNew: false });
    for (const patch of <Record<string, string>[]>[{ decision: "x" }, { tenant: "x" }, { id: "x" }, { customer: "qualquer" }]) {
      expect(readDecision(form({ tenant: U1, id: U2, decision: "confirm", ...patch })), JSON.stringify(patch)).toBeNull();
    }
  });
});
