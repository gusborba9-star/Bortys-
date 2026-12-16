import { describe, expect, it } from "vitest";
import {
  INVITE_TEMPLATE, readInviteKind, tokenInText, channelNotice, channelNoticeFor, readChannel, readDays, readPolicy, readReason, readRequestKind, readTemplate, readText, readUpdateKind,
} from "../src/lib/channel-links";
import { answerErrorCode, bookingErrorCode, linkInviteText, linkNotice, readLinkDay, readPublicLink } from "../src/lib/links";

const response = {
  ok: true, kind: "order_response", company: "Oficina", expires_at: "2026-12-30T00:00:00Z",
  request: { kind: "approval", title: "Peça extra", body: "Precisamos trocar.", amount_cents: 1500, state: "open", answered_at: null, answer: null },
};
const booking = {
  ok: true, kind: "booking_change", company: "Clínica", expires_at: "2026-12-30T00:00:00Z",
  booking: { starts_at: "2026-12-29T12:00:00Z", ends_at: "2026-12-29T12:30:00Z", state: "confirmed", service: "Consulta", resource: "Dra. Ana" },
  policy: { notice_min: 60, reschedules_left: 2, can_reschedule: true, can_cancel: true },
};

describe("Canal do cliente: leitura dos formulários da equipe", () => {
  it("só aceita os tipos, canais e modelos que o banco conhece", () => {
    expect(readUpdateKind("note")).toBe("note");
    expect(readRequestKind("approval")).toBe("approval");
    expect(readChannel("whatsapp")).toBe("whatsapp");
    expect(readTemplate("link_booking")).toBe("link_booking");
    for (const bad of ["", null, 3, "NOTE", "telegram", "push"]) {
      expect(readUpdateKind(bad)).toBeNull();
      expect(readChannel(bad)).toBeNull();
      expect(readTemplate(bad)).toBeNull();
      expect(readRequestKind(bad)).toBeNull();
    }
  });
  it("texto: corta no limite, tira caracteres de controle e exige o mínimo", () => {
    expect(readText("  oi  ", 3, 10)).toBeNull();
    expect(readText("olá, tudo bem?", 3, 6)).toBe("olá, t");
    expect(readText("a\u0000b\u0007cd", 3, 10)).toBe("abcd");
    expect(readText(42, 1, 10)).toBeNull();
    expect(readReason("ab")).toBeNull();
    expect(readReason("motivo certo")).toBe("motivo certo");
  });
  it("validade do link: inteiro de 1 ao máximo, vazio usa o padrão", () => {
    expect(readDays("", 7, 30)).toBe(7);
    expect(readDays(null, 14, 60)).toBe(14);
    expect(readDays("30", 7, 30)).toBe(30);
    for (const bad of ["0", "31", "-1", "1.5", "abc", " 5", 5]) expect(readDays(bad, 7, 30)).toBeNull();
  });
  it("política de remarcação: números dentro do limite do banco", () => {
    const form = (v: Record<string, string>) => { const f = new FormData(); for (const [k, x] of Object.entries(v)) f.set(k, x); return f; };
    expect(readPolicy(form({ notice_min: "120", max_reschedules: "2", allow_cancel: "on" }))).toEqual({ notice_min: 120, max_reschedules: 2, allow_cancel: true });
    expect(readPolicy(form({ notice_min: "0", max_reschedules: "0" }))).toEqual({ notice_min: 0, max_reschedules: 0, allow_cancel: false });
    const bads: Record<string, string>[] = [{ notice_min: "20161", max_reschedules: "2" }, { notice_min: "60", max_reschedules: "21" }, { notice_min: "x", max_reschedules: "1" }, { notice_min: "60" }];
    for (const bad of bads) {
      expect(readPolicy(form(bad))).toBeNull();
    }
  });
  it("avisos e códigos de erro: nunca texto do banco, só códigos fixos", () => {
    expect(channelNoticeFor("42501")).toBe("negado");
    expect(channelNoticeFor("22023")).toBe("invalido");
    expect(channelNoticeFor("0A000")).toBe("desligado");
    expect(channelNoticeFor("XX000")).toBe("falha");
    expect(channelNotice("fila")?.failed).toBe(false);
    expect(channelNotice("fila_bloqueada")?.failed).toBe(true);
    for (const bad of ["__proto__", "constructor", "toString", 7, undefined]) expect(channelNotice(bad)).toBeNull();
  });
});

describe("Canal do cliente: o que o cliente lê", () => {
  it("pedido de resposta e reserva só são lidos com a forma completa", () => {
    expect(readPublicLink(response)?.kind).toBe("order_response");
    expect(readPublicLink(booking)?.kind).toBe("booking_change");
    expect(readPublicLink({ ...response, request: null })).toBeNull();
    expect(readPublicLink({ ...response, request: { ...response.request, kind: "payment" } })).toBeNull();
    expect(readPublicLink({ ...booking, policy: undefined })).toBeNull();
    expect(readPublicLink({ ...booking, booking: { ...booking.booking, starts_at: 5 } })).toBeNull();
    expect(readPublicLink({ ok: false, error: "unavailable" })).toBeNull();
  });
  it("erros do banco viram códigos fixos do endereço", () => {
    expect(answerErrorCode("already_answered")).toBe("ja_respondido");
    expect(answerErrorCode("qualquer")).toBe("invalido");
    expect(bookingErrorCode("slot_unavailable")).toBe("horario");
    expect(bookingErrorCode("too_late")).toBe("tarde");
    expect(bookingErrorCode("limit")).toBe("limite_remarcacao");
    expect(bookingErrorCode("not_allowed")).toBe("sem_cancelar");
    expect(bookingErrorCode("<script>")).toBe("invalido");
    for (const code of ["respondido", "ja_respondido", "remarcado", "cancelado", "horario", "tarde", "limite_remarcacao", "sem_cancelar", "mesmo", "sem_suporte"]) {
      expect(linkNotice(code)).not.toBeNull();
    }
  });
  it("dia da remarcação: só data que existe", () => {
    expect(readLinkDay("2026-12-29")).toBe("2026-12-29");
    for (const bad of ["2026-02-30", "2026-13-01", "29/12/2026", "", null, "2026-12-29T00:00"]) expect(readLinkDay(bad)).toBeNull();
  });
  it("o convite não leva dado do cliente", () => {
    for (const kind of ["order_response", "booking_change"] as const) {
      const text = linkInviteText(kind, "Oficina", "https://x/link/abc");
      expect(text).toContain("Oficina");
      expect(text).toContain("https://x/link/abc");
    }
  });
});

describe("Canal do cliente: mensagem que leva o link", () => {
  const token = "ab".repeat(32);
  it("cada tipo de link tem o seu modelo, e tipo desconhecido é recusado", () => {
    expect(INVITE_TEMPLATE.order_response).toBe("link_approval");
    expect(readInviteKind("booking_change")).toBe("booking_change");
    for (const bad of ["acceptance", "", null, "toString", "__proto__"]) expect(readInviteKind(bad)).toBeNull();
  });
  it("o texto precisa trazer exatamente um código de link", () => {
    expect(tokenInText(`Olá! https://x/link/${token}`)).toBe(token);
    expect(tokenInText(`${token} e de novo ${token}`)).toBe(token);
    expect(tokenInText("sem código nenhum")).toBeNull();
    expect(tokenInText(`${token} ${"cd".repeat(32)}`)).toBeNull();
    expect(tokenInText(`curto ${"ab".repeat(31)}`)).toBeNull();
  });
});
