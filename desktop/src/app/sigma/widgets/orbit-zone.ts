import { Component, computed, inject, input, viewChild } from "@angular/core";
import { formatNumber, unitOf } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { Pin } from "../handles";
import { clamp, live, numberOf } from "../drawing";
import { FigureDrag, dragNumbers, editNumbers, held, type Drag } from "../figures/frame";
import { NumberPill } from "../number-pill";
import { numbersOf } from "../rows";

const FOCUS = { x: 112, y: 70 };
const REACH = 96;
const SMALLEST_SHARE = 0.02;
const ECCENTRICITY_MAX = 0.99;

const niceCeil = (value: number) => {
  const decade = 10 ** Math.floor(Math.log10(value));
  return ([1, 1.5, 2, 3, 5, 10].find((m) => m * decade >= value) ?? 10) * decade;
};

@Component({
  selector: "sh-orbit-zone",
  imports: [FigureDrag, NumberPill, Pin],
  template: `
    @if (orbit(); as o) {
      <svg viewBox="0 0 224 140" width="224" height="140" role="img" aria-label="The orbit and the habitable zone" shFigure #fig="figure" (dragged)="drag($event)">
        @if (o.zone) { <path class="zone" [attr.d]="o.zone" fill-rule="evenodd" /> }
        <ellipse class="ln" [attr.cx]="o.centre" [attr.cy]="FOCUS.y" [attr.rx]="o.rx" [attr.ry]="o.ry" />
        <circle class="star" [attr.cx]="FOCUS.x" [attr.cy]="FOCUS.y" r="4" />
        <path class="dim" [attr.d]="'M' + (FOCUS.x - REACH) + ' ' + FOCUS.y + 'H' + (FOCUS.x + REACH)" />
        <g shPin [x]="o.peri" [y]="FOCUS.y" [normal]="90" (pointerdown)="fig.grab($event, 'peri', [o.peri, FOCUS.y])" />
        <g shPin [x]="o.aph" [y]="FOCUS.y" [normal]="90" (pointerdown)="fig.grab($event, 'aph', [o.aph, FOCUS.y])" />
        <text x="2" y="136">{{ fmt(o.extent) }} {{ o.unit }}</text>
      </svg>
      <ul>
        <li>semi-major axis<sh-number-pill [value]="o.a" [unit]="o.unit" label="semi-major axis" [above]="0" (changed)="type({ semi_major_axis: $event })" /></li>
        <li>eccentricity<sh-number-pill [value]="o.e" label="eccentricity" [fromZero]="0.01" (changed)="type({ eccentricity: clamp($event, 0, ECCENTRICITY_MAX) })" /></li>
        <li>perihelion · aphelion<span class="sh-pill">{{ fmt(o.q) }} · {{ fmt(o.Q) }}<small>{{ o.unit }}</small></span></li>
        @if (o.inner !== null) { <li><i></i>habitable zone<span class="sh-pill">{{ fmt(o.inner) }} – {{ fmt(o.outer!) }}<small>{{ o.unit }}</small></span></li> }
      </ul>
    }
  `,
  styles: `
    :host { display: grid; justify-items: center; gap: 10px; }
    svg { touch-action: pan-y; overflow: visible; }
    .ln { fill: none; stroke: var(--ink); stroke-width: 1.2; }
    .dim { fill: none; stroke: var(--ink-faint); stroke-width: 0.6; }
    .zone { fill: var(--m-biosphere); opacity: 0.35; }
    .star { fill: var(--star); }
    text { font-size: 9px; fill: var(--ink-dim); }
    ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; font-size: 12px; width: 100%; }
    li { display: flex; align-items: center; gap: 8px; }
    li i { width: 8px; height: 8px; border-radius: 50%; background: var(--m-biosphere); }
    li .sh-pill, li sh-number-pill { margin-left: auto; }
  `,
})
export class OrbitZone {
  private readonly world = inject(WorldState);
  readonly orbitId = input.required<string>();
  readonly starId = input.required<string>();
  protected readonly FOCUS = FOCUS;
  protected readonly REACH = REACH;
  protected readonly ECCENTRICITY_MAX = ECCENTRICITY_MAX;
  protected readonly clamp = clamp;
  protected readonly fmt = (v: number) => formatNumber(v, 3);

  private readonly entity = computed(() => this.world.byId().get(this.orbitId()));

  private readonly fig = viewChild(FigureDrag);
  private readonly extent = held(this.fig, () => {
    const entity = this.entity();
    const e = entity && live(this.world, entity);
    const Q = e ? (numberOf(e, "semi_major_axis") ?? 1) * (1 + (numberOf(e, "eccentricity") ?? 0)) : 1;
    return niceCeil(Math.max(Q, numbersOf(this.world.byId().get(this.starId())?.["habitable_zone"])[1] ?? 0) * 1.15);
  });

  protected readonly orbit = computed(() => {
    const entity = this.entity();
    if (!entity) return null;
    const e = live(this.world, entity);
    const a = numberOf(e, "semi_major_axis") ?? 1;
    const ecc = numberOf(e, "eccentricity") ?? 0;
    const [q, Q] = [a * (1 - ecc), a * (1 + ecc)];
    const [inner, outer] = numbersOf(this.world.byId().get(this.starId())?.["habitable_zone"]);
    const extent = this.extent();
    const scale = REACH / extent;
    const ring = (r: number) => `M${FOCUS.x + r * scale} ${FOCUS.y}A${r * scale} ${r * scale} 0 1 0 ${FOCUS.x - r * scale} ${FOCUS.y}A${r * scale} ${r * scale} 0 1 0 ${FOCUS.x + r * scale} ${FOCUS.y}Z`;
    return {
      a,
      e: ecc,
      q,
      Q,
      extent,
      scale,
      unit: unitOf(entity["semi_major_axis"]),
      inner: inner ?? null,
      outer: outer ?? null,
      zone: inner !== undefined && outer !== undefined ? ring(outer) + ring(inner) : null,
      centre: FOCUS.x - a * ecc * scale,
      rx: a * scale,
      ry: a * Math.sqrt(Math.max(0, 1 - ecc * ecc)) * scale,
      peri: FOCUS.x + q * scale,
      aph: FOCUS.x - Q * scale,
    };
  });

  protected type(values: Record<string, number>): void {
    editNumbers(this.world, this.entity()!, values);
  }

  protected drag({ handle, at: [x] }: Drag): void {
    const [entity, o] = [this.entity(), this.orbit()];
    if (!entity || !o) return;
    const smallest = o.extent * SMALLEST_SHARE;
    const q = handle === "peri" ? clamp((x - FOCUS.x) / o.scale, smallest, o.Q) : o.q;
    const Q = handle === "aph" ? clamp((FOCUS.x - x) / o.scale, o.q, o.extent) : o.Q;
    dragNumbers(this.world, entity, { semi_major_axis: (q + Q) / 2, eccentricity: (Q - q) / (Q + q) });
  }
}
