import { describe, expect, it } from "vitest";
import { followupNoticeFor, outcomeLabel, readAddTask, readFinish, readStart, readTemplate } from "../src/lib/followups";

const T = "11111111-1111-4111-8111-111111111111";
const C = "22222222-2222-4222-8222-222222222222";
const K = "33333333-3333-4333-8333-333333333333";
const form = (data: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(data)) f.append(k, v);
  return f;
};

describe("acompanhamento", () => {
  it("modelo: ignora linhas em branco e recusa passo malformado", () => {
    const ok = readTemplate(form({ tenant: T, name: " Pós ", title1: "Ligar", kind1: "contact", days1: "1", title2: "", kind2: "x", days2: "zz" }));
    expect(ok).toEqual({ tenant: T, template: null, name: "Pós", steps: [{ title: "Ligar", kind: "contact", offset_days: 1 }] });
    expect(readTemplate(form({ tenant: T, name: "Pós" }))).toBeNull();
    for (const bad of [
      { title1: "a", kind1: "diagnosis", days1: "1" },
      { title1: "a", kind1: "contact", days1: "-1" },
      { title1: "a", kind1: "contact", days1: "731" },
      { title1: "a", kind1: "contact", days1: "1.5" },
      { title1: "a".repeat(121), kind1: "contact", days1: "1" },
    ]) expect(readTemplate(form({ tenant: T, name: "Pós", ...bad }))).toBeNull();
    expect(readTemplate(form({ tenant: T, name: "x".repeat(81), title1: "a", kind1: "contact", days1: "1" }))).toBeNull();
    expect(readTemplate(form({ tenant: "nao-uuid", name: "Pós", title1: "a", kind1: "contact", days1: "1" }))).toBeNull();
  });

  it("concluir exige desfecho da lista; dispensar não tem desfecho", () => {
    expect(readFinish(form({ tenant: T, task: K, status: "done", outcome: "returned", note: " ok " }))?.note).toBe("ok");
    expect(readFinish(form({ tenant: T, task: K, status: "done" }))).toBeNull();
    expect(readFinish(form({ tenant: T, task: K, status: "done", outcome: "curado" }))).toBeNull();
    expect(readFinish(form({ tenant: T, task: K, status: "skipped", outcome: "reached" }))?.outcome).toBeNull();
    expect(readFinish(form({ tenant: T, task: K, status: "done", outcome: "reached", note: "x".repeat(501) }))).toBeNull();
    expect(readFinish(form({ tenant: T, task: K, status: "apagar" }))).toBeNull();
  });

  it("início e lembrete leem datas de verdade", () => {
    expect(readStart(form({ tenant: T, customer: C, template: K, start: "2026-12-05" }))?.start).toBe("2026-12-05");
    expect(readStart(form({ tenant: T, customer: C, template: K }))?.start).toBeNull();
    expect(readStart(form({ tenant: T, customer: C, template: K, start: "05/12/2026" }))).toBeNull();
    expect(readAddTask(form({ tenant: T, customer: C, title: "Ligar", kind: "return", due: "2026-12-05" }))?.kind).toBe("return");
    expect(readAddTask(form({ tenant: T, customer: C, title: "Ligar", kind: "return", due: "" }))).toBeNull();
  });

  it("rótulos e avisos", () => {
    expect(outcomeLabel("returned")).toBe("A pessoa voltou");
    expect(outcomeLabel("__proto__")).toBeNull();
    expect(followupNoticeFor("53400")).toBe("limite_plano");
    expect(followupNoticeFor("23505")).toBe("repetido");
  });
});
