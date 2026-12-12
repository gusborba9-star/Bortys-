/**
 * Repete uma chamada ao banco quando ele derruba a tentativa por impasse (40P01) ou falha de serialização (40001).
 * Só é seguro para operações que carregam chave de idempotência: repetir nunca duplica. Até 4 tentativas, espera crescente com variação.
 */
export const RETRYABLE = new Set(["40P01", "40001"]);
export const MAX_TRIES = 4;

export function waitMs(attempt: number, random: () => number = Math.random): number {
  return 50 * 2 ** (attempt - 1) + Math.floor(random() * 50);
}

export async function withRetry<T extends { error: { code?: string } | null }>(
  call: () => PromiseLike<T>,
  sleep: (ms: number) => Promise<void> = (ms) => new Promise((r) => setTimeout(r, ms)),
): Promise<T> {
  let out = await call();
  for (let attempt = 1; attempt < MAX_TRIES && out.error?.code && RETRYABLE.has(out.error.code); attempt++) {
    await sleep(waitMs(attempt));
    out = await call();
  }
  return out;
}
