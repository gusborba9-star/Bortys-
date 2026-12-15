import "server-only";

import { createServerClient } from "@supabase/ssr";
import { cookies, headers } from "next/headers";
import { authCookieOptions } from "@/lib/auth/cookies";
import type { SupabaseClient } from "@supabase/supabase-js";
import { previewSimulated, readSupabaseEnv } from "@/lib/env";
import { createPreviewClient } from "@/lib/preview/client";
import { CORRELATION_HEADER } from "@/lib/log";

/** Um cliente por requisição, sempre com a identidade de quem pediu. Nunca com chave secreta. */
export async function createClient() {
  // Preview: API simulada com dados sintéticos; nenhuma variável de banco é lida
  if (previewSimulated(process.env)) return createPreviewClient() as unknown as SupabaseClient;
  const { url, publishableKey } = readSupabaseEnv(process.env);
  const store = await cookies();
  const requestId = (await headers()).get(CORRELATION_HEADER);
  return createServerClient(url, publishableKey, {
    // o banco grava este identificador no evento e na auditoria do que o pedido fizer
    global: { headers: requestId ? { [CORRELATION_HEADER]: requestId } : {} },
    cookieOptions: authCookieOptions(process.env.NODE_ENV === "production"),
    cookies: {
      getAll: () => store.getAll(),
      setAll(toSet) {
        try {
          for (const { name, value, options } of toSet) store.set(name, value, options);
        } catch {
          // Componente de servidor não grava cookie; o proxy já renovou a sessão antes dele.
        }
      },
    },
  });
}
