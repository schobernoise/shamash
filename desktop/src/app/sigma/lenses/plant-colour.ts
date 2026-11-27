import { Component, computed, input } from "@angular/core";
import type { Entity } from "@src/api/types";
import { numberOf } from "../drawing";
import { FIGURE_HOST, FigureDefs, FigureFit } from "../figures/frame";
import { lensData, type PlantColour } from "./lens-data";
import { Tip } from "../../shell/tooltip";

const [X0, X1, Y0, Y1] = [80, 600, 90, 420];
const [LOW, HIGH] = [380, 780];
const xOf = (nm: number) => X0 + ((nm - LOW) / (HIGH - LOW)) * (X1 - X0);

function curve(wavelengths: number[], values: number[], scale: number): string {
  return values.map((v, i) => `${i ? "L" : "M"}${xOf(wavelengths[i]).toFixed(1)} ${(Y1 - (v / scale) * (Y1 - Y0)).toFixed(1)}`).join("");
}

@Component({
  selector: "sh-plant-colour-figure",
  imports: [FigureDefs, FigureFit, Tip],
  styles: FIGURE_HOST,
  template: `
    <svg class="fig" viewBox="0 0 640 640" shFit role="img" aria-label="Plant color drawing">
      <defs shFigureDefs></defs>
      @if (view(); as v) {
        <path class="ln" [attr.d]="'M' + X0 + ' ' + Y1 + 'H' + X1 + 'M' + X0 + ' ' + Y1 + 'V' + Y0" />
        @for (tick of ticks; track tick) {
          <path class="dim" [attr.d]="'M' + x(tick) + ' ' + Y1 + 'v6'" />
          <text [attr.x]="x(tick)" [attr.y]="Y1 + 20" text-anchor="middle">{{ tick }}</text>
        }
        <text [attr.x]="X1 - 20" [attr.y]="Y1 + 40" text-anchor="end">wavelength · nm</text>
        <g class="svg-info" shTip="Curves scaled to the top of the atmosphere; reflectance 0 – 1.">
          <circle [attr.cx]="X1 - 6" [attr.cy]="Y1 + 36" r="6" />
          <text [attr.x]="X1 - 6" [attr.y]="Y1 + 39" text-anchor="middle">i</text>
        </g>
        <path [attr.d]="v.top" fill="none" stroke="var(--star)" stroke-width="1.5" stroke-dasharray="5 4" />
        <path [attr.d]="v.surface" fill="none" stroke="var(--ink)" stroke-width="1.5" />
        <path [attr.d]="v.photons" fill="none" stroke="var(--accent)" stroke-width="1" />
        <path [attr.d]="v.reflectance" fill="none" [attr.stroke]="v.colour" stroke-width="3" />
        @for (m of v.marks; track m.name) {
          <path class="dim dash" [attr.d]="'M' + m.x + ' ' + Y0 + 'V' + Y1" />
          <text [attr.x]="X1" [attr.y]="m.row" text-anchor="end">{{ m.name }} · {{ m.nm }} nm</text>
        }
        <rect x="80" y="470" width="60" height="60" [style.fill]="v.colour" class="ln" />
        <text class="note" x="156" y="494"><tspan class="name">leaves</tspan> · {{ v.colour }}</text>
      } @else {
        <text class="note" x="320" y="320" text-anchor="middle">computing the light…</text>
      }
    </svg>
  `,
})
export class PlantColourFigure {
  readonly biosphere = input.required<Entity>();
  protected readonly X0 = X0;
  protected readonly X1 = X1;
  protected readonly Y0 = Y0;
  protected readonly Y1 = Y1;
  protected readonly ticks = [400, 500, 600, 700];
  protected readonly x = xOf;
  private readonly data = lensData<PlantColour>("plant-colour", computed(() => this.biosphere().id));

  protected readonly view = computed(() => {
    const spectra = this.data();
    if (!spectra) return null;
    const e = this.biosphere();
    const w = spectra.wavelengths_nm;
    const top = Math.max(...spectra.top_of_atmosphere);
    const marks = (
      [
        ["photon peak", "photon_flux_peak", Y0 - 75],
        ["absorption", "pigment_absorption_peak", Y0 - 59],
        ["red edge", "red_edge_wavelength", Y0 - 43],
      ] as const
    ).flatMap(([name, key, row]) => {
      const nm = numberOf(e, key);
      return nm === null ? [] : [{ name, nm: Math.round(nm), x: xOf(Math.min(HIGH, Math.max(LOW, nm))), row }];
    });
    return {
      top: curve(w, spectra.top_of_atmosphere, top),
      surface: curve(w, spectra.surface, top),
      photons: curve(w, spectra.photon_flux, Math.max(...spectra.photon_flux)),
      reflectance: curve(w, spectra.leaf_reflectance, 1),
      colour: Array.isArray(e["plant_color"]) ? String(e["plant_color"][1]) : "var(--ink-faint)",
      marks,
    };
  });
}
