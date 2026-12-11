import { computedOf, fieldsOf, type Source, type SpanSpec } from "@src/api/generated/entities";
import type { Entity, EntityValue } from "@src/api/types";
import { isPlainRecord, isQuantity } from "@src/api/types";
import { formatValue, labelOf, unitOf } from "@src/lib/format";

export type Editor = "quantity" | "number" | "text" | "flag" | "choice" | "record" | "fixed";

export interface Row {
  entityId: string;
  name: string;
  label: string;
  value: EntityValue | undefined;
  shown: string;
  unit: string;
  editor: Editor;
  description: string | null;
  docs: string;
  invalid: boolean;
  span: SpanSpec | null;
  numbers: number[];
  band: { low: number; high: number } | null;
  choices: [string, string][];
  sources: Source[];
}

function editorFor(value: EntityValue | undefined, dimension: string | null, choices: unknown): Editor {
  if (choices) return "choice";
  if (isQuantity(value)) return typeof value.value === "number" ? "quantity" : "fixed";
  if (typeof value === "number") return "number";
  if ((value === null || value === undefined) && dimension) return "quantity";
  if (typeof value === "string" || value === null || value === undefined) return "text";
  if (typeof value === "boolean") return "flag";
  if (isPlainRecord(value)) return "record";
  return "fixed";
}

export function numbersOf(value: EntityValue | undefined): number[] {
  const raw = isQuantity(value) ? value.value : value;
  if (typeof raw === "number") return [raw];
  return Array.isArray(raw) && raw.every((v) => typeof v === "number") ? (raw as number[]) : [];
}

export function inputRows(entity: Entity, draft: Entity | undefined, errorKeys: Set<string>): Row[] {
  return fieldsOf(entity.type).map((spec) => {
      const value = draft?.[spec.name] ?? entity[spec.name];
      return {
        entityId: entity.id,
        name: spec.name,
        label: labelOf(spec.name),
        value,
        shown: formatValue(value),
        unit: unitOf(value) || (spec.export_unit ?? ""),
        editor: spec.name.startsWith("parent_") ? "fixed" : editorFor(value, spec.dimension, spec.choices),
        description: spec.description,
        docs: `development/definitions/properties/${entity.type}/${spec.name}`,
        invalid: errorKeys.has(`${entity.id}.${spec.name}`),
        span: entity._spans?.[spec.name] ?? spec.span,
        numbers: numbersOf(value),
        band: null,
        choices: spec.choices ?? [],
        sources: [],
      };
    });
}

export function outputRows(entity: Entity): Row[] {
  const unavailable = entity._unavailable ?? {};
  return computedOf(entity.type).map((spec) => ({
    entityId: entity.id,
    name: spec.name,
    label: labelOf(spec.name),
    value: entity[spec.name],
    shown: unavailable[spec.name] ? "unavailable" : formatValue(entity[spec.name]),
    unit: unavailable[spec.name] ? "" : unitOf(entity[spec.name]),
    editor: "fixed",
    description: unavailable[spec.name] ?? spec.description,
    docs: `development/definitions/properties/${entity.type}/${spec.name}`,
    invalid: Boolean(unavailable[spec.name]),
    span: spec.span,
    numbers: unavailable[spec.name] ? [] : numbersOf(entity[spec.name]),
    band: spec.band,
    choices: [],
    sources: spec.sources,
  }));
}
