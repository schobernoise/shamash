import { Component, computed, inject, input } from "@angular/core";
import type { EntityValue } from "@src/api/types";
import { isPlainRecord } from "@src/api/types";
import { unitOf } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { clamp, live, numberOf, share, spanOf, valueAt } from "../drawing";
import { gasShare } from "../figures/atmosphere";
import { dragNumbers, editNumbers } from "../figures/frame";
import { NumberPill } from "../number-pill";

const STEPS = 1000;
const GASES: { key: string; label: string; low: number; high: number }[] = [
  { key: "co_2", label: "CO₂", low: 1e-4, high: 100 },
  { key: "water_vapor", label: "water vapor", low: 1e-3, high: 10 },
];

@Component({
  selector: "sh-atmosphere-sliders",
  imports: [NumberPill],
  template: `
    @if (state(); as s) {
      <div class="slider">
        <span class="name">pressure</span>
        <input class="sh-slider" type="range" min="0" [max]="STEPS" [value]="s.pressureStep" (input)="setPressure($event.target)" aria-label="pressure" />
        <sh-number-pill [value]="s.pressure" [unit]="s.pressureUnit" label="pressure" (changed)="typePressure($event)" />
      </div>
      @for (gas of s.gases; track gas.key) {
        <div class="slider">
          <span class="name">{{ gas.label }}</span>
          <input class="sh-slider" type="range" min="0" [max]="STEPS" [value]="gas.step" (input)="setGas(gas.key, $event.target)" [attr.aria-label]="gas.label" />
          <sh-number-pill [value]="gas.share" unit="%" [label]="gas.label" (changed)="typeGas(gas.key, $event)" />
        </div>
      }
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
  protected readonly STEPS = STEPS;

  private readonly entity = computed(() => this.world.byId().get(this.atmosphereId()));

  private composition(): Record<string, number> {
    const e = this.entity();
    const value = e ? live(this.world, e)["atm_composition"] : null;
    return isPlainRecord(value) ? (Object.fromEntries(Object.entries(value).filter(([, v]) => typeof v === "number")) as Record<string, number>) : {};
  }

  protected readonly state = computed(() => {
    const entity = this.entity();
    if (!entity) return null;
    const e = live(this.world, entity);
    const pressure = numberOf(e, "atmospheric_pressure") ?? 0;
    const span = spanOf(e, "atmospheric_pressure");
    const composition = this.composition();
    return {
      pressure,
      pressureUnit: unitOf(entity["atmospheric_pressure"]),
      pressureStep: span ? Math.round(share(pressure, span) * STEPS) : 0,
      gases: GASES.map((gas) => {
        const value = composition[gas.key] ?? 0;
        const step = value > 0 ? Math.round((Math.log(Math.max(value, gas.low) / gas.low) / Math.log(gas.high / gas.low)) * STEPS) : 0;
        return { ...gas, share: value, step };
      }),
    };
  });

  protected setPressure(target: EventTarget | null): void {
    const e = this.entity();
    const span = e ? spanOf(e, "atmospheric_pressure") : null;
    if (!e || !span) return;
    dragNumbers(this.world, e, { atmospheric_pressure: valueAt(Number((target as HTMLInputElement).value) / STEPS, span) });
  }

  protected setGas(key: string, target: EventTarget | null): void {
    const gas = GASES.find((g) => g.key === key)!;
    const wanted = gas.low * (gas.high / gas.low) ** (Number((target as HTMLInputElement).value) / STEPS);
    this.writeGas(key, gasShare(wanted, this.roomFor(key)));
  }

  protected typePressure(value: number): void {
    editNumbers(this.world, this.entity()!, { atmospheric_pressure: Math.max(0, value) });
  }

  protected typeGas(key: string, share: number): void {
    this.writeGas(key, clamp(share, 0, this.roomFor(key)));
  }

  private roomFor(key: string): number {
    const others = Object.entries(this.composition()).reduce((sum, [k, v]) => (k === key ? sum : sum + v), 0);
    return Math.max(0, Number((100 - others).toFixed(6)));
  }

  private writeGas(key: string, share: number): void {
    this.world.edit(this.atmosphereId(), { atm_composition: { ...this.composition(), [key]: share } as EntityValue });
  }
}
