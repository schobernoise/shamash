import { Component, computed, inject, input } from "@angular/core";
import type { Entity } from "@src/api/types";
import { formatNumber, labelOf } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { meanOf, numberOf } from "../drawing";
import { FIGURE_HOST, FigureDefs, FigureFit } from "../figures/frame";

const [PX, PY, PR] = [250, 300, 80];
const ORBIT = 230;
const fmt = (v: number | null, d = 3) => (v === null ? "—" : formatNumber(v, d));

@Component({
  selector: "sh-tides-figure",
  imports: [FigureDefs, FigureFit],
  styles: FIGURE_HOST,
  template: `
    @let v = view();
    <svg class="fig" viewBox="0 0 640 640" shFit role="img" aria-label="Tides drawing">
      <defs shFigureDefs></defs>
      <circle [attr.cx]="PX" [attr.cy]="PY" [attr.r]="ORBIT" class="faint dash" />
      <ellipse [attr.cx]="PX" [attr.cy]="PY" [attr.rx]="PR + v.bulge" [attr.ry]="PR - v.bulge / 3" fill="var(--m-hydrosphere)" opacity="0.35" />
      <g class="day">
        <circle [attr.cx]="PX" [attr.cy]="PY" [attr.r]="PR" class="paper" />
        <circle [attr.cx]="PX" [attr.cy]="PY" [attr.r]="PR" class="ln15" />
        <circle [attr.cx]="PX + ORBIT" [attr.cy]="PY" r="16" class="paper" />
        <circle [attr.cx]="PX + ORBIT" [attr.cy]="PY" r="16" class="ln15" />
      </g>
      <text class="note" [attr.x]="PX" [attr.y]="PY + PR + 40" text-anchor="middle">{{ v.planet }}</text>
      <text class="note" [attr.x]="PX + ORBIT" [attr.y]="PY + 44" text-anchor="middle">{{ v.moon }}</text>
      <path class="dim" [attr.d]="'M' + (PX + PR + v.bulge) + ' ' + PY + 'L' + (PX + PR + 40) + ' ' + (PY - 120)" />
      <text class="note" [attr.x]="PX + PR + 44" [attr.y]="PY - 98">
        <tspan class="name" [attr.dy]="v.period === null ? 0 : '-1.3em'">tidal range</tspan> {{ fmt(v.range) }} m
        @if (v.period !== null) { <tspan [attr.x]="PX + PR + 44" dy="1.3em">high tide every {{ fmt(v.period) }} h</tspan> }
      </text>
      <text class="note" x="60" y="520">{{ fmt(v.months, 4) }} months a year</text>
      @for (bar of v.bars; track bar.label; let i = $index) {
        <rect x="60" [attr.y]="550 + i * 26" [attr.width]="bar.width" height="10" [attr.fill]="i ? 'var(--star)' : 'var(--m-hydrosphere)'" />
        <text [attr.x]="70 + bar.width" [attr.y]="559 + i * 26">{{ bar.label }} {{ fmt(bar.value) }}</text>
      }
    </svg>
  `,
})
export class TidesFigure {
  private readonly world = inject(WorldState);
  readonly moon = input.required<Entity>();
  protected readonly PX = PX;
  protected readonly PY = PY;
  protected readonly PR = PR;
  protected readonly ORBIT = ORBIT;
  protected readonly fmt = fmt;

  protected readonly view = computed(() => {
    const moon = this.moon();
    const planet = this.world.byId().get(String(moon["parent_planet"]));
    const range = meanOf(moon, "tidal_range_on_planet");
    const periodS = numberOf(moon, "main_planet_tidal_period");
    const forces = [
      ["tidal_force_on_planet", moon],
      ["main_star_tidal_forces", planet],
    ] as const;
    const values = forces.map(([key, entity]) => (entity ? meanOf(entity, key) : null));
    const largest = Math.max(...values.map((v) => v ?? 0), 1e-30);
    return {
      planet: planet ? String(planet["name"] || planet.id) : "",
      moon: String(moon["name"] || moon.id),
      range,
      period: periodS === null ? null : periodS / 3600,
      months: numberOf(moon, "months_per_year"),
      bulge: range === null ? 6 : Math.min(40, 6 + Math.log10(1 + range) * 14),
      bars: forces.map(([key], i) => ({ label: labelOf(key), value: values[i], width: 8 + ((values[i] ?? 0) / largest) * 360 })),
    };
  });
}
