"use server";

import { redirect } from "next/navigation";
import { linkErrorCode, readKey, readLinkToken } from "@/lib/links";
import { readChange } from "@/lib/closing";
import { reportFailure } from "@/lib/report";
import { createAnonymousClient } from "@/lib/supabase/anon";

const back = (token: string, notice?: string): never => redirect(notice ? `/link/${token}?aviso=${notice}` : `/link/${token}`);

type Reply = { ok?: boolean; error?: string } | null;

/**
 * O cliente pede para pagar. O valor não vem daqui: o banco usa o saldo da cobrança (ou o valor parcial que a empresa fixou neste
 * link). Voltar do provedor não prova nada; a cobrança só é baixada por evento assinado do provedor.
 */
export async function requestLinkPayment(form: FormData): Promise<void> {
  const token = readLinkToken(form.get("token"));
  if (!token) return redirect("/");
  const key = readKey(form.get("key"));
  if (!key) return back(token, "invalido");
  const { data, error } = await (await createAnonymousClient()).rpc("link_pay", { p_token: token, p_key: key });
  if (error) {
    if (error.code === "53400") return back(token, "muitos");
    await reportFailure("link_pay", error);
    return back(token, "falha");
  }
  const result = data as Reply;
  if (result?.ok === true) return back(token, "pagar");
  if (result?.error === "unavailable") return back(token);
  return back(token, linkErrorCode(result?.error));
}

/** Recado do cliente pelo acompanhamento: texto curto para a empresa; não altera a ordem. */
export async function sendLinkMessage(form: FormData): Promise<void> {
  const token = readLinkToken(form.get("token"));
  if (!token) return redirect("/");
  const message = readChange(form.get("message"));
  const key = readKey(form.get("key"));
  if (!message || !key) return back(token, "invalido");
  const { data, error } = await (await createAnonymousClient()).rpc("link_message", { p_token: token, p_message: message, p_key: key });
  if (error) {
    if (error.code === "53400") return back(token, "muitos");
    await reportFailure("link_message", error);
    return back(token, "falha");
  }
  const result = data as Reply;
  if (result?.ok === true) return back(token, "recado");
  if (result?.error === "unavailable") return back(token);
  return back(token, linkErrorCode(result?.error));
}
