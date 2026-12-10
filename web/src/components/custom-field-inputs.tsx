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
        return (
          <label key={field.field_key}>
            {t(field.label)}{field.required ? " *" : ""}
            {field.field_type === "choice" ? (
              <select name={`custom_${field.field_key}`} defaultValue={defaultValue} required={field.required}>
                <option value="">{t("Selecione")}</option>
                {(field.options ?? []).map((option) => <option key={option} value={option}>{t(option)}</option>)}
              </select>
            ) : (
              <input
                name={`custom_${field.field_key}`}
                type={field.field_type === "number" ? "number" : field.field_type === "date" ? "date" : "text"}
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
          <dt>{t(item.label)}</dt>
          <dd>{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}
