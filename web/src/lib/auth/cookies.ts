import type { CookieOptionsWithName } from "@supabase/ssr";

/**
 * Cookies da sessão. O navegador nunca precisa lê-los (não há cliente Supabase no navegador),
 * então são HttpOnly: um script injetado não alcança o token. Em produção levam o prefixo
 * `__Host-`, que impede outro subdomínio de plantar ou sobrescrever a sessão.
 */
export function authCookieOptions(production: boolean): CookieOptionsWithName & { name: string } {
  return {
    name: production ? "__Host-bortys-auth" : "bortys-auth",
    path: "/",
    httpOnly: true,
    secure: production,
    sameSite: "lax",
  };
}
