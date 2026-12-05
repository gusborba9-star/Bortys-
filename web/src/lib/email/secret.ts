import { createHash, timingSafeEqual } from "node:crypto";

/** Compara por hash: tempo constante e sem vazar o tamanho do segredo. */
export function secretMatches(header: string | null, secret: string): boolean {
  const m = /^Bearer (.+)$/.exec(header ?? "");
  const given = createHash("sha256").update(m?.[1] ?? "").digest();
  const want = createHash("sha256").update(secret).digest();
  return timingSafeEqual(given, want) && m !== null;
}
