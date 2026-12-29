import { Component, computed, input } from "@angular/core";
import { Field } from "./field";
import { cardsOf, INPUT_GROUPS, OUTPUT_GROUPS } from "./groups";
import { Readout } from "./readout";
import type { Row } from "./rows";
import { AtmosphereRing } from "./widgets/atmosphere-ring";
import { CometOrbit } from "./widgets/comet-orbit";
import { GalaxyPlace } from "./widgets/galaxy-place";
import { MoonDistance } from "./widgets/moon-distance";

const GALACTIC_PLACE = ["galactic_radius", "galactic_azimuth", "galactic_height"];

@Component({
  selector: "sh-cards",
  imports: [AtmosphereRing, CometOrbit, Field, GalaxyPlace, MoonDistance, Readout],
  template: `
    @for (card of cards(); track card.title) {
      <section class="sh-card">
        <span class="title sh-micro">{{ card.title }}</span>
        @if (!dependent() && placeOf(card.rows).length) { <sh-galaxy-place [rows]="placeOf(card.rows)" /> }
        @if (!dependent() && type() === "Comet" && cometOf(card.rows); as id) { <sh-comet-orbit [cometId]="id" /> }
        @if (distance() && shapeOf(card.rows); as id) { <sh-moon-distance [orbitId]="id" /> }
        @for (row of card.rows; track row.entityId + row.name) {
          @if (dependent()) {
            <sh-readout [row]="row" [lead]="row === lead()" />
          } @else if (ring() && row.name === "atm_composition") {
            <sh-atmosphere-ring [row]="row" />
          } @else if (!GALACTIC_PLACE.includes(row.name)) {
            <sh-field [row]="row" />
          }
        }
      </section>
    }
  `,
  styles: `:host { display: grid; }`,
})
export class Cards {
  readonly rows = input.required<Row[]>();
  readonly type = input.required<string>();
  readonly dependent = input(false);
  readonly ring = input(false);
  readonly distance = input(false);
  readonly lead = input<Row | undefined>(undefined);
  protected readonly GALACTIC_PLACE = GALACTIC_PLACE;
  protected readonly cards = computed(() => cardsOf(this.rows(), (this.dependent() ? OUTPUT_GROUPS : INPUT_GROUPS)[this.type()]));

  protected cometOf(rows: Row[]): string | null {
    return rows.find((row) => row.name === "perihelion")?.entityId ?? null;
  }

  protected shapeOf(rows: Row[]): string | null {
    return rows.find((row) => row.name === "semi_major_axis")?.entityId ?? null;
  }

  protected placeOf(rows: Row[]): Row[] {
    return rows.filter((row) => GALACTIC_PLACE.includes(row.name));
  }
}
