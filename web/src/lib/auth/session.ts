import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";
import { createClient } from "@/lib/supabase/server";

export type CurrentUser = { id: string; email: string };

/**
 * Quem está logado, confirmado pelo servidor de autenticação (`getUser`), e não só pela assinatura
 * do token: assim uma sessão encerrada deixa de valer na hora. Sessão anônima não é ninguém.
 */
export const currentUser = cache(async (): Promise<CurrentUser | null> => {
  const supabase = await createClient();
  const { data, error } = await supabase.auth.getUser();
  const user = data.user;
  if (error || !user || user.is_anonymous) return null;
  return { id: user.id, email: user.email ?? "" };
});

/** Toda página e ação protegida chama isto: o proxy é a primeira barreira, nunca a única. */
export async function requireUser(): Promise<CurrentUser> {
  return (await currentUser()) ?? redirect("/login");
}
