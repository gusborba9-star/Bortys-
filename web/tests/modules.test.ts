import { describe, expect, it } from "vitest";
import {
  companyNotice,
  companyStateLabel,
  entitlementLabel,
  moduleNoticeFor,
  neighbours,
  readAllow,
  readEntitlement,
  readFeatureDefault,
  readFeatureGrant,
  readLifecycle,
  readReason,
  readRollout,
  readSuspension,
  readToggle,
  staffNotice,
  today,
} from "@/lib/modules";
import { translator } from "../src/lib/i18n/translate";

const pt = translator("pt-BR");

const TENANT = "11111111-1111-4111-8111-111111111111";

const form = (values: Record<string, string>) => {
  const data = new FormData();
  for (const [name, value] of Object.entries(values)) data.set(name, value);
  return data;
};

describe("motivo", () => {
  it.each(["12345", "  pedido do cliente  ", "linha um\r\nlinha dois", "é".repeat(2000), "😀".repeat(2000)])(
    "aceita %j",
    (reason) => expect(readReason(form({ reason }))).toBe(reason.replace(/\r\n/g, "\n").trim()),
  );
  it.each(["", "1234", "    oi    ", "a".repeat(2001), "motivo\u0000oculto", "motivo\u001b[2J", "x".repeat(5000)])(
    "recusa %j",
    (reason) => expect(readReason(form({ reason }))).toBeNull(),
  );
  it("recusa ausência e arquivo", () => {
    expect(readReason(form({}))).toBeNull();
    const data = new FormData();
    data.set("reason", new Blob(["motivo longo"]));
    expect(readReason(data)).toBeNull();
  });
});

describe("pedidos", () => {
  it("lê o liga e desliga", () => {
    expect(readToggle(form({ tenant: TENANT, module: "crm", enabled: "false" }))).toEqual({
      tenant: TENANT,
      module: "crm",
      enabled: false,
    });
  });

  it.each([
    { tenant: "x", module: "crm", enabled: "true" },
    { tenant: TENANT, module: "CRM", enabled: "true" },
    { tenant: TENANT, module: "crm'; --", enabled: "true" },
    { tenant: TENANT, module: "", enabled: "true" },
    { tenant: TENANT, module: "crm", enabled: "1" },
    { tenant: TENANT, module: "crm" },
  ])("não lê %j", (values) => {
    expect(readToggle(form(values as Record<string, string>))).toBeNull();
  });

  it("só aceita etapas e ofertas do vocabulário", () => {
    const base = { module: "crm", from: "released", to: "homologated" };
    expect(readLifecycle(form(base))).not.toBeNull();
    expect(readLifecycle(form({ ...base, to: "deprecated" }))).toBeNull();
    expect(readLifecycle(form({ ...base, from: "" }))).toBeNull();
    const offer = { module: "crm", from: "none", rollout: "general" };
    expect(readRollout(form(offer))).not.toBeNull();
    expect(readRollout(form({ ...offer, rollout: "everyone" }))).toBeNull();
    // sem o estado visto, o banco não teria como recusar uma tela antiga
    expect(readRollout(form({ module: "crm", rollout: "general" }))).toBeNull();
    expect(readSuspension(form({ module: "crm", suspended: "true" }))?.suspended).toBe(true);
    expect(readSuspension(form({ module: "crm", suspended: "sim" }))).toBeNull();
    expect(readAllow(form({ tenant: TENANT, module: "crm", allowed: "false" }))?.allowed).toBe(false);
    expect(readAllow(form({ module: "crm", allowed: "false" }))).toBeNull();
  });

  it("conhece só as etapas vizinhas", () => {
    expect(neighbours("designed")).toEqual({ next: "implemented", previous: null });
    expect(neighbours("released")).toEqual({ next: null, previous: "homologated" });
  });
});

describe("direito de uso", () => {
  // 01:30 de 1º de dezembro em UTC ainda é 30 de novembro em Brasília
  const now = new Date("2026-12-01T01:30:00Z");
  const base = { tenant: TENANT, module: "crm" };
  const read = (values: Record<string, string>) => readEntitlement(form({ ...base, ...values }), now);

  it("sem término, até um dia e encerrado", () => {
    expect(read({ term: "open", until: "2027-01-01" })?.until).toBeNull();
    expect(read({ term: "until", until: "2026-11-30" })?.until).toBe("2026-11-30T23:59:59-03:00");
    expect(read({ term: "end" })?.until).toBe("2026-12-01T01:29:00.000Z");
    expect(today(now)).toBe("2026-11-30");
  });

  it.each(["", "2026-11-29", "2027-02-30", "2027-13-01", "30/11/2027", "2101-01-01", "2027-01-01T00:00:00Z"])(
    "recusa o dia %j",
    (until) => expect(read({ term: "until", until })).toBeNull(),
  );

  it("exige escolher a vigência", () => {
    expect(read({})).toBeNull();
    expect(read({ term: "forever" })).toBeNull();
  });

  it("descreve a vigência", () => {
    expect(entitlementLabel(pt, { entitled: true, entitled_until: null })).toBe("Direito sem término");
    expect(entitlementLabel(pt, { entitled: true, entitled_until: "2027-01-02T02:59:59Z" })).toBe(
      "Direito até 01/01/2027",
    );
    expect(entitlementLabel(pt, { entitled: false, entitled_until: "2026-01-01T12:00:00Z" })).toContain("encerrado");
    expect(entitlementLabel(pt, { entitled: false, entitled_until: null })).toBe("Sem direito");
  });
});

describe("avisos", () => {
  it("não repete nada do banco nem do endereço", () => {
    for (const code of ["42501", "23514", "55000", "22023", "23503", "XX000", undefined]) {
      expect(staffNotice(moduleNoticeFor(code))?.failed).toBe(true);
    }
    expect(moduleNoticeFor("<script>")).toBe("falha");
    for (const code of ["__proto__", "toString", "<b>oi</b>", ["salvo"], undefined]) {
      expect(companyNotice(code)).toBeNull();
      expect(staffNotice(code)).toBeNull();
    }
    expect(companyStateLabel("constructor")).toBe("Situação desconhecida");
  });
});

describe("direito avulso por empresa", () => {
  const now = new Date("2026-12-01T01:30:00Z");
  const base = { tenant: TENANT, feature: "channel.checkin" };
  const read = (values: Record<string, string>) => readFeatureGrant(form({ ...base, ...values }), now);

  it("liga, desliga e volta ao padrão", () => {
    expect(read({ choice: "on" })).toEqual({ tenant: TENANT, feature: "channel.checkin", granted: true, until: null });
    expect(read({ choice: "off" })?.granted).toBe(false);
    expect(read({ choice: "default", until: "2027-01-01" })).toEqual({
      tenant: TENANT,
      feature: "channel.checkin",
      granted: null,
      until: null,
    });
  });

  it("aceita validade futura e recusa as inválidas", () => {
    expect(read({ choice: "on", until: "2027-01-01" })?.until).toBe("2027-01-01T23:59:59-03:00");
    for (const until of ["2026-11-30", "2027-02-30", "01/01/2027", "2101-01-01"]) {
      expect(read({ choice: "on", until })).toBeNull();
    }
  });

  it("recusa chave, empresa e escolha inválidas", () => {
    expect(read({ choice: "talvez" })).toBeNull();
    expect(read({})).toBeNull();
    expect(read({ choice: "on", feature: "Channel.Checkin" })).toBeNull();
    expect(read({ choice: "on", feature: "checkin" })).toBeNull();
    expect(read({ choice: "on", tenant: "x" })).toBeNull();
  });

  it("lê o padrão", () => {
    expect(readFeatureDefault(form({ feature: "channel.sentinel", on: "false" }))).toEqual({
      feature: "channel.sentinel",
      on: false,
    });
    expect(readFeatureDefault(form({ feature: "channel.sentinel", on: "sim" }))).toBeNull();
    expect(readFeatureDefault(form({ feature: "x", on: "true" }))).toBeNull();
  });
});
