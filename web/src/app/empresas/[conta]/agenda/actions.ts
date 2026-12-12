"use server";

import { randomUUID } from "node:crypto";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { tenantZone } from "@/lib/data/operations";
import { isUuid } from "@/lib/invitations";
import { operationsNoticeFor, readBooking, readBookingStatus, readResource } from "@/lib/operations";
import { readHold, readServices } from "@/lib/wallet";
import { withRetry } from "@/lib/retry";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const HOLD_MINUTES = 15;

const back = (tenant: string, unit: string | null, day: string | null, notice: string): never => {
  const q = new URLSearchParams();
  if (unit && isUuid(unit)) q.set("unidade", unit);
  if (day && /^\d{4}-\d{2}-\d{2}$/.test(day)) q.set("dia", day);
  q.set("aviso", notice);
  revalidatePath(`/empresas/${tenant}/agenda`);
  redirect(`/empresas/${tenant}/agenda?${q}`);
};

const fieldsOf = (form: FormData) => ({
  tenant: form.get("tenant"),
  unit: typeof form.get("unit") === "string" ? (form.get("unit") as string) : null,
  day: typeof form.get("day") === "string" ? (form.get("day") as string) : null,
});

function invalid(form: FormData): never {
  const f = fieldsOf(form);
  if (!isUuid(f.tenant)) redirect("/");
  return back(f.tenant, f.unit, f.day, "invalido");
}

export async function createResource(form: FormData): Promise<void> {
  await requireUser();
  const input = readResource(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase
    .from("resources")
    .insert({ tenant_id: input.tenant, unit_id: input.unit, name: input.name });
  if (error) await reportFailure("resources_insert", error);
  const f = fieldsOf(form);
  back(input.tenant, input.unit, f.day, error ? operationsNoticeFor(error.code, error.message) : "salvo");
}

export async function createBooking(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  if (!isUuid(tenant)) redirect("/");
  const input = readBooking(form, await tenantZone(tenant));
  if (!input) invalid(form);
  const f = fieldsOf(form);
  const supabase = await createClient();
  // a duração e as folgas vêm do catálogo no servidor, nunca do formulário
  const { data: item } = await supabase
    .from("catalog_items")
    .select("kind,duration_min,buffer_before,buffer_after,active")
    .eq("tenant_id", input.tenant)
    .eq("id", input.item)
    .maybeSingle();
  const svc = item as { kind: string; duration_min: number | null; buffer_before: number; buffer_after: number; active: boolean } | null;
  if (!svc || svc.kind !== "service" || !svc.active || !svc.duration_min) {
    return back(input.tenant, input.unit, f.day, "semservico");
  }
  const start = new Date(input.start);
  const bookingId = randomUUID();
  const { error } = await supabase.from("bookings").insert({
    tenant_id: input.tenant,
    unit_id: input.unit,
    id: bookingId,
    resource_id: input.resource,
    customer_id: input.customer,
    starts_at: start.toISOString(),
    ends_at: new Date(start.getTime() + svc.duration_min * 60000).toISOString(),
    buffer_before: svc.buffer_before,
    buffer_after: svc.buffer_after,
    status: input.hold ? "held" : "confirmed",
    hold_expires_at: input.hold ? new Date(Date.now() + HOLD_MINUTES * 60000).toISOString() : null,
  });
  if (error) await reportFailure("bookings_insert", error);
  if (!error) {
    // o serviço efetivamente agendado fica no histórico do agendamento; sem ele o agendamento não vale (volta a cancelado)
    const { error: serviceError } = await withRetry(async () =>
      supabase.rpc("set_booking_services", { p_tenant: input.tenant, p_unit: input.unit, p_booking: bookingId, p_items: [input.item], p_reason: null }),
    );
    if (serviceError) {
      await reportFailure("set_booking_services", serviceError);
      await supabase.from("bookings").update({ status: "cancelled" }).eq("tenant_id", input.tenant).eq("id", bookingId);
      return back(input.tenant, input.unit, f.day, operationsNoticeFor(serviceError.code, serviceError.message));
    }
  }
  back(input.tenant, input.unit, f.day, error ? operationsNoticeFor(error.code, error.message) : "salvo");
}

/** Registra (ou troca) os serviços de um agendamento aberto; o histórico de trocas fica no banco. */
export async function setBookingServices(form: FormData): Promise<void> {
  await requireUser();
  const input = readServices(form);
  if (!input) return invalid(form);
  const { error } = await withRetry(async () =>
    (await createClient()).rpc("set_booking_services", {
      p_tenant: input.tenant, p_unit: input.unit, p_booking: input.booking, p_items: input.items, p_reason: null,
    }),
  );
  if (error && !["42501", "22023", "23514"].includes(error.code)) await reportFailure("set_booking_services", error);
  back(input.tenant, input.unit, input.day, error ? operationsNoticeFor(error.code, error.message) : "salvo");
}

export async function moveBooking(form: FormData): Promise<void> {
  await requireUser();
  const input = readBookingStatus(form);
  if (!input) invalid(form);
  const f = fieldsOf(form);
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("bookings")
    .update({ status: input.to })
    .eq("tenant_id", input.tenant)
    .eq("id", input.id)
    .select("id");
  if (error) await reportFailure("bookings_status", error);
  back(
    input.tenant,
    f.unit,
    f.day,
    error ? operationsNoticeFor(error.code, error.message) : data?.length ? "salvo" : "negado",
  );
}

/** Reserva uma unidade do pacote do cliente para este agendamento; concluir consome, cancelar segue a política da empresa. */
export async function reserveFromPackage(form: FormData): Promise<void> {
  await requireUser();
  const input = readHold(form);
  if (!input) return invalid(form);
  const { error } = await withRetry(async () => (await createClient()).rpc("wallet_hold", {
    p_tenant: input.tenant,
    p_unit: input.unit,
    p_instrument: input.instrument,
    p_amount: 1,
    p_ref_type: "booking",
    p_ref: input.booking,
    p_key: input.key,
  }));
  const expected = ["42501", "22023", "23514", "23505"];
  if (error && !expected.includes(error.code)) await reportFailure("wallet_hold", error);
  back(input.tenant, input.unit, input.day, error ? operationsNoticeFor(error.code, error.message) : "salvo");
}
