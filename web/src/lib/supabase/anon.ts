import "server-only";

import { createServerClient } from "@supabase/ssr";
import type { SupabaseClient } from "@supabase/supabase-js";
import { previewSimulated, readSupabaseEnv } from "@/lib/env";
import { createPreviewClient } from "@/lib/preview/client";
import { CORRELATION_HEADER } from "@/lib/log";
import { headers } from "next/headers";

/**
 * Cliente SEM sessão, só para a leitura pública. Nunca lê nem grava cookie: quem entrou e abre uma página pública
 * não leva a identidade para lá (a função pública só existe para `anon`), e a visita não deixa rastro de sessão.
 */
export async function createAnonymousClient() {
  if (previewSimulated(process.env)) return createPreviewClient() as unknown as SupabaseClient;
  const { url, publishableKey } = readSupabaseEnv(process.env);
  const requestId = (await headers()).get(CORRELATION_HEADER);
  return createServerClient(url, publishableKey, {
    global: { headers: requestId ? { [CORRELATION_HEADER]: requestId } : {} },
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
    cookies: { getAll: () => [], setAll: () => {} },
  });
}
