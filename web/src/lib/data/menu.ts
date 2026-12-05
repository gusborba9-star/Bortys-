import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

/** O que a pessoa pode abrir na empresa, como o banco decide (módulo ligado + permissão de leitura). */
export async function myMenu(tenant: string): Promise<Set<string>> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("my_menu", { p_tenant: tenant });
  if (error?.code === "42501") return new Set();
  if (error) throw await readFailed("my_menu", error, "Não foi possível ler o menu.");
  return new Set(data as string[]);
}
