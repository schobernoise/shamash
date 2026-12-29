import { Component, computed, inject, input } from "@angular/core";
import { formatNumber, unitOf } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { Pin } from "../handles";
import { EARTH_RADIUS_KM, METRES, clamp, earthRadii, live, metres, numberOf } from "../drawing";
import { FigureDrag, dragNumbers, type Drag } from "../figures/frame";
import { seconds } from "../time";

const LEFT = 16;
const LENGTH = 300;
const Y = 66;
const HALF_BAR = 7;
const PIN_GAP = 11;
const PLANET_R = 6;
const TEXT_HALF_CHAR = 2.7;
const WIDTH = LEFT + LENGTH + 4;
const LARGEST_ECCENTRICITY = 0.97;

@Component({
  selector: "sh-moon-distance",
  imports: [FigureDrag, Pin],
  template: `
    @if (bar(); as b) {
      <svg [attr.viewBox]="'0 0 ' + WIDTH + ' 122'" role="img" aria-label="The moon's distance from its planet" shFigure #fig="figure" (dragged)="drag($event)">
        @if (b.roche > LEFT) { <rect class="roche" [attr.x]="LEFT" [attr.y]="Y - HALF_BAR" [attr.width]="b.roche - LEFT" [attr.height]="2 * HALF_BAR" /> }
        @if (b.hill > b.roche) { <rect class="kept" [attr.x]="b.roche" [attr.y]="Y - HALF_BAR" [attr.width]="b.hill - b.roche" [attr.height]="2 * HALF_BAR" /> }
        <path class="dim" [attr.d]="'M' + LEFT + ' ' + Y + 'H' + (LEFT + LENGTH)" />
        <circle class="planet" [attr.cx]="LEFT - PLANET_R" [attr.cy]="Y" [attr.r]="PLANET_R" />
        @for (mark of b.marks; track mark.text) {
          <path class="ln" [class.dash]="mark.dash" [attr.d]="mark.line" />
          <text [attr.x]="mark.at" [attr.y]="mark.y" text-anchor="middle">{{ mark.text }}</text>
        }
        <g shPin [x]="b.far[0]" [y]="b.far[1]" [normal]="90" [class.locked]="b.roundest <= 0" (pointerdown)="b.roundest > 0 && fig.grab($event, 'far', b.far)" />
        <g shPin [x]="b.mean[0]" [y]="b.mean[1]" [normal]="-90" (pointerdown)="fig.grab($event, 'mean', b.mean)" />
      </svg>
    }
  `,
  styles: `
    :host { display: grid; justify-items: center; }
    svg { width: 100%; max-width: 460px; touch-action: pan-y; overflow: visible; }
    .ln { fill: none; stroke: var(--ink); stroke-width: 1; }
    .dash { stroke-dasharray: 2 3; }
    .dim { fill: none; stroke: var(--ink-faint); stroke-width: 0.6; }
    .roche { fill: var(--warn); opacity: 0.3; }
    .kept { fill: var(--m-biosphere); opacity: 0.35; }
    .planet { fill: var(--m-hydrosphere); }
    text { font-size: 9px; fill: var(--ink-dim); paint-order: stroke; stroke: var(--ground); stroke-width: 4px; stroke-linejoin: round; }
  `,
})
export class MoonDistance {
  private readonly world = inject(WorldState);
  readonly orbitId = input.required<string>();
  protected readonly LEFT = LEFT;
  protected readonly LENGTH = LENGTH;
  protected readonly WIDTH = WIDTH;
  protected readonly Y = Y;
  protected readonly HALF_BAR = HALF_BAR;
  protected readonly PLANET_R = PLANET_R;

  protected readonly bar = computed(() => {
    const orbit = this.world.byId().get(this.orbitId());
    const moon = this.world.entities().find((e) => e.type === "Moon" && e["parent_orbit"] === this.orbitId());
    const planet = moon && this.world.byId().get(String(moon["parent_planet"]));
    if (!orbit || !moon || !planet) return null;
    const unit = unitOf(orbit["semi_major_axis"]);
    const [roche, hill] = [metres(moon, "inner_moon_zone"), metres(moon, "outer_moon_zone")];
    const drawn = live(this.world, orbit);
    const [a, e] = [numberOf(drawn, "semi_major_axis"), numberOf(drawn, "eccentricity") ?? 0];
    if (a === null || roche === null || hill === null || !(unit in METRES)) return null;
    const touching = ((earthRadii(planet) + earthRadii(moon)) * EARTH_RADIUS_KM * METRES["km"]) / METRES[unit];
    const [inner, outer] = [roche / METRES[unit], hill / METRES[unit]];
    const end = Math.max(2 * outer, 1.5 * inner, 1.5 * touching);
    const x = (distance: number) => LEFT + LENGTH * clamp(Math.log(distance / touching) / Math.log(end / touching), 0, 1);
    const [day, month] = [seconds(planet["rotation_period"]), seconds(orbit["orbital_period"])];
    const synchronous = day && month ? numberOf(orbit, "semi_major_axis")! * (Math.abs(day) / month) ** (2 / 3) : 0;
    const mark = (distance: number, name: string, y: number, from: number, to: number, dash = false) => {
      const text = `${name} ${formatNumber(distance, 3)} ${unit}`;
      const half = text.length * TEXT_HALF_CHAR;
      return { distance, text, y, dash, at: clamp(x(distance), half, WIDTH - half), line: `M${x(distance)} ${from}V${to}` };
    };
    return {
      a,
      e,
      touching,
      end,
      unit,
      roche: x(inner),
      hill: x(outer),
      roundest: Math.min(LARGEST_ECCENTRICITY, end / a - 1, 1 - touching / a),
      mean: [x(a), Y - PIN_GAP],
      far: [x(a * (1 + e)), Y + PIN_GAP],
      marks: [
        mark(outer, "half the Hill radius", 9, 12, Y + HALF_BAR + 2),
        mark(inner, "Roche limit", 24, 27, Y + HALF_BAR + 2),
        mark(synchronous, "synchronous", 116, Y - HALF_BAR - 2, 106, true),
      ].filter((m) => m.distance > touching && m.distance < end),
    };
  });

  protected drag({ handle, at: [x] }: Drag): void {
    const [orbit, b] = [this.world.byId().get(this.orbitId()), this.bar()];
    if (!orbit || !b) return;
    const distance = b.touching * (b.end / b.touching) ** clamp((x - LEFT) / LENGTH, 0, 1);
    const [low, high] = [b.touching / (1 - b.e), b.end / (1 + b.e)];
    dragNumbers(
      this.world,
      orbit,
      handle === "mean" ? { semi_major_axis: low < high ? clamp(distance, low, high) : distance } : { eccentricity: clamp(distance / b.a - 1, 0, b.roundest) },
    );
  }
}
