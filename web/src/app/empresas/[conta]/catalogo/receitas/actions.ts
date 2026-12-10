"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { materialsNoticeFor, readRecipe } from "@/lib/materials";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export async function saveRecipe(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  if (!isUuid(tenant)) redirect("/");
  const i = readRecipe(form);
  let notice = "invalido";
  if (i) {
    const { error } = await (await createClient()).rpc("set_service_recipe", { p_tenant: i.tenant, p_service: i.service, p_items: i.items });
    if (error && !["42501", "22023", "23514"].includes(error.code)) await reportFailure("set_service_recipe", error);
    notice = error ? materialsNoticeFor(error.code, error.message) : "salvo";
  }
  revalidatePath(`/empresas/${tenant}/catalogo/receitas`);
  redirect(`/empresas/${tenant}/catalogo/receitas?aviso=${notice}`);
}
