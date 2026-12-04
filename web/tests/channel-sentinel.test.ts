import { describe, expect, it } from "vitest";
import {
  channelNotice, checkinAnswerLabel, checkinPurposeLabel, eventLabel, readCheckinAnswer, readCheckinSend, readSentinelPolicy,
  readSentinelResolve, sentinelRuleLabel, sentinelRuleWhy,
} from "../src/lib/channel";

const T = "11111111-1111-4111-8111-111111111111";
const L = "22222222-2222-4222-8222-222222222222";
const C = "33333333-3333-4333-8333-333333333333";
const K = "44444444-4444-4444-8444-444444444444";
const form = (data: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) f.append(k, v);
  return f;
};

describe("sentinela", () => {
  it("a decisão só aceita regra e desfecho da lista", () => {
    expect(readSentinelResolve(form({ tenant: T, customer: C, rule: "no_return", outcome: "task" }))).toEqual({ tenant: T, customer: C, rule: "no_return", outcome: "task" });
    expect(readSentinelResolve(form({ tenant: T, customer: C, rule: "nada", outcome: "task" }))).toBeNull();
    expect(readSentinelResolve(form({ tenant: T, customer: C, rule: "no_return", outcome: "apagar" }))).toBeNull();
    expect(readSentinelResolve(form({ tenant: T, customer: "x", rule: "no_return", outcome: "task" }))).toBeNull();
    expect(readSentinelResolve(form({ tenant: T, customer: C, rule: "no_return" }))).toBeNull();
  });

  it("as regras só aceitam os valores oferecidos", () => {
    expect(readSentinelPolicy(form({ tenant: T, return_days: "90", wait_days: "3" }))).toEqual({ tenant: T, returnDays: 90, waitDays: 3 });
    for (const [r, w] of [["29", "3"], ["91", "3"], ["90", "0"], ["90", "4"], ["", "3"], ["90", ""], ["abc", "3"]]) {
      expect(readSentinelPolicy(form({ tenant: T, return_days: r!, wait_days: w! }))).toBeNull();
    }
    expect(readSentinelPolicy(form({ tenant: "x", return_days: "90", wait_days: "3" }))).toBeNull();
  });

  it("toda regra tem rótulo e explicação; regra desconhecida não", () => {
    for (const rule of ["checkin_unanswered", "contact_failed", "plan_review", "no_return"]) {
      expect(sentinelRuleLabel(rule)).not.toBeNull();
      expect(sentinelRuleWhy(rule)).not.toBeNull();
    }
    expect(sentinelRuleLabel("toString")).toBeNull();
    expect(sentinelRuleWhy("qualquer")).toBeNull();
  });
});

describe("check-in", () => {
  it("o envio exige tipo da lista, nota curta e tarefa válida ou ausente", () => {
    expect(readCheckinSend(form({ tenant: T, link: L, purpose: "checkin", note: " Como foi? " }))).toEqual({ tenant: T, link: L, purpose: "checkin", note: "Como foi?", task: null });
    expect(readCheckinSend(form({ tenant: T, link: L, purpose: "presence", note: "", task: K }))).toEqual({ tenant: T, link: L, purpose: "presence", note: null, task: K });
    expect(readCheckinSend(form({ tenant: T, link: L, purpose: "outro" }))).toBeNull();
    expect(readCheckinSend(form({ tenant: T, link: L, purpose: "checkin", note: "x".repeat(201) }))).toBeNull();
    expect(readCheckinSend(form({ tenant: T, link: L, purpose: "checkin", task: "abc" }))).toBeNull();
    expect(readCheckinSend(form({ tenant: T, link: "x", purpose: "checkin" }))).toBeNull();
  });

  it("a resposta só vale para as opções do tipo", () => {
    expect(readCheckinAnswer(form({ link: L, checkin: K, purpose: "checkin", answer: "help", note: " dor " }))).toEqual({ link: L, checkin: K, answer: "help", note: "dor" });
    expect(readCheckinAnswer(form({ link: L, checkin: K, purpose: "presence", answer: "no" }))?.answer).toBe("no");
    expect(readCheckinAnswer(form({ link: L, checkin: K, purpose: "presence", answer: "help" }))).toBeNull();
    expect(readCheckinAnswer(form({ link: L, checkin: K, purpose: "checkin", answer: "yes" }))).toBeNull();
    expect(readCheckinAnswer(form({ link: L, checkin: K, purpose: "checkin", answer: "ok", note: "x".repeat(501) }))).toBeNull();
    expect(readCheckinAnswer(form({ link: L, checkin: K, purpose: "xx", answer: "ok" }))).toBeNull();
    expect(readCheckinAnswer(form({ link: L, checkin: "x", purpose: "checkin", answer: "ok" }))).toBeNull();
  });

  it("rótulos conhecidos e nada inventado", () => {
    expect(checkinPurposeLabel("checkin")).not.toBeNull();
    expect(checkinPurposeLabel("toString")).toBeNull();
    expect(checkinAnswerLabel("later")).not.toBeNull();
    expect(checkinAnswerLabel(null)).toBeNull();
    expect(checkinAnswerLabel("constructor")).toBeNull();
  });

  it("avisos novos existem e os eventos do paciente têm rótulo próprio", () => {
    for (const code of ["sentinela", "decidido", "tarefa", "checkin", "jaaberto"]) expect(channelNotice(code)).not.toBeNull();
    for (const kind of ["reply", "confirm", "checkin", "answer"]) expect(eventLabel(kind)).not.toBe(eventLabel("linked"));
  });
});
