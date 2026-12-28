import { Component, computed, inject, input, viewChild } from "@angular/core";
import { formatNumber, unitOf } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { Pin } from "../handles";
import { clamp, live, numberOf } from "../drawing";
import { FigureDrag, dragNumbers, held, type Drag } from "../figures/frame";

const STAR = { x: 80, y: 80 };
const REACH = 72;
const STEPS = 180;
const LARGEST_ECCENTRICITY = 0.999;
const SMALLEST_REACH = 3;

const niceCeil = (value: number) => {
  const decade = 10 ** Math.floor(Math.log10(value));
  return ([1, 1.5, 2, 3, 5, 10].find((m) => m * decade >= value) ?? 10) * decade;
};

@Component({
  selector: "sh-comet-orbit",
  imports: [FigureDrag, Pin],
  template: `
    @if (orbit(); as o) {
      <svg viewBox="0 0 160 160" width="160" height="160" role="img" aria-label="The comet's orbit around its star" shFigure #fig="figure" (dragged)="drag($event)">
        <circle class="reach" [attr.cx]="STAR.x" [attr.cy]="STAR.y" [attr.r]="REACH" />
        <path class="dim" [attr.d]="o.axis" />
        <path class="ln" [attr.d]="o.path" />
        <circle class="star" [attr.cx]="STAR.x" [attr.cy]="STAR.y" r="4" />
        <g shPin [x]="o.peri[0]" [y]="o.peri[1]" [normal]="o.normal" (pointerdown)="fig.grab($event, 'peri', o.peri)" />
        <g shPin [x]="o.aph[0]" [y]="o.aph[1]" [normal]="o.normal" (pointerdown)="fig.grab($event, 'aph', o.aph)" />
        <text x="0" y="158">√ scale · {{ fmt(o.extent) }} {{ o.unit }}</text>
      </svg>
    }
  `,
  styles: `
    :host { display: grid; justify-items: center; }
    svg { touch-action: pan-y; overflow: visible; }
    .ln { fill: none; stroke: var(--ink); stroke-width: 1.2; }
    .dim { fill: none; stroke: var(--ink-faint); stroke-width: 0.6; }
    .reach { fill: none; stroke: var(--hair); stroke-dasharray: 2 3; }
    .star { fill: var(--star); }
    text { font-size: 9px; fill: var(--ink-dim); }
  `,
})
export class CometOrbit {
  private readonly world = inject(WorldState);
  readonly cometId = input.required<string>();
  protected readonly STAR = STAR;
  protected readonly REACH = REACH;
  protected readonly fmt = (v: number) => formatNumber(v, 3);

  private readonly entity = computed(() => this.world.byId().get(this.cometId()));

  private readonly fig = viewChild(FigureDrag);
  private readonly extent = held(this.fig, () => {
    const entity = this.entity();
    const shown = entity && live(this.world, entity);
    const [q, e] = shown ? [numberOf(shown, "perihelion") ?? 1, numberOf(shown, "eccentricity") ?? 0] : [1, 0];
    return niceCeil((q * (1 + e)) / (1 - e));
  });

  protected readonly orbit = computed(() => {
    const entity = this.entity();
    if (!entity) return null;
    const shown = live(this.world, entity);
    const q = numberOf(shown, "perihelion") ?? 1;
    const e = numberOf(shown, "eccentricity") ?? 0;
    const turn = ((numberOf(shown, "argument_of_perihelion") ?? 0) * Math.PI) / 180;
    const Q = (q * (1 + e)) / (1 - e);
    const extent = this.extent();
    const point = (r: number, angle: number) => {
      const reach = REACH * Math.sqrt(Math.min(r, extent) / extent);
      return [STAR.x + reach * Math.cos(angle), STAR.y - reach * Math.sin(angle)];
    };
    const p = q * (1 + e);
    const path = Array.from({ length: STEPS + 1 }, (_, i) => {
      const nu = (2 * Math.PI * i) / STEPS;
      return (i ? "L" : "M") + point(p / (1 + e * Math.cos(nu)), turn + nu).map((v) => v.toFixed(2)).join(" ");
    }).join("") + "Z";
    const [peri, aph] = [point(q, turn), point(Q, turn + Math.PI)];
    return {
      q,
      e,
      extent,
      unit: unitOf(entity["perihelion"]),
      path,
      peri,
      aph,
      axis: `M${point(extent, turn).join(" ")}L${point(extent, turn + Math.PI).join(" ")}`,
      normal: 90 - (turn * 180) / Math.PI,
    };
  });

  protected drag({ handle, at: [x, y] }: Drag): void {
    const [entity, o] = [this.entity(), this.orbit()];
    if (!entity || !o) return;
    const [dx, dy] = [x - STAR.x, STAR.y - y];
    const distance = (reach: number) => o.extent * (clamp(reach, SMALLEST_REACH, REACH) / REACH) ** 2;
    if (handle === "peri") {
      const degrees = ((Math.atan2(dy, dx) * 180) / Math.PI + 360) % 360;
      dragNumbers(this.world, entity, { perihelion: distance(Math.hypot(dx, dy)), argument_of_perihelion: degrees });
      return;
    }
    const turn = Math.atan2(o.peri[1] - STAR.y, o.peri[0] - STAR.x);
    const along = -(x - STAR.x) * Math.cos(turn) - (y - STAR.y) * Math.sin(turn);
    const Q = Math.max(o.q, distance(along));
    dragNumbers(this.world, entity, { eccentricity: Math.min(LARGEST_ECCENTRICITY, (Q - o.q) / (Q + o.q)) });
  }
}
