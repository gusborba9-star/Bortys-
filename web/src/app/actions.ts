"use server";

import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";

/**
 * Encerra a sessão deste aparelho. Com `local`, a biblioteca tira o cookie antes de falar com o
 * servidor de autenticação: sair não depende da rede.
 */
export async function signOut() {
  const supabase = await createClient();
  const { error } = await supabase.auth.signOut({ scope: "local" });
  if (error) console.error("signOut", error.status);
  redirect("/login");
}
