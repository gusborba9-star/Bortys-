// Nada é publicado sozinho: só ramos "previa/…" geram prévia (docs/onda-2/02-hospedagem.md).
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import nextConfig from "../next.config";

const config = JSON.parse(readFileSync(new URL("../vercel.json", import.meta.url), "utf8")) as {
  regions: string[];
  git: { deploymentEnabled: Record<string, boolean> };
};

describe("hospedagem", () => {
  it("a main e os ramos comuns não publicam sozinhos", () => {
    expect(config.git.deploymentEnabled).toEqual({ "**": false, "previa/**": true });
  });

  it("o servidor roda na região do banco (São Paulo)", () => {
    expect(config.regions).toEqual(["gru1"]);
  });

  it("o serviço de imagens não aceita origem nenhuma", () => {
    expect(nextConfig.images).toEqual({ unoptimized: true, localPatterns: [], remotePatterns: [] });
  });
});
