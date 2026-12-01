"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { LOGIN_REFUSED, loginError, readCredentials } from "@/lib/auth/credentials";
import { safeNextPath } from "@/lib/security/redirect";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import type { LoginState } from "./state";

export async function signIn(_previous: LoginState, form: FormData): Promise<LoginState> {
  const typed = form.get("email");
  const email = typeof typed === "string" ? typed.slice(0, 254) : "";
  const credentials = readCredentials(form);
  if (!credentials) return { error: LOGIN_REFUSED, email };
  // o Next repassa a /login um envio feito em outro endereço; o limite da hospedagem olha o caminho
  if ((await headers()).has("x-action-forwarded")) return { error: LOGIN_REFUSED, email };
  const supabase = await createClient();
  const { error } = await supabase.auth.signInWithPassword(credentials);
  if (error) {
    await reportFailure("sign_in", error, "auth_error");
    return { error: loginError(error.status), email };
  }
  redirect(safeNextPath(form.get("next")));
}
