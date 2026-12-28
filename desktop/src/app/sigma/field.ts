import { Info } from "../shell/info";
import { Tip } from "../shell/tooltip";
import { Component, computed, inject, input, signal } from "@angular/core";
import type { EntityValue } from "@src/api/types";
import { isPlainRecord, isQuantity } from "@src/api/types";
import { Gauge, toneOf } from "../micro/gauge";
import { Select } from "../shell/select";
import { WatchState, ageLocked, newestSnapshot } from "../state/watch";
import { WorldState } from "../state/world";
import { share, valueAt } from "./drawing";
import { NumberPill } from "./number-pill";
import type { Row } from "./rows";

const STEPS = 1000;

@Component({
  selector: "sh-field",
  imports: [Tip, Info, Gauge, NumberPill, Select],
  template: `
    @let r = row();
    <div class="sh-field" [class.invalid]="r.invalid">
      <header>
        <label class="sh-micro" [for]="key()">{{ r.label }}@if (r.description) {<sh-info [text]="r.description" [docs]="r.docs" />}</label>
        @if (r.editor === "quantity" || r.editor === "number") {
          <sh-number-pill [id]="key()" [value]="number()" [unit]="r.unit" [locked]="!!newest()" [shTip]="newest() ? ageLocked(newest()!) : ''" (changed)="setNumber($event)" />
        }
      </header>
      @switch (r.editor) {
        @case ("quantity") {
          @if (slider() !== null) {
            <input class="sh-slider" type="range" min="0" [max]="STEPS" [value]="slider()" [disabled]="!!newest()" (input)="slid($event.target)" [attr.aria-label]="r.label" />
          }
        }
        @case ("number") {
          @if (slider() !== null) {
            <input class="sh-slider" type="range" min="0" [max]="STEPS" [value]="slider()" [disabled]="!!newest()" (input)="slid($event.target)" [attr.aria-label]="r.label" />
          }
        }
        @case ("text") {
          <input class="text" type="text" [id]="key()" [value]="r.value ?? ''" (input)="set($any($event.target).value)" />
        }
        @case ("choice") {
          <sh-select [options]="r.choices" [value]="$any(r.value)" [label]="r.label" (changed)="set($event)" />
        }
        @case ("flag") {
          <input type="checkbox" class="switch" [id]="key()" [checked]="r.value" (change)="set($any($event.target).checked)" />
        }
        @case ("record") {
          <div class="record">
            @for (entry of entries(); track entry[0]) {
              <span class="sh-micro">{{ entry[0] }}</span>
              <input type="number" step="any" [value]="entry[1]" (input)="editEntry(entry[0], $event.target)" />
              <button class="remove" shTip="remove" (click)="removeEntry(entry[0])">×</button>
            }
            <input class="species" type="text" placeholder="species" [value]="species()" (input)="species.set($any($event.target).value)" (keydown.enter)="addEntry()" />
            <button class="remove" shTip="add" (click)="addEntry()">+</button>
          </div>
        }
        @default {
          <span class="sh-pill">{{ r.shown }}</span>
        }
      }
      @if (r.span && r.numbers.length && slider() === null) {
        <sh-gauge [class]="tone()" [span]="r.span" [values]="r.numbers" />
      }
    </div>
  `,
  styles: `
    header label { flex: 1; }
    .text { font: inherit; font-size: 13px; color: var(--on-field); background: var(--field); border: none; border-radius: 3px; padding: 5px 12px; box-shadow: var(--shadow-press); }
    .invalid .sh-micro { color: var(--bad); }
    .record { display: grid; grid-template-columns: 1fr auto auto; gap: 4px 8px; align-items: center; }
    .record input { font: inherit; color: var(--ink); background: none; border: none; border-bottom: var(--hairline) solid var(--hair-strong); width: 100%; }
    .remove { all: unset; cursor: pointer; color: var(--ink-dim); padding: 0 4px; }
    .remove:hover { color: var(--accent-ink); }
  `,
})
export class Field {
  private readonly world = inject(WorldState);
  private readonly watch = inject(WatchState);
  readonly row = input.required<Row>();
  protected readonly STEPS = STEPS;
  protected readonly species = signal("");
  protected readonly ageLocked = ageLocked;

  protected readonly key = computed(() => `${this.row().entityId}-${this.row().name}`);
  protected readonly number = computed(() => {
    const value = this.row().value;
    const raw = isQuantity(value) ? value.value : value;
    return typeof raw === "number" ? raw : null;
  });
  protected readonly newest = computed(() => (this.row().name === "current_age" ? newestSnapshot(this.watch.fingerprint(), this.world.entities(), this.row().entityId) : null));
  protected readonly slider = computed(() => {
    const { span } = this.row();
    const n = this.number();
    return span && n !== null && (span.scale !== "log" || span.low > 0) ? Math.round(share(n, span) * STEPS) : null;
  });
  protected readonly tone = computed(() => toneOf(this.row().numbers, this.row().span));
  protected readonly entries = computed(() => (isPlainRecord(this.row().value) ? Object.entries(this.row().value as object) : []));

  protected slid(target: EventTarget | null): void {
    const span = this.row().span;
    if (span) this.setNumber(valueAt((target as HTMLInputElement).valueAsNumber / STEPS, span));
  }

  protected set(value: EntityValue): void {
    this.world.edit(this.row().entityId, { [this.row().name]: value });
  }

  protected setNumber(n: number): void {
    const { editor, unit } = this.row();
    this.set(editor === "quantity" ? { value: n, unit } : n);
  }

  protected editEntry(key: string, target: EventTarget | null): void {
    const n = (target as HTMLInputElement).valueAsNumber;
    if (!Number.isNaN(n)) this.set({ ...(this.row().value as object), [key]: n } as EntityValue);
  }

  protected removeEntry(key: string): void {
    const { [key]: _, ...rest } = this.row().value as Record<string, unknown>;
    this.set(rest as EntityValue);
  }

  protected addEntry(): void {
    const key = this.species().trim();
    if (!key) return;
    this.set({ ...(this.row().value as object), [key]: 0 } as EntityValue);
    this.species.set("");
  }
}
