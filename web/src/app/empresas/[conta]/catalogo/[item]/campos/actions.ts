"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { fieldDefinitions } from "@/lib/data/custom-fields";
import { parseCustomFieldValues } from "@/lib/custom-fields";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const done = (tenant: string, item: string, notice: string): never => {
  revalidatePath(`/empresas/${tenant}/catalogo/${item}/campos`);
  redirect(`/empresas/${tenant}/catalogo/${item}/campos?aviso=${notice}`);
};

export async function saveCatalogItemCustomFields(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const item = form.get("item");
  if (!isUuid(tenant) || !isUuid(item)) return redirect("/");

  const supabase = await createClient();
  const { data: current, error: readError } = await supabase.from("catalog_items")
    .select("kind,attributes").eq("tenant_id", tenant).eq("id", item).maybeSingle();
  if (readError) {
    await reportFailure("custom_catalog_item_read", readError);
    return done(tenant, item, readError.code === "42501" ? "negado" : "falhou");
  }
  if (!current) return done(tenant, item, "negado");

  const definitions = await fieldDefinitions(tenant, "catalog_item", current.kind);
  if (definitions === null) return done(tenant, item, "negado");
  const parsed = parseCustomFieldValues(form, definitions, current.kind, (current.attributes ?? {}) as Record<string, unknown>);
  if (parsed.error) return done(tenant, item, "invalido");

  const { data: updated, error } = await supabase.from("catalog_items")
    .update({ attributes: parsed.attributes }).eq("tenant_id", tenant).eq("id", item).select("id");
  if (error) {
    if (["42501", "22023", "23514", "23502"].includes(error.code ?? "")) return done(tenant, item, error.code === "42501" ? "negado" : "invalido");
    await reportFailure("custom_catalog_item_update", error);
    return done(tenant, item, "falhou");
  }
  if (!updated?.length) return done(tenant, item, "negado");
  return done(tenant, item, "salvo");
}
