import { Component, computed, input } from "@angular/core";
import { Gauge, toneOf } from "../micro/gauge";
import type { Row } from "./rows";
import { DegreeDial } from "./widgets/degree-dial";
import { SunGlyph } from "./widgets/sun-glyph";

@Component({
  selector: "sh-readout",
  imports: [DegreeDial, Gauge, SunGlyph],
  template: `
    @let r = row();
    <div class="sh-readout" [class.lead]="lead()" [class.warn]="tone() !== ''" [title]="r.description ?? ''">
      <span class="sh-micro">{{ r.label }}</span>
      @if (r.name === "convection_degree" && !r.invalid) {
        <sh-degree-dial [value]="r.numbers[0] ?? null" />
      } @else {
        <span class="line">
          <span class="value" [class.sh-pill]="!lead() && !r.invalid" [class.unavailable]="r.invalid">{{ r.shown }}@if (r.unit) {<small>{{ r.unit }}</small>}</span>
          @if (r.name === "main_star_apparent_brightness" && r.numbers.length) { <sh-sun-glyph [values]="r.numbers" /> }
        </span>
      }
      @if (r.span && r.numbers.length) {
        <sh-gauge [class]="tone()" [span]="r.span" [values]="r.numbers" [between]="r.band" />
      }
    </div>
  `,
  styles: `.unavailable { color: var(--ink-faint); font-size: 13px; } .value.sh-pill { font-size: 13px; } .line { display: flex; align-items: center; gap: 10px; }`,
})
export class Readout {
  readonly row = input.required<Row>();
  readonly lead = input(false);
  protected readonly tone = computed(() => toneOf(this.row().numbers, this.row().span));
}
