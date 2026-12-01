"use server";

import { redirect } from "next/navigation";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

/**
 * Encerra a sessão deste aparelho. Com `local`, a biblioteca tira o cookie antes de falar com o
 * servidor de autenticação: sair não depende da rede.
 */
export async function signOut() {
  const supabase = await createClient();
  const { error } = await supabase.auth.signOut({ scope: "local" });
  if (error) await reportFailure("sign_out", error, "auth_error");
  redirect("/login");
}
