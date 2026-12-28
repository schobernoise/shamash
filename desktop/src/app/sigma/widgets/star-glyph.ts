import { Pin } from "../handles";
import { Component, computed, inject, input } from "@angular/core";
import { formatNumber } from "@src/lib/format";
import { WatchState, ageLocked, newestSnapshot } from "../../state/watch";
import { WorldState } from "../../state/world";
import { Tip } from "../../shell/tooltip";
import { arcPath, clamp, lerp, live, numberOf, share, spanOf, valueAt } from "../drawing";
import { FigureDrag, dragNumbers, editNumbers, type Drag } from "../figures/frame";
import { NumberPill } from "../number-pill";

const SOLAR_LUMINOSITY_W = 3.828e26;
const DISC = { cx: 62, cy: 78, r: 32 };
const LUMINOSITY = { r: 46, from: 196, to: 263 };
const AGE = { x: 132, top: 18, bottom: 118 };
const MASS = { y: 136, left: 14, right: 110 };

@Component({
  selector: "sh-star-glyph",
  imports: [FigureDrag, NumberPill, Pin, Tip],
  template: `
    @if (star(); as s) {
      <div class="glyph">
        <svg viewBox="0 0 150 150" width="112" height="112" role="img" aria-label="The star" shFigure #fig="figure" (dragged)="drag($event)">
          <circle [attr.cx]="DISC.cx" [attr.cy]="DISC.cy" [attr.r]="DISC.r" [attr.fill]="s.colour" class="ln15" />
          <path class="ln" [attr.d]="s.lumArc" />
          <path class="acc" [attr.d]="s.lumValue" />
          <path class="ln" [attr.d]="s.ageAxis" />
          <g shPin [x]="AGE.x" [y]="s.ageY" [normal]="180" [class.locked]="!!s.newest" [shTip]="s.newest ? ageLocked(s.newest) : ''" (pointerdown)="s.newest || fig.grab($event, 'age', [AGE.x, s.ageY])" />
          <path class="ln" [attr.d]="s.massAxis" />
          <g shPin [x]="s.massX" [y]="MASS.y" [normal]="-90" (pointerdown)="fig.grab($event, 'mass', [s.massX, MASS.y])" />
        </svg>
        <ul>
          <li>mass<sh-number-pill [value]="s.mass" unit="M☉" label="mass" [above]="0" (changed)="type({ mass: $event })" /></li>
          <li [shTip]="s.newest ? ageLocked(s.newest) : ''">age<sh-number-pill [value]="s.age" unit="Ga" label="age" [locked]="!!s.newest" (changed)="type({ current_age: atLeastZero($event) })" /></li>
          <li>temperature<span class="sh-pill">{{ fmt(s.temperature) }}<small>K</small></span></li>
          <li>luminosity<span class="sh-pill">{{ fmt(s.luminosity) }}<small>L☉</small></span></li>
        </ul>
      </div>
    }
  `,
  styles: `
    .glyph { display: grid; justify-items: center; gap: 10px; min-width: 0; }
    svg { flex: none; touch-action: pan-y; overflow: visible; }
    .ln { fill: none; stroke: var(--ink); stroke-width: 1; }
    .ln15 { stroke: var(--ink); stroke-width: 1.5; }
    .acc { fill: none; stroke: var(--accent); stroke-width: 1.5; }
    ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; font-size: 12px; width: 100%; min-width: 0; }
    li { display: flex; align-items: center; gap: 8px; }
    li .sh-pill, li sh-number-pill { margin-left: auto; }
  `,
})
export class StarGlyph {
  private readonly world = inject(WorldState);
  private readonly watch = inject(WatchState);
  protected readonly ageLocked = ageLocked;
  protected readonly atLeastZero = (n: number) => Math.max(0, n);
  readonly starId = input.required<string>();
  protected readonly DISC = DISC;
  protected readonly AGE = AGE;
  protected readonly MASS = MASS;
  protected readonly fmt = (value: number | null) => (value === null ? "—" : formatNumber(value, 4));

  private readonly entity = computed(() => this.world.byId().get(this.starId()));

  protected readonly star = computed(() => {
    const entity = this.entity();
    if (!entity) return null;
    const e = live(this.world, entity);
    const mass = numberOf(e, "mass") ?? 1;
    const age = numberOf(e, "current_age") ?? 0;
    const luminosity = (numberOf(e, "luminosity") ?? SOLAR_LUMINOSITY_W) / SOLAR_LUMINOSITY_W;
    const massSpan = spanOf(e, "mass");
    const lumA = lerp(LUMINOSITY.from, LUMINOSITY.to, clamp(Math.log(luminosity / 1e-3) / Math.log(1e8), 0, 1));
    return {
      colour: Array.isArray(e["star_color"]) ? String(e["star_color"][1]) : "var(--star)",
      mass,
      age,
      newest: newestSnapshot(this.watch.fingerprint(), this.world.entities(), e.id),
      luminosity,
      temperature: numberOf(e, "temperature"),
      lumArc: arcPath(DISC.cx, DISC.cy, LUMINOSITY.r, LUMINOSITY.from, LUMINOSITY.to),
      lumValue: arcPath(DISC.cx, DISC.cy, LUMINOSITY.r, LUMINOSITY.from, lumA),
      ageAxis: `M${AGE.x} ${AGE.bottom}V${AGE.top}M${AGE.x - 4} ${AGE.bottom}h8M${AGE.x - 4} ${AGE.top}h8`,
      ageY: lerp(AGE.bottom, AGE.top, clamp(age / this.ageHigh(), 0, 1)),
      massAxis: `M${MASS.left} ${MASS.y}H${MASS.right}M${MASS.left} ${MASS.y - 4}v8M${MASS.right} ${MASS.y - 4}v8`,
      massX: lerp(MASS.left, MASS.right, massSpan ? share(mass, massSpan) : 0.5),
    };
  });

  private ageHigh(): number {
    const e = this.entity()!;
    return Math.max(spanOf(e, "current_age")?.high ?? 15, numberOf(e, "max_age") ?? 0, numberOf(e, "current_age") ?? 0);
  }

  protected type(values: Record<string, number>): void {
    editNumbers(this.world, this.entity()!, values);
  }

  protected drag({ handle, at: [x, y] }: Drag): void {
    const e = this.entity();
    if (!e) return;
    if (handle === "age") dragNumbers(this.world, e, { current_age: clamp(((AGE.bottom - y) / (AGE.bottom - AGE.top)) * this.ageHigh(), 0, this.ageHigh()) });
    const span = spanOf(e, "mass");
    if (handle === "mass" && span) dragNumbers(this.world, e, { mass: valueAt(clamp((x - MASS.left) / (MASS.right - MASS.left), 0, 1), span) });
  }
}
