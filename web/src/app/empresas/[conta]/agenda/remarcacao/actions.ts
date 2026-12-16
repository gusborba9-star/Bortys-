"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { channelNoticeFor, readDays, readPolicy } from "@/lib/channel-links";
import { isUuid } from "@/lib/invitations";
import { linkUrl } from "@/lib/links";
import { readDay } from "@/lib/operations";
import { publicOrigin } from "@/lib/public-origin";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type NewBookingLink = { ok: true; url: string; expiresAt: string; linkId: string } | { ok: false; notice: string } | null;

/** Gera o link de remarcação de uma reserva confirmada e futura. O código aparece só aqui; nada é enviado. */
export async function createBookingLink(_prev: NewBookingLink, form: FormData): Promise<NewBookingLink> {
  await requireUser();
  const tenant = form.get("tenant"), unit = form.get("unit"), booking = form.get("booking");
  const days = readDays(form.get("days"), 14, 60);
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(booking) || days === null) return { ok: false, notice: "invalido" };
  const { data, error } = await (await createClient()).rpc("create_booking_link", { p_tenant: tenant, p_unit: unit, p_booking: booking, p_days: days });
  if (error) {
    await reportFailure("create_booking_link", error);
    return { ok: false, notice: channelNoticeFor(error.code) };
  }
  const made = data as { token?: string; expires_at?: string; link_id?: string } | null;
  const origin = await publicOrigin();
  if (!made?.token || !made.expires_at || !made.link_id || !origin) return { ok: false, notice: "falha" };
  return { ok: true, url: linkUrl(origin, made.token), expiresAt: made.expires_at, linkId: made.link_id };
}

export async function savePolicy(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant"), unit = form.get("unit");
  if (!isUuid(tenant) || !isUuid(unit)) return redirect("/");
  const day = readDay(form.get("dia"));
  const base = `/empresas/${tenant}/agenda/remarcacao?unidade=${unit}${day ? `&dia=${day}` : ""}`;
  const policy = readPolicy(form);
  if (!policy) return redirect(`${base}&aviso=invalido`);
  const { error } = await (await createClient()).rpc("set_booking_change_policy", {
    p_tenant: tenant, p_unit: unit, p_notice_min: policy.notice_min, p_max_reschedules: policy.max_reschedules, p_allow_cancel: policy.allow_cancel,
  });
  if (error) await reportFailure("set_booking_change_policy", error);
  revalidatePath(`/empresas/${tenant}/agenda/remarcacao`);
  return redirect(`${base}&aviso=${error ? channelNoticeFor(error.code) : "politica"}`);
}
