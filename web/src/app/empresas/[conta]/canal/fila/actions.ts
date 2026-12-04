"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { readHold, readMute, readTransfer } from "@/lib/channel";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const queue = (tenant: string) => `/empresas/${tenant}/canal/fila`;

function back(tenant: string, notice: string): never {
  revalidatePath(queue(tenant));
  redirect(`${queue(tenant)}?aviso=${notice}`);
}

const noticeFor = (code: string | undefined) => (code === "42501" ? "negado" : code === "22023" || code === "23514" ? "invalido" : "falha");

function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  return redirect(isUuid(tenant) ? `${queue(tenant)}?aviso=invalido` : "/");
}

export async function muteConversation(form: FormData): Promise<void> {
  await requireUser();
  const input = readMute(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_channel_mute", { p_tenant: input.tenant, p_link: input.link, p_muted: input.muted });
  if (error) await reportFailure("set_channel_mute", error);
  back(input.tenant, error ? noticeFor(error.code) : input.muted ? "silenciado" : "reativado");
}

export async function holdConversation(form: FormData): Promise<void> {
  await requireUser();
  const input = readHold(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("hold_channel", { p_tenant: input.tenant, p_link: input.link, p_reason: input.reason, p_days: input.days });
  if (error) await reportFailure("hold_channel", error);
  back(input.tenant, error ? noticeFor(error.code) : input.days === 0 ? "retomado" : "pausado");
}

export async function transferConversation(form: FormData): Promise<void> {
  await requireUser();
  const input = readTransfer(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("transfer_channel", { p_tenant: input.tenant, p_link: input.link, p_to: input.to, p_reason: input.reason });
  if (error) await reportFailure("transfer_channel", error);
  back(input.tenant, error ? noticeFor(error.code) : "transferido");
}
