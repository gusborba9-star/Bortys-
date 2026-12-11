// Dois idiomas sem sobra nem falta (Blueprint §43.5). O compilador já recusa `t()` sem tradução;
// aqui se pega o que ele não vê: texto escrito direto na tela e frase mostrada sem passar por `t`.
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";
import { describe, expect, it } from "vitest";
import { EN } from "../src/lib/i18n/en";
import { formatDateOnly, formatDateTime } from "../src/lib/i18n/format";
import { translator } from "../src/lib/i18n/translate";
import { waitLabel } from "../src/lib/queue";
import { OWNER_ROLE, roleName } from "../src/lib/roles";

const web = fileURLToPath(new URL("..", import.meta.url));
const pt = translator("pt-BR");
const en = translator("en");

function files(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    return entry.isDirectory() ? files(full) : [full];
  });
}

const migrations = files(path.join(web, "../supabase/migrations"))
  .map((file) => readFileSync(file, "utf8"))
  .join("\n");

/** Descrições de permissão e nomes de módulo que as migrações semeiam. */
const seeded = ["permissions", "modules"].flatMap((table) =>
  [...migrations.matchAll(new RegExp(`insert into public\\.${table} \\([^)]*\\) values([\\s\\S]*?);\\n`, "g"))].flatMap(
    (block) => [...block[1]!.matchAll(/\('[a-z_.]+',\s*'((?:[^']|'')*)'/g)].map((row) => row[1]!),
  ),
);

/** Títulos e descrições do catálogo de presets, também semeados no banco. */
const presetSeeded = [
  ...[...migrations.matchAll(/insert into app\.activity_presets \([^)]*\)\s*values([\s\S]*?);\n/g)].flatMap(
    (block) => [...block[1]!.matchAll(/\('[a-z_]+',\s*\d+,\s*'((?:[^']|'')*)',\s*'((?:[^']|'')*)'/g)].flatMap((row) => [row[1]!, row[2]!]),
  ),
];

/** Nome e descrição dos recursos avulsos que a migração semeia (`chave`, `módulo`, `nome`, `descrição`). */
const features = [
  ...migrations.matchAll(/insert into public\.features \([^)]*\) values([\s\S]*?);\n/g),
].flatMap((block) =>
  [...block[1]!.matchAll(/\('[a-z_.]+',\s*'[a-z_]+',\s*'((?:[^']|'')*)',\s*'((?:[^']|'')*)'(?:,\s*(?:true|false))?\)/g)].flatMap((row) => [
    row[1]!,
    row[2]!,
  ]),
);

describe("tradução", () => {
  it("em português a frase é a própria chave; em inglês, a do dicionário", () => {
    expect(pt("Sair")).toBe("Sair");
    expect(en("Sair")).toBe("Sign out");
    expect(pt("{count} dias", { count: 3 })).toBe("3 dias");
    expect(en("{count} dias", { count: 3 })).toBe("3 days");
  });

  it("preenche numa passada só e não inventa o que não recebeu", () => {
    expect(en("Retirar {role} · {unit}", { role: "{unit}", unit: "Matriz" })).toBe("Remove {unit} · Matriz");
    expect(en("Vale até {date}.", {})).toBe("Valid until {date}.");
    expect(en("Vale até {date}.", { outra: "x" })).toBe("Valid until {date}.");
  });

  it("cada tradução usa os mesmos valores que a frase", () => {
    const holes = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]!).sort();
    for (const [source, target] of Object.entries(EN)) {
      expect(holes(target), source).toEqual(holes(source));
      expect(target.trim(), source).not.toBe("");
    }
  });

  it("todo texto que nasce no banco tem tradução", () => {
    expect(seeded.length).toBeGreaterThanOrEqual(34);
    expect([...seeded, ...presetSeeded].filter((text) => !Object.hasOwn(EN, text))).toEqual([]);
    expect(presetSeeded).toHaveLength(8);
    expect(features.length).toBeGreaterThanOrEqual(6);
    expect(features.filter((text) => !Object.hasOwn(EN, text))).toEqual([]);
    expect(migrations).toContain(`'owner', '${OWNER_ROLE}', true`);
  });

  it("não traduz o que uma empresa digitou", () => {
    // um papel criado por alguém, com nome igual a uma frase do app, continua como foi escrito
    for (const name of ["Entrar", "Sair", "Estoque", "constructor", "__proto__"]) {
      expect(roleName(en, name)).toBe(name);
    }
    expect(roleName(en, OWNER_ROLE)).toBe("Owner");
    expect(roleName(pt, OWNER_ROLE)).toBe(OWNER_ROLE);
    expect(en.system("constructor")).toBe("constructor");
    expect(en.system("Gerir unidades")).toBe("Manage units");
    expect(pt.system("Gerir unidades")).toBe("Gerir unidades");
  });

  it("não sobra frase no dicionário", () => {
    const source = files(path.join(web, "src"))
      .filter((file) => /\.tsx?$/.test(file) && !file.endsWith(path.join("i18n", "en.ts")))
      .map((file) => readFileSync(file, "utf8"))
      .join("\n");
    const unused = Object.keys(EN).filter((key) => !seeded.includes(key) && !presetSeeded.includes(key) && !features.includes(key) && !source.includes(JSON.stringify(key)));
    expect(unused).toEqual([]);
  });

  it("escreve data e hora no jeito de cada idioma, no horário de Brasília", () => {
    const instant = "2027-01-02T02:59:59Z";
    expect(formatDateOnly("pt-BR", instant)).toBe("01/01/2027");
    expect(formatDateOnly("en", instant)).toBe("Jan 1, 2027");
    expect(formatDateTime("pt-BR", instant, "short")).toContain("23:59");
    expect(formatDateTime("en", instant, "short")).toMatch(/^Jan 1, 2027.*11:59\sPM$/);
  });

  it("usa o singular quando é um", () => {
    expect([waitLabel(pt, 86_400), waitLabel(en, 86_400), waitLabel(en, 172_800)]).toEqual([
      "1 dia",
      "1 day",
      "2 days",
    ]);
  });
});

/** Atributos cujo valor a pessoa lê ou ouve. */
const SPOKEN = new Set(["aria-label", "aria-description", "alt", "title", "placeholder", "label"]);
/** Nome próprio: igual nos dois idiomas. */
const NAMES = new Set(["Bortys"]);
const LETTERS = /\p{L}/u;

function translated(node: ts.Node): boolean {
  if (!ts.isCallExpression(node)) return false;
  const callee = node.expression.getText();
  return callee === "t" || callee === "t.system";
}

function offences(checker: ts.TypeChecker, file: ts.SourceFile): string[] {
  const found: string[] = [];
  const report = (node: ts.Node, why: string) => {
    const { line } = file.getLineAndCharacterOfPosition(node.getStart());
    found.push(`${path.relative(web, file.fileName)}:${line + 1} ${why}: ${node.getText().trim().slice(0, 60)}`);
  };
  const frase = (type: ts.Type): boolean =>
    type.isUnion() ? type.types.some(frase) : type.isStringLiteral() && Object.hasOwn(EN, type.value);

  /** O que vai parar na tela a partir de uma expressão: textos escritos e frases sem tradução. */
  function shown(node: ts.Expression) {
    if (translated(node) || ts.isJsxElement(node) || ts.isJsxFragment(node) || ts.isJsxSelfClosingElement(node)) return;
    if (ts.isParenthesizedExpression(node)) return shown(node.expression);
    if (ts.isConditionalExpression(node)) {
      shown(node.whenTrue);
      return shown(node.whenFalse);
    }
    if (ts.isBinaryExpression(node)) {
      const operator = node.operatorToken.kind;
      if (operator === ts.SyntaxKind.AmpersandAmpersandToken) return shown(node.right);
      shown(node.left);
      return shown(node.right);
    }
    if (ts.isStringLiteralLike(node)) {
      if (LETTERS.test(node.text) && !NAMES.has(node.text)) report(node, "texto sem tradução");
      return;
    }
    if (ts.isTemplateExpression(node)) {
      const fixed = [node.head.text, ...node.templateSpans.map((span) => span.literal.text)].join("");
      if (LETTERS.test(fixed)) report(node, "texto sem tradução");
      for (const span of node.templateSpans) shown(span.expression);
      return;
    }
    // lista montada na tela: o que cada item devolve é conferido nos elementos dele
    if (ts.isCallExpression(node)) {
      if (frase(checker.getTypeAtLocation(node))) report(node, "frase mostrada sem t()");
      return;
    }
    if (frase(checker.getTypeAtLocation(node))) report(node, "frase mostrada sem t()");
  }

  function visit(node: ts.Node) {
    if (ts.isJsxText(node) && LETTERS.test(node.text) && !NAMES.has(node.text.trim())) report(node, "texto sem tradução");
    if (ts.isJsxExpression(node) && node.expression) {
      const parent = node.parent;
      const child = ts.isJsxElement(parent) || ts.isJsxFragment(parent);
      const spoken = ts.isJsxAttribute(parent) && SPOKEN.has(parent.name.getText());
      if (child || spoken) shown(node.expression);
    }
    if (
      ts.isJsxAttribute(node) &&
      SPOKEN.has(node.name.getText()) &&
      node.initializer &&
      ts.isStringLiteral(node.initializer) &&
      LETTERS.test(node.initializer.text)
    ) {
      report(node, "texto sem tradução");
    }
    // título da aba escrito direto
    if (ts.isPropertyAssignment(node) && node.name.getText() === "title" && ts.isStringLiteral(node.initializer)) {
      if (!NAMES.has(node.initializer.text)) report(node, "título sem tradução");
    }
    ts.forEachChild(node, visit);
  }

  visit(file);
  return found;
}

function program(extra?: { name: string; source: string }) {
  const config = ts.getParsedCommandLineOfConfigFile(path.join(web, "tsconfig.json"), {}, {
    ...ts.sys,
    onUnRecoverableConfigFileDiagnostic: () => {},
  })!;
  const roots = files(path.join(web, "src")).filter((file) => /\.tsx?$/.test(file));
  const host = ts.createCompilerHost(config.options);
  if (extra) {
    const read = host.getSourceFile.bind(host);
    host.getSourceFile = (name, options, ...rest) =>
      name === extra.name ? ts.createSourceFile(name, extra.source, options, true, ts.ScriptKind.TSX) : read(name, options, ...rest);
    const exists = host.fileExists.bind(host);
    host.fileExists = (name) => name === extra.name || exists(name);
    roots.push(extra.name);
  }
  return ts.createProgram(roots, config.options, host);
}

describe("telas", () => {
  it("o detector enxerga cada forma de texto sem tradução", () => {
    const name = path.join(web, "src/zz-amostra.tsx");
    const source = `
      import type { Message } from "@/lib/i18n/translate";
      declare const t: (m: Message) => string;
      declare const aviso: { text: Message };
      declare const rotulo: () => Message;
      declare const x: boolean;
      declare const nome: string;
      export const Amostra = () => (
        <div aria-label="Rótulo">
          Solto
          {x ? "Sim" : t("Sair")}
          {x && "Talvez"}
          {\`Olá \${nome}\`}
          {aviso.text}
          {rotulo()}
          <img alt={x ? "Foto" : nome} src="a.png" />
          {t("Sair")}
          {nome} · {1}
          <b className={x ? "card" : "muted"}>Bortys</b>
        </div>
      );
      export const metadata = { title: "Aba" };
    `;
    const built = program({ name, source });
    const found = offences(built.getTypeChecker(), built.getSourceFile(name)!);
    expect(found.map((line) => line.replace(/^[^ ]+ /, ""))).toEqual([
      'texto sem tradução: aria-label="Rótulo"',
      "texto sem tradução: Solto",
      'texto sem tradução: "Sim"',
      'texto sem tradução: "Talvez"',
      "texto sem tradução: `Olá ${nome}`",
      "frase mostrada sem t(): aviso.text",
      "frase mostrada sem t(): rotulo()",
      'texto sem tradução: "Foto"',
      'título sem tradução: title: "Aba"',
    ]);
  }, 60_000);

  it("nenhuma tela mostra texto fora da tradução", () => {
    const built = program();
    const checker = built.getTypeChecker();
    const screens = built
      .getSourceFiles()
      .filter((file) => file.fileName.startsWith(path.join(web, "src")) && file.fileName.endsWith(".tsx"));
    expect(screens.length).toBeGreaterThanOrEqual(15);
    expect(screens.flatMap((file) => offences(checker, file))).toEqual([]);
  }, 60_000);
});
