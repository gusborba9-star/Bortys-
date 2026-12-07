import { describe, expect, it } from "vitest";
import { MAX_FILL_MS, MIN_FILL_MS, filledTooFast, readContact, readContactNotice } from "../src/lib/contact";

const form = (fields: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(fields)) f.set(k, v);
  return f;
};
const ok = { kind: "contact", name: "Maria Souza", phone: "(11) 97777-6666", message: "Quero saber os horários", consent: "on", opened: "1796672000000" };

describe("pedido de contato do perfil público", () => {
  it("aceita o pedido completo e normaliza telefone e e-mail", () => {
    const input = readContact(form({ ...ok, email: " Maria@Exemplo.com ", service: "2" }));
    expect(input).toMatchObject({ kind: "contact", name: "Maria Souza", phone: "11977776666", email: "maria@exemplo.com", service: 2, consent: true, trap: "" });
    expect(readContact(form({ ...ok, phone: "", email: "a@b.co" }))).toMatchObject({ phone: null, email: "a@b.co" });
  });

  it("recusa o que o banco recusaria", () => {
    const bad: Record<string, string>[] = [
      { kind: "spam" }, { name: "x" }, { name: "n".repeat(81) }, { message: " " }, { message: "m".repeat(601) },
      { phone: "", email: "" }, { phone: "123" }, { phone: "", email: "sem-arroba" }, { service: "0" }, { service: "31" }, { service: "1.5" }, { service: "abc" },
    ];
    for (const patch of bad) expect(readContact(form({ ...ok, ...patch })), JSON.stringify(patch)).toBeNull();
  });

  it("não aceita arquivo no lugar de texto", () => {
    const f = form(ok);
    f.set("name", new File(["x"], "x.txt"));
    expect(readContact(f)).toBeNull();
  });

  it("sem marcar o consentimento o pedido sai, mas o banco recusa (a leitura não decide)", () => {
    const f = form(ok);
    f.delete("consent");
    expect(readContact(f)?.consent).toBe(false);
  });

  it("o campo-isca preenchido é lido, para o banco descartar", () => {
    expect(readContact(form({ ...ok, website: "http://spam.example" }))?.trap).toBe("http://spam.example");
  });

  it("preencher depressa demais, sem hora ou com hora do futuro ou velha é robô", () => {
    const now = 1_800_000_000_000;
    expect(filledTooFast(now - MIN_FILL_MS + 1, now)).toBe(true);
    expect(filledTooFast(now - MIN_FILL_MS, now)).toBe(false);
    expect(filledTooFast(null, now)).toBe(true);
    expect(filledTooFast(now + 1000, now)).toBe(true);
    expect(filledTooFast(now - MAX_FILL_MS - 1, now)).toBe(true);
  });

  it("o aviso na página só aceita os códigos conhecidos", () => {
    expect(readContactNotice("ok")).toBe("ok");
    expect(readContactNotice(["muitos", "ok"])).toBe("muitos");
    expect(readContactNotice("<script>")).toBeNull();
    expect(readContactNotice(undefined)).toBeNull();
  });
});

import { conversionNotice, readConversion } from "../src/lib/contact";

describe("conversão do pedido", () => {
  const A = "11111111-1111-4111-8111-111111111111";
  const B = "22222222-2222-4222-8222-222222222222";
  const C = "33333333-3333-4333-8333-333333333333";
  const make = (patch: Record<string, string>) => {
    const f = new FormData();
    for (const [k, v] of Object.entries({ tenant: A, id: B, unit: C, ...patch })) f.set(k, v);
    return f;
  };

  it("lê o cadastro escolhido, o «novo» dito de propósito e o orçamento", () => {
    expect(readConversion(make({}))).toEqual({ tenant: A, id: B, unit: C, customer: null, isNew: false, quote: false });
    expect(readConversion(make({ customer: A, quote: "on" }))).toMatchObject({ customer: A, isNew: false, quote: true });
    expect(readConversion(make({ customer: "new" }))).toMatchObject({ customer: null, isNew: true });
  });

  it("recusa o que não é identificador", () => {
    for (const patch of <Record<string, string>[]>[{ tenant: "x" }, { id: "" }, { unit: "1" }, { customer: "qualquer" }, { customer: "NEW" }])
      expect(readConversion(make(patch)), JSON.stringify(patch)).toBeNull();
  });

  it("traduz os erros do banco em avisos", () => {
    expect(conversionNotice(undefined, undefined)).toBe("convertido");
    expect(conversionNotice("42501", "x")).toBe("sem_permissao");
    expect(conversionNotice("22023", "matching customers exist: choose one or confirm a new one")).toBe("escolha");
    expect(conversionNotice("22023", "the request expired")).toBe("invalido");
    expect(conversionNotice("XX000", "boom")).toBe("invalido");
  });
});
