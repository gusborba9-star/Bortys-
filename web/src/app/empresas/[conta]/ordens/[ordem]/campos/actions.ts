"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { fieldDefinitions } from "@/lib/data/custom-fields";
import { parseCustomFieldValues } from "@/lib/custom-fields";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const page = (tenant: string, order: string) => `/empresas/${tenant}/ordens/${order}/campos`;
const done = (tenant: string, order: string, notice: string): never => {
  revalidatePath(page(tenant, order));
  revalidatePath(`/empresas/${tenant}/ordens/${order}`);
  redirect(`${page(tenant, order)}?aviso=${notice}`);
};

export async function saveWorkOrderCustomFields(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const order = form.get("order");
  if (!isUuid(tenant) || !isUuid(order)) return redirect("/");

  const supabase = await createClient();
  const { data: current, error: readError } = await supabase.from("work_orders")
    .select("unit_id,status,attributes").eq("tenant_id", tenant).eq("id", order).maybeSingle();
  if (readError) {
    await reportFailure("custom_work_order_read", readError);
    return done(tenant, order, readError.code === "42501" ? "negado" : "falhou");
  }
  if (!current?.unit_id) return done(tenant, order, "negado");

  const definitions = await fieldDefinitions(tenant, "work_order", "*", current.unit_id, null);
  if (definitions === null) return done(tenant, order, "negado");
  const parsed = parseCustomFieldValues(form, definitions, "*", (current.attributes ?? {}) as Record<string, unknown>);
  if (parsed.error) return done(tenant, order, "invalido");

  const { data: updated, error } = await supabase.from("work_orders")
    .update({ attributes: parsed.attributes })
    .eq("tenant_id", tenant).eq("unit_id", current.unit_id).eq("id", order).select("id");
  if (error) {
    if (["42501", "22023", "23514", "23502"].includes(error.code ?? "")) return done(tenant, order, error.code === "42501" ? "negado" : "invalido");
    await reportFailure("custom_work_order_update", error);
    return done(tenant, order, "falhou");
  }
  if (!updated?.length) return done(tenant, order, "negado");
  return done(tenant, order, "salvo");
}
