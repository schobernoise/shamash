import { Component, computed, inject, input } from "@angular/core";
import { WorldState } from "../../state/world";
import { clamp } from "../drawing";
import { FigureDrag, type Drag } from "../figures/frame";
import { NumberPill } from "../number-pill";
import type { Row } from "../rows";

const CX = 100;
const CY = 92;
const RX = 86;
const RY = 28;
const LIFT = 56;
const DEFAULT_RADIUS_KPC = 20;
const DEFAULT_HEIGHT_PC = 1000;

@Component({
  selector: "sh-galaxy-place",
  imports: [FigureDrag, NumberPill],
  template: `
    @let p = place();
    <div class="place">
      <svg viewBox="0 0 200 184" width="170" height="156" role="img" aria-label="Place in the galaxy" shFigure #fig="figure" (dragged)="drag($event)">
        <path class="axis" [attr.d]="'M' + CX + ' ' + (CY - LIFT - 14) + 'V' + (CY + LIFT + 14)" />
        <ellipse class="disc grab" [attr.cx]="CX" [attr.cy]="CY" [attr.rx]="RX" [attr.ry]="RY" (pointerdown)="fig.grab($event, 'disc', fig.pointerAt($event)); drag({ handle: 'disc', at: fig.pointerAt($event) })" />
        <ellipse class="ring" [attr.cx]="CX" [attr.cy]="CY" [attr.rx]="RX * p.share" [attr.ry]="RY * p.share" />
        <path class="stem" [class.below]="p.head[1] > p.foot[1]" [attr.d]="'M' + p.foot.join(' ') + 'L' + p.head.join(' ')" />
        <circle class="foot grab" [attr.cx]="p.foot[0]" [attr.cy]="p.foot[1]" r="6" (pointerdown)="fig.grab($event, 'disc', p.foot)" />
        <circle class="head grab" [attr.cx]="p.head[0]" [attr.cy]="p.head[1]" r="6" (pointerdown)="fig.grab($event, 'height', p.head)" />
      </svg>
      <dl>
        @for (r of rows(); track r.name) {
          <dt class="sh-micro">{{ r.label }}</dt>
          <dd><sh-number-pill [value]="r.numbers[0] ?? null" [unit]="r.unit" [label]="r.label" (changed)="type(r, $event)" /></dd>
        }
      </dl>
    </div>
  `,
  styles: `
    .place { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 14px; }
    svg { flex: none; overflow: visible; touch-action: pan-y; }
    .disc { fill: var(--surface-inset); stroke: var(--hair-strong); cursor: crosshair; }
    .ring { fill: none; stroke: var(--accent); stroke-dasharray: 3 3; opacity: 0.7; }
    .axis { stroke: var(--ink-dim); stroke-dasharray: 2 3; }
    .stem { stroke: var(--ink); }
    .stem.below { stroke-dasharray: 3 2; }
    .foot { fill: var(--ground); stroke: var(--ink); stroke-width: 1.5; cursor: grab; }
    .head { fill: var(--accent); stroke: var(--ground); stroke-width: 2; cursor: grab; }
    dl { display: grid; gap: 4px; margin: 0; }
    dd { margin: 0 0 6px; }
  `,
})
export class GalaxyPlace {
  private readonly world = inject(WorldState);
  readonly rows = input.required<Row[]>();
  protected readonly CX = CX;
  protected readonly CY = CY;
  protected readonly RX = RX;
  protected readonly RY = RY;
  protected readonly LIFT = LIFT;

  private row(name: string): Row | undefined {
    return this.rows().find((r) => r.name === `galactic_${name}`);
  }

  private readonly maxRadius = computed(() => this.row("radius")?.span?.high ?? DEFAULT_RADIUS_KPC);
  private readonly maxHeight = computed(() => {
    const span = this.row("height")?.span;
    return span ? Math.max(Math.abs(span.low), Math.abs(span.high)) : DEFAULT_HEIGHT_PC;
  });

  protected readonly place = computed(() => {
    const radius = this.row("radius")?.numbers[0] ?? 0;
    const azimuth = ((this.row("azimuth")?.numbers[0] ?? 0) * Math.PI) / 180;
    const height = this.row("height")?.numbers[0] ?? 0;
    const share = clamp(radius / this.maxRadius(), 0, 1);
    const foot: [number, number] = [CX + RX * share * Math.cos(azimuth), CY - RY * share * Math.sin(azimuth)];
    const head: [number, number] = [foot[0], foot[1] - LIFT * clamp(height / this.maxHeight(), -1, 1)];
    return { share, foot, head };
  });

  drag({ handle, at: [x, y] }: Drag): void {
    if (handle === "disc") {
      const [dx, dy] = [(x - CX) / RX, (CY - y) / RY];
      this.set({ radius: clamp(Math.hypot(dx, dy), 0, 1) * this.maxRadius(), azimuth: ((((Math.atan2(dy, dx) * 180) / Math.PI) % 360) + 360) % 360 });
    } else {
      this.set({ height: clamp((this.place().foot[1] - y) / LIFT, -1, 1) * this.maxHeight() });
    }
  }

  protected type(row: Row, value: number): void {
    this.world.edit(row.entityId, { [row.name]: { value, unit: row.unit } });
  }

  private set(values: Record<string, number>): void {
    const rows = Object.entries(values).map(([name, value]) => ({ ...this.row(name)!, set: value }));
    this.world.edit(rows[0].entityId, Object.fromEntries(rows.map((r) => [r.name, { value: Number(r.set.toPrecision(4)), unit: r.unit }])));
  }
}
