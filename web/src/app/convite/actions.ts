"use server";

import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { answerError, INVITE_REFUSED, tokenFrom } from "@/lib/invitations";
import { createClient } from "@/lib/supabase/server";
import type { AnswerState } from "./state";

type Preview = { company: string; role_name: string; unit_name: string | null; expires: string }[];

/** Ver o convite ou aceitá-lo. O banco confere o código, o e-mail da sessão e quem convidou. */
export async function answerInvitation(_previous: AnswerState, form: FormData): Promise<AnswerState> {
  await requireUser();
  const token = tokenFrom(form.get("token"));
  if (!token) return { stage: "ask", error: INVITE_REFUSED };
  const supabase = await createClient();
  if (form.get("intent") === "accept") {
    const { error } = await supabase.rpc("accept_invitation_link", { p_token: token });
    return error ? { stage: "ask", error: answerError(error.code) } : { stage: "accepted", error: "" };
  }
  const { data, error } = await supabase.rpc("invitation_preview", { p_token: token });
  if (error) return { stage: "ask", error: answerError(error.code) };
  const rows = data as Preview;
  const first = rows[0];
  if (!first) return { stage: "ask", error: INVITE_REFUSED };
  return {
    stage: "preview",
    error: "",
    token,
    company: first.company,
    expires: first.expires,
    grants: rows.map((row) => ({ role: row.role_name, unit: row.unit_name })),
  };
}

/** Sair e entrar com o e-mail convidado, voltando para cá. */
export async function switchAccount() {
  const supabase = await createClient();
  const { error } = await supabase.auth.signOut({ scope: "local" });
  if (error) console.error("signOut", error.status);
  redirect("/login?next=%2Fconvite");
}
