// Nada é publicado sozinho: só ramos "previa/…" geram prévia (docs/onda-2/02-hospedagem.md).
import { readFileSync } from "node:fs";
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";
import nextConfig from "../next.config";
import { config as proxyConfig, proxy } from "../src/proxy";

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

  it.each([
    "/_next/image",
    "/_next/image?url=%2Ffavicon.ico&w=64&q=75",
    "/_next/image/",
    "/_NEXT/Image",
    "/_vercel/image?url=%2Ffavicon.ico&w=64&q=75",
  ])("o serviço de imagens é recusado pelo proxy: %s", async (path) => {
    const url = new URL(path, "https://bortys.test");
    // o proxy precisa ser chamado nesse caminho e responder antes de ler a configuração
    expect(new RegExp(`^${proxyConfig.matcher[0]}$`).test(url.pathname)).toBe(true);
    expect((await proxy(new NextRequest(url))).status).toBe(404);
  });

  it("a otimização de imagens segue desligada na configuração", () => {
    expect(nextConfig.images).toEqual({ unoptimized: true });
  });
});
