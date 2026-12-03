import { describe, expect, it } from "vitest";
import {
  answerError,
  inviteError,
  INVITE_REFUSED,
  notice,
  noticeFor,
  readInvite,
  tokenFrom,
} from "../src/lib/invitations";
import { safeNextPath } from "../src/lib/security/redirect";

// sintético e de baixa variedade, para não se parecer com um segredo
const TOKEN = "ab01".repeat(16);
const ID = "11111111-2222-4333-8444-555555555555";

function form(values: Record<string, string>) {
  const data = new FormData();
  for (const [key, value] of Object.entries(values)) data.set(key, value);
  return data;
}

const valid = { tenant: ID, email: " Ana@Exemplo.test ", role: ID, unit: "", days: "7" };

describe("código do convite", () => {
  it("sai do código puro, do link inteiro e do fragmento", () => {
    for (const input of [TOKEN, ` ${TOKEN.toUpperCase()} `, `https://app.exemplo/convite#${TOKEN}`, `#${TOKEN}`]) {
      expect(tokenFrom(input)).toBe(TOKEN);
    }
  });

  it("recusa o que não é um código", () => {
    for (const input of [null, 1, "", "#", TOKEN.slice(1), `${TOKEN}0`, `g${TOKEN.slice(1)}`, "x".repeat(3000) + TOKEN]) {
      expect(tokenFrom(input)).toBeNull();
    }
  });
});

describe("formulário de convite", () => {
  it("lê o pedido e normaliza o e-mail", () => {
    expect(readInvite(form(valid))).toEqual({ tenant: ID, email: "ana@exemplo.test", role: ID, unit: null, days: 7 });
    expect(readInvite(form({ ...valid, unit: ID }))?.unit).toBe(ID);
  });

  it.each([
    { tenant: "1" },
    { role: "" },
    { unit: "x" },
    { email: "  " },
    { email: `${"a".repeat(250)}@x.io` },
    { days: "0" },
    { days: "365" },
    { days: "7.5" },
    { days: "" },
  ])("recusa %o", (change) => {
    expect(readInvite(form({ ...valid, ...change }))).toBeNull();
  });
});

describe("mensagens", () => {
  it("avisos vêm de uma lista fechada: nada do endereço é exibido", () => {
    for (const code of ["<script>", "__proto__", "constructor", "toString", "", undefined, ["feito"]]) {
      expect(notice(code)).toBeNull();
    }
    expect(notice("feito")?.failed).toBe(false);
    for (const error of ["42501", "23514", "22023", "XX000", undefined]) {
      expect(notice(noticeFor(error))?.failed).toBe(true);
    }
  });

  it("erro desconhecido não vaza o texto do banco", () => {
    expect(inviteError("XX000")).toBe("Não foi possível criar o convite. Tente de novo.");
    expect(inviteError(undefined)).toBe(inviteError("XX000"));
    expect(answerError("42501")).toBe(INVITE_REFUSED);
    expect(answerError("XX000")).not.toBe(INVITE_REFUSED);
  });

  it("o login volta para a tela do convite", () => {
    expect(safeNextPath("/convite")).toBe("/convite");
  });
});

describe("convite de contador e prazo de acesso", () => {
  const f = (data: Record<string, string>) => {
    const form = new FormData();
    for (const [k, v] of Object.entries(data)) form.set(k, v);
    return form;
  };
  const T = "11111111-1111-4111-8111-111111111111";
  const M = "22222222-2222-4222-8222-222222222222";

  it("aceita só os prazos da lista (vazio = sem prazo)", async () => {
    const { readAccountantInvite, readDeadline } = await import("../src/lib/invitations");
    expect(readAccountantInvite(f({ tenant: T, email: " Ana@Exemplo.test ", days: "7", acesso: "" }))).toEqual({
      tenant: T, email: "ana@exemplo.test", days: 7, accessDays: null });
    expect(readAccountantInvite(f({ tenant: T, email: "a@b.c", days: "7", acesso: "90" }))?.accessDays).toBe(90);
    for (const acesso of ["0", "1", "366", "-30", "abc", "30.5", "1e2"]) {
      expect(readAccountantInvite(f({ tenant: T, email: "a@b.c", days: "7", acesso }))).toBeNull();
    }
    expect(readAccountantInvite(f({ tenant: T, email: "", days: "7", acesso: "" }))).toBeNull();
    expect(readAccountantInvite(f({ tenant: "x", email: "a@b.c", days: "7", acesso: "" }))).toBeNull();
    expect(readAccountantInvite(f({ tenant: T, email: "a@b.c", days: "99", acesso: "" }))).toBeNull();
    expect(readDeadline(f({ tenant: T, member: M, acesso: "" }))).toEqual({ tenant: T, member: M, days: null });
    expect(readDeadline(f({ tenant: T, member: M, acesso: "180" }))?.days).toBe(180);
    expect(readDeadline(f({ tenant: T, member: "x", acesso: "30" }))).toBeNull();
    expect(readDeadline(f({ tenant: T, member: M, acesso: "31" }))).toBeNull();
  });
});
