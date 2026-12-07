import { describe, expect, it } from "vitest";
import { formatPhone, isProfilePath, mapLink, readProfile, readPhone, readPublish, readServices, readSlug, whatsappLink } from "../src/lib/profile";

const TENANT = "11111111-1111-4111-8111-111111111111";
const ITEM = "22222222-2222-4222-8222-222222222222";
const form = (fields: Record<string, string>) => {
  const f = new FormData();
  for (const [k, v] of Object.entries(fields)) f.set(k, v);
  return f;
};
const base = { tenant: TENANT, slug: "Casa-Azul", name: "Casa Azul", phone: "(11) 98888-7777" };

describe("endereço público", () => {
  it("normaliza maiúsculas e espaços", () => expect(readSlug("  Casa-Azul ")).toBe("casa-azul"));
  it.each(["ab", "x".repeat(41), "-casa", "casa-", "casa--azul", "casa azul", "casa_azul", "casá", "login", "admin", "canal", "api", "", "a/b", "../x"])(
    "recusa %s", (v) => expect(readSlug(v)).toBeNull());
  it("recusa o que não é texto", () => {
    expect(readSlug(null)).toBeNull();
    expect(readSlug(42)).toBeNull();
  });
});

describe("telefone", () => {
  it("guarda só dígitos", () => expect(readPhone("(11) 98888-7777")).toEqual({ ok: true, value: "11988887777" }));
  it("vazio é ausente", () => expect(readPhone("  ")).toEqual({ ok: true, value: null }));
  it.each(["123", "1".repeat(16), "abc1234"])("recusa %s", (v) => expect(readPhone(v)).toEqual({ ok: false }));
  it("formata", () => {
    expect(formatPhone("11988887777")).toBe("(11) 98888-7777");
    expect(formatPhone("1133334444")).toBe("(11) 3333-4444");
    expect(formatPhone("5511988887777")).toBe("+5511988887777");
  });
});

describe("formulário do perfil", () => {
  it("lê e normaliza", () => {
    const p = readProfile(form({ ...base, email: " Contato@Exemplo.com ", state: "sp", show_prices: "on" }));
    expect(p).toMatchObject({ slug: "casa-azul", phone: "11988887777", email: "contato@exemplo.com", state: "SP", showPrices: true, searchable: false });
  });
  it("campo vazio vira ausente", () => expect(readProfile(form({ ...base, about: "  " }))?.about).toBeNull());
  it.each([
    ["sem empresa", { ...base, tenant: "x" }], ["endereço reservado", { ...base, slug: "login" }], ["nome curto", { ...base, name: "A" }],
    ["telefone ruim", { ...base, phone: "12" }], ["e-mail ruim", { ...base, email: "sem-arroba" }], ["estado ruim", { ...base, state: "SAO" }],
    ["texto longo", { ...base, about: "x".repeat(1001) }], ["sem nome", { tenant: TENANT, slug: "casa-azul" }],
  ])("recusa %s", (_n, fields) => expect(readProfile(form(fields))).toBeNull());
  it("só liga as opções com 'on'", () => expect(readProfile(form({ ...base, searchable: "true" }))?.searchable).toBe(false));
});

describe("serviços e publicação", () => {
  it("tira repetidos", () => {
    const f = form({ tenant: TENANT });
    f.append("service", ITEM);
    f.append("service", ITEM);
    expect(readServices(f)).toEqual({ tenant: TENANT, items: [ITEM] });
  });
  it("recusa identificador ruim e lista grande", () => {
    const bad = form({ tenant: TENANT });
    bad.append("service", "x");
    expect(readServices(bad)).toBeNull();
    const big = form({ tenant: TENANT });
    for (let i = 0; i < 31; i++) big.append("service", `${String(i).padStart(8, "0")}-1111-4111-8111-111111111111`);
    expect(readServices(big)).toBeNull();
  });
  it("publicar só com 'on' ou 'off'", () => {
    expect(readPublish(form({ tenant: TENANT, to: "on" }))).toEqual({ tenant: TENANT, published: true });
    expect(readPublish(form({ tenant: TENANT, to: "off" }))).toEqual({ tenant: TENANT, published: false });
    expect(readPublish(form({ tenant: TENANT, to: "true" }))).toBeNull();
  });
});

describe("rota pública e links", () => {
  it.each(["/p/casa-azul", "/p/abc"])("abre %s", (p) => expect(isProfilePath(p)).toBe(true));
  it.each(["/p", "/p/", "/p/Casa", "/p/ab", "/p/casa-azul/x", "/p/../login", "/p/casa azul", "/pp/casa", "/p/%2e%2e", "/p/-a-"])(
    "fecha %s", (p) => expect(isProfilePath(p)).toBe(false));
  it("monta links sem texto livre", () => {
    expect(whatsappLink("11988887777")).toBe("https://wa.me/11988887777");
    expect(mapLink(["Rua A, 1", null, "SP"])).toBe("https://www.google.com/maps/search/?api=1&query=Rua%20A%2C%201%2C%20SP");
  });
});
