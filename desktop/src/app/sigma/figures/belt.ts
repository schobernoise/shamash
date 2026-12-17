import { Component, computed, inject, input } from "@angular/core";
import type { Entity } from "@src/api/types";
import { fieldsOf } from "@src/api/generated/entities";
import { formatNumber } from "@src/lib/format";
import { fraction, seconds } from "../time";
import { TimeState, toSeconds } from "../../state/time";
import { WorldState } from "../../state/world";
import { live, numberOf, valueAt } from "../drawing";
import { FIGURE_HOST, FigureDefs, FigureFit } from "./frame";

const C = 320;
const OUTER_PX = 220;
const VIEW_RADIUS = 300;

export const asteroidsOf = (entities: Entity[], belt: Entity) => entities.filter((e) => e.type === "Asteroid" && e["parent_asteroid_belt"] === belt.id);
export const cometsOf = (entities: Entity[], starId: unknown) => entities.filter((e) => e.type === "Comet" && e["parent_star"] === starId);

export function randomCometOrbit(): Record<string, string> {
  const pick = (name: string) => Number(valueAt(Math.random(), fieldsOf("Comet").find((f) => f.name === name)!.span!).toPrecision(3));
  return { perihelion: `${pick("perihelion")}:ASol`, eccentricity: String(pick("eccentricity")), argument_of_perihelion: `${Math.round(Math.random() * 360)}:deg` };
}

@Component({
  selector: "sh-belt-figure",
  imports: [FigureDefs, FigureFit],
  styles: FIGURE_HOST + `
    .belt { fill: url(#stip); stroke: var(--ink); stroke-width: 1; fill-rule: evenodd; }
    .rock { fill: var(--ink); cursor: pointer; }
    .rock.sel { fill: var(--accent); }
    .comet { fill: none; stroke: var(--ink-dim); stroke-width: 1; stroke-dasharray: 4 3; cursor: pointer; }
    .comet.sel { stroke: var(--accent); stroke-width: 1.5; }
    .star { fill: var(--star); }
  `,
  template: `
    @if (view(); as v) {
      <svg class="fig" viewBox="0 0 640 640" shFit role="img" aria-label="Asteroid belt drawing">
        <defs shFigureDefs><clipPath id="belt-view"><circle [attr.cx]="C" [attr.cy]="C" [attr.r]="VIEW_RADIUS" /></clipPath></defs>
        <g class="bleed" clip-path="url(#belt-view)">
          @for (c of v.comets; track c.id) {
            <ellipse [class]="c.sel ? 'comet sel' : 'comet'" [attr.cx]="c.cx" [attr.cy]="C" [attr.rx]="c.rx" [attr.ry]="c.ry" [attr.transform]="'rotate(' + -c.turn + ' ' + C + ' ' + C + ')'" (click)="world.selectedId.set(c.id)"><title>{{ c.name }}</title></ellipse>
          }
        </g>
        <path class="belt" [attr.d]="v.ring" />
        <circle class="star" [attr.cx]="C" [attr.cy]="C" r="7" />
        @for (r of v.rocks; track r.id) {
          <circle [class]="r.sel ? 'rock sel' : 'rock'" [attr.cx]="r.x" [attr.cy]="r.y" [attr.r]="r.sel ? 5 : 3.5" (click)="world.selectedId.set(r.id)"><title>{{ r.name }}</title></circle>
          @if (r.sel) { <text class="note" [attr.x]="r.x + 9" [attr.y]="r.y + 4">{{ r.name }}</text> }
        }
        <text class="note" [attr.x]="C" [attr.y]="C - v.inner - 8" text-anchor="middle">{{ v.innerLabel }}</text>
        <text class="note" [attr.x]="C" [attr.y]="C - v.outer - 8" text-anchor="middle">{{ v.outerLabel }}</text>
      </svg>
    } @else {
      <p class="hint">This belt has no edges: its star has no gas giant.</p>
    }
  `,
})
export class BeltFigure {
  protected readonly world = inject(WorldState);
  private readonly time = inject(TimeState);
  readonly belt = input.required<Entity>();
  protected readonly C = C;
  protected readonly VIEW_RADIUS = VIEW_RADIUS;

  protected readonly view = computed(() => {
    const belt = this.belt();
    const [innerAsol, outerAsol] = [numberOf(belt, "inner_edge"), numberOf(belt, "outer_edge")];
    if (innerAsol === null || outerAsol === null) return null;
    const px = OUTER_PX / outerAsol;
    const entities = this.world.entities();
    const selected = this.world.selectedId();
    const moment = toSeconds(this.time.momentOf(String(belt["parent_star"])));
    const circle = (r: number) => `M${C - r} ${C}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;

    const rocks = asteroidsOf(entities, belt).map((rock) => {
      const shown = live(this.world, rock);
      const r = (numberOf(shown, "semi_major_axis") ?? 0) * px;
      const period = seconds(rock["orbital_period"]);
      const angle = period ? 2 * Math.PI * fraction(moment, period) : 0;
      return { id: rock.id, name: String(rock["name"] || rock.id), x: C + r * Math.cos(angle), y: C - r * Math.sin(angle), sel: rock.id === selected };
    });
    const comets = cometsOf(entities, belt["parent_star"]).map((comet) => {
      const a = (numberOf(comet, "semi_major_axis") ?? 0) * px;
      const shown = live(this.world, comet);
      const e = numberOf(shown, "eccentricity") ?? 0;
      return { id: comet.id, name: String(comet["name"] || comet.id), cx: C - a * e, rx: a, ry: a * Math.sqrt(Math.max(0, 1 - e * e)), turn: numberOf(shown, "argument_of_perihelion") ?? 0, sel: comet.id === selected };
    });
    return {
      ring: circle(outerAsol * px) + circle(innerAsol * px),
      inner: innerAsol * px,
      outer: outerAsol * px,
      innerLabel: `${formatNumber(innerAsol, 3)} ASol`,
      outerLabel: `${formatNumber(outerAsol, 3)} ASol`,
      rocks,
      comets,
    };
  });
}
