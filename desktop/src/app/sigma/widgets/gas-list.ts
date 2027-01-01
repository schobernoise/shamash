import { Component, computed, inject, input } from "@angular/core";
import { fieldSpec } from "@src/api/generated/entities";
import type { EntityValue } from "@src/api/types";
import { isPlainRecord } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { Select } from "../../shell/select";
import { Tip } from "../../shell/tooltip";
import { WorldState } from "../../state/world";
import { clamp, live, share, valueAt } from "../drawing";
import { COLOURS, gasName, gasShare } from "../figures/atmosphere";
import { NumberPill } from "../number-pill";

const STEPS = 1000;
const SPAN = { low: 1e-4, high: 100, scale: "log", plausible: false } as const;
const KNOWN = fieldSpec("Atmosphere", "atm_composition")?.keys ?? [];
const WORDS: Record<string, string> = { water_vapor: "water vapor", o_2: "oxygen" };

const colourOf = (key: string) => `var(--${COLOURS[key] ?? "ink-faint"})`;
const nameOf = (key: string) => (KNOWN.includes(key) ? gasName(key) : key);

@Component({
  selector: "sh-gas-list",
  imports: [NumberPill, Select, Tip],
  template: `
    @if (!only()) {
      <div class="gas">
        <span class="name"><i [style.background]="NITROGEN"></i>N₂</span>
        <span class="rest">the rest</span>
        <span class="sh-pill">{{ nitrogen() }}<small>%</small></span>
      </div>
    }
    @for (gas of gases(); track gas.key) {
      <div class="gas">
        <span class="name">@if (!only()) {<i [style.background]="gas.colour"></i>}{{ gas.label }}</span>
        <input class="sh-slider" type="range" min="0" [max]="STEPS" [value]="gas.step" (input)="slid(gas.key, $event.target)" [attr.aria-label]="gas.label" />
        <sh-number-pill [value]="gas.share" unit="%" [label]="gas.label" (changed)="typed(gas.key, $event)" />
        @if (!only()) { <button class="remove" [attr.aria-label]="'Remove ' + gas.label" [shTip]="'Remove ' + gas.label" (click)="remove(gas.key)">×</button> }
      </div>
    }
    @if (!only()) {
      @if (offered().length > 1) { <sh-select [options]="offered()" value="" label="add a gas" (changed)="write($event, 0)" /> }
      <p class="sh-micro scale">%, log scale from 0.0001 to 100</p>
    }
  `,
  styles: `
    :host { display: grid; gap: 8px; font-size: 12px; container-type: inline-size; }
    .gas { display: grid; grid-template-columns: 84px 1fr minmax(112px, auto); align-items: center; gap: 8px; }
    .name { display: flex; align-items: center; gap: 8px; }
    .name i { flex: none; width: 8px; height: 8px; border-radius: 50%; }
    .rest { color: var(--ink-dim); }
    .rest + .sh-pill { justify-self: end; font-size: 13px; }
    .gas:has(.rest), .gas:has(.remove) { grid-template-columns: 52px 1fr minmax(112px, auto) 12px; }
    .remove { all: unset; cursor: pointer; text-align: center; color: var(--ink-dim); }
    .remove:hover { color: var(--bad); }
    .remove:focus-visible { outline: 1.5px solid var(--accent); }
    sh-number-pill { display: flex; }
    sh-number-pill ::ng-deep output { flex: 1; justify-content: flex-end; }
    .scale { margin: 0; }
    @container (max-width: 340px) {
      .gas { grid-template-columns: 1fr auto; gap: 2px 8px; }
      .gas:has(.rest), .gas:has(.remove) { grid-template-columns: auto 1fr auto 12px; }
      .gas input[type="range"] { grid-area: 2 / 1 / 3 / -1; }
      .gas:has(.remove) sh-number-pill { grid-column: 3; grid-row: 1; }
      .gas .remove { grid-column: 4; grid-row: 1; }
    }
  `,
})
export class GasList {
  private readonly world = inject(WorldState);
  readonly atmosphereId = input.required<string>();
  readonly only = input<string[] | null>(null);
  protected readonly STEPS = STEPS;
  protected readonly NITROGEN = colourOf("n_2");

  private readonly composition = computed<Record<string, unknown>>(() => {
    const entity = this.world.byId().get(this.atmosphereId());
    const value = entity ? live(this.world, entity)["atm_composition"] : null;
    return isPlainRecord(value) ? { ...value } : {};
  });
  protected readonly gases = computed(() => {
    const [composition, only] = [this.composition(), this.only()];
    return (only ?? Object.keys(composition)).map((key) => {
      const found = key in composition ? composition[key] : 0;
      const value = typeof found === "number" ? found : null;
      return { key, label: (only && WORDS[key]) || nameOf(key), colour: colourOf(key), share: value, step: value ? Math.round(share(value, SPAN) * STEPS) : 0 };
    });
  });
  protected readonly nitrogen = computed(() => formatNumber(this.roomFor("n_2"), 4));
  protected readonly offered = computed<[string, string][]>(() => [["", "add a gas"], ...KNOWN.filter((key) => !(key in this.composition())).map((key): [string, string] => [key, gasName(key)])]);

  protected slid(key: string, target: EventTarget | null): void {
    const slider = target as HTMLInputElement;
    this.write(key, gasShare(valueAt(Number(slider.value) / STEPS, SPAN), this.roomFor(key)));
    slider.value = String(this.gases().find((gas) => gas.key === key)!.step);
  }

  protected typed(key: string, value: number): void {
    this.write(key, clamp(value, 0, this.roomFor(key)));
  }

  protected write(key: string, value: number): void {
    this.world.edit(this.atmosphereId(), { atm_composition: { ...this.composition(), [key]: value } as EntityValue });
  }

  protected remove(key: string): void {
    const { [key]: _, ...rest } = this.composition();
    this.world.edit(this.atmosphereId(), { atm_composition: rest as EntityValue });
  }

  private roomFor(key: string): number {
    const others = Object.entries(this.composition()).reduce((sum, [k, v]) => (k === key || typeof v !== "number" ? sum : sum + v), 0);
    return Math.max(0, Number((100 - others).toFixed(6)));
  }
}
