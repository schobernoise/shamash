import { Info } from "../shell/info";
import { Tip } from "../shell/tooltip";
import { Component, computed, input } from "@angular/core";
import { Gauge, toneOf } from "../micro/gauge";
import type { Row } from "./rows";
import { DegreeDial } from "./widgets/degree-dial";
import { SunGlyph } from "./widgets/sun-glyph";

const COLOUR_FIELDS = ["star_color", "sky_color", "plant_color"];
const DARK_TEXT = "#1c1d1f";
const LIGHT_TEXT = "#f5f4f1";

@Component({
  selector: "sh-readout",
  imports: [Tip, Info, DegreeDial, Gauge, SunGlyph],
  template: `
    @let r = row();
    <div class="sh-readout" [class.lead]="lead()" [class.warn]="tone() !== ''">
      <span class="sh-micro">{{ r.label }}@if (r.description) {<sh-info [text]="r.description" [docs]="r.docs" />}</span>
      @if (r.name === "convection_degree" && !r.invalid) {
        <sh-degree-dial [value]="r.numbers[0] ?? null" />
      } @else {
        <span class="line">
          <span class="value" [class.sh-pill]="!lead() && !r.invalid" [class.unavailable]="r.invalid" [class.swatch]="!!swatch()" [style.background]="swatch()?.background" [style.color]="swatch()?.text">{{ r.shown }}@if (r.unit) {<small>{{ r.unit }}</small>}</span>
          @if (r.name === "main_star_apparent_brightness" && r.numbers.length) { <sh-sun-glyph [values]="r.numbers" /> }
        </span>
      }
      @if (r.span && r.numbers.length) {
        <sh-gauge [class]="tone()" [span]="r.span" [values]="r.numbers" [between]="r.band" />
      }
    </div>
  `,
  styles: `.unavailable { color: var(--ink-faint); font-size: 13px; } .value.sh-pill { font-size: 13px; } .value.swatch { box-shadow: inset 0 0 0 1px var(--hair); } .line { display: flex; align-items: center; gap: 10px; }`,
})
export class Readout {
  readonly row = input.required<Row>();
  readonly lead = input(false);
  protected readonly tone = computed(() => toneOf(this.row().numbers, this.row().span));
  protected readonly swatch = computed(() => {
    const hex = COLOUR_FIELDS.includes(this.row().name) ? this.row().shown.match(/#[0-9a-f]{6}/i)?.[0] : undefined;
    if (!hex) return null;
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    return { background: hex, text: 0.299 * r + 0.587 * g + 0.114 * b > 140 ? DARK_TEXT : LIGHT_TEXT };
  });
}
