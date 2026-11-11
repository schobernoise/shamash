import { Component, computed, inject, signal } from "@angular/core";
import { ApiError } from "@web/api/client";
import { computedOf, fieldsOf, type SpanSpec } from "@web/api/generated/entities";
import type { EntityValue } from "@web/api/types";
import { isPlainRecord, isQuantity } from "@web/api/types";
import { formatValue, labelOf, unitOf } from "@web/lib/format";
import { Gauge } from "../micro/gauge";
import { WorldState } from "../state/world";
import { CreateForm, childTypes } from "./create-form";
import { BodyPad, HrDiagram } from "./pads";

type Editor = "quantity" | "number" | "text" | "flag" | "choice" | "record" | "fixed";

interface Row {
  name: string;
  label: string;
  value: EntityValue | undefined;
  shown: string;
  unit: string;
  editor: Editor;
  description: string | null;
  invalid: boolean;
  span: SpanSpec | null;
  numbers: number[];
  band: { low: number; high: number } | null;
  choices: [string, string][];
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

function numbersOf(value: EntityValue | undefined): number[] {
  const raw = isQuantity(value) ? value.value : value;
  if (typeof raw === "number") return [raw];
  return Array.isArray(raw) && raw.every((v) => typeof v === "number") ? (raw as number[]) : [];
}

@Component({
  selector: "sh-datasheet",
  imports: [BodyPad, CreateForm, Gauge, HrDiagram],
  templateUrl: "./datasheet.html",
  styleUrl: "./datasheet.css",
})
export class DatasheetPage {
  protected readonly world = inject(WorldState);
  protected readonly adding = signal<"root" | "child" | null>(null);
  protected readonly blocked = signal<string | null>(null);
  protected readonly newSpecies = signal("");

  protected readonly index = computed(() => {
    const groups = new Map<string, string[]>();
    for (const entity of this.world.entities()) {
      groups.set(entity.type, [...(groups.get(entity.type) ?? []), entity.id]);
    }
    return [...groups.entries()];
  });

  protected readonly canAddChild = computed(() => {
    const entity = this.world.selected();
    return entity ? childTypes(entity.type).length > 0 : false;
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
        editor: editorFor(value, spec.dimension, spec.choices),
        description: spec.description,
        invalid: errorKeys.has(`${entity.id}.${spec.name}`),
        span: entity._spans?.[spec.name] ?? spec.span,
        numbers: numbersOf(entity[spec.name]),
        band: null,
        choices: spec.choices ?? [],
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
      span: spec.span,
      numbers: unavailable[spec.name] ? [] : numbersOf(entity[spec.name]),
      band: spec.band,
      choices: [],
    }));
  });

  protected readonly pad = computed(() => {
    const entity = this.world.selected();
    if (!entity) return null;
    const draft = this.world.draftEntity(entity.id);
    const number = (name: string) => {
      const [edited, shown] = [draft?.[name], entity[name]];
      const sameUnit = isQuantity(edited) && isQuantity(shown) && edited.unit === shown.unit;
      return numbersOf(sameUnit ? edited : shown)[0] ?? null;
    };
    return { type: entity.type, mass: number("mass"), density: number("density") };
  });

  protected setQuantities(values: Record<string, number>): void {
    const entity = this.world.selected();
    if (!entity) return;
    for (const [name, value] of Object.entries(values)) {
      const current = entity[name];
      const unit = isQuantity(current) ? current.unit : (fieldsOf(entity.type).find((f) => f.name === name)?.export_unit ?? "");
      this.world.edit(entity.id, name, { value, unit });
    }
  }

  protected select(id: string): void {
    this.world.selectedId.set(id);
    this.adding.set(null);
    this.blocked.set(null);
  }

  protected edit(row: Row, target: EventTarget | null): void {
    const id = this.world.selectedId();
    const field = target as HTMLInputElement;
    if (!id) return;
    if (row.editor === "text" || row.editor === "choice") return this.world.edit(id, row.name, field.value);
    if (row.editor === "flag") return this.world.edit(id, row.name, field.checked);
    const number = field.valueAsNumber;
    if (Number.isNaN(number)) return;
    this.world.edit(id, row.name, row.editor === "quantity" ? { value: number, unit: row.unit } : number);
  }

  protected numberOf(row: Row): number | null {
    if (isQuantity(row.value) && typeof row.value.value === "number") return row.value.value;
    return typeof row.value === "number" ? row.value : null;
  }

  protected entriesOf(row: Row): [string, unknown][] {
    return isPlainRecord(row.value) ? Object.entries(row.value) : [];
  }

  protected editEntry(row: Row, key: string, target: EventTarget | null): void {
    const number = (target as HTMLInputElement).valueAsNumber;
    if (!Number.isNaN(number)) this.setRecord(row, { ...(row.value as object), [key]: number });
  }

  protected removeEntry(row: Row, key: string): void {
    const { [key]: _, ...rest } = row.value as Record<string, unknown>;
    this.setRecord(row, rest);
  }

  protected addEntry(row: Row): void {
    const key = this.newSpecies().trim();
    if (!key) return;
    this.setRecord(row, { ...(row.value as object), [key]: 0 });
    this.newSpecies.set("");
  }

  private setRecord(row: Row, value: Record<string, unknown>): void {
    const id = this.world.selectedId();
    if (id) this.world.edit(id, row.name, value as EntityValue);
  }

  protected async remove(cascade: boolean): Promise<void> {
    const id = this.world.selectedId();
    if (!id) return;
    try {
      await this.world.remove(id, cascade);
      this.blocked.set(null);
    } catch (error) {
      if (error instanceof ApiError && error.code === "ENTITY_HAS_DEPENDENTS") {
        this.blocked.set(error.message);
      } else {
        this.world.failure.set(error as Error);
      }
    }
  }
}
