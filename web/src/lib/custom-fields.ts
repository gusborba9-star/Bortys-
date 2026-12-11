import type { Message } from "@/lib/i18n/translate";

// Qualquer chave registrada em app.extensible_entities; o banco valida a entidade e o tipo de cada definição.
export type CustomFieldEntity = string;
export type ExtensibleEntity = {
  entity: string;
  label: string;
  registry_version: number;
  kind_column: string | null;
  kind_values: string[] | null;
  scope_mode: "none" | "legal_entity" | "unit";
  required_mode: "on_write" | "on_status";
  events: string[];
};
export type CustomFieldType = "text" | "number" | "date" | "choice";
export type FieldDefinition = {
  id: string;
  kind: string;
  field_key: string;
  label: string;
  field_type: CustomFieldType;
  required: boolean;
  options: string[] | null;
  version: number;
  active: boolean;
  created_at: string;
};
export type CustomFieldValues = Record<string, unknown>;

const RESERVED = new Set([
  "id", "tenant_id", "legal_entity_id", "customer_id", "unit_id", "kind", "label",
  "status", "created_at", "updated_at", "attributes", "attributes_versions",
]);

export function effectiveCustomFields(definitions: FieldDefinition[], kind: string): FieldDefinition[] {
  const chosen = new Map<string, FieldDefinition>();
  for (const definition of definitions.filter((field) => field.active)) {
    if (definition.kind !== "*" && definition.kind !== kind) continue;
    const current = chosen.get(definition.field_key);
    if (!current || (current.kind === "*" && definition.kind === kind)) {
      chosen.set(definition.field_key, definition);
    }
  }
  return [...chosen.values()].sort((a, b) => a.label.localeCompare(b.label, "pt-BR"));
}

export function parseCustomFieldValues(
  form: FormData,
  definitions: FieldDefinition[],
  kind: string,
  initial: Record<string, unknown> = {},
): { attributes: CustomFieldValues; error: string | null } {
  const attributes: Record<string, unknown> = { ...initial };
  const fields = effectiveCustomFields(definitions, kind);

  for (const field of fields) {
    const raw = form.get(`custom_${field.field_key}`);
    if (raw === null) continue;
    const value = raw.toString().trim();
    if (!value) {
      delete attributes[field.field_key];
      continue;
    }
    const previous = initial[field.field_key];
    if (previous !== undefined && String(previous) === value) {
      attributes[field.field_key] = previous;
      continue;
    }

    if (field.field_type === "text") {
      if (value.length > 500) return { attributes: {}, error: `O campo "${field.label}" excede 500 caracteres.` };
      attributes[field.field_key] = value;
    } else if (field.field_type === "number") {
      if (!/^-?(?:\d+(?:\.\d+)?|\.\d+)$/.test(value)) {
        return { attributes: {}, error: `O campo "${field.label}" precisa ser um número válido.` };
      }
      const number = Number(value);
      if (!Number.isFinite(number) || Math.abs(number) > 999999999999) {
        return { attributes: {}, error: `O campo "${field.label}" precisa ser um número válido.` };
      }
      attributes[field.field_key] = number;
    } else if (field.field_type === "date") {
      const date = new Date(`${value}T00:00:00.000Z`);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value.slice(0, 4) === "0000" || Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== value) {
        return { attributes: {}, error: `O campo "${field.label}" precisa conter uma data válida.` };
      }
      attributes[field.field_key] = value;
    } else {
      if (!field.options?.includes(value)) {
        return { attributes: {}, error: `Selecione uma opção válida para "${field.label}".` };
      }
      attributes[field.field_key] = value;
    }
  }

  for (const field of fields) {
    const value = attributes[field.field_key];
    if (field.required && (value === undefined || value === null || (typeof value === "string" && !value.trim()))) {
      return { attributes: {}, error: `Preencha o campo obrigatório "${field.label}".` };
    }
  }

  return { attributes: attributes as CustomFieldValues, error: null };
}

export function formatCustomFieldValues(
  attributes: Record<string, unknown> | null | undefined,
  versions: Record<string, unknown> | null | undefined,
  definitions: FieldDefinition[],
): Array<{ key: string; label: string; value: string; version: number }> {
  return Object.entries(attributes ?? {}).map(([key, value]) => {
    const version = Number(versions?.[key] ?? 0);
    const definition = version > 0
      ? definitions.find((field) => field.field_key === key && field.version === version)
      : undefined;
    return {
      key,
      label: definition?.label ?? key,
      value: typeof value === "string" ? value : typeof value === "number" ? String(value) : JSON.stringify(value),
      version,
    };
  }).sort((a, b) => a.label.localeCompare(b.label, "pt-BR"));
}

export function readFieldDefinitionForm(form: FormData): {
  tenant: string;
  entity: CustomFieldEntity;
  kind: string;
  fieldKey: string;
  label: string;
  fieldType: CustomFieldType;
  required: boolean;
  options: string[] | null;
} | null {
  const tenant = String(form.get("tenant") ?? "");
  const entity = String(form.get("entity") ?? "");
  const kind = String(form.get("kind") ?? "");
  const fieldKey = String(form.get("field_key") ?? "").trim().toLowerCase();
  const label = String(form.get("label") ?? "").trim();
  const fieldType = String(form.get("field_type") ?? "") as CustomFieldType;
  const required = form.get("required") === "on" || form.get("required") === "true";
  const optionsRaw = String(form.get("options") ?? "");
  if (!/^[0-9a-f-]{36}$/i.test(tenant) || !/^[a-z][a-z0-9_]{1,39}$/.test(entity)) return null;
  if (kind !== "*" && !/^[a-z][a-z0-9_]{1,39}$/.test(kind)) return null;
  if (!/^[a-z][a-z0-9_]{1,39}$/.test(fieldKey) || RESERVED.has(fieldKey) || !label || label.length > 80) return null;
  if (!["text", "number", "date", "choice"].includes(fieldType)) return null;
  let options: string[] | null = null;
  if (fieldType === "choice") {
    options = optionsRaw.split(/[\n,]/).map((item) => item.trim()).filter(Boolean);
    if (options.length < 1 || options.length > 50 || options.some((item) => item.length > 80)
      || new Set(options.map((item) => item.toLocaleLowerCase("pt-BR"))).size !== options.length) return null;
  } else if (optionsRaw.trim()) return null;
  return { tenant, entity: entity as CustomFieldEntity, kind, fieldKey, label, fieldType, required, options };
}

export function fieldDefinitionNotice(code: string | undefined): { text: Message; failed: boolean } | null {
  if (code === "salvo") return { text: "Campo personalizado salvo.", failed: false };
  if (code === "desativado") return { text: "Campo personalizado desativado. O histórico foi preservado.", failed: false };
  if (code === "invalido") return { text: "A definição ou os valores dos campos são inválidos.", failed: true };
  if (code === "negado") return { text: "Você não tem permissão para executar esta operação.", failed: true };
  if (code === "falhou") return { text: "Não foi possível salvar os campos personalizados.", failed: true };
  return null;
}

export function customDataNotice(code: string | undefined): { text: Message; failed: boolean } | null {
  if (code === "salvo") return { text: "Alterações salvas.", failed: false };
  if (code === "invalido") return { text: "Confira os campos e tente novamente.", failed: true };
  if (code === "negado") return { text: "Você não tem permissão para executar esta operação.", failed: true };
  if (code === "falhou") return { text: "Não foi possível salvar as alterações.", failed: true };
  return null;
}
