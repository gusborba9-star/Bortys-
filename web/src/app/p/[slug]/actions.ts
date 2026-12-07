"use server";

import { redirect } from "next/navigation";
import { filledTooFast, readContact, type ContactNotice } from "@/lib/contact";
import { readSlug } from "@/lib/profile";
import { reportFailure } from "@/lib/report";
import { createAnonymousClient } from "@/lib/supabase/anon";

const back = (slug: string, notice: ContactNotice): never => redirect(`/p/${slug}?contato=${notice}#contato`);

/**
 * Pedido de contato de quem não tem login. Sem sessão, sem cookie e sem confiar em cabeçalho: os limites estão no banco.
 * A resposta de sucesso é a mesma para o pedido guardado, o repetido e o descartado como robô.
 */
export async function sendContact(form: FormData): Promise<void> {
  const slug = readSlug(form.get("slug"));
  if (!slug) return redirect("/");
  const input = readContact(form);
  if (!input) return back(slug, "invalido");
  if (filledTooFast(input.openedAt, Date.now())) return back(slug, "ok");
  const { data, error } = await (await createAnonymousClient()).rpc("request_public_contact", {
    p_slug: slug, p_kind: input.kind, p_name: input.name, p_phone: input.phone, p_email: input.email,
    p_message: input.message, p_service: input.service, p_consent: input.consent, p_trap: input.trap,
  });
  if (error) {
    if (error.code === "53400") return back(slug, "muitos");
    await reportFailure("request_public_contact", error);
    return back(slug, "falha");
  }
  const result = data as { ok?: boolean; error?: string } | null;
  if (result?.ok === true) return back(slug, "ok");
  return back(slug, result?.error === "unavailable" ? "indisponivel" : "invalido");
}
