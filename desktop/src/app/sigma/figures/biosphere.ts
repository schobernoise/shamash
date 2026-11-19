import { Component, computed, inject, input } from "@angular/core";
import type { Entity } from "@src/api/types";
import { WorldState } from "../../state/world";
import { nameOf } from "../model";
import { numberOf } from "../drawing";
import { FIGURE_HOST, FigureDefs } from "./frame";

const LOW_NM = 380;
const HIGH_NM = 800;
const X0 = 60;
const X1 = 580;
const SPECTRUM: [number, string][] = [
  [380, "#4b0082"], [440, "#3b3bff"], [490, "#00b4ff"], [510, "#00d26a"], [580, "#ffe600"], [645, "#ff2a00"], [700, "#a30000"], [800, "#2a0000"],
];

const xOf = (nm: number) => X0 + ((nm - LOW_NM) / (HIGH_NM - LOW_NM)) * (X1 - X0);

@Component({
  selector: "sh-biosphere-figure",
  imports: [FigureDefs],
  styles: FIGURE_HOST,
  template: `
    @let f = figure();
    <svg class="fig" viewBox="0 0 640 640" role="img" aria-label="Biosphere drawing">
      <defs shFigureDefs></defs>
      <defs>
        <linearGradient id="spectrum" x1="0" x2="1" y1="0" y2="0">
          @for (stop of stops; track stop.offset) { <stop [attr.offset]="stop.offset" [attr.stop-color]="stop.colour" /> }
        </linearGradient>
      </defs>
      @for (leaf of leaves; track $index) {
        <path [attr.d]="leaf" [style.fill]="f.colour" class="ln" />
      }
      <text class="note" x="90" y="440">leaves under {{ f.star }} · {{ f.type }} photosynthesis</text>
      <rect [attr.x]="X0" y="480" [attr.width]="X1 - X0" height="26" fill="url(#spectrum)" />
      <rect [attr.x]="X0" y="480" [attr.width]="X1 - X0" height="26" class="ln" fill="none" />
      @for (m of f.marks; track m.name) {
        <path class="ln15" [attr.d]="'M' + m.x + ' 472V516'" />
        <text [attr.x]="m.x" [attr.y]="m.row" text-anchor="middle">{{ m.name }} · {{ m.nm }} nm</text>
      }
      <text [attr.x]="X0" y="530">380 nm</text>
      <text [attr.x]="X1" y="530" text-anchor="end">800 nm</text>
    </svg>
  `,
})
export class BiosphereFigure {
  private readonly world = inject(WorldState);
  readonly entity = input.required<Entity>();
  protected readonly X0 = X0;
  protected readonly X1 = X1;
  protected readonly stops = SPECTRUM.map(([nm, colour]) => ({ offset: (nm - LOW_NM) / (HIGH_NM - LOW_NM), colour }));
  protected readonly leaves = Array.from({ length: 50 }, (_, i) => {
    const [x, y] = [90 + (i % 10) * 48, 90 + Math.floor(i / 10) * 66];
    return `M${x} ${y + 26}c-12 -8 -12 -24 0 -32 12 8 12 24 0 32zM${x} ${y + 26}v-24`;
  });

  protected readonly figure = computed(() => {
    const e = this.entity();
    const byId = this.world.byId();
    const body = byId.get(String(e["parent_moon_or_planet"]));
    const star = body ? byId.get(String(body["parent_star"] ?? "")) : undefined;
    const marks = (
      [
        ["photon peak", "photon_flux_peak", 560],
        ["absorption", "pigment_absorption_peak", 580],
        ["red edge", "red_edge_wavelength", 600],
      ] as const
    ).flatMap(([name, key, row]) => {
      const nm = numberOf(e, key);
      return nm === null ? [] : [{ name, nm: Math.round(nm), x: xOf(Math.min(HIGH_NM, Math.max(LOW_NM, nm))), row }];
    });
    return {
      colour: Array.isArray(e["plant_color"]) ? String(e["plant_color"][1]) : "none",
      star: star ? nameOf(star) : "its star",
      type: typeof e["photosynthesis_type"] === "string" ? e["photosynthesis_type"] : "",
      marks,
    };
  });
}
