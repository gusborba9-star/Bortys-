import { createClient } from "@/lib/supabase/server";
import type { CustomFieldEntity, FieldDefinition } from "@/lib/custom-fields";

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
  if (error) throw new Error("custom_field_definitions_read_failed");
  return (data ?? []) as FieldDefinition[];
}
