"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { readAbsence, readHours, readPolicy, readResourceBooking, readServiceMode } from "@/lib/availability";
import { tenantZone } from "@/lib/data/operations";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const EXPECTED = ["42501", "22023", "0A000"];

/** Volta à tela com o resultado; erro esperado (permissão, dado recusado, direito retirado) vira aviso, o resto é registrado. */
async function finish(tenant: string, unit: string | null, name: string, error: { code: string; message: string } | null): Promise<never> {
  if (error && !EXPECTED.includes(error.code)) await reportFailure(name, error);
  revalidatePath(`/empresas/${tenant}/agenda/disponibilidade`);
  const notice = !error ? "salvo" : error.code === "42501" ? "sem_permissao" : error.code === "0A000" ? "sem_direito" : "invalido";
  return redirect(`/empresas/${tenant}/agenda/disponibilidade?${unit && isUuid(unit) ? `unidade=${unit}&` : ""}aviso=${notice}`);
}

const tenantOf = (form: FormData): string => {
  const tenant = form.get("tenant");
  return isUuid(tenant) ? tenant : redirect("/");
};
const unitOf = (form: FormData) => (typeof form.get("unit") === "string" ? (form.get("unit") as string) : null);

export async function savePolicy(form: FormData): Promise<void> {
  await requireUser();
  const tenant = tenantOf(form);
  const input = readPolicy(form);
  if (!input) return finish(tenant, unitOf(form), "set_public_booking_policy", { code: "22023", message: "invalid" });
  const { error } = await (await createClient()).rpc("set_public_booking_policy", {
    p_tenant: tenant, p_unit: input.unit, p_default_mode: input.mode, p_hold_minutes: input.hold,
    p_min_notice_min: input.notice, p_max_advance_days: input.advance, p_slot_step_min: input.step,
  });
  return finish(tenant, input.unit, "set_public_booking_policy", error);
}

export async function saveServiceMode(form: FormData): Promise<void> {
  await requireUser();
  const tenant = tenantOf(form);
  const input = readServiceMode(form);
  if (!input) return finish(tenant, unitOf(form), "set_public_booking_mode", { code: "22023", message: "invalid" });
  const { error } = await (await createClient()).rpc("set_public_booking_mode", { p_tenant: tenant, p_item: input.item, p_mode: input.mode });
  return finish(tenant, unitOf(form), "set_public_booking_mode", error);
}

export async function saveResource(form: FormData): Promise<void> {
  await requireUser();
  const tenant = tenantOf(form);
  const input = readResourceBooking(form);
  const hours = readHours(form);
  if (!input || !hours) return finish(tenant, unitOf(form), "set_resource_booking", { code: "22023", message: "invalid" });
  const supabase = await createClient();
  const first = await supabase.rpc("set_resource_booking", {
    p_tenant: tenant, p_unit: input.unit, p_resource: input.resource, p_items: input.items, p_label: input.label,
  });
  if (first.error) return finish(tenant, input.unit, "set_resource_booking", first.error);
  const { error } = await supabase.rpc("set_agenda_hours", { p_tenant: tenant, p_unit: input.unit, p_resource: input.resource, p_rows: hours });
  return finish(tenant, input.unit, "set_agenda_hours", error);
}

export async function saveUnitHours(form: FormData): Promise<void> {
  await requireUser();
  const tenant = tenantOf(form);
  const unit = unitOf(form);
  const hours = readHours(form);
  if (!isUuid(unit) || !hours) return finish(tenant, unit, "set_agenda_hours", { code: "22023", message: "invalid" });
  const { error } = await (await createClient()).rpc("set_agenda_hours", { p_tenant: tenant, p_unit: unit, p_resource: null, p_rows: hours });
  return finish(tenant, unit, "set_agenda_hours", error);
}

export async function addAbsence(form: FormData): Promise<void> {
  await requireUser();
  const tenant = tenantOf(form);
  const input = readAbsence(form, await tenantZone(tenant));
  if (!input) return finish(tenant, unitOf(form), "add_agenda_absence", { code: "22023", message: "invalid" });
  const { error } = await (await createClient()).rpc("add_agenda_absence", {
    p_tenant: tenant, p_unit: input.unit, p_resource: input.resource, p_starts: input.from, p_ends: input.to, p_reason: input.reason,
  });
  return finish(tenant, input.unit, "add_agenda_absence", error);
}

export async function removeAbsence(form: FormData): Promise<void> {
  await requireUser();
  const tenant = tenantOf(form);
  const id = form.get("id");
  if (!isUuid(id)) return finish(tenant, unitOf(form), "remove_agenda_absence", { code: "22023", message: "invalid" });
  const { error } = await (await createClient()).rpc("remove_agenda_absence", { p_tenant: tenant, p_id: id });
  return finish(tenant, unitOf(form), "remove_agenda_absence", error);
}
