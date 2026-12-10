import { describe, expect, it } from "vitest";
import { materialsNotice, materialsNoticeFor, readMaterials, readRecipe, readReturn } from "../src/lib/materials";

const T = "11111111-1111-4111-8111-111111111111";
const U = "22222222-2222-4222-8222-222222222222";
const O = "33333333-3333-4333-8333-333333333333";
const S1 = "44444444-4444-4444-8444-444444444444";
const S2 = "55555555-5555-4555-8555-555555555555";
const KEY = "abcdefghijklmnopqrstuv";

const form = (entries: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(entries)) f.set(k, v);
  return f;
};
const base = { tenant: T, unit: U, order: O, key: KEY };

describe("readMaterials", () => {
  it("aceita linhas manuais com vírgula ou ponto e ignora campos em branco", () => {
    const r = readMaterials(form({ ...base, [`qty_${S1}`]: "1,5", [`qty_${S2}`]: "" }));
    expect(r).toEqual({ ...base, useRecipe: false, items: [{ stock_item: S1, qty: "1.5" }] });
  });
  it("aceita só a receita, sem linhas", () => {
    expect(readMaterials(form({ ...base, recipe: "1" }))?.useRecipe).toBe(true);
  });
  it.each([
    ["sem linhas nem receita", { ...base }],
    ["quantidade zero", { ...base, [`qty_${S1}`]: "0" }],
    ["quantidade negativa", { ...base, [`qty_${S1}`]: "-1" }],
    ["quantidade com 4 casas", { ...base, [`qty_${S1}`]: "1,2345" }],
    ["texto no lugar da quantidade", { ...base, [`qty_${S1}`]: "abc" }],
    ["item de estoque que não é uuid", { ...base, qty_x: "1" }],
    ["chave curta", { ...base, key: "curta", recipe: "1" }],
    ["chave com caracteres fora do padrão", { ...base, key: "abcdefghijklmnopqrstu!", recipe: "1" }],
    ["unidade inválida", { ...base, unit: "x", recipe: "1" }],
  ])("recusa %s", (_, entries) => {
    expect(readMaterials(form(entries))).toBeNull();
  });
});

describe("readReturn", () => {
  const ok = { tenant: T, unit: U, order: O, line: S1, reason: " sobrou na bancada " };
  it("aparar o motivo e aceitar", () => expect(readReturn(form(ok))?.reason).toBe("sobrou na bancada"));
  it("exige motivo de ao menos 3 letras", () => expect(readReturn(form({ ...ok, reason: "ok" }))).toBeNull());
  it("exige linha válida", () => expect(readReturn(form({ ...ok, line: "x" }))).toBeNull());
  it("limita o motivo a 200 caracteres", () => expect(readReturn(form({ ...ok, reason: "a".repeat(300) }))?.reason).toHaveLength(200));
});

describe("readRecipe", () => {
  const head = { tenant: T, service: O };
  it("lê pares material/quantidade e ignora linhas em branco", () => {
    const r = readRecipe(form({ ...head, material_0: S1, qty_0: "0,25", material_1: "", qty_1: "", material_2: S2, qty_2: "3" }));
    expect(r?.items).toEqual([{ material: S1, qty: "0.25" }, { material: S2, qty: "3" }]);
  });
  it("aceita receita vazia (limpar)", () => expect(readRecipe(form(head))?.items).toEqual([]));
  it.each([
    ["material repetido", { material_0: S1, qty_0: "1", material_1: S1, qty_1: "2" }],
    ["quantidade sem material", { material_0: "", qty_0: "1" }],
    ["material sem quantidade", { material_0: S1, qty_0: "" }],
    ["quantidade zero", { material_0: S1, qty_0: "0" }],
  ])("recusa %s", (_, extra) => expect(readRecipe(form({ ...head, ...extra }))).toBeNull());
});

describe("avisos", () => {
  it.each([
    ["42501", "permission stock.write required", "negado"],
    ["23514", "insufficient stock", "saldo"],
    ["23514", "recipe already applied to this order", "receitajafoi"],
    ["23514", "line already returned", "devolvido"],
    ["23514", "materials only after the work started and never on a cancelled order", "estado"],
    ["23514", "outra coisa", "invalido"],
    ["22023", "recipe needs an order with a quote", "semreceita"],
    ["22023", "invalid materials", "invalido"],
    ["XX000", "boom", "falha"],
  ])("%s %s → %s", (code, message, expected) => {
    expect(materialsNoticeFor(code, message)).toBe(expected);
    expect(materialsNotice(expected)).not.toBeNull();
  });
  it("não aceita aviso desconhecido nem herdado do protótipo", () => {
    expect(materialsNotice("xyz")).toBeNull();
    expect(materialsNotice("constructor")).toBeNull();
    expect(materialsNotice(["salvo"])).toBeNull();
  });
});
