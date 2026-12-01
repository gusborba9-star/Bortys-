import { describe, expect, it } from "vitest";
import { authenticatorLink, mfaNotice, mfaNoticeFor, readCode } from "../src/lib/mfa";

describe("código do segundo fator", () => {
  it("aceita seis dígitos, com ou sem espaço", () => {
    expect(readCode("123456")).toBe("123456");
    expect(readCode(" 123 456 ")).toBe("123456");
  });

  it.each(["", "12345", "1234567", "12345a", "１２３４５６", "123456'; --", " ".repeat(20) + "123456", null, 123456])(
    "recusa %o",
    (value) => {
      expect(readCode(value)).toBeNull();
    },
  );
});

describe("avisos e link", () => {
  it("vêm de uma lista fechada", () => {
    expect(mfaNotice("confirmado")?.failed).toBe(false);
    for (const code of ["<b>", "toString", "__proto__", ["codigo"], undefined]) expect(mfaNotice(code)).toBeNull();
  });

  it("distinguem código errado, excesso de tentativas e falha", () => {
    expect(mfaNoticeFor(422)).toBe("codigo");
    expect(mfaNoticeFor(429)).toBe("espera");
    expect(mfaNoticeFor(503)).toBe("falha");
    expect(mfaNoticeFor(undefined)).toBe("falha");
  });

  it("só o endereço de aplicativo autenticador vira link", () => {
    expect(authenticatorLink("otpauth://totp/Bortys:a?secret=AB")).toContain("otpauth://");
    for (const uri of ["javascript:alert(1)", "https://exemplo.invalid", "otpauth://hotp/x", " otpauth://totp/x"]) {
      expect(authenticatorLink(uri)).toBeNull();
    }
  });
});
