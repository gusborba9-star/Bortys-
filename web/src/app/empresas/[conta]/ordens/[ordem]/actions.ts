"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { materialsNoticeFor, readMaterials, readReturn } from "@/lib/materials";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const EXPECTED = ["42501", "22023", "23514"];

function back(tenant: string, order: string, notice: string): never {
  revalidatePath(`/empresas/${tenant}/ordens/${order}`);
  redirect(`/empresas/${tenant}/ordens/${order}?aviso=${notice}`);
}

function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  const order = form.get("order");
  if (!isUuid(tenant)) redirect("/");
  return isUuid(order) ? back(tenant, order, "invalido") : redirect(`/empresas/${tenant}/ordens?aviso=invalido`);
}

export async function recordMaterials(form: FormData): Promise<void> {
  await requireUser();
  const i = readMaterials(form);
  if (!i) invalid(form);
  const { error } = await (await createClient()).rpc("record_work_order_materials", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_order: i!.order, p_items: i!.items, p_use_recipe: i!.useRecipe, p_key: i!.key,
  });
  if (error && !EXPECTED.includes(error.code)) await reportFailure("record_work_order_materials", error);
  return back(i!.tenant, i!.order, error ? materialsNoticeFor(error.code, error.message) : "salvo");
}

export async function returnMaterial(form: FormData): Promise<void> {
  await requireUser();
  const i = readReturn(form);
  if (!i) invalid(form);
  const { error } = await (await createClient()).rpc("return_work_order_material", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_line: i!.line, p_reason: i!.reason,
  });
  if (error && !EXPECTED.includes(error.code)) await reportFailure("return_work_order_material", error);
  return back(i!.tenant, i!.order, error ? materialsNoticeFor(error.code, error.message) : "salvo");
}
