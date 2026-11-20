import { Component, computed, input } from "@angular/core";
import { Gauge, toneOf } from "../micro/gauge";
import type { Row } from "./rows";

@Component({
  selector: "sh-readout",
  imports: [Gauge],
  template: `
    @let r = row();
    <div class="sh-readout" [class.lead]="lead()" [class.warn]="tone() !== ''" [title]="r.description ?? ''">
      <span class="sh-micro">{{ r.label }}</span>
      <span class="value" [class.sh-pill]="!lead() && !r.invalid" [class.unavailable]="r.invalid">{{ r.shown }}@if (r.unit) {<small>{{ r.unit }}</small>}</span>
      @if (r.span && r.numbers.length) {
        <sh-gauge [class]="tone()" [span]="r.span" [values]="r.numbers" [between]="r.band" />
      }
    </div>
  `,
  styles: `.unavailable { color: var(--ink-faint); font-size: 13px; } .value.sh-pill { justify-self: start; font-size: 13px; }`,
})
export class Readout {
  readonly row = input.required<Row>();
  readonly lead = input(false);
  protected readonly tone = computed(() => toneOf(this.row().numbers, this.row().span));
}
