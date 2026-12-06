// A proposta de limite de requisições (contracts/vercel-waf.proposed.json) tem de cobrir
// todo caminho que o proxy deixa aberto a quem não entrou (docs/onda-2/08-limite-de-requisicoes-e-previa.md).
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

type Regra = {
  id: string;
  metodos: string[];
  caminhos: string[];
  limite?: number;
  janela_s?: number;
  acao_ao_exceder: string;
  condicao?: string;
  modo: string;
};
const proposta = JSON.parse(readFileSync(new URL("../../contracts/vercel-waf.proposed.json", import.meta.url), "utf8")) as {
  aplicada: boolean;
  regras: Regra[];
  crs: { estado_atual: string };
};
const proxy = readFileSync(new URL("../src/proxy.ts", import.meta.url), "utf8");

function conjunto(nome: string): string[] {
  const m = new RegExp(`const ${nome} = new Set\\(\\[([^\\]]*)\\]\\)`).exec(proxy);
  expect(m, `${nome} não encontrado em proxy.ts`).not.toBeNull();
  return [...((m as RegExpExecArray)[1] ?? "").matchAll(/"([^"]+)"/g)].map((x) => x[1] ?? "");
}
const cobre = (r: Regra, caminho: string) =>
  r.caminhos.some((c) => c === caminho || (c.endsWith("/*") && caminho.startsWith(c.slice(0, -1))));

describe("proposta de limite de requisições", () => {
  it("é só proposta: nada foi aplicado e tudo começa em modo de registro", () => {
    expect(proposta.aplicada).toBe(false);
    expect(proposta.regras.every((r) => r.modo === "log")).toBe(true);
    expect(proposta.crs.estado_atual).toBe("log");
  });

  it("todo caminho aberto a quem não entrou tem regra específica, além do piso global", () => {
    const abertos = [...conjunto("PUBLIC_PATHS"), ...conjunto("PUBLIC_READ_PATHS"), ...conjunto("WORKER_PATHS")];
    expect(abertos.length).toBeGreaterThan(0);
    for (const caminho of abertos) {
      const especificas = proposta.regras.filter((r) => !r.caminhos.includes("/*") && cobre(r, caminho));
      expect(especificas.length, `sem regra específica para ${caminho}`).toBeGreaterThan(0);
    }
  });

  it("o login é limitado no envio e a leitura pública não é tratada como envio", () => {
    const login = proposta.regras.find((r) => r.id === "login-envio") as Regra;
    expect(login.metodos).toEqual(["POST"]);
    expect(login.limite).toBeLessThanOrEqual(10);
    const leitura = proposta.regras.find((r) => r.id === "leitura-publica") as Regra;
    expect(leitura.metodos.every((m) => m === "GET" || m === "HEAD")).toBe(true);
  });

  it("o trabalhador de envio é negado sem segredo e tem teto de volume", () => {
    const semSegredo = proposta.regras.find((r) => r.id === "worker-sem-segredo") as Regra;
    expect(semSegredo.condicao).toMatch(/authorization ausente/);
    expect(semSegredo.acao_ao_exceder).toBe("deny");
    const volume = proposta.regras.find((r) => r.id === "worker-volume") as Regra;
    expect(volume.acao_ao_exceder).toBe("deny");
  });

  it("toda regra com limite tem janela positiva e ação definida", () => {
    for (const r of proposta.regras) {
      expect(["challenge", "deny", "rate_limit"]).toContain(r.acao_ao_exceder);
      if (r.limite !== undefined) {
        expect(r.limite).toBeGreaterThan(0);
        expect(r.janela_s).toBeGreaterThan(0);
      }
    }
    expect(proposta.regras.some((r) => r.caminhos.includes("/*") && r.metodos.includes("*"))).toBe(true);
  });
});
