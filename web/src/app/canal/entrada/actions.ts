"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { entryCodeFrom, readEntryRequest, readRequestId } from "@/lib/channel";
import { previewEntry } from "@/lib/data/channel";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import type { EntryAnswer } from "./state";

const REFUSED: EntryAnswer = { stage: "ask", error: "Esse QR não vale mais. Peça outro à recepção." };

/** Primeiro passo: mostrar a que empresa o QR leva. Nada é gravado. */
export async function previewEntryCode(_previous: EntryAnswer, form: FormData): Promise<EntryAnswer> {
  await requireUser();
  const code = entryCodeFrom(form.get("code"));
  if (!code) return REFUSED;
  const preview = await previewEntry(code);
  if (!preview) return REFUSED;
  return { stage: "form", error: "", code, company: preview.company, label: preview.entry_label, professional: preview.professional };
}

/** Segundo passo: pedir o vínculo. A equipe decide; qualquer falha de código responde igual. */
export async function sendEntryRequest(previous: EntryAnswer, form: FormData): Promise<EntryAnswer> {
  await requireUser();
  const input = readEntryRequest(form);
  if (!input) {
    return previous.stage === "form" ? { ...previous, error: "Confira o nome e o telefone." } : REFUSED;
  }
  const supabase = await createClient();
  const { error } = await supabase.rpc("request_channel_link", { p_code: input.code, p_name: input.name, p_phone: input.phone });
  if (error) {
    await reportFailure("request_channel_link", error);
    if (error.code === "53400") return previous.stage === "form" ? { ...previous, error: "Há pedidos demais em aberto. Tente mais tarde." } : REFUSED;
    return error.code === "22023" ? REFUSED : previous.stage === "form" ? { ...previous, error: "Não foi possível enviar. Tente de novo." } : REFUSED;
  }
  revalidatePath("/canal");
  return { stage: "sent", error: "" };
}

export async function stepEntry(previous: EntryAnswer, form: FormData): Promise<EntryAnswer> {
  return form.get("step") === "send" ? sendEntryRequest(previous, form) : previewEntryCode(previous, form);
}

export async function cancelRequest(form: FormData): Promise<void> {
  await requireUser();
  const request = readRequestId(form);
  if (!request) return redirect("/canal");
  const supabase = await createClient();
  const { error } = await supabase.rpc("cancel_channel_request", { p_request: request });
  if (error) await reportFailure("cancel_channel_request", error);
  revalidatePath("/canal");
  redirect("/canal");
}
