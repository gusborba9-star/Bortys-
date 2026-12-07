"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { previewLink } from "@/lib/data/channel";
import { readConsentToggle, readCheckinAnswer, readGuidanceConfirm, readLinkId, readLinkToken, readReport } from "@/lib/channel";
import { readVisitAnswer, readVisitConfirm } from "@/lib/field";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import type { LinkAnswer } from "./state";

/** Primeiro passo: mostrar a quem o convite se refere. Nada é gravado; falha responde igual a qualquer outra. */
export async function previewChannelLink(_previous: LinkAnswer, form: FormData): Promise<LinkAnswer> {
  await requireUser();
  const token = readLinkToken(form);
  const refused: LinkAnswer = { stage: "ask", error: "Esse convite não vale: confira o link e o e-mail com que você entrou." };
  if (!token) return refused;
  const preview = await previewLink(token);
  if (!preview) return refused;
  return { stage: "confirm", error: "", token, company: preview.company, label: preview.customer_label, professional: preview.professional };
}

/** Segundo passo: aceitar o vínculo. O banco confere o código e o e-mail da sessão; qualquer falha responde igual. */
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
  back(input.link, error ? (error.code === "53400" ? "limite" : error.code === "42501" ? "privacidade" : "falha") : "enviado");
}

export async function confirmGuidance(form: FormData): Promise<void> {
  await requireUser();
  const input = readGuidanceConfirm(form);
  const link = readLinkId(form);
  if (!input) return redirect(link ? `/canal/${link}?aviso=invalido` : "/canal");
  const supabase = await createClient();
  const { error } = await supabase.rpc("confirm_channel_guidance", { p_link: input.link, p_reply: input.reply });
  if (error && error.code !== "22023") await reportFailure("confirm_channel_guidance", error);
  back(input.link, error ? (error.code === "22023" ? "invalido" : "falha") : "confirmado");
}

export async function answerCheckin(form: FormData): Promise<void> {
  await requireUser();
  const input = readCheckinAnswer(form);
  const link = readLinkId(form);
  if (!input) return redirect(link ? `/canal/${link}?aviso=invalido` : "/canal");
  const supabase = await createClient();
  const { error } = await supabase.rpc("answer_channel_checkin", { p_link: input.link, p_checkin: input.checkin, p_answer: input.answer, p_note: input.note });
  if (error && error.code !== "22023") await reportFailure("answer_channel_checkin", error);
  back(input.link, error ? (error.code === "22023" ? "invalido" : error.code === "53400" ? "limite" : error.code === "42501" ? "privacidade" : "falha") : "respondido");
}

export async function answerVisit(form: FormData): Promise<void> {
  await requireUser();
  const input = readVisitAnswer(form);
  const link = readLinkId(form);
  if (!input) return redirect(link ? `/canal/${link}?aviso=invalido` : "/canal");
  const supabase = await createClient();
  const { error } = await supabase.rpc("answer_field_visit", { p_link: input.link, p_visit: input.visit, p_answer: input.answer });
  if (error && error.code !== "22023") await reportFailure("answer_field_visit", error);
  back(input.link, error ? (error.code === "22023" ? "invalido" : "falha") : "visita_respondida");
}

export async function confirmVisitGuidance(form: FormData): Promise<void> {
  await requireUser();
  const input = readVisitConfirm(form);
  const link = readLinkId(form);
  if (!input) return redirect(link ? `/canal/${link}?aviso=invalido` : "/canal");
  const supabase = await createClient();
  const { error } = await supabase.rpc("confirm_field_visit_guidance", { p_link: input.link, p_visit: input.visit });
  if (error && error.code !== "22023") await reportFailure("confirm_field_visit_guidance", error);
  back(input.link, error ? (error.code === "22023" ? "invalido" : "falha") : "confirmado");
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

/** O cliente abriu a conversa: as respostas passam a constar como lidas. Chamado pela tela, sem redirecionar. */
export async function markChannelRead(link: string): Promise<void> {
  await requireUser();
  if (!isUuid(link)) return;
  const supabase = await createClient();
  const { error } = await supabase.rpc("mark_channel_read", { p_link: link });
  if (error && error.code !== "22023") await reportFailure("mark_channel_read", error);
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

/** Um só caminho para os dois passos: o campo `step` diz qual; sem ele, é o primeiro. */
export async function stepChannelLink(previous: LinkAnswer, form: FormData): Promise<LinkAnswer> {
  return form.get("step") === "accept" ? acceptChannelLink(previous, form) : previewChannelLink(previous, form);
}
