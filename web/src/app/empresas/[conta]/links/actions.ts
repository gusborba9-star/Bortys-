"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { closingNoticeFor, readShareHow } from "@/lib/closing";
import { readEmailEnv } from "@/lib/env";
import { isUuid } from "@/lib/invitations";
import { linkUrl, readLinkKind, safeOrigin } from "@/lib/links";
import { parseMoney } from "@/lib/operations";
import { reportFailure } from "@/lib/report";
import { backTo } from "@/lib/sales-actions";
import { createClient } from "@/lib/supabase/server";

export type NewDocLink = { ok: true; url: string; linkId: string; expiresAt: string; kind: string; company: string } | { ok: false; notice: string } | null;

/** O endereço público: o APP_URL configurado ou, na falta, o do próprio pedido (https; http só na própria máquina). */
async function publicOrigin(): Promise<string | null> {
  const incoming = await headers();
  const configured = safeOrigin(readEmailEnv(process.env).appUrl);
  const host = incoming.get("x-forwarded-host") ?? incoming.get("host");
  const proto = incoming.get("x-forwarded-proto") !== "https" && /^(localhost|127\.0\.0\.1)(:\d+)?$/.test(host ?? "") ? "http" : "https";
  return configured ?? safeOrigin(host ? `${proto}://${host}` : null);
}

/**
 * Gera um link da Central. O código aparece uma única vez, na resposta; o banco só guarda o resumo dele. Nada é enviado a ninguém.
 * O valor parcial de uma cobrança é opcional; o banco recusa o que passar do saldo.
 */
export async function createDocumentLink(_prev: NewDocLink, form: FormData): Promise<NewDocLink> {
  await requireUser();
  const tenant = form.get("tenant"), unit = form.get("unit"), subject = form.get("subject");
  const kind = readLinkKind(form.get("kind"));
  const company = typeof form.get("company") === "string" ? (form.get("company") as string).slice(0, 120) : "";
  const daysRaw = form.get("days");
  const days = typeof daysRaw === "string" && /^\d{1,2}$/.test(daysRaw) ? Number(daysRaw) : null;
  const amountRaw = typeof form.get("amount") === "string" ? (form.get("amount") as string).trim() : "";
  const amount = amountRaw === "" ? null : parseMoney(amountRaw);
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(subject) || !kind || (daysRaw && daysRaw !== "" && (days === null || days < 1 || days > 90))
    || (amountRaw !== "" && (amount === null || kind !== "charge_payment"))) {
    return { ok: false, notice: "invalido" };
  }
  const { data, error } = await (await createClient()).rpc("create_document_link", {
    p_tenant: tenant, p_unit: unit, p_kind: kind, p_subject: subject, p_days: daysRaw ? days : null, p_amount: amount,
  });
  if (error) {
    await reportFailure("create_document_link", error);
    return { ok: false, notice: closingNoticeFor(error.code) };
  }
  const made = data as { link_id?: string; token?: string; expires_at?: string } | null;
  if (!made?.token || !made.link_id || !made.expires_at) return { ok: false, notice: "falha" };
  const origin = await publicOrigin();
  if (!origin) return { ok: false, notice: "falha" };
  return { ok: true, url: linkUrl(origin, made.token), linkId: made.link_id, expiresAt: made.expires_at, kind, company };
}

/** A equipe declara como compartilhou. Não envia nada; só deixa o registro no histórico do link. */
export async function markDocumentShared(link: string, tenant: string, unit: string, how: string): Promise<boolean> {
  await requireUser();
  const h = readShareHow(how);
  if (!isUuid(link) || !isUuid(tenant) || !isUuid(unit) || !h) return false;
  const { error } = await (await createClient()).rpc("mark_document_link_shared", { p_tenant: tenant, p_unit: unit, p_link: link, p_how: h });
  if (error) await reportFailure("mark_document_link_shared", error);
  return !error;
}

export async function revokeDocumentLink(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant"), unit = form.get("unit"), link = form.get("link");
  const reason = typeof form.get("reason") === "string" ? (form.get("reason") as string).trim().slice(0, 300) : "";
  if (!isUuid(tenant)) return redirect("/");
  if (!isUuid(unit) || !isUuid(link) || reason.length < 3) return backTo(tenant, "links", "invalido");
  const { error } = await (await createClient()).rpc("revoke_document_link", { p_tenant: tenant, p_unit: unit, p_link: link, p_reason: reason });
  if (error) await reportFailure("revoke_document_link", error);
  return backTo(tenant, "links", error ? closingNoticeFor(error.code) : "revogado");
}
