import { Component, computed, inject, input } from "@angular/core";
import type { EntityValue } from "@src/api/types";
import { isPlainRecord } from "@src/api/types";
import { formatNumber, unitOf } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { live, numberOf, share, spanOf, valueAt } from "../drawing";
import { gasShare } from "../figures/atmosphere";
import { dragNumbers } from "../figures/frame";

const STEPS = 1000;
const GASES: { key: string; label: string; low: number; high: number }[] = [
  { key: "co_2", label: "CO₂", low: 1e-4, high: 100 },
  { key: "water_vapor", label: "water vapor", low: 1e-3, high: 10 },
];

@Component({
  selector: "sh-atmosphere-sliders",
  template: `
    @if (state(); as s) {
      <label>
        <span class="name">pressure</span>
        <input class="sh-slider" type="range" min="0" [max]="STEPS" [value]="s.pressureStep" (input)="setPressure($event.target)" aria-label="pressure" />
        <span class="sh-pill">{{ fmt(s.pressure) }}<small>{{ s.pressureUnit }}</small></span>
      </label>
      @for (gas of s.gases; track gas.key) {
        <label>
          <span class="name">{{ gas.label }}</span>
          <input class="sh-slider" type="range" min="0" [max]="STEPS" [value]="gas.step" (input)="setGas(gas.key, $event.target)" [attr.aria-label]="gas.label" />
          <span class="sh-pill">{{ fmt(gas.share) }}<small>%</small></span>
        </label>
      }
    }
  `,
  styles: `
    :host { display: grid; gap: 8px; font-size: 12px; }
    label { display: grid; grid-template-columns: 84px 1fr auto; align-items: center; gap: 8px; }
    .sh-pill { min-width: 9ch; justify-content: flex-end; }
  `,
})
export class AtmosphereSliders {
  private readonly world = inject(WorldState);
  readonly atmosphereId = input.required<string>();
  protected readonly STEPS = STEPS;
  protected readonly fmt = (v: number) => formatNumber(v, 3);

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
    const composition = this.composition();
    const others = Object.entries(composition).reduce((sum, [k, v]) => (k === key ? sum : sum + v), 0);
    const wanted = gas.low * (gas.high / gas.low) ** (Number((target as HTMLInputElement).value) / STEPS);
    const value = gasShare(wanted, 100 - others);
    this.world.edit(this.atmosphereId(), { atm_composition: { ...composition, [key]: value } as EntityValue });
  }
}
