/**
 * Evidência de rede do Link de Aceite: o que o SERVIDOR DO APP declara sobre quem abriu a página.
 *
 * O navegador do cliente nunca fala com o banco (toda chamada sai da Vercel), então o banco só vê o servidor do app. O endereço
 * de quem acessou é conhecido aqui, no app. Por isso o app declara dois cabeçalhos próprios (`x-bortys-client-ip` e
 * `x-bortys-client-ua`), e o banco guarda apenas o resumo (hash) deles, marcado como "declarado pelo app". É indício para
 * correlação e auditoria, nunca prova de identidade nem base de autorização.
 *
 * Confiança no endereço:
 *  - Na Vercel, `x-vercel-forwarded-for` e `x-forwarded-for` são sobrescritos pela borda; o cliente não consegue forjá-los.
 *  - Fora da Vercel (desenvolvimento, teste, outra hospedagem) esses cabeçalhos são do cliente e NÃO são usados.
 *  - Qualquer `x-bortys-*` que chegue de fora é ignorado: só este módulo os escreve, na saída para o banco.
 */

const IP = /^[0-9a-fA-F:.]{3,45}$/;
const UA_MAX = 300;

export type DeclaredEvidence = { "x-bortys-client-ip"?: string; "x-bortys-client-ua"?: string };

/** O primeiro endereço da lista da borda. Formato inválido não vira evidência. */
export function clientIp(get: (name: string) => string | null, onEdge: boolean): string | null {
  if (!onEdge) return null;
  const raw = get("x-vercel-forwarded-for") ?? get("x-forwarded-for");
  const first = raw?.split(",")[0]?.trim() ?? "";
  return IP.test(first) && (first.includes(".") || first.includes(":")) ? first : null;
}

export function declaredEvidence(get: (name: string) => string | null, env: Record<string, string | undefined>): DeclaredEvidence {
  const out: DeclaredEvidence = {};
  const ip = clientIp(get, env.VERCEL === "1");
  if (ip) out["x-bortys-client-ip"] = ip;
  const ua = get("user-agent")?.replace(/[^\x20-\x7e]/g, "").trim().slice(0, UA_MAX);
  if (ua) out["x-bortys-client-ua"] = ua;
  return out;
}
