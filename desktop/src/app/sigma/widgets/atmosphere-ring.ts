import { Component, computed, inject, input } from "@angular/core";
import type { EntityValue } from "@src/api/types";
import { isPlainRecord } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { clamp, pt } from "../drawing";
import { COLOURS, gasName } from "../figures/atmosphere";
import { FigureDrag, type Drag } from "../figures/frame";
import type { Row } from "../rows";

const C = 70;
const R = 54;
const WIDTH = 16;
const NITROGEN = "n_2";

const arc = (from: number, to: number) => {
  const [a0, a1] = [-90 + from * 3.6, -90 + to * 3.6];
  const [o0, o1, i1, i0] = [pt(C, C, R + WIDTH / 2, a0), pt(C, C, R + WIDTH / 2, a1), pt(C, C, R - WIDTH / 2, a1), pt(C, C, R - WIDTH / 2, a0)];
  const large = to - from > 50 ? 1 : 0;
  return `M${o0.join(" ")}A${R + WIDTH / 2} ${R + WIDTH / 2} 0 ${large} 1 ${o1.join(" ")}L${i1.join(" ")}A${R - WIDTH / 2} ${R - WIDTH / 2} 0 ${large} 0 ${i0.join(" ")}Z`;
};

@Component({
  selector: "sh-atmosphere-ring",
  imports: [FigureDrag],
  template: `
    <div class="ring">
      <svg viewBox="0 0 140 140" width="140" height="140" role="img" aria-label="Atmosphere composition" shFigure #fig="figure" (dragged)="drag($event)">
        @for (s of segments(); track s.key) { <path [attr.d]="s.d" [style.fill]="s.fill" /> }
        @for (s of segments(); track s.key) {
          @if (s.key !== NITROGEN) { <circle class="handle" [attr.cx]="s.handle[0]" [attr.cy]="s.handle[1]" r="5" (pointerdown)="fig.grab($event, s.key)" /> }
        }
      </svg>
      <ul>
        @for (s of segments(); track s.key) {
          <li><i [style.background]="s.fill"></i>{{ s.name }}<span class="sh-pill">{{ fmt(s.share) }}<small>%</small></span></li>
        }
      </ul>
    </div>
  `,
  styles: `
    .ring { display: flex; align-items: center; gap: 16px; }
    svg { flex: none; touch-action: none; }
    .handle { fill: var(--ground); stroke: var(--accent); stroke-width: 1.5; cursor: grab; }
    ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; font-size: 13px; }
    li { display: flex; align-items: center; gap: 8px; }
    li i { width: 8px; height: 8px; border-radius: 50%; }
    li .sh-pill { margin-left: auto; }
  `,
})
export class AtmosphereRing {
  private readonly world = inject(WorldState);
  readonly row = input.required<Row>();
  protected readonly NITROGEN = NITROGEN;
  protected readonly fmt = (v: number) => formatNumber(v, 3);

  private readonly composition = computed(() => {
    const value = this.row().value;
    return isPlainRecord(value) ? (Object.entries(value).filter(([, v]) => typeof v === "number") as [string, number][]) : [];
  });

  protected readonly segments = computed(() => {
    const explicit = this.composition();
    const nitrogen = Math.max(0, 100 - explicit.reduce((sum, [, share]) => sum + share, 0));
    let start = 0;
    return [...explicit, [NITROGEN, nitrogen] as [string, number]].map(([key, share]) => {
      const from = start;
      start += share;
      return {
        key,
        share,
        from,
        name: gasName(key),
        fill: `var(--${COLOURS[key] ?? "ink-faint"})`,
        d: arc(from, from + share),
        handle: pt(C, C, R, -90 + (from + share) * 3.6),
      };
    });
  });

  protected drag({ handle, at }: Drag): void {
    const segment = this.segments().find((s) => s.key === handle);
    const nitrogen = this.segments().at(-1)!.share;
    if (!segment) return;
    const angle = (Math.atan2(at[1] - C, at[0] - C) * 180) / Math.PI + 90;
    const position = ((angle % 360) + 360) % 360 / 3.6;
    const share = Math.round(clamp(position - segment.from, 0, segment.share + nitrogen) * 100) / 100;
    this.world.edit(this.row().entityId, this.row().name, { ...Object.fromEntries(this.composition()), [handle]: share } as EntityValue);
  }
}
