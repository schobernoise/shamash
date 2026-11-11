import { Component, computed, inject } from "@angular/core";
import { computedOf, fieldsOf } from "@web/api/generated/entities";
import type { EntityValue } from "@web/api/types";
import { isQuantity } from "@web/api/types";
import { formatValue, labelOf, unitOf } from "@web/lib/format";
import { WorldState } from "../state/world";

type Editor = "quantity" | "number" | "text" | "flag" | "fixed";

interface Row {
  name: string;
  label: string;
  value: EntityValue | undefined;
  shown: string;
  unit: string;
  editor: Editor;
  description: string | null;
  invalid: boolean;
}

function editorFor(value: EntityValue | undefined, dimension: string | null): Editor {
  if (isQuantity(value)) return typeof value.value === "number" ? "quantity" : "fixed";
  if (typeof value === "number") return "number";
  if ((value === null || value === undefined) && dimension) return "quantity";
  if (typeof value === "string" || value === null || value === undefined) return "text";
  if (typeof value === "boolean") return "flag";
  return "fixed";
}

@Component({
  selector: "sh-datasheet",
  templateUrl: "./datasheet.html",
  styleUrl: "./datasheet.css",
})
export class DatasheetPage {
  protected readonly world = inject(WorldState);

  protected readonly index = computed(() => {
    const groups = new Map<string, string[]>();
    for (const entity of this.world.entities()) {
      groups.set(entity.type, [...(groups.get(entity.type) ?? []), entity.id]);
    }
    return [...groups.entries()];
  });

  protected readonly inputs = computed<Row[]>(() => {
    const entity = this.world.selected();
    if (!entity) return [];
    const draft = this.world.draftEntity(entity.id);
    const errorKeys = this.world.errorKeys();
    return fieldsOf(entity.type).map((spec) => {
      const value = draft?.[spec.name] ?? entity[spec.name];
      return {
        name: spec.name,
        label: labelOf(spec.name),
        value,
        shown: formatValue(value),
        unit: unitOf(value) || (spec.export_unit ?? ""),
        editor: editorFor(value, spec.dimension),
        description: spec.description,
        invalid: errorKeys.has(`${entity.id}.${spec.name}`),
      };
    });
  });

  protected readonly outputs = computed<Row[]>(() => {
    const entity = this.world.selected();
    if (!entity) return [];
    const unavailable = entity._unavailable ?? {};
    return computedOf(entity.type).map((spec) => ({
      name: spec.name,
      label: labelOf(spec.name),
      value: entity[spec.name],
      shown: unavailable[spec.name] ? "unavailable" : formatValue(entity[spec.name]),
      unit: unavailable[spec.name] ? "" : unitOf(entity[spec.name]),
      editor: "fixed",
      description: unavailable[spec.name] ?? spec.description,
      invalid: Boolean(unavailable[spec.name]),
    }));
  });

  protected edit(row: Row, target: EventTarget | null): void {
    const id = this.world.selectedId();
    const field = target as HTMLInputElement;
    if (!id) return;
    if (row.editor === "text") return this.world.edit(id, row.name, field.value);
    if (row.editor === "flag") return this.world.edit(id, row.name, field.checked);
    const number = field.valueAsNumber;
    if (Number.isNaN(number)) return;
    this.world.edit(id, row.name, row.editor === "quantity" ? { value: number, unit: row.unit } : number);
  }

  protected numberOf(row: Row): number | null {
    if (isQuantity(row.value) && typeof row.value.value === "number") return row.value.value;
    return typeof row.value === "number" ? row.value : null;
  }
}
