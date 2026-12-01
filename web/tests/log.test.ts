import { describe, expect, it } from "vitest";
import { logLine } from "../src/lib/log";

const NOW = new Date("2026-12-01T12:00:00Z");
const parse = (line: string) => JSON.parse(line) as Record<string, string>;

describe("registro do servidor", () => {
  it("grava uma linha em JSON com o que ajuda a achar o problema", () => {
    const line = logLine(
      "database_error",
      { operation: "save_role", code: "42501", requestId: "6f1c2d9e-0000-4000-8000-00000000abcd" },
      NOW,
    );
    expect(parse(line)).toEqual({
      time: "2026-12-01T12:00:00.000Z",
      level: "error",
      event: "database_error",
      operation: "save_role",
      code: "42501",
      requestId: "6f1c2d9e-0000-4000-8000-00000000abcd",
    });
    expect(parse(logLine("auth_error", { code: 429 }, NOW)).code).toBe("429");
    expect(parse(logLine("request_error", { route: "/empresas/[conta]/acessos", method: "GET", kind: "render" }, NOW)))
      .toMatchObject({ route: "/empresas/[conta]/acessos", method: "GET", kind: "render" });
  });

  it("descarta o que não tem a forma esperada, e o campo que não existe", () => {
    const line = logLine(
      "request_error",
      {
        operation: "ler maria@exemplo.invalid",
        code: "Key (email)=(maria@exemplo.invalid)",
        route: "/plataforma?busca=maria",
        method: 'GET"\n{"level":"info"',
        kind: { toString: () => "render" },
        digest: "x".repeat(65),
        requestId: "curto",
        message: "maria@exemplo.invalid",
        email: "maria@exemplo.invalid",
      } as never,
      NOW,
    );
    expect(Object.keys(parse(line))).toEqual(["time", "level", "event"]);
    expect(line).not.toContain("maria");
    expect(line.split("\n")).toHaveLength(1);
  });
});
