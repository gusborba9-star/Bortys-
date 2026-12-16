"use server";

import { redirect } from "next/navigation";
import { answerErrorCode, bookingErrorCode, linkErrorCode, readKey, readLinkToken } from "@/lib/links";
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

/** Aprovar, recusar ou responder ao pedido da empresa. O banco aceita uma resposta só; repetir o envio não duplica. */
export async function answerRequest(form: FormData): Promise<void> {
  const token = readLinkToken(form.get("token"));
  if (!token) return redirect("/");
  const key = readKey(form.get("key"));
  const decision = form.get("decision");
  const raw = typeof form.get("text") === "string" ? (form.get("text") as string).trim() : "";
  const text = raw === "" ? null : readChange(raw);
  if (!key || (decision !== "approve" && decision !== "decline" && decision !== "reply") || (raw !== "" && !text)) return back(token, "invalido");
  const { data, error } = await (await createAnonymousClient()).rpc("link_answer", { p_token: token, p_decision: decision, p_text: text, p_key: key });
  if (error) {
    if (error.code === "53400") return back(token, "muitos");
    await reportFailure("link_answer", error);
    return back(token, "falha");
  }
  const result = data as Reply;
  if (result?.ok === true) return back(token, "respondido");
  if (result?.error === "unavailable") return back(token);
  return back(token, answerErrorCode(result?.error));
}

const INSTANT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/;

/** Remarcar para um dos horários oferecidos. Quem decide se o horário é válido e livre é o banco, no momento do pedido. */
export async function changeBooking(form: FormData): Promise<void> {
  const token = readLinkToken(form.get("token"));
  if (!token) return redirect("/");
  const key = readKey(form.get("key"));
  const when = form.get("slot");
  if (!key || typeof when !== "string" || !INSTANT.test(when) || Number.isNaN(Date.parse(when))) return back(token, "invalido");
  const { data, error } = await (await createAnonymousClient()).rpc("link_booking_change", { p_token: token, p_new_start: when, p_key: key });
  if (error) {
    if (error.code === "53400") return back(token, "muitos");
    await reportFailure("link_booking_change", error);
    return back(token, "falha");
  }
  const result = data as Reply;
  if (result?.ok === true) return back(token, "remarcado");
  if (result?.error === "unavailable") return back(token);
  return back(token, bookingErrorCode(result?.error));
}

export async function cancelBooking(form: FormData): Promise<void> {
  const token = readLinkToken(form.get("token"));
  if (!token) return redirect("/");
  const key = readKey(form.get("key"));
  const raw = typeof form.get("reason") === "string" ? (form.get("reason") as string).trim() : "";
  const reason = raw === "" ? null : readChange(raw);
  if (!key || (raw !== "" && (!reason || reason.length > 300))) return back(token, "invalido");
  const { data, error } = await (await createAnonymousClient()).rpc("link_booking_cancel", { p_token: token, p_key: key, p_reason: reason });
  if (error) {
    if (error.code === "53400") return back(token, "muitos");
    await reportFailure("link_booking_cancel", error);
    return back(token, "falha");
  }
  const result = data as Reply;
  if (result?.ok === true) return back(token, "cancelado");
  if (result?.error === "unavailable") return back(token);
  return back(token, bookingErrorCode(result?.error));
}
