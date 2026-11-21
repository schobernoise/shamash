import { Component, computed, input } from "@angular/core";
import { clamp, pt } from "../drawing";

const LOW = 1;
const HIGH = 10;
const CX = 60;
const CY = 58;
const R = 46;

@Component({
  selector: "sh-degree-dial",
  template: `
    <svg viewBox="0 0 120 66" width="120" height="66" role="img" [attr.aria-label]="'degree ' + value()">
      @for (tick of ticks; track tick.n) {
        <path [attr.d]="tick.d" [class.major]="tick.n === LOW || tick.n === HIGH" />
      }
      <path class="needle" [attr.d]="needle()" />
      <text [attr.x]="CX" [attr.y]="CY - 4" text-anchor="middle">{{ value() ?? "—" }}</text>
    </svg>
  `,
  styles: `
    svg { display: block; overflow: visible; }
    path { stroke: var(--ink-dim); stroke-width: 1; stroke-linecap: round; }
    path.major { stroke: var(--ink); }
    .needle { stroke: var(--accent); stroke-width: 3; }
    text { fill: var(--ink); font: 300 22px var(--font-ui); }
  `,
})
export class DegreeDial {
  readonly value = input<number | null>(null);
  protected readonly CX = CX;
  protected readonly CY = CY;
  protected readonly LOW = LOW;
  protected readonly HIGH = HIGH;
  protected readonly ticks = Array.from({ length: HIGH - LOW + 1 }, (_, i) => {
    const angle = 180 + (i / (HIGH - LOW)) * 180;
    return { n: LOW + i, d: `M${pt(CX, CY, R, angle).join(" ")}L${pt(CX, CY, R + 7, angle).join(" ")}` };
  });
  protected readonly needle = computed(() => {
    const v = clamp(this.value() ?? LOW, LOW, HIGH);
    const angle = 180 + ((v - LOW) / (HIGH - LOW)) * 180;
    return `M${pt(CX, CY, R - 14, angle).join(" ")}L${pt(CX, CY, R + 9, angle).join(" ")}`;
  });
}
