import type { T } from "@/lib/i18n/translate";
import { effectiveCustomFields, formatCustomFieldValues, type FieldDefinition } from "@/lib/custom-fields";

export function CustomFieldInputs({
  definitions,
  kind,
  values,
  t,
}: {
  definitions: FieldDefinition[];
  kind: string;
  values?: Record<string, unknown> | null;
  t: T;
}) {
  const fields = effectiveCustomFields(definitions, kind);
  if (!fields.length) return <p className="muted">{t("Nenhum campo adicional configurado para este tipo.")}</p>;
  return (
    <div className="stack">
      {fields.map((field) => {
        const value = values?.[field.field_key];
        const defaultValue = value === undefined || value === null ? "" : String(value);
        const legacyValue = value !== undefined && value !== null && (
          (field.field_type === "number" && typeof value !== "number")
          || (field.field_type === "date" && (typeof value !== "string" || !/^\\d{4}-\\d{2}-\\d{2}$/.test(value)))
        );
        const inputType = legacyValue ? "text" : field.field_type === "number" ? "number" : field.field_type === "date" ? "date" : "text";
        return (
          <label key={field.field_key}>
            {field.label}{field.required ? " *" : ""}
            {field.field_type === "choice" ? (
              <select name={`custom_${field.field_key}`} defaultValue={defaultValue} required={field.required}>
                <option value="">{t("Selecione")}</option>
                {defaultValue && !field.options?.includes(defaultValue) ? <option value={defaultValue}>{t("Valor histórico: {value}", { value: defaultValue })}</option> : null}
                {(field.options ?? []).map((option) => <option key={option} value={option}>{option}</option>)}
              </select>
            ) : (
              <input
                name={`custom_${field.field_key}`}
                type={field.field_type === "number" && typeof value === "number" ? "number" : field.field_type === "date" && typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) ? "date" : "text"}
                step={field.field_type === "number" ? "any" : undefined}
                maxLength={field.field_type === "text" ? 500 : undefined}
                defaultValue={defaultValue}
                required={field.required}
              />
            )}
          </label>
        );
      })}
    </div>
  );
}

export function CustomFieldValues({
  attributes,
  versions,
  definitions,
  t,
}: {
  attributes: Record<string, unknown> | null | undefined;
  versions: Record<string, unknown> | null | undefined;
  definitions: FieldDefinition[];
  t: T;
}) {
  const values = formatCustomFieldValues(attributes, versions, definitions);
  if (!values.length) return <p className="muted">{t("Nenhum campo personalizado preenchido.")}</p>;
  return (
    <dl>
      {values.map((item) => (
        <div key={item.key}>
          <dt>{item.label}</dt>
          <dd>{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}
