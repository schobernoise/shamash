import type { Entity } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { isComputed, unitSpec } from "@src/api/generated/entities";
import { formatQuantityValue, formatValue, unitOf } from "@src/lib/format";

export interface Row {
  entity: string;
  type: string;
  key: string;
  source: "input" | "computed" | "unavailable";
  text: string;
  unit: string;
  dimension: string;
  numeric: number | null;
}

export type Column = "entity" | "type" | "key" | "source" | "text" | "unit" | "dimension";

const HIDDEN = new Set(["type", "id", "_unavailable", "_spans"]);
export const COLUMNS: [Column, string][] = [
  ["entity", "entity"],
  ["type", "type"],
  ["key", "key"],
  ["source", "src"],
  ["text", "value"],
  ["unit", "unit"],
  ["dimension", "dimension"],
];

export function buildRows(entities: Entity[]): Row[] {
  return entities.flatMap((entity) => [
    ...Object.entries(entity)
      .filter(([key]) => !HIDDEN.has(key))
      .map(([key, value]): Row => {
        const quantity = isQuantity(value) ? value : null;
        return {
          entity: entity.id,
          type: entity.type,
          key,
          source: isComputed(entity.type, key) ? "computed" : "input",
          text: quantity ? formatQuantityValue(quantity) : formatValue(value),
          unit: quantity ? quantity.unit : unitOf(value),
          dimension: unitSpec(entity.type, key)?.dimension ?? "",
          numeric: quantity && typeof quantity.value === "number" ? quantity.value : typeof value === "number" ? value : null,
        };
      }),
    ...Object.entries(entity._unavailable ?? {}).map(([key, reason]): Row => ({
      entity: entity.id,
      type: entity.type,
      key,
      source: "unavailable",
      text: String(reason),
      unit: "",
      dimension: unitSpec(entity.type, key)?.dimension ?? "",
      numeric: null,
    })),
  ]);
}

const EXPORTED = ["entity", "type", "property", "source", "value", "unit", "dimension"];

function exportedOf(row: Row): string[] {
  return [row.entity, row.type, row.key, row.source, row.numeric !== null ? String(row.numeric) : row.text, row.unit, row.dimension];
}

export function download(name: string, text: string, type: string): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type }));
  link.download = name;
  link.click();
  URL.revokeObjectURL(link.href);
}

export function matrixCsv(rows: Row[]): string {
  const cell = (text: string) => (/[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text);
  return [EXPORTED.join(","), ...rows.map((row) => exportedOf(row).map(cell).join(","))].join("\n") + "\n";
}

export function matrixYaml(rows: Row[]): string {
  const items = rows.map((row) =>
    exportedOf(row)
      .map((value, i) => `${i ? "  " : "- "}${EXPORTED[i]}: ${row.numeric !== null && EXPORTED[i] === "value" ? value : JSON.stringify(value)}`)
      .join("\n"),
  );
  return (items.length ? items.join("\n") : "[]") + "\n";
}
