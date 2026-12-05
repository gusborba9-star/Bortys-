"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { operationsNoticeFor, readItem, readItemToggle } from "@/lib/operations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const list = (tenant: string) => `/empresas/${tenant}/catalogo`;

const done = (tenant: string, notice: string): never => {
  revalidatePath(list(tenant));
  redirect(`${list(tenant)}?aviso=${notice}`);
};

function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  if (!isUuid(tenant)) redirect("/");
  redirect(`${list(tenant)}?aviso=invalido`);
}

export async function createItem(form: FormData): Promise<void> {
  await requireUser();
  const input = readItem(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.from("catalog_items").insert({
    tenant_id: input.tenant,
    kind: input.kind,
    name: input.name,
    price_cents: input.price,
    duration_min: input.duration,
    buffer_before: input.before,
    buffer_after: input.after,
  });
  if (error) await reportFailure("catalog_insert", error);
  done(input.tenant, error ? operationsNoticeFor(error.code, error.message) : "salvo");
}

export async function setItemActive(form: FormData): Promise<void> {
  await requireUser();
  const input = readItemToggle(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("catalog_items")
    .update({ active: input.active })
    .eq("tenant_id", input.tenant)
    .eq("id", input.id)
    .select("id");
  if (error) await reportFailure("catalog_toggle", error);
  done(input.tenant, error ? operationsNoticeFor(error.code, error.message) : data?.length ? "salvo" : "negado");
}
