import { describe, expect, it } from "vitest";
import {
  DEFAULT_PREFERENCES,
  parsePreferences,
  preferenceCookie,
  preferenceNotice,
  readPreferences,
  serializePreferences,
} from "../src/lib/preferences";

describe("preferências de idioma e tema", () => {
  it("vai e volta pelo cookie sem mudar", () => {
    for (const locale of ["pt-BR", "en"] as const) {
      for (const theme of ["system", "light", "dark"] as const) {
        expect(parsePreferences(serializePreferences({ locale, theme }))).toEqual({ locale, theme });
      }
    }
  });

  it.each([
    undefined,
    "",
    "en",
    "en~",
    "~dark",
    "en~dark~x",
    "pt~dark",
    "EN~dark",
    "en~Dark",
    "en~__proto__",
    "constructor~light",
    'en~dark"><script>',
    " en~dark",
    "en.dark",
  ])("um cookie fora da forma (%j) vira o padrão inteiro", (value) => {
    expect(parsePreferences(value)).toEqual(DEFAULT_PREFERENCES);
  });

  it("começa em português e segue o aparelho", () => {
    expect(DEFAULT_PREFERENCES).toEqual({ locale: "pt-BR", theme: "system" });
  });

  it("recusa o que não for texto conhecido", () => {
    for (const [locale, theme] of [[null, "dark"], ["en", null], [["en"], "dark"], ["en", 1], ["es", "dark"]]) {
      expect(readPreferences(locale, theme)).toBeNull();
    }
  });

  it("guarda a escolha fora do alcance de script e de outro site", () => {
    expect(preferenceCookie(true)).toMatchObject({
      name: "__Host-bortys-pref",
      path: "/",
      httpOnly: true,
      secure: true,
      sameSite: "lax",
    });
    expect(preferenceCookie(false)).toMatchObject({ name: "bortys-pref", secure: false });
    expect(preferenceCookie(true)).not.toHaveProperty("domain");
  });

  it("só reconhece os próprios avisos", () => {
    expect(preferenceNotice("salvo")?.failed).toBe(false);
    for (const code of ["__proto__", "toString", "<b>", ["salvo"], undefined]) {
      expect(preferenceNotice(code)).toBeNull();
    }
  });
});
