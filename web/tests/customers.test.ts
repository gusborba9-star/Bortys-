import { describe, expect, it } from "vitest";
import {
  customerNotice,
  customerNoticeFor,
  readAsset,
  readConsent,
  readCustomer,
  readEdit,
  readHandover,
  readMyName,
  readResponsible,
  personLabel,
  readOneHandover,
  readStatus,
  readTransfer,
  searchTerm,
} from "@/lib/customers";

const TENANT = "11111111-1111-4111-8111-111111111111";
const ENTITY = "22222222-2222-4222-8222-222222222222";
const CUSTOMER = "33333333-3333-4333-8333-333333333333";

const form = (values: Record<string, string>) => {
  const data = new FormData();
  for (const [name, value] of Object.entries(values)) data.set(name, value);
  return data;
};

describe("cliente", () => {
  const base = { tenant: TENANT, entity: ENTITY, name: " Maria ", phone: "", email: "" };

  it("lê o cadastro e apara os espaços", () => {
    expect(readCustomer(form(base))).toEqual({ tenant: TENANT, entity: ENTITY, name: "Maria", phone: null, email: null });
  });

  it("recusa nome vazio, e-mail sem arroba, tamanhos acima do limite e ids que não são ids", () => {
    expect(readCustomer(form({ ...base, name: "   " }))).toBeNull();
    expect(readCustomer(form({ ...base, email: "sem-arroba" }))).toBeNull();
    expect(readCustomer(form({ ...base, name: "x".repeat(201) }))).toBeNull();
    expect(readCustomer(form({ ...base, phone: "1".repeat(41) }))).toBeNull();
    expect(readCustomer(form({ ...base, email: `${"a".repeat(250)}@b.co` }))).toBeNull();
    expect(readCustomer(form({ ...base, tenant: "x" }))).toBeNull();
    expect(readCustomer(form({ ...base, entity: "' or 1=1" }))).toBeNull();
    expect(readCustomer(new FormData())).toBeNull();
  });

  it("a edição não aceita trocar a empresa legal", () => {
    expect(readEdit(form({ tenant: TENANT, customer: CUSTOMER, name: "Ana", phone: "", email: "" }))).toEqual({
      tenant: TENANT,
      id: CUSTOMER,
      name: "Ana",
      phone: null,
      email: null,
    });
    expect(readEdit(form({ tenant: TENANT, customer: "x", name: "Ana", phone: "", email: "" }))).toBeNull();
  });

  it("a situação só muda entre ativo e inativo", () => {
    expect(readStatus(form({ tenant: TENANT, customer: CUSTOMER, status: "inactive" }))?.status).toBe("inactive");
    expect(readStatus(form({ tenant: TENANT, customer: CUSTOMER, status: "closed" }))).toBeNull();
  });
});

describe("itens e consentimento", () => {
  it("item só de tipo conhecido", () => {
    expect(readAsset(form({ tenant: TENANT, customer: CUSTOMER, kind: "animal", label: "Rex" }))?.kind).toBe("animal");
    expect(readAsset(form({ tenant: TENANT, customer: CUSTOMER, kind: "outro", label: "Rex" }))).toBeNull();
    expect(readAsset(form({ tenant: TENANT, customer: CUSTOMER, kind: "animal", label: " " }))).toBeNull();
  });

  it("consentimento vale por canal e finalidade, e não existe «todos»", () => {
    const ok = { tenant: TENANT, customer: CUSTOMER, purpose: "marketing", channel: "sms", granted: "true" };
    expect(readConsent(form(ok))).toMatchObject({ channel: "sms", granted: true });
    expect(readConsent(form({ ...ok, channel: "all" }))).toBeNull();
    expect(readConsent(form({ ...ok, channel: "not_applicable" }))).toBeNull();
    expect(readConsent(form({ ...ok, granted: "talvez" }))).toBeNull();
    expect(readConsent(form({ ...ok, purpose: "outra" }))).toBeNull();
  });
});

describe("busca e avisos", () => {
  it("o termo de busca perde o que montaria filtro", () => {
    expect(searchTerm("a%,name.eq.x")).toBe("a  name.eq.x");
    expect(searchTerm("x);drop")).toBe("x  drop");
    expect(searchTerm("é João")).toBe("é João");
    expect(searchTerm("a".repeat(100))).toHaveLength(60);
    expect(searchTerm(undefined)).toBe("");
    expect(searchTerm(["x"])).toBe("");
  });

  it("só os códigos conhecidos viram aviso", () => {
    expect(customerNotice("salvo")?.failed).toBe(false);
    expect(customerNotice("negado")?.failed).toBe(true);
    expect(customerNotice("__proto__")).toBeNull();
    expect(customerNotice(undefined)).toBeNull();
    expect(customerNoticeFor("0A000")).toBe("recurso");
    expect(customerNoticeFor("53400")).toBe("limite_ficha");
    expect(customerNoticeFor("42501")).toBe("negado");
    expect(customerNoticeFor("23514")).toBe("invalido");
    expect(customerNoticeFor(undefined)).toBe("falha");
  });
});

describe("entrega da carteira", () => {
  const FROM = "44444444-4444-4444-8444-444444444444";
  const TO = "55555555-5555-4555-8555-555555555555";
  const base = { tenant: TENANT, from: FROM, to: TO, reason: " saída da dra. " };

  it("lê a entrega em lote e apara o motivo", () => {
    expect(readHandover(form(base))).toEqual({ tenant: TENANT, from: FROM, to: TO, reason: "saída da dra." });
  });

  it("recusa sem motivo, de si para si, ids que não são ids e motivo grande demais", () => {
    expect(readHandover(form({ ...base, reason: "   " }))).toBeNull();
    expect(readHandover(form({ ...base, to: FROM }))).toBeNull();
    expect(readHandover(form({ ...base, from: "' or 1=1" }))).toBeNull();
    expect(readHandover(form({ ...base, reason: "x".repeat(501) }))).toBeNull();
    expect(readHandover(new FormData())).toBeNull();
  });

  it("lê a entrega de um cliente e recusa o que não é id ou vem sem motivo", () => {
    const one = { tenant: TENANT, customer: CUSTOMER, to: TO, reason: "paciente voltou" };
    expect(readOneHandover(form(one))).toEqual(one);
    expect(readOneHandover(form({ ...one, reason: "" }))).toBeNull();
    expect(readOneHandover(form({ ...one, customer: "x" }))).toBeNull();
  });
});

describe("responsáveis e nomes", () => {
  const MEMBER = "66666666-6666-4666-8666-666666666666";

  it("lê incluir/retirar responsável e recusa o que não é id", () => {
    const base = { tenant: TENANT, customer: CUSTOMER, membership: MEMBER };
    expect(readResponsible(form(base))).toEqual(base);
    expect(readResponsible(form({ ...base, membership: "x" }))).toBeNull();
    expect(readResponsible(form({ ...base, customer: "' or 1=1" }))).toBeNull();
  });

  it("lê a transferência: dois responsáveis diferentes, motivo da lista, observação curta", () => {
    const TO = "44444444-4444-4444-8444-444444444444";
    const base = { tenant: TENANT, customer: CUSTOMER, from: MEMBER, to: TO, reason: "absence", note: "  férias  " };
    expect(readTransfer(form(base))).toEqual({ ...base, note: "férias" });
    expect(readTransfer(form({ ...base, note: "   " }))?.note).toBeNull();
    expect(readTransfer(form({ ...base, to: MEMBER }))).toBeNull();
    expect(readTransfer(form({ ...base, reason: "porque sim" }))).toBeNull();
    expect(readTransfer(form({ ...base, note: "x".repeat(301) }))).toBeNull();
    expect(readTransfer(form({ ...base, from: "x" }))).toBeNull();
  });

  it("lê o nome de exibição aparado e recusa vazio e grande demais", () => {
    expect(readMyName(form({ tenant: TENANT, name: "  Dra. Ana " }))).toEqual({ tenant: TENANT, name: "Dra. Ana" });
    expect(readMyName(form({ tenant: TENANT, name: "   " }))).toBeNull();
    expect(readMyName(form({ tenant: TENANT, name: "x".repeat(121) }))).toBeNull();
  });

  it("mostra o nome, senão o e-mail, senão o código; quem saiu vem marcado", () => {
    const names = new Map([[MEMBER, { name: "Dra. Ana", departed: true }]]);
    expect(personLabel(MEMBER, names, new Map(), "saiu")).toBe("Dra. Ana (saiu)");
    expect(personLabel(CUSTOMER, new Map(), new Map([[CUSTOMER, "a@b.co"]]), "saiu")).toBe("a@b.co");
    expect(personLabel(CUSTOMER, new Map(), new Map(), "saiu")).toBe("#33333333");
  });
});
