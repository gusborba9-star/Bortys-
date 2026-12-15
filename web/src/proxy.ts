import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { authCookieOptions } from "@/lib/auth/cookies";
import { backendDisabled, previewSimulated, readSupabaseEnv } from "@/lib/env";
import { CORRELATION_HEADER } from "@/lib/log";
import { isProfilePath } from "@/lib/profile";
import { contentSecurityPolicy } from "@/lib/security/headers";

/** Caminhos abertos a quem não entrou. Tudo o mais é fechado por padrão. */
const PUBLIC_PATHS = new Set(["/login"]);
/** Abertos a quem não entrou só para leitura: nenhum envio sem sessão passa daqui. */
const PUBLIC_READ_PATHS = new Set(["/convite", "/canal", "/canal/entrada"]);
/** Rota do trabalhador de envio: o cron da hospedagem não tem sessão; a própria rota exige o segredo (Bearer). */
const WORKER_PATHS = new Set(["/api/worker/email", "/api/worker/payments"]);
/** Aviso do provedor de cobrança/nota: sem sessão; a rota confere a assinatura do corpo e responde igual a quem não é válido. */
const WEBHOOK_PREFIX = "/api/webhooks/payments/";
const READ_METHODS = new Set(["GET", "HEAD"]);

export async function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.getRandomValues(new Uint8Array(16))).toString("base64");
  const https =
    request.headers.get("x-forwarded-proto") === "https" || request.nextUrl.protocol === "https:";
  const csp = contentSecurityPolicy(nonce, { dev: process.env.NODE_ENV === "development", https });
  // sorteado aqui, por cima do que o navegador tenha mandado
  const requestId = crypto.randomUUID();

  const forwarded = (rewriteTo?: URL) => {
    const headers = new Headers(request.headers);
    headers.set("x-nonce", nonce);
    headers.set("content-security-policy", csp);
    headers.set(CORRELATION_HEADER, requestId);
    return rewriteTo ? NextResponse.rewrite(rewriteTo, { request: { headers } }) : NextResponse.next({ request: { headers } });
  };

  // Prévia simulada: sem sessão real e sem consulta. Páginas e ações de tela seguem; entradas de máquina (/api) são recusadas.
  if (previewSimulated(process.env)) {
    const sim = request.nextUrl.pathname.startsWith("/api/")
      ? new NextResponse("previa_sem_banco", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8", "Retry-After": "0" } })
      : forwarded();
    // envio de formulário: a tela seguinte avisa que a operação foi só simulada (vale por poucos segundos)
    if (!READ_METHODS.has(request.method) && !request.nextUrl.pathname.startsWith("/api/")) {
      sim.cookies.set("bortys-demo-op", "1", { maxAge: 20, path: "/", httpOnly: false, sameSite: "lax", secure: https });
    }
    sim.headers.set("Content-Security-Policy", csp);
    sim.headers.set("Cache-Control", "private, no-store");
    sim.headers.set("X-Robots-Tag", "noindex, nofollow");
    return sim;
  }

  // Prévia sem banco (BORTYS_BACKEND=off): nenhuma sessão, nenhuma consulta. Leitura mostra a página explicativa; o resto é recusado.
  if (backendDisabled(process.env)) {
    const off = READ_METHODS.has(request.method)
      ? forwarded(new URL("/previa-sem-banco", request.url))
      : new NextResponse("previa_sem_banco", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8", "Retry-After": "0" } });
    off.headers.set("Content-Security-Policy", csp);
    off.headers.set("Cache-Control", "private, no-store");
    off.headers.set("X-Robots-Tag", "noindex, nofollow");
    return off;
  }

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
  const open =
    PUBLIC_PATHS.has(pathname) ||
    WORKER_PATHS.has(pathname) ||
    (pathname.startsWith(WEBHOOK_PREFIX) && request.method === "POST") ||
    (PUBLIC_READ_PATHS.has(pathname) && READ_METHODS.has(request.method)) ||
    // a página pública é de leitura, e o único envio sem sessão é o pedido de contato dela (protegido no banco)
    (isProfilePath(pathname) && (READ_METHODS.has(request.method) || request.method === "POST"));
  if (!signedIn && !open) {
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
  matcher: ["/((?!_next/static|_next/image|favicon\\.ico$).*)"],
};
