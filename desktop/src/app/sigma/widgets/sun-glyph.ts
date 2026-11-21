import { Tip } from "../../shell/tooltip";
import { Component, computed, input } from "@angular/core";
import { clamp, pt } from "../drawing";

const EARTH_W_M2 = 1361;
const EARTH_R = 8;
const C = 22;

@Component({
  imports: [Tip],
  selector: "sh-sun-glyph",
  template: `
    <svg viewBox="0 0 44 44" width="44" height="44" role="img" [attr.aria-label]="label()" [shTip]="label()">
      <circle class="earth" [attr.cx]="C" [attr.cy]="C" [attr.r]="EARTH_R" />
      <circle class="sun" [attr.cx]="C" [attr.cy]="C" [attr.r]="r()" />
      @for (ray of rays(); track $index) { <path [attr.d]="ray" /> }
    </svg>
  `,
  styles: `
    svg { display: block; overflow: visible; }
    .sun { fill: var(--star); }
    .earth { fill: none; stroke: var(--ink-faint); stroke-dasharray: 2 2; }
    path { stroke: var(--star); stroke-width: 1.4; stroke-linecap: round; }
  `,
})
export class SunGlyph {
  readonly values = input<number[]>([]);
  protected readonly C = C;
  protected readonly EARTH_R = EARTH_R;
  private readonly ratio = computed(() => {
    const v = this.values();
    return v.length ? v.reduce((a, b) => a + b, 0) / v.length / EARTH_W_M2 : 0;
  });
  protected readonly r = computed(() => clamp(EARTH_R * Math.sqrt(this.ratio()), 2, 20));
  protected readonly rays = computed(() =>
    Array.from({ length: 8 }, (_, i) => `M${pt(C, C, this.r() + 2, i * 45).join(" ")}L${pt(C, C, this.r() + 5, i * 45).join(" ")}`),
  );
  protected readonly label = computed(() => `${this.ratio().toFixed(2)} × Earth's 1361 W/m²`);
}
