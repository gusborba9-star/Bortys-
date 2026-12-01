import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { authCookieOptions } from "@/lib/auth/cookies";
import { readSupabaseEnv } from "@/lib/env";
import { contentSecurityPolicy } from "@/lib/security/headers";

/** Caminhos abertos a quem não entrou. Tudo o mais é fechado por padrão. */
const PUBLIC_PATHS = new Set(["/login"]);

/**
 * Serviço de imagens: o app não usa. A hospedagem o mantém ligado mesmo com `unoptimized`
 * em `next.config.ts`, então a recusa é feita aqui, antes de qualquer outro trabalho.
 */
const IMAGE_SERVICE = /^\/+_(next|vercel)\/+image(\/|$)/i;

export async function proxy(request: NextRequest) {
  if (IMAGE_SERVICE.test(request.nextUrl.pathname)) return new NextResponse(null, { status: 404 });

  const nonce = Buffer.from(crypto.getRandomValues(new Uint8Array(16))).toString("base64");
  const https =
    request.headers.get("x-forwarded-proto") === "https" || request.nextUrl.protocol === "https:";
  const csp = contentSecurityPolicy(nonce, { dev: process.env.NODE_ENV === "development", https });

  const forwarded = () => {
    const headers = new Headers(request.headers);
    headers.set("x-nonce", nonce);
    headers.set("content-security-policy", csp);
    return NextResponse.next({ request: { headers } });
  };

  let response = forwarded();
  const cacheHeaders: Record<string, string> = {};
  const { url, publishableKey } = readSupabaseEnv(process.env);
  const supabase = createServerClient(url, publishableKey, {
    cookieOptions: authCookieOptions(process.env.NODE_ENV === "production"),
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(toSet, headers) {
        // o servidor desta requisição precisa enxergar o token renovado, e o navegador recebê-lo
        for (const { name, value } of toSet) request.cookies.set(name, value);
        response = forwarded();
        for (const { name, value, options } of toSet) response.cookies.set(name, value, options);
        Object.assign(cacheHeaders, headers);
      },
    },
  });

  // renova a sessão vencida e confere a assinatura do token; nada pode rodar entre os dois
  const { data } = await supabase.auth.getClaims();
  const claims = data?.claims;
  const signedIn = Boolean(claims?.sub) && claims?.is_anonymous !== true;

  const { pathname, search } = request.nextUrl;
  if (!signedIn && !PUBLIC_PATHS.has(pathname)) {
    const login = request.nextUrl.clone();
    login.pathname = "/login";
    login.search = "";
    if (pathname + search !== "/") login.searchParams.set("next", pathname + search);
    // 303: um POST sem sessão não é repetido no endereço de login
    const redirect = NextResponse.redirect(login, 303);
    for (const cookie of response.cookies.getAll()) redirect.cookies.set(cookie);
    response = redirect;
  }

  for (const [key, value] of Object.entries(cacheHeaders)) response.headers.set(key, value);
  response.headers.set("Content-Security-Policy", csp);
  // nenhuma página com sessão pode ficar guardada em cache de navegador ou de CDN
  response.headers.set("Cache-Control", "private, no-store");
  return response;
}

export const config = {
  // só os arquivos gerados na compilação ficam de fora; eles não têm dado de ninguém
  matcher: ["/((?!_next/static|favicon\\.ico$).*)"],
};
