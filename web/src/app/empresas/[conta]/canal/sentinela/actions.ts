"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { readCheckinSend, readSentinelResolve } from "@/lib/channel";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const page = (tenant: string) => `/empresas/${tenant}/canal/sentinela`;

function back(tenant: string, notice: string): never {
  revalidatePath(page(tenant));
  redirect(`${page(tenant)}?aviso=${notice}`);
}

const noticeFor = (code: string | undefined) =>
  code === "42501" ? "negado" : code === "0A000" ? "recurso" : code === "53400" ? "limite" : code === "22023" || code === "23514" ? "invalido" : "falha";

function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  return redirect(isUuid(tenant) ? `${page(tenant)}?aviso=invalido` : "/");
}

export async function resolveSignal(form: FormData): Promise<void> {
  await requireUser();
  const input = readSentinelResolve(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("resolve_sentinel", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_rule: input.rule,
    p_outcome: input.outcome,
  });
  if (error) await reportFailure("resolve_sentinel", error);
  back(input.tenant, error ? noticeFor(error.code) : input.outcome === "task" ? "tarefa" : "decidido");
}

export async function askCheckin(form: FormData): Promise<void> {
  await requireUser();
  const input = readCheckinSend(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("send_channel_checkin", {
    p_tenant: input.tenant,
    p_link: input.link,
    p_purpose: input.purpose,
    p_note: input.note,
    p_task: input.task,
  });
  if (error) await reportFailure("send_channel_checkin", error);
  back(input.tenant, error ? (error.code === "22023" ? "jaaberto" : noticeFor(error.code)) : "checkin");
}
