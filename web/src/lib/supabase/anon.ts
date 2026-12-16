import "server-only";

import { createServerClient } from "@supabase/ssr";
import { declaredEvidence } from "@/lib/client-evidence";
import { readSupabaseEnv } from "@/lib/env";
import { CORRELATION_HEADER } from "@/lib/log";
import { headers } from "next/headers";

/**
 * Cliente SEM sessão, só para a leitura pública. Nunca lê nem grava cookie: quem entrou e abre uma página pública
 * não leva a identidade para lá (a função pública só existe para `anon`), e a visita não deixa rastro de sessão.
 *
 * Com `evidence`, o servidor do app declara ao banco o endereço e o navegador de quem acessou (ver `client-evidence.ts`).
 * Só as páginas que guardam prova (o aceite) pedem isso; as demais não mandam nada.
 */
export async function createAnonymousClient(options: { evidence?: boolean } = {}) {
  const { url, publishableKey } = readSupabaseEnv(process.env);
  const incoming = await headers();
  const requestId = incoming.get(CORRELATION_HEADER);
  const extra = options.evidence ? declaredEvidence((name) => incoming.get(name), process.env) : {};
  return createServerClient(url, publishableKey, {
    global: { headers: { ...(requestId ? { [CORRELATION_HEADER]: requestId } : {}), ...extra } },
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
    cookies: { getAll: () => [], setAll: () => {} },
  });
}
