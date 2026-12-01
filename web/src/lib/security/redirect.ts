const BASE = "https://bortys.invalid";

/**
 * Destino depois do login: só um caminho deste mesmo site. Qualquer outra coisa vira "/".
 * Recusa endereço absoluto, "//host", barra invertida e caracteres de controle, que navegadores
 * reinterpretam como outro site.
 */
export function safeNextPath(value: unknown): string {
  if (typeof value !== "string" || value.length === 0 || value.length > 512) return "/";
  if (!value.startsWith("/") || value.startsWith("//")) return "/";
  if (/[\\\u0000-\u001f\u007f]/.test(value)) return "/";
  const url = new URL(value, BASE);
  if (url.origin !== BASE || url.pathname.startsWith("//")) return "/";
  // voltar ao próprio login criaria um laço
  if (url.pathname === "/login") return "/";
  return url.pathname + url.search;
}
