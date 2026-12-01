import "server-only";

import { readPreferences, type Preferences } from "@/lib/preferences";
import { reportFailure } from "@/lib/report";
import type { createClient } from "@/lib/supabase/server";

type Client = Awaited<ReturnType<typeof createClient>>;

/**
 * A escolha guardada de quem está na sessão do cliente. `null` se nunca escolheu, ou se a leitura
 * falhar: preferência não impede ninguém de entrar.
 */
export async function savedPreferences(supabase: Client): Promise<Preferences | null> {
  const { data, error } = await supabase.rpc("my_preferences");
  if (error) {
    await reportFailure("my_preferences", error);
    return null;
  }
  const row = (data as { locale: string; theme: string }[] | null)?.[0];
  return row ? readPreferences(row.locale, row.theme) : null;
}
