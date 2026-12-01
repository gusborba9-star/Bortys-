import { describe, expect, it } from "vitest";
import {
  errorLabel,
  healthLabel,
  queueState,
  readCursor,
  readReplay,
  replayNoticeFor,
  waitLabel,
} from "../src/lib/queue";
import { translator } from "../src/lib/i18n/translate";

const pt = translator("pt-BR");

const ID = "3f2b8c1e-5d4a-4b7e-9c10-8a6f2e1d4b5c";

describe("fila de eventos", () => {
  it("continua de um instante e um evento legíveis, com a precisão do banco", () => {
    for (const at of ["2026-12-01T12:00:00.123456+00:00", "2026-12-01T09:00:00-03:00", "2026-02-28T23:59:59Z"]) {
      expect(readCursor(at, ID)).toEqual({ at, id: ID });
    }
  });

  it("volta ao começo diante de qualquer outra coisa", () => {
    const bad: [unknown, unknown][] = [
      [undefined, ID],
      ["2026-12-01T12:00:00Z", undefined],
      [["2026-12-01T12:00:00Z"], ID],
      ["2026-12-01T12:00:00Z", [ID]],
      ["2026-12-01T12:00:00Z", "nada"],
      ["2026-02-30T12:00:00Z", ID],
      ["2026-13-01T12:00:00Z", ID],
      ["0000-01-01T00:00:00Z", ID],
      ["2026-12-01T24:00:00Z", ID],
      ["2026-12-01T12:60:00Z", ID],
      ["2026-12-01T12:00:00+99:00", ID],
      ["2026-12-01 12:00:00", ID],
      ["agora", ID],
      ["infinity", ID],
      ["2026-12-01T12:00:00Z'; --", ID],
    ];
    for (const [at, id] of bad) expect(readCursor(at, id), String(at)).toBeNull();
  });

  it("só existem duas listas", () => {
    expect(queueState("tentativas")).toBe("retrying");
    for (const value of [undefined, "", "mortos", "retrying", ["tentativas"], "__proto__"]) {
      expect(queueState(value)).toBe("dead");
    }
  });

  it("reprocessa só um identificador", () => {
    const form = new FormData();
    expect(readReplay(form)).toBeNull();
    form.set("event", "1 or 1=1");
    expect(readReplay(form)).toBeNull();
    form.set("event", ID);
    expect(readReplay(form)).toEqual({ event: ID });
  });

  it("diz o que aconteceu em vocabulário fechado", () => {
    expect(replayNoticeFor("42501")).toBe("negado");
    expect(replayNoticeFor("22023")).toBe("mudou");
    for (const code of [undefined, "", "XX000", "__proto__", "constructor"]) {
      expect(replayNoticeFor(code)).toBe("falha");
    }
    expect(healthLabel("constructor")).toBe("Situação desconhecida.");
    expect(errorLabel(pt, "hidden")).toContain("não exibido");
    expect(errorLabel(pt, "lease expired")).toContain("prazo");
    expect(errorLabel(pt, null)).toBe("sem registro");
    expect(errorLabel(pt, "P0001 t.first")).toBe("código P0001 t.first");
  });

  it("mostra a espera em unidade legível", () => {
    expect([waitLabel(pt, 0), waitLabel(pt, 59), waitLabel(pt, 60), waitLabel(pt, 3600), waitLabel(pt, 172_800)]).toEqual([
      "menos de 1 minuto",
      "menos de 1 minuto",
      "1 min",
      "1 h",
      "2 dias",
    ]);
  });
});
