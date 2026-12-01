"use server";

import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { readPreferences } from "@/lib/preferences";
import { rememberPreferences } from "@/lib/preferences.server";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

/** Cada pessoa muda só o próprio idioma e tema: o banco não recebe de quem é a escolha. */
export async function savePreferences(form: FormData): Promise<void> {
  await requireUser();
  const chosen = readPreferences(form.get("locale"), form.get("theme"));
  if (!chosen) redirect("/preferencias?aviso=invalido");
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_my_preferences", { p_locale: chosen.locale, p_theme: chosen.theme });
  if (error) {
    await reportFailure("set_my_preferences", error);
    redirect("/preferencias?aviso=falha");
  }
  await rememberPreferences(chosen);
  redirect("/preferencias?aviso=salvo");
}
