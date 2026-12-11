import { createClient } from "@/lib/supabase/server";
import type { CustomFieldEntity, ExtensibleEntity, FieldDefinition } from "@/lib/custom-fields";
import { reportFailure } from "@/lib/report";

export async function fieldDefinitions(
  tenant: string,
  entity: CustomFieldEntity,
  kind: string,
  unit: string | null = null,
  legalEntity: string | null = null,
): Promise<FieldDefinition[] | null> {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("field_definitions_list", {
    p_tenant: tenant,
    p_entity: entity,
    p_kind: kind,
    p_unit: unit,
    p_legal_entity: legalEntity,
  });
  if (error?.code === "42501") return null;
  if (error) {
    await reportFailure("custom_field_definitions_read", error);
    return null;
  }
  return (data ?? []) as FieldDefinition[];
}

export async function extensibleEntities(tenant: string): Promise<ExtensibleEntity[] | null> {
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("extensible_entities_list", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) {
    await reportFailure("extensible_entities_read", error);
    return null;
  }
  return (data ?? []) as ExtensibleEntity[];
}
