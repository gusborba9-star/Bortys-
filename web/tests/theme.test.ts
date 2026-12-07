// Os dois temas precisam ser legíveis (Blueprint §43.6): o contraste é calculado a partir da folha.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const css = readFileSync(fileURLToPath(new URL("../src/app/globals.css", import.meta.url)), "utf8").replace(
  /\/\*[\s\S]*?\*\//g,
  "",
);

function tokens(selector: string): Record<string, string> {
  const at = css.indexOf(`${selector} {`);
  expect(at, `bloco ${selector}`).toBeGreaterThanOrEqual(0);
  const body = css.slice(css.indexOf("{", at) + 1, css.indexOf("}", at));
  return Object.fromEntries([...body.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => [m[1]!, m[2]!.trim()]));
}

const light = tokens(":root");
const chosenDark = tokens(':root[data-theme="dark"]');
const deviceDark = tokens(':root:not([data-theme="light"])');

function luminance(hex: string): number {
  expect(hex).toMatch(/^#[0-9a-f]{6}$/);
  const [r, g, b] = [1, 3, 5].map((i) => {
    const channel = parseInt(hex.slice(i, i + 2), 16) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}

const contrast = (a: string, b: string) => {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high! + 0.05) / (low! + 0.05);
};

describe("temas", () => {
  it("o escuro escolhido e o escuro do aparelho são o mesmo", () => {
    expect(chosenDark).toEqual(deviceDark);
  });

  it("os dois temas definem os mesmos nomes", () => {
    expect(Object.keys(chosenDark).sort()).toEqual(Object.keys(light).sort());
  });

  it("a escolha manda no esquema de cores, inclusive nos controles do navegador", () => {
    expect(css).toMatch(/:root\[data-theme="light"\] \{\s*color-scheme: light;/);
    expect(css).toMatch(/:root\[data-theme="dark"\] \{\s*color-scheme: dark;/);
    expect(css).toMatch(/@media \(prefers-color-scheme: dark\) \{\s*:root:not\(\[data-theme="light"\]\) \{/);
  });

  const themes = [
    ["claro", light],
    ["escuro", chosenDark],
  ] as const;

  describe.each(themes)("%s", (_name, theme) => {
    it.each([
      ["--text", "--bg"],
      ["--text", "--card"],
      ["--muted", "--bg"],
      ["--muted", "--card"],
      ["--accent", "--bg"],
      ["--accent", "--card"],
      ["--accent-text", "--accent"],
      ["--danger", "--bg"],
      ["--danger", "--card"],
    ])("texto %s sobre %s tem contraste de pelo menos 4,5", (text, back) => {
      expect(contrast(theme[text]!, theme[back]!)).toBeGreaterThanOrEqual(4.5);
    });

    it.each([
      ["--field-line", "--bg"],
      ["--field-line", "--card"],
      ["--accent", "--bg"],
    ])("o contorno %s sobre %s é visível (pelo menos 3)", (line, back) => {
      expect(contrast(theme[line]!, theme[back]!)).toBeGreaterThanOrEqual(3);
    });
  });

  it("nenhum componente usa cor fora dos nomes, salvo o fundo do código QR e as cores de destaque da página pública", () => {
    const outside = css
      .replace(/(:root(?:\[data-theme="dark"\]|:not\(\[data-theme="light"\]\))?) \{[^}]*\}/g, "")
      .replace(/img\.qr \{[^}]*\}/, "")
      // as cores de destaque da página pública têm contraste conferido abaixo
      .replace(/[^\n{}]*\.vitrine\[data-accent="\w+"\] \{[^}]*\}/g, "");
    expect(outside).not.toMatch(/#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/);
    for (const [, name] of css.matchAll(/var\((--[\w-]+)\)/g)) expect(light).toHaveProperty([name!]);
  });

  it("os campos usam o contorno visível", () => {
    expect(css).toMatch(/input,\s*select,\s*textarea \{[^}]*border: 1px solid var\(--field-line\);/);
  });
});

describe("cores de destaque da página pública", () => {
  const rules = [...css.matchAll(/\.vitrine\[data-accent="(\w+)"\]\s*\{\s*--accent:\s*(#[0-9a-f]{6});\s*--accent-text:\s*(#[0-9a-f]{6});/g)];
  it("há quatro cores em cada um dos três lugares (claro, escuro escolhido, escuro do aparelho)", () => {
    expect(rules.length).toBe(12);
  });
  it.each(rules.map((r) => [r[1]!, r[2]!, r[3]!]))("%s: botão %s com texto %s tem contraste de pelo menos 4,5", (_name, back, text) => {
    expect(contrast(back!, text!)).toBeGreaterThanOrEqual(4.5);
  });
});
