import { describe, expect, it } from "vitest";
import {
  effectiveCustomFields,
  formatCustomFieldValues,
  parseCustomFieldValues,
  type FieldDefinition,
} from "../src/lib/custom-fields";

const definition = (
  field_key: string,
  kind: string,
  field_type: FieldDefinition["field_type"] = "text",
  overrides: Partial<FieldDefinition> = {},
): FieldDefinition => ({
  id: `${field_key}-${kind}-${overrides.version ?? 1}`,
  kind,
  field_key,
  label: field_key,
  field_type,
  required: false,
  options: null,
  version: 1,
  active: true,
  created_at: "2026-12-10T00:00:00.000Z",
  ...overrides,
});

const form = (values: Record<string, string>) => {
  const result = new FormData();
  for (const [key, value] of Object.entries(values)) result.set(`custom_${key}`, value);
  return result;
};

describe("campos personalizados", () => {
  it("combina campos globais e específicos sem duplicar chaves", () => {
    const fields = effectiveCustomFields([
      definition("serial", "*", "text", { label: "Identificador global" }),
      definition("serial", "vehicle", "text", { label: "Chassi", version: 2 }),
      definition("color", "vehicle", "choice", { options: ["Preto", "Branco"] }),
      definition("inactive", "vehicle", "text", { active: false }),
    ], "vehicle");

    expect(fields.map((field) => [field.field_key, field.label])).toEqual([
      ["serial", "Chassi"],
      ["color", "color"],
    ]);
  });

  it("normaliza texto, valida decimal estrito e rejeita notação ambígua", () => {
    const fields = [
      definition("description", "*", "text"),
      definition("mileage", "*", "number"),
    ];
    expect(parseCustomFieldValues(form({ description: "  Revisado  ", mileage: "1250.75" }), fields, "*"))
      .toMatchObject({ attributes: { description: "Revisado", mileage: 1250.75 }, error: null });
    for (const mileage of ["0x10", "1e3", "NaN", "Infinity", "1,5", "9999999999999"]) {
      expect(parseCustomFieldValues(form({ mileage }), fields, "*").error).not.toBeNull();
    }
  });

  it("valida datas reais do calendário e não aceita ano zero", () => {
    const fields = [definition("inspection_date", "*", "date")];
    expect(parseCustomFieldValues(form({ inspection_date: "2024-02-29" }), fields, "*").error).toBeNull();
    for (const value of ["2025-02-29", "2026-13-01", "2026-04-31", "0000-01-01", "01/01/2026"]) {
      expect(parseCustomFieldValues(form({ inspection_date: value }), fields, "*").error).not.toBeNull();
    }
  });

  it("valida opções fechadas e campos obrigatórios", () => {
    const fields = [
      definition("temperament", "*", "choice", { required: true, options: ["Calmo", "Ativo"] }),
    ];
    expect(parseCustomFieldValues(form({ temperament: "Calmo" }), fields, "*").error).toBeNull();
    expect(parseCustomFieldValues(form({ temperament: "Agressivo" }), fields, "*").error).not.toBeNull();
    expect(parseCustomFieldValues(form({}), fields, "*").error).not.toBeNull();
  });

  it("preserva valores legados idênticos sem reinterpretá-los pelo tipo atual", () => {
    const fields = [definition("mileage", "*", "number")];
    expect(parseCustomFieldValues(form({ mileage: "desconhecido" }), fields, "*", { mileage: "desconhecido" }))
      .toEqual({ attributes: { mileage: "desconhecido" }, error: null });
    expect(parseCustomFieldValues(form({ mileage: "1200" }), fields, "*", { mileage: "desconhecido" }))
      .toEqual({ attributes: { mileage: 1200 }, error: null });
  });

  it("usa exatamente o rótulo da versão registrada e não inventa rótulo para legado", () => {
    const fields = [
      definition("breed", "animal", "text", { label: "Raça", version: 1, active: false }),
      definition("breed", "animal", "text", { label: "Raça do animal", version: 2, active: true }),
    ];
    expect(formatCustomFieldValues(
      { breed: "Labrador" },
      { breed: 1 },
      fields,
    )[0]).toMatchObject({ label: "Raça", version: 1 });
    expect(formatCustomFieldValues(
      { breed: "Sem classificação" },
      { breed: 0 },
      fields,
    )[0]).toMatchObject({ label: "breed", version: 0 });
  });
});
