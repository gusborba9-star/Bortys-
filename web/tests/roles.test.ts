import { describe, expect, it } from "vitest";
import { looksLikeOwner, readAssignment, readRole, roleNotice, roleNoticeFor, sameName } from "../src/lib/roles";

const ID = "11111111-2222-4333-8444-555555555555";

function form(values: Record<string, string | string[]>) {
  const data = new FormData();
  for (const [key, value] of Object.entries(values)) for (const item of [value].flat()) data.append(key, item);
  return data;
}

const valid = { tenant: ID, role: "", name: "  Atendente   da  loja ", permission: ["customers.read", "customers.read"] };

describe("formulário de papel", () => {
  it("lê o pedido, arruma o nome e não repete permissão", () => {
    expect(readRole(form(valid))).toEqual({
      tenant: ID,
      role: null,
      name: "Atendente da loja",
      permissions: ["customers.read"],
    });
    expect(readRole(form({ ...valid, role: ID, permission: [] }))).toMatchObject({ role: ID, permissions: [] });
  });

  it.each([
    { tenant: "1" },
    { role: "owner" },
    { name: "   " },
    { name: "a".repeat(121) },
    { name: "Proprie​tário" },
    { name: "Proprietário‮" },
    { name: "Proprietárioㅤ" },
    { name: "Proprietário️" },
    { name: "a\u0000b" },
    { name: "a\nb" },
    { permission: ["*"] },
    { permission: ["customers.read", "x'; drop table roles; --"] },
    { permission: Array.from({ length: 101 }, () => "customers.read") },
  ])("recusa %o", (change) => {
    expect(readRole(form({ ...valid, ...change }))).toBeNull();
  });

  it("considera iguais os nomes que se leem iguais", () => {
    for (const other of ["proprietario", " PROPRIETÁRIO ", "Proprietário", "Ｐｒｏｐｒｉｅｔáｒｉｏ", "Proprietário"]) {
      expect(sameName("Proprietário", other), other).toBe(true);
    }
    expect(sameName("Atendente", "Atendente 2")).toBe(false);
  });

  it("reserva o nome do dono em todos os idiomas", () => {
    for (const taken of ["Owner", " OWNER ", "Proprietário", "proprietario", "Ｏwner"]) {
      expect(looksLikeOwner(taken), taken).toBe(true);
    }
    for (const free of ["Co-owner", "Owner assistant", "Proprietário da loja", "Dono"]) {
      expect(looksLikeOwner(free), free).toBe(false);
    }
  });
});

describe("atribuição de papel", () => {
  const request = { tenant: ID, member: ID, role: ID, unit: "" };

  it("lê com e sem unidade", () => {
    expect(readAssignment(form(request))).toEqual({ tenant: ID, member: ID, role: ID, unit: null });
    expect(readAssignment(form({ ...request, unit: ID }))?.unit).toBe(ID);
  });

  it.each([{ tenant: "" }, { member: "1" }, { role: "x" }, { unit: "todas" }])("recusa %o", (change) => {
    expect(readAssignment(form({ ...request, ...change }))).toBeNull();
  });
});

describe("avisos de papel", () => {
  it("vêm de uma lista fechada", () => {
    expect(roleNotice("salvo")?.failed).toBe(false);
    for (const code of ["<script>", "toString", "__proto__", ["salvo"], undefined]) expect(roleNotice(code)).toBeNull();
  });

  it("traduzem o erro do banco sem repetir a mensagem dele", () => {
    expect(roleNoticeFor("42501")).toBe("negado");
    expect(roleNoticeFor("23503")).toBe("invalido");
    expect(roleNoticeFor("XX000")).toBe("falha");
    expect(roleNoticeFor(undefined)).toBe("falha");
  });
});
