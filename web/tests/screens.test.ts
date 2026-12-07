// Toda tela e todo dado que o app lê constam do registro de esquemas (docs/onda-1/05).
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const web = fileURLToPath(new URL("..", import.meta.url));
const registry = JSON.parse(readFileSync(path.join(web, "../contracts/schema-registry.json"), "utf8")) as {
  entities: Record<string, { table: string }>;
  consumers: { kind: string; ref: string; fields: string[]; functions?: string[]; anonymousFunctions?: string[] }[];
};
const screens = registry.consumers.filter((c) => c.kind === "screen" && c.ref.startsWith("web:"));

function files(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    return entry.isDirectory() ? files(full) : [full];
  });
}

/** Funções do banco que o código chama. Nome montado em tempo de execução não se lê: reprova. */
function functionsCalled(source: string): string[] {
  return source
    .split(/\.rpc\b/)
    .slice(1)
    .map((call) => {
      const name = /^\(\s*"(\w+)"\s*[,)]/.exec(call)?.[1];
      expect(name, `chamada de função que não dá para ler: .rpc${call.slice(0, 40)}`).toBeDefined();
      return name!;
    });
}

const FILTERS = "eq|neq|gt|gte|lt|lte|in|is|like|ilike|contains|overlaps|order";

/** "entidade.campo" de cada coluna que as consultas citam. Forma que não dá para ler reprova. */
function columnsRead(source: string): string[] {
  expect(source, "filtro livre: ensine este teste a lê-lo").not.toMatch(/\.(or|filter|match|not|textSearch)\(\s*["'`{]/);
  return source
    .split(/(?<!Array|Buffer)\.from\(/)
    .slice(1)
    .flatMap((chain) => {
      const table = /^\s*"(\w+)"\s*\)/.exec(chain)?.[1];
      const entity = Object.entries(registry.entities).find(([, e]) => e.table === table)?.[0];
      expect(entity, `tabela fora do registro: ${chain.slice(0, 40)}`).toBeDefined();
      const selected = [...chain.matchAll(/\.select\(([^)]*)\)/g)].flatMap((found) => {
        const list = /^"([\w,]+)"$/.exec(found[1] ?? "")?.[1];
        expect(list, "o select precisa listar as colunas, uma a uma").toBeDefined();
        return list!.split(",");
      });
      const filtered = [...chain.matchAll(new RegExp(`\\.(?:${FILTERS})\\(\\s*"(\\w+)"`, "g"))].map((m) => m[1]!);
      return [...selected, ...filtered].map((column) => `${entity}.${column}`);
    });
}

describe("registro de telas", () => {
  it("toda página está registrada, e não sobra registro", () => {
    const app = path.join(web, "src/app");
    const pages = files(app)
      .filter((file) => path.basename(file) === "page.tsx")
      .map((file) => {
        const parts = path.relative(app, path.dirname(file)).split(path.sep);
        return `web:/${parts.filter((part) => !/^\(.*\)$/.test(part)).join("/")}`;
      });
    expect(screens.map((s) => s.ref).sort()).toEqual(pages.sort());
  });

  const sources = () =>
    files(path.join(web, "src"))
      .filter((file) => /\.tsx?$/.test(file))
      .map((file) => readFileSync(file, "utf8"));

  it("as funções chamadas são exatamente as declaradas, e existem no banco", () => {
    const used = [...new Set(sources().flatMap(functionsCalled))].sort();
    const declared = [...new Set(screens.flatMap((s) => [...(s.functions ?? []), ...(s.anonymousFunctions ?? [])]))].sort();
    expect(used).toEqual(declared);
    const migrations = files(path.join(web, "../supabase/migrations"))
      .map((file) => readFileSync(file, "utf8"))
      .join("\n");
    for (const name of used) {
      expect(migrations, name).toMatch(new RegExp(`create (or replace )?function public\\.${name}\\(`));
    }
  });

  it("o que o app lê é exatamente o que as telas declaram", () => {
    const used = sources().flatMap(columnsRead);
    const declared = screens.flatMap((s) => s.fields);
    expect([...new Set(used)].sort()).toEqual([...new Set(declared)].sort());
  });
});
