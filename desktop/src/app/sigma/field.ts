import { Info } from "../shell/info";
import { Tip } from "../shell/tooltip";
import { Component, Injector, afterNextRender, computed, inject, input } from "@angular/core";
import type { EntityValue } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { Gauge, toneOf } from "../micro/gauge";
import { Select } from "../shell/select";
import { WatchState, ageLocked, newestSnapshot } from "../state/watch";
import { WorldState } from "../state/world";
import { share, valueAt } from "./drawing";
import { editNumbers } from "./figures/frame";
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
          <sh-number-pill [id]="key()" [value]="number()" [unit]="r.unit" [locked]="!!newest()" [above]="above()" [shTip]="newest() ? ageLocked(newest()!) : ''" (changed)="setNumber($event)" />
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
  `,
})
export class Field {
  private readonly world = inject(WorldState);
  private readonly watch = inject(WatchState);
  private readonly injector = inject(Injector);
  readonly row = input.required<Row>();
  protected readonly STEPS = STEPS;
  protected readonly ageLocked = ageLocked;

  protected readonly key = computed(() => `${this.row().entityId}-${this.row().name}`);
  protected readonly number = computed(() => {
    const value = this.row().value;
    const raw = isQuantity(value) ? value.value : value;
    return typeof raw === "number" ? raw : null;
  });
  protected readonly above = computed(() => (["mass", "semi_major_axis"].includes(this.row().name) ? 0 : -Infinity));
  protected readonly newest = computed(() => (this.row().name === "current_age" ? newestSnapshot(this.watch.fingerprint(), this.world.entities(), this.row().entityId) : null));
  protected readonly slider = computed(() => {
    const { span } = this.row();
    const n = this.number();
    return span && n !== null && (span.scale !== "log" || span.low > 0) ? Math.round(share(n, span) * STEPS) : null;
  });
  protected readonly tone = computed(() => toneOf(this.row().numbers, this.row().span));

  protected slid(target: EventTarget | null): void {
    const slider = target as HTMLInputElement;
    const span = this.row().span;
    if (span) this.setNumber(valueAt(slider.valueAsNumber / STEPS, span), true);
    afterNextRender(() => (slider.value = String(this.slider())), { injector: this.injector });
  }

  protected set(value: EntityValue): void {
    this.world.edit(this.row().entityId, { [this.row().name]: value });
  }

  protected setNumber(n: number, stops = false): void {
    const { entityId, name } = this.row();
    editNumbers(this.world, this.world.byId().get(entityId)!, { [name]: n }, stops);
  }
}
