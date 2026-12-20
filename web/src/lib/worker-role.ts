/**
 * Identidade do trabalhador: toda consulta dele roda como `bortys_worker` (o único papel com permissão nas funções `worker_*`),
 * nunca como o usuário da conexão.
 *
 * Por que `set local` dentro de uma transação por consulta, e não `set role` uma vez na conexão: a cadeia de conexão de produção
 * pode passar por um pooler em modo transação, onde o estado da sessão não acompanha a consulta seguinte. `set local role` vale só
 * para a transação que o contém, então a identidade nunca vaza para outra consulta nem para outro cliente do pooler.
 *
 * Falha fechada: se o papel não existir ou o usuário da conexão não puder assumi-lo, o `set local role` falha e nada executa;
 * o trabalhador nunca cai silenciosamente para o papel da conexão.
 */
export const WORKER_ROLE = "bortys_worker";

export type WorkerRows<T> = { rows: T[] };
export type WorkerClient = {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  query<T = any>(sql: string, params?: unknown[]): Promise<WorkerRows<T>>;
};
type RawClient = { query(sql: string, params?: unknown[]): Promise<{ rows: unknown[] }> };

export function asWorker(client: RawClient): WorkerClient {
  return {
    async query<T>(sql: string, params?: unknown[]): Promise<WorkerRows<T>> {
      await client.query("begin");
      try {
        await client.query(`set local role ${WORKER_ROLE}`);
        const result = await client.query(sql, params);
        await client.query("commit");
        return { rows: result.rows as T[] };
      } catch (error) {
        await client.query("rollback").catch(() => undefined);
        throw error;
      }
    },
  };
}
