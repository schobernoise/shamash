import { Component, computed, inject, input } from "@angular/core";
import { referencesOf } from "@src/api/generated/entities";
import type { Entity } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { WorldState } from "../state/world";
import { live, numberOf, share, spanOf } from "./drawing";

const x = (t: number) => 8 + t * 984;
const ROWS = [24, 58];
const CHAR_WIDTH = 9;
const LABEL_GAP = 10;

function placeLabels<T extends { name: string; x: number }>(references: T[]): (T & { y: number; shown: boolean })[] {
  const rightEdge = ROWS.map(() => -Infinity);
  return [...references]
    .sort((a, b) => a.x - b.x)
    .map((ref) => {
      const half = (ref.name.length * CHAR_WIDTH) / 2;
      const row = rightEdge.findIndex((edge) => ref.x - half >= edge + LABEL_GAP);
      if (row === -1) return { ...ref, y: ROWS[0], shown: false };
      rightEdge[row] = ref.x + half;
      return { ...ref, y: ROWS[row], shown: true };
    });
}

@Component({
  selector: "sh-mass-strip",
  template: `
    @if (strip(); as s) {
      <div class="strip">
        <svg viewBox="0 0 1000 78" aria-label="Mass compared">
          <path d="M8 40H992" stroke="var(--hair-strong)" />
          @for (tick of s.ticks; track tick.x) {
            <path [attr.d]="'M' + tick.x + ' 36v8'" stroke="var(--hair-strong)" />
            @if (tick.shown) { <text [attr.x]="tick.x" y="74" text-anchor="middle">{{ tick.label }}</text> }
          }
          @for (ref of s.references; track ref.name) {
            <g class="pick" [class.dropped]="!ref.shown" (click)="pick(ref)">
              <rect [attr.x]="ref.x - 5" y="8" width="10" height="52" fill="transparent" />
              <path [attr.d]="ref.y < 40 ? 'M' + ref.x + ' 30v10' : 'M' + ref.x + ' 40v8'" stroke="var(--ink-dim)" />
              <text [attr.x]="ref.x" [attr.y]="ref.y" text-anchor="middle">{{ ref.name }}</text>
            </g>
          }
          <path [attr.d]="'M' + s.at + ' 26v18'" stroke="var(--accent)" stroke-width="3" />
          <text x="992" y="74" text-anchor="end">{{ s.unit }}</text>
        </svg>
      </div>
    }
  `,
  styles: `
    .strip svg { height: auto; }
    .strip text { font-size: 13px; }
    .pick { cursor: pointer; }
    .pick:hover text { fill: var(--accent-ink); }
    .pick.dropped text { opacity: 0; }
    .pick.dropped:hover text { opacity: 1; }
  `,
})
export class MassStrip {
  private readonly world = inject(WorldState);
  readonly entity = input.required<Entity>();

  protected readonly strip = computed(() => {
    const e = live(this.world, this.entity());
    const span = spanOf(e, "mass");
    const mass = numberOf(e, "mass");
    if (!span || mass === null || span.scale !== "log") return null;
    const decades = [];
    for (let p = Math.ceil(Math.log10(span.low)); p <= Math.floor(Math.log10(span.high)); p++) decades.push(10 ** p);
    const unit = isQuantity(e["mass"]) ? e["mass"].unit : "";
    const unitLeft = 992 - unit.length * CHAR_WIDTH - LABEL_GAP;
    return {
      unit,
      at: x(share(mass, span)),
      ticks: decades.map((v) => {
        const label = formatNumber(v, 3);
        const tickX = x(share(v, span));
        return { x: tickX, label, shown: tickX + (label.length * CHAR_WIDTH) / 2 < unitLeft };
      }),
      references: placeLabels(
        referencesOf(e.type)
          .filter((r) => r.mass >= span.low && r.mass <= span.high)
          .map((r) => ({ ...r, x: x(share(r.mass, span)) })),
      ),
    };
  });

  protected pick(reference: { mass: number; density?: number }): void {
    const e = live(this.world, this.entity());
    for (const [name, value] of [["mass", reference.mass], ["density", reference.density]] as const) {
      const current = e[name];
      if (value !== undefined && isQuantity(current)) this.world.edit(e.id, name, { value, unit: current.unit });
    }
  }
}
