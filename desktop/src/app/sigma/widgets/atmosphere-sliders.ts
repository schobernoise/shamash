import { Component, computed, inject, input } from "@angular/core";
import { unitOf } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { live, numberOf, share, spanOf, valueAt } from "../drawing";
import { dragNumbers, editNumbers } from "../figures/frame";
import { NumberPill } from "../number-pill";
import { GasList } from "./gas-list";

const STEPS = 1000;

@Component({
  selector: "sh-atmosphere-sliders",
  imports: [GasList, NumberPill],
  template: `
    @if (state(); as s) {
      <div class="slider">
        <span class="name">pressure</span>
        <input class="sh-slider" type="range" min="0" [max]="STEPS" [value]="s.pressureStep" (input)="setPressure($event.target)" aria-label="pressure" />
        <sh-number-pill [value]="s.pressure" [unit]="s.pressureUnit" label="pressure" (changed)="typePressure($event)" />
      </div>
      <sh-gas-list [atmosphereId]="atmosphereId()" [only]="gases()" />
    }
  `,
  styles: `
    :host { display: grid; gap: 8px; font-size: 12px; container-type: inline-size; }
    .slider { display: grid; grid-template-columns: 84px 1fr minmax(112px, auto); align-items: center; gap: 8px; }
    sh-number-pill { display: flex; }
    sh-number-pill ::ng-deep output { flex: 1; justify-content: flex-end; }
    @container (max-width: 340px) {
      .slider { grid-template-columns: 1fr auto; gap: 2px 8px; }
      .slider input[type="range"] { grid-area: 2 / 1 / 3 / 3; }
    }
  `,
})
export class AtmosphereSliders {
  private readonly world = inject(WorldState);
  readonly atmosphereId = input.required<string>();
  readonly gases = input.required<string[]>();
  protected readonly STEPS = STEPS;

  private readonly entity = computed(() => this.world.byId().get(this.atmosphereId()));

  protected readonly state = computed(() => {
    const entity = this.entity();
    if (!entity) return null;
    const e = live(this.world, entity);
    const pressure = numberOf(e, "atmospheric_pressure") ?? 0;
    const span = spanOf(e, "atmospheric_pressure");
    return {
      pressure,
      pressureUnit: unitOf(entity["atmospheric_pressure"]),
      pressureStep: span ? Math.round(share(pressure, span) * STEPS) : 0,
    };
  });

  protected setPressure(target: EventTarget | null): void {
    const e = this.entity();
    const span = e ? spanOf(e, "atmospheric_pressure") : null;
    if (!e || !span) return;
    dragNumbers(this.world, e, { atmospheric_pressure: valueAt(Number((target as HTMLInputElement).value) / STEPS, span) });
  }

  protected typePressure(value: number): void {
    editNumbers(this.world, this.entity()!, { atmospheric_pressure: Math.max(0, value) });
  }
}
