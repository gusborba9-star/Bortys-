import "server-only";

import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { authCookieOptions } from "@/lib/auth/cookies";
import { readSupabaseEnv } from "@/lib/env";

/** Um cliente por requisição, sempre com a identidade de quem pediu. Nunca com chave secreta. */
export async function createClient() {
  const { url, publishableKey } = readSupabaseEnv(process.env);
  const store = await cookies();
  return createServerClient(url, publishableKey, {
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
