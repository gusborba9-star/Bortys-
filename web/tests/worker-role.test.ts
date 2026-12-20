import { describe, expect, it } from "vitest";
import { asWorker, WORKER_ROLE } from "../src/lib/worker-role";

function fake(failOn?: string) {
  const log: string[] = [];
  return {
    log,
    client: {
      async query(sql: string) {
        log.push(sql);
        if (failOn && sql.startsWith(failOn)) throw new Error("boom");
        return { rows: [{ ok: true }] };
      },
    },
  };
}

describe("identidade do trabalhador", () => {
  it("cada consulta roda numa transação própria como bortys_worker, antes da consulta e com commit", async () => {
    const f = fake();
    const r = await asWorker(f.client).query("select public.worker_claim_emails($1::int, 120)", [3]);
    expect(r.rows).toEqual([{ ok: true }]);
    expect(f.log).toEqual(["begin", `set local role ${WORKER_ROLE}`, "select public.worker_claim_emails($1::int, 120)", "commit"]);
  });
  it("usa set local (nunca set role de sessão), para não vazar a identidade por um pooler", async () => {
    const f = fake();
    await asWorker(f.client).query("select 1");
    expect(f.log.some((s) => /^set role/i.test(s))).toBe(false);
    expect(f.log).toContain("set local role bortys_worker");
  });
  it("falha fechada: se o papel não puder ser assumido, a consulta não executa e a transação é desfeita", async () => {
    const f = fake("set local role");
    await expect(asWorker(f.client).query("select public.worker_payments_scan(1)")).rejects.toThrow("boom");
    expect(f.log).toEqual(["begin", `set local role ${WORKER_ROLE}`, "rollback"]);
    expect(f.log).not.toContain("select public.worker_payments_scan(1)");
  });
  it("erro na consulta desfaz a transação e propaga o erro", async () => {
    const f = fake("select public.x");
    await expect(asWorker(f.client).query("select public.x()")).rejects.toThrow("boom");
    expect(f.log.at(-1)).toBe("rollback");
    expect(f.log).not.toContain("commit");
  });
});
