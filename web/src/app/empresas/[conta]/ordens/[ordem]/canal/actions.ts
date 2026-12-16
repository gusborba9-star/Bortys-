"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import {
  channelNoticeFor, readChannel, readDays, readReason, readRequestKind, readTemplate, readText, readUpdateKind,
} from "@/lib/channel-links";
import { isUuid } from "@/lib/invitations";
import { linkUrl } from "@/lib/links";
import { parseMoney } from "@/lib/operations";
import { publicOrigin } from "@/lib/public-origin";
import { reportFailure } from "@/lib/report";
import { readKey } from "@/lib/closing";
import { createClient } from "@/lib/supabase/server";

export type NewRequestLink = { ok: true; url: string; linkId: string; expiresAt: string; kind: "approval" | "information" } | { ok: false; notice: string } | null;

function back(tenant: string, order: string, notice: string): never {
  const base = `/empresas/${tenant}/ordens/${order}/canal`;
  revalidatePath(base);
  return redirect(`${base}?aviso=${notice}`);
}

type Ids = { tenant: string; unit: string; order: string };
function ids(form: FormData): Ids | null {
  const tenant = form.get("tenant"), unit = form.get("unit"), order = form.get("order");
  return isUuid(tenant) && isUuid(unit) && isUuid(order) ? { tenant, unit, order } : null;
}

export async function publishUpdate(form: FormData): Promise<void> {
  await requireUser();
  const i = ids(form);
  if (!i) return redirect("/");
  const kind = readUpdateKind(form.get("kind"));
  const body = readText(form.get("body"), 3, 1000);
  const statusRaw = form.get("status_to");
  const statusTo = typeof statusRaw === "string" && /^[a-z_]{2,30}$/.test(statusRaw) ? statusRaw : null;
  if (!kind || !body) return back(i.tenant, i.order, "invalido");
  const { error } = await (await createClient()).rpc("publish_order_update", {
    p_tenant: i.tenant, p_unit: i.unit, p_order: i.order, p_kind: kind, p_body: body, p_status_to: statusTo,
  });
  if (error) await reportFailure("publish_order_update", error);
  return back(i.tenant, i.order, error ? channelNoticeFor(error.code) : "publicado");
}

/** Cria o pedido e o link de resposta dele. O código aparece só na resposta, uma vez; o banco guarda o resumo. */
export async function createRequest(_prev: NewRequestLink, form: FormData): Promise<NewRequestLink> {
  await requireUser();
  const i = ids(form);
  const kind = readRequestKind(form.get("kind"));
  const title = readText(form.get("title"), 3, 120);
  const body = readText(form.get("body"), 3, 1500);
  const days = readDays(form.get("days"), 7, 30);
  const amountRaw = typeof form.get("amount") === "string" ? (form.get("amount") as string).trim() : "";
  const amount = amountRaw === "" ? null : parseMoney(amountRaw);
  if (!i || !kind || !title || !body || days === null || (amountRaw !== "" && (amount === null || kind !== "approval"))) return { ok: false, notice: "invalido" };
  const { data, error } = await (await createClient()).rpc("create_order_request", {
    p_tenant: i.tenant, p_unit: i.unit, p_order: i.order, p_kind: kind, p_title: title, p_body: body, p_amount: amount, p_days: days,
  });
  if (error) {
    await reportFailure("create_order_request", error);
    return { ok: false, notice: channelNoticeFor(error.code) };
  }
  const made = data as { link_id?: string; token?: string; expires_at?: string } | null;
  const origin = await publicOrigin();
  if (!made?.token || !made.link_id || !made.expires_at || !origin) return { ok: false, notice: "falha" };
  revalidatePath(`/empresas/${i.tenant}/ordens/${i.order}/canal`);
  return { ok: true, url: linkUrl(origin, made.token), linkId: made.link_id, expiresAt: made.expires_at, kind };
}

export async function cancelRequest(form: FormData): Promise<void> {
  await requireUser();
  const i = ids(form);
  if (!i) return redirect("/");
  const request = form.get("request"), reason = readReason(form.get("reason"));
  if (!isUuid(request) || !reason) return back(i.tenant, i.order, "invalido");
  const { error } = await (await createClient()).rpc("cancel_order_request", { p_tenant: i.tenant, p_unit: i.unit, p_request: request, p_reason: reason });
  if (error) await reportFailure("cancel_order_request", error);
  return back(i.tenant, i.order, error ? channelNoticeFor(error.code) : "pedido_cancelado");
}

export async function shareItem(form: FormData): Promise<void> {
  await requireUser();
  const i = ids(form);
  if (!i) return redirect("/");
  const attachment = form.get("attachment");
  if (!isUuid(attachment)) return back(i.tenant, i.order, "invalido");
  const { error } = await (await createClient()).rpc("share_order_item", { p_tenant: i.tenant, p_unit: i.unit, p_order: i.order, p_attachment: attachment });
  if (error) await reportFailure("share_order_item", error);
  return back(i.tenant, i.order, error ? channelNoticeFor(error.code) : "documento");
}

export async function unshareItem(form: FormData): Promise<void> {
  await requireUser();
  const i = ids(form);
  if (!i) return redirect("/");
  const item = form.get("item"), reason = readReason(form.get("reason"));
  if (!isUuid(item) || !reason) return back(i.tenant, i.order, "invalido");
  const { error } = await (await createClient()).rpc("unshare_order_item", { p_tenant: i.tenant, p_unit: i.unit, p_item: item, p_reason: reason });
  if (error) await reportFailure("unshare_order_item", error);
  return back(i.tenant, i.order, error ? channelNoticeFor(error.code) : "documento_retirado");
}

/**
 * Coloca uma mensagem na fila. NÃO envia: nenhum provedor está ligado. O banco confere opt-out, endereço, limite do dia e, nos
 * modelos com link, se o código bate com o link ativo do cliente.
 */
export async function queueMessage(form: FormData): Promise<void> {
  await requireUser();
  const i = ids(form);
  if (!i) return redirect("/");
  const customer = form.get("customer");
  const channel = readChannel(form.get("channel"));
  const template = readTemplate(form.get("template"));
  const body = readText(form.get("body"), 3, 1000);
  const key = readKey(form.get("key"));
  const subjectRaw = typeof form.get("subject") === "string" ? (form.get("subject") as string).trim() : "";
  const subject = channel === "email" ? readText(subjectRaw, 3, 120) : null;
  const linkRaw = form.get("link");
  const link = isUuid(linkRaw) ? linkRaw : null;
  const token = body ? (/[0-9a-f]{64}/.exec(body)?.[0] ?? null) : null;
  const needsLink = template !== null && template.startsWith("link_");
  if (!isUuid(customer) || !channel || !template || !body || !key || (channel === "email") !== (subject !== null) || (needsLink && (!link || !token))) {
    return back(i.tenant, i.order, "invalido");
  }
  const { data, error } = await (await createClient()).rpc("queue_customer_message", {
    p_tenant: i.tenant, p_unit: i.unit, p_customer: customer, p_channel: channel, p_template: template, p_subject: subject,
    p_body: body, p_link: needsLink ? link : null, p_token: needsLink ? token : null, p_key: key,
  });
  if (error) {
    await reportFailure("queue_customer_message", error);
    return back(i.tenant, i.order, channelNoticeFor(error.code));
  }
  const r = data as { ok?: boolean; state?: string; status?: string; error?: string } | null;
  if (r?.ok === true) return back(i.tenant, i.order, r.state === "duplicate" ? "fila_duplicada" : r.status === "blocked" ? "fila_bloqueada" : "fila");
  return back(i.tenant, i.order, r?.error === "no_address" ? "sem_endereco" : r?.error === "link_closed" ? "link_encerrado" : "invalido");
}

export async function cancelMessage(form: FormData): Promise<void> {
  await requireUser();
  const i = ids(form);
  if (!i) return redirect("/");
  const id = form.get("message"), reason = readReason(form.get("reason"));
  if (!isUuid(id) || !reason) return back(i.tenant, i.order, "invalido");
  const { error } = await (await createClient()).rpc("cancel_outbound_message", { p_tenant: i.tenant, p_unit: i.unit, p_id: id, p_reason: reason });
  if (error) await reportFailure("cancel_outbound_message", error);
  return back(i.tenant, i.order, error ? channelNoticeFor(error.code) : "fila_cancelada");
}

export async function requeueMessage(form: FormData): Promise<void> {
  await requireUser();
  const i = ids(form);
  if (!i) return redirect("/");
  const id = form.get("message"), body = readText(form.get("body"), 3, 1000);
  if (!isUuid(id) || !body) return back(i.tenant, i.order, "invalido");
  const { data, error } = await (await createClient()).rpc("requeue_outbound_message", { p_tenant: i.tenant, p_unit: i.unit, p_id: id, p_body: body });
  if (error) {
    await reportFailure("requeue_outbound_message", error);
    return back(i.tenant, i.order, channelNoticeFor(error.code));
  }
  const r = data as { ok?: boolean; error?: string } | null;
  if (r?.ok === true) return back(i.tenant, i.order, "fila_reenviada");
  return back(i.tenant, i.order, r?.error === "limit" ? "limite_fila" : r?.error === "link_closed" || r?.error === "link_mismatch" ? "link_encerrado" : "estado");
}

