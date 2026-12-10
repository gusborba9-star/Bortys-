"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { fieldDefinitions } from "@/lib/data/custom-fields";
import { ASSET_KINDS } from "@/lib/customers";
import { parseCustomFieldValues } from "@/lib/custom-fields";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const customerPath = (tenant: string, customer: string) => `/empresas/${tenant}/clientes/${customer}`;
const newPath = (tenant: string, customer: string) => `${customerPath(tenant, customer)}/itens/novo`;
const editPath = (tenant: string, customer: string, asset: string) => `${customerPath(tenant, customer)}/itens/${asset}/editar`;
const done = (tenant: string, customer: string, notice: string, asset?: string): never => {
  revalidatePath(customerPath(tenant, customer));
  revalidatePath(newPath(tenant, customer));
  if (asset) revalidatePath(editPath(tenant, customer, asset));
  redirect(`${asset ? editPath(tenant, customer, asset) : customerPath(tenant, customer)}?aviso=${notice}`);
};
const invalid = (form: FormData): never => {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  if (!isUuid(tenant) || !isUuid(customer)) return redirect("/");
  return done(tenant, customer, "invalido");
};
const noticeFor = (code?: string) => code === "42501" ? "negado" : ["22023", "23514", "23502"].includes(code ?? "") ? "invalido" : "falhou";

export async function createAssetWithFields(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const kind = String(form.get("kind") ?? "");
  const label = String(form.get("label") ?? "").trim();
  if (!isUuid(tenant) || !isUuid(customer) || !(ASSET_KINDS as readonly string[]).includes(kind) || !label || label.length > 200) return invalid(form);

  const supabase = await createClient();
  const { data: customerRow, error: customerError } = await supabase
    .from("customers").select("legal_entity_id").eq("tenant_id", tenant).eq("id", customer).maybeSingle();
  if (customerError) {
    await reportFailure("custom_asset_customer_read", customerError);
    return done(tenant, customer, noticeFor(customerError.code));
  }
  if (!customerRow?.legal_entity_id) return done(tenant, customer, "negado");

  const definitions = await fieldDefinitions(tenant, "customer_asset", kind, null, customerRow.legal_entity_id);
  if (definitions === null) return done(tenant, customer, "negado");
  const parsed = parseCustomFieldValues(form, definitions, kind, {});
  if (parsed.error) return done(tenant, customer, "invalido");

  const { error } = await supabase.from("customer_assets").insert({
    tenant_id: tenant,
    customer_id: customer,
    kind,
    label,
    attributes: parsed.attributes,
  });
  if (error) {
    if (["42501", "22023", "23514", "23502"].includes(error.code ?? "")) return done(tenant, customer, noticeFor(error.code));
    await reportFailure("custom_asset_insert", error);
    return done(tenant, customer, "falhou");
  }
  return done(tenant, customer, "salvo");
}

export async function updateAssetWithFields(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const asset = form.get("asset");
  const label = String(form.get("label") ?? "").trim();
  if (!isUuid(tenant) || !isUuid(customer) || !isUuid(asset) || !label || label.length > 200) return invalid(form);

  const supabase = await createClient();
  const { data: current, error: currentError } = await supabase
    .from("customer_assets").select("kind,attributes")
    .eq("tenant_id", tenant).eq("customer_id", customer).eq("id", asset).maybeSingle();
  if (currentError) {
    await reportFailure("custom_asset_read", currentError);
    return done(tenant, customer, noticeFor(currentError.code), asset);
  }
  if (!current) return done(tenant, customer, "negado", asset);

  const { data: customerRow, error: customerError } = await supabase
    .from("customers").select("legal_entity_id").eq("tenant_id", tenant).eq("id", customer).maybeSingle();
  if (customerError) {
    await reportFailure("custom_asset_customer_read", customerError);
    return done(tenant, customer, noticeFor(customerError.code), asset);
  }
  if (!customerRow?.legal_entity_id) return done(tenant, customer, "negado", asset);

  const definitions = await fieldDefinitions(tenant, "customer_asset", current.kind, null, customerRow.legal_entity_id);
  if (definitions === null) return done(tenant, customer, "negado", asset);
  const parsed = parseCustomFieldValues(form, definitions, current.kind, (current.attributes ?? {}) as Record<string, unknown>);
  if (parsed.error) return done(tenant, customer, "invalido", asset);

  const { data: updated, error } = await supabase.from("customer_assets")
    .update({ label, attributes: parsed.attributes })
    .eq("tenant_id", tenant).eq("customer_id", customer).eq("id", asset).select("id");
  if (error) {
    if (["42501", "22023", "23514", "23502"].includes(error.code ?? "")) return done(tenant, customer, noticeFor(error.code), asset);
    await reportFailure("custom_asset_update", error);
    return done(tenant, customer, "falhou", asset);
  }
  if (!updated?.length) return done(tenant, customer, "negado", asset);
  return done(tenant, customer, "salvo", asset);
}
