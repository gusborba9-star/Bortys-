"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { readFieldDefinitionForm } from "@/lib/custom-fields";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const path = (tenant: string) => `/empresas/${tenant}/catalogo/campos`;
const done = (tenant: string, notice: string): never => {
  revalidatePath(path(tenant));
  revalidatePath(`/empresas/${tenant}/catalogo`);
  redirect(`${path(tenant)}?aviso=${notice}`);
};
const invalid = (form: FormData): never => {
  const tenant = form.get("tenant");
  if (!isUuid(tenant)) return redirect("/");
  return done(tenant, "invalido");
};

export async function saveFieldDefinition(form: FormData): Promise<void> {
  await requireUser();
  const input = readFieldDefinitionForm(form);
  if (!input) return invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("save_field_definition", {
    p_tenant: input.tenant,
    p_entity: input.entity,
    p_kind: input.kind,
    p_field_key: input.fieldKey,
    p_label: input.label,
    p_field_type: input.fieldType,
    p_required: input.required,
    p_options: input.options,
  });
  if (error?.code === "42501") return done(input.tenant, "negado");
  if (error && ["22023", "23514", "23502"].includes(error.code)) return done(input.tenant, "invalido");
  if (error) {
    await reportFailure("save_field_definition", error);
    return done(input.tenant, "falhou");
  }
  return done(input.tenant, "salvo");
}

export async function deactivateFieldDefinition(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const entity = String(form.get("entity") ?? "");
  const kind = String(form.get("kind") ?? "");
  const fieldKey = String(form.get("field_key") ?? "");
  if (!isUuid(tenant) || !["customer_asset", "work_order"].includes(entity) || !kind || !/^[a-z][a-z0-9_]{1,39}$/.test(fieldKey)) {
    return invalid(form);
  }
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("deactivate_field_definition", {
    p_tenant: tenant,
    p_entity: entity,
    p_kind: kind,
    p_field_key: fieldKey,
  });
  if (error?.code === "42501") return done(tenant, "negado");
  if (error && ["22023", "23514"].includes(error.code)) return done(tenant, "invalido");
  if (error) {
    await reportFailure("deactivate_field_definition", error);
    return done(tenant, "falhou");
  }
  return done(tenant, data ? "desativado" : "invalido");
}
