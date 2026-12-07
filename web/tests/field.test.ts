import { describe, expect, it } from "vitest";
import {
  attachmentKindLabel,
  attachmentStatusLabel,
  outcomeLabel,
  readAttachmentRemove,
  readCancel,
  readFinish,
  readResolve,
  readSchedule,
  readVisitAnswer,
  readVisitConfirm,
  readVisitRef,
  readWhen,
  visitAnswerLabel,
  visitStatusLabel,
} from "../src/lib/field";

const T = "11111111-1111-4111-8111-111111111111";
const C = "22222222-2222-4222-8222-222222222222";
const V = "33333333-3333-4333-8333-333333333333";
const P = "44444444-4444-4444-8444-444444444444";
const form = (data: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) f.append(k, v);
  return f;
};

describe("atendimento em campo", () => {
  it("data e hora valem no horário de Brasília e só no formato do campo", () => {
    expect(readWhen("2026-12-10T14:30")).toBe("2026-12-10T17:30:00.000Z");
    for (const bad of ["2026-12-10", "2026-12-10T14:30:00", "10/12/2026 14:30", "2026-13-40T99:99", "", null]) expect(readWhen(bad)).toBeNull();
  });
  it("agendamento: ids válidos, data válida e observação com limite", () => {
    const ok = { tenant: T, customer: C, professional: P, when: "2026-12-10T14:30", note: " Rua A, 10 " };
    expect(readSchedule(form(ok))).toEqual({ tenant: T, customer: C, professional: P, when: "2026-12-10T17:30:00.000Z", note: "Rua A, 10" });
    expect(readSchedule(form({ ...ok, note: "" }))?.note).toBeNull();
    expect(readSchedule(form({ ...ok, note: "x".repeat(301) }))).toBeNull();
    expect(readSchedule(form({ ...ok, professional: "x" }))).toBeNull();
    expect(readSchedule(form({ ...ok, when: "amanhã" }))).toBeNull();
  });
  it("encerramento: só desfechos da lista; orientação só no atendimento realizado", () => {
    const base = { tenant: T, customer: C, visit: V };
    expect(readFinish(form({ ...base, outcome: "done", guidance: "Repouso" }))).toEqual({ ...base, outcome: "done", note: null, guidance: "Repouso" });
    expect(readFinish(form({ ...base, outcome: "absent", note: "portão fechado" }))?.note).toBe("portão fechado");
    expect(readFinish(form({ ...base, outcome: "absent", guidance: "x" }))).toBeNull();
    expect(readFinish(form({ ...base, outcome: "feito" }))).toBeNull();
    expect(readFinish(form({ ...base, outcome: "done", note: "x".repeat(501) }))).toBeNull();
    expect(readFinish(form({ ...base, outcome: "done", guidance: "x".repeat(1001) }))).toBeNull();
    expect(readFinish(form({ tenant: T, customer: C, outcome: "done" }))).toBeNull();
  });
  it("cancelamento e remoção exigem motivo de 3 a 300 caracteres", () => {
    const base = { tenant: T, customer: C, visit: V };
    expect(readCancel(form({ ...base, reason: " cliente desistiu " }))?.reason).toBe("cliente desistiu");
    for (const reason of ["", "  ", "ab", "x".repeat(301)]) {
      expect(readCancel(form({ ...base, reason }))).toBeNull();
      expect(readAttachmentRemove(form({ tenant: T, customer: C, attachment: V, reason }))).toBeNull();
    }
    expect(readAttachmentRemove(form({ tenant: T, customer: C, attachment: V, reason: "enviado por engano" }))?.attachment).toBe(V);
    expect(readAttachmentRemove(form({ tenant: T, customer: C, attachment: "x", reason: "enviado por engano" }))).toBeNull();
  });
  it("pendência: nota opcional com limite", () => {
    const base = { tenant: T, customer: C, visit: V };
    expect(readResolve(form(base))?.note).toBeNull();
    expect(readResolve(form({ ...base, note: "reagendado" }))?.note).toBe("reagendado");
    expect(readResolve(form({ ...base, note: "x".repeat(501) }))).toBeNull();
    expect(readVisitRef(form({ ...base, visit: "x" }))).toBeNull();
  });
  it("cliente: só responde presença ou ausência e confirma a orientação com ids válidos", () => {
    expect(readVisitAnswer(form({ link: T, visit: V, answer: "present" }))).toEqual({ link: T, visit: V, answer: "present" });
    for (const answer of ["talvez", "", "PRESENT"]) expect(readVisitAnswer(form({ link: T, visit: V, answer }))).toBeNull();
    expect(readVisitAnswer(form({ link: "x", visit: V, answer: "absent" }))).toBeNull();
    expect(readVisitConfirm(form({ link: T, visit: V }))).toEqual({ link: T, visit: V });
    expect(readVisitConfirm(form({ link: T, visit: "x" }))).toBeNull();
  });
  it("rótulos conhecidos e valor desconhecido sem quebrar a tela", () => {
    expect(outcomeLabel("absent")).toBe("Cliente ausente");
    expect(outcomeLabel("constructor")).toBeNull();
    expect(outcomeLabel(null)).toBeNull();
    expect(visitAnswerLabel("toString")).toBeNull();
    expect(visitStatusLabel("finished")).toBe("Encerrada");
    expect(visitStatusLabel("__proto__")).toBe("Agendada");
    expect(attachmentKindLabel("photo")).toBe("Foto");
    expect(attachmentKindLabel("constructor")).toBe("Documento");
    expect(attachmentStatusLabel("blocked")).toBe("Bloqueado pela verificação");
    expect(attachmentStatusLabel("hasOwnProperty")).toBe("Aguardando verificação");
  });
});
