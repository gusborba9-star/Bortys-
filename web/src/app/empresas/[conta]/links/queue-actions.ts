"use server";

import { requireUser } from "@/lib/auth/session";
import { readKey } from "@/lib/closing";
import { channelNoticeFor, INVITE_TEMPLATE, readChannel, readInviteKind, readText, tokenInText } from "@/lib/channel-links";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type QueueState = { ok: boolean; notice: string } | null;

/**
 * Coloca na fila a mensagem que leva um link recém-gerado. NÃO envia: nenhum provedor está ligado. O banco confere opt-out, endereço,
 * limite do dia, repetição (pela chave) e se o código do texto é o do link ativo daquele cliente.
 */
export async function queueInviteMessage(_prev: QueueState, form: FormData): Promise<QueueState> {
  await requireUser();
  const tenant = form.get("tenant"), unit = form.get("unit"), customer = form.get("customer"), link = form.get("link");
  const kind = readInviteKind(form.get("kind"));
  const channel = readChannel(form.get("channel"));
  const body = readText(form.get("body"), 3, 1000);
  const key = readKey(form.get("key"));
  const subject = channel === "email" ? readText(form.get("subject"), 3, 120) : null;
  const token = body ? tokenInText(body) : null;
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(customer) || !isUuid(link) || !kind || !channel || !body || !key || !token || (channel === "email") !== (subject !== null)) {
    return { ok: false, notice: "invalido" };
  }
  const { data, error } = await (await createClient()).rpc("queue_customer_message", {
    p_tenant: tenant, p_unit: unit, p_customer: customer, p_channel: channel, p_template: INVITE_TEMPLATE[kind], p_subject: subject,
    p_body: body, p_link: link, p_token: token, p_key: key,
  });
  if (error) {
    await reportFailure("queue_customer_message", error);
    return { ok: false, notice: channelNoticeFor(error.code) };
  }
  const r = data as { ok?: boolean; state?: string; status?: string; error?: string } | null;
  if (r?.ok === true) return { ok: r.status !== "blocked", notice: r.state === "duplicate" ? "fila_duplicada" : r.status === "blocked" ? "fila_bloqueada" : "fila" };
  return { ok: false, notice: r?.error === "no_address" ? "sem_endereco" : r?.error === "link_closed" ? "link_encerrado" : "invalido" };
}
