import { Component, computed, inject, input } from "@angular/core";
import { referencesOf } from "@src/api/generated/entities";
import type { Entity } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { WorldState } from "../state/world";
import { live, numberOf, share, spanOf } from "./drawing";

const x = (t: number) => 8 + t * 984;

@Component({
  selector: "sh-mass-strip",
  template: `
    @if (strip(); as s) {
      <div class="strip">
        <svg viewBox="0 0 1000 60" aria-label="Mass compared">
          <path d="M8 40H992" stroke="var(--hair-strong)" />
          @for (tick of s.ticks; track tick.x) {
            <path [attr.d]="'M' + tick.x + ' 36v8'" stroke="var(--hair-strong)" />
            <text [attr.x]="tick.x" y="56" text-anchor="middle">{{ tick.label }}</text>
          }
          @for (ref of s.references; track ref.name; let i = $index) {
            <g class="pick" (click)="pick(ref)">
              <path [attr.d]="'M' + ref.x + ' 30v8'" stroke="var(--ink-dim)" />
              <text [attr.x]="ref.x" [attr.y]="i % 2 ? 14 : 24" text-anchor="middle">{{ ref.name }}</text>
            </g>
          }
          <path [attr.d]="'M' + s.at + ' 26v18'" stroke="var(--accent)" stroke-width="3" />
          <text x="992" y="56" text-anchor="end">{{ s.unit }}</text>
        </svg>
      </div>
    }
  `,
  styles: `
    .strip svg { height: auto; }
    .strip text { font-size: 13px; }
    .pick { cursor: pointer; }
    .pick:hover text { fill: var(--accent-ink); }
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
    return {
      unit: isQuantity(e["mass"]) ? e["mass"].unit : "",
      at: x(share(mass, span)),
      ticks: decades.map((v) => ({ x: x(share(v, span)), label: formatNumber(v, 3) })),
      references: referencesOf(e.type)
        .filter((r) => r.mass >= span.low && r.mass <= span.high)
        .map((r) => ({ ...r, x: x(share(r.mass, span)) })),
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
