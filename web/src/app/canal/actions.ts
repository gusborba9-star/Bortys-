"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { readConsentToggle, readLinkId, readLinkToken, readReport } from "@/lib/channel";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import type { LinkAnswer } from "./state";

/** Aceitar o vínculo. O banco confere o código e o e-mail da sessão; qualquer falha responde igual. */
export async function acceptChannelLink(_previous: LinkAnswer, form: FormData): Promise<LinkAnswer> {
  await requireUser();
  const token = readLinkToken(form);
  const refused: LinkAnswer = { stage: "ask", error: "Esse convite não vale: confira o link e o e-mail com que você entrou." };
  if (!token) return refused;
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("accept_customer_link", { p_token: token });
  if (error || typeof data !== "string") {
    if (error) await reportFailure("accept_customer_link", error);
    return refused;
  }
  revalidatePath("/canal");
  return { stage: "accepted", error: "", link: data };
}

const back = (link: string, notice: string): never => {
  revalidatePath(`/canal/${link}`);
  redirect(`/canal/${link}?aviso=${notice}`);
};

export async function sendReport(form: FormData): Promise<void> {
  await requireUser();
  const input = readReport(form);
  const link = readLinkId(form);
  if (!input) return redirect(link ? `/canal/${link}?aviso=invalido` : "/canal");
  const supabase = await createClient();
  const { error } = await supabase.rpc("send_channel_report", { p_link: input.link, p_kind: input.kind, p_body: input.body });
  if (error) await reportFailure("send_channel_report", error);
  back(input.link, error ? (error.code === "53400" ? "limite" : "falha") : "enviado");
}

export async function setConsent(form: FormData): Promise<void> {
  await requireUser();
  const input = readConsentToggle(form);
  if (!input) return redirect("/canal");
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_my_consent", { p_link: input.link, p_purpose: input.purpose, p_granted: input.granted });
  if (error) await reportFailure("set_my_consent", error);
  back(input.link, error ? "falha" : "salvo");
}

export async function leaveChannel(form: FormData): Promise<void> {
  await requireUser();
  const link = readLinkId(form);
  if (!link) return redirect("/canal");
  const supabase = await createClient();
  const { error } = await supabase.rpc("unlink_channel", { p_link: link });
  if (error) await reportFailure("unlink_channel", error);
  revalidatePath("/canal");
  redirect(error ? `/canal/${link}?aviso=falha` : "/canal?aviso=encerrado");
}
