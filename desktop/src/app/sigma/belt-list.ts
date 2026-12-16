import { Component, computed, inject, input } from "@angular/core";
import type { Entity } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { WorldState } from "../state/world";
import { Cards } from "./cards";
import { Editable } from "./editable";
import { numberOf } from "./drawing";
import { asteroidsOf, cometsOf, randomCometOrbit } from "./figures/belt";
import { HEADER_FIELDS } from "./groups";
import { inputRows, outputRows } from "./rows";

const nameOf = (e: Entity) => String(e["name"] || e.id);

@Component({
  selector: "sh-belt-list",
  imports: [Cards, Editable],
  styles: `
    :host { display: grid; gap: 20px; margin-top: 22px; }
    .row { all: unset; display: flex; align-items: baseline; gap: 12px; padding: 6px 8px; border-radius: var(--radius-cell); cursor: pointer; font-size: 13px; color: var(--ink); }
    .row:hover { background: var(--surface-raised); }
    .row[aria-pressed="true"] { background: var(--surface-inset); box-shadow: var(--shadow-press), inset 0 0 0 1.5px var(--accent); }
    .row > :first-child { flex: 1; }
    .row .when { font-family: var(--font-micro); font-size: 10px; letter-spacing: 0.08em; color: var(--ink-dim); }
    .list { display: grid; gap: 2px; }
    .warn { color: var(--warn); }
    .tools { display: flex; gap: 8px; }
    .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
    @container (max-width: 560px) { .cols { grid-template-columns: 1fr; } }
  `,
  template: `
    <div class="cols">
      <section class="sh-card">
        <span class="title sh-micro">Asteroids</span>
        <div class="list">
          @for (a of asteroids(); track a.id) {
            <button class="row" type="button" [attr.aria-pressed]="a.id === world.selectedId()" (click)="world.selectedId.set(a.id)"><span>{{ a.name }}</span><span class="when">{{ a.detail }}</span></button>
          }
        </div>
        <div class="tools"><button class="sh-button" type="button" (click)="addAsteroid()">Add asteroid</button></div>
      </section>
      <section class="sh-card">
        <span class="title sh-micro">Comets</span>
        <div class="list">
          @for (c of comets(); track c.id) {
            <button class="row" type="button" [attr.aria-pressed]="c.id === world.selectedId()" (click)="world.selectedId.set(c.id)"><span>{{ c.name }}</span><span class="when">e {{ c.eccentricity }}</span><span class="when">q {{ c.perihelion }} ASol</span><span class="when">{{ c.detail }}</span></button>
          }
        </div>
        <div class="tools"><button class="sh-button" type="button" (click)="addComet()">Add comet</button></div>
      </section>
    </div>
    @if (chosen(); as c) {
      <h2><sh-editable [entityId]="c.id" field="name" [value]="c.rawName" [placeholder]="c.id" /></h2>
      @if (c.outside) { <p class="hint warn">Outside the belt's edges.</p> }
      <div class="cols">
        <div><sh-cards [rows]="c.inputs" [type]="c.type" /></div>
        <div><sh-cards [rows]="c.outputs" [type]="c.type" [dependent]="true" /></div>
      </div>
      <div class="tools"><button class="sh-button danger" type="button" (click)="remove(c.id)">Remove {{ c.name }}</button></div>
    }
  `,
})
export class BeltList {
  protected readonly world = inject(WorldState);
  readonly belt = input.required<Entity>();

  protected readonly asteroids = computed(() =>
    asteroidsOf(this.world.entities(), this.belt()).map((a) => ({ id: a.id, name: nameOf(a), detail: `${formatNumber(numberOf(a, "semi_major_axis") ?? 0, 3)} ASol` })),
  );
  protected readonly comets = computed(() =>
    cometsOf(this.world.entities(), this.belt()["parent_star"]).map((c) => ({
      id: c.id,
      name: nameOf(c),
      eccentricity: formatNumber(numberOf(c, "eccentricity") ?? 0, 3),
      perihelion: formatNumber(numberOf(c, "perihelion") ?? 0, 3),
      detail: `${formatNumber(numberOf(c, "orbital_period") ?? 0, 3)} years`,
    })),
  );
  protected readonly chosen = computed(() => {
    const id = this.world.selectedId();
    const entity = this.world.byId().get(id ?? "");
    const ours = entity && (this.asteroids().some((a) => a.id === id) || this.comets().some((c) => c.id === id));
    if (!entity || !ours) return null;
    return {
      id: entity.id,
      name: nameOf(entity),
      rawName: typeof entity["name"] === "string" ? entity["name"] : "",
      type: entity.type,
      outside: entity.type === "Asteroid" && entity["in_belt"] !== true,
      inputs: inputRows(entity, this.world.draftEntity(entity.id), this.world.errorKeys()).filter((row) => !HEADER_FIELDS.includes(row.name)),
      outputs: outputRows(entity),
    };
  });

  protected addAsteroid(): void {
    const belt = this.belt();
    const [inner, outer] = [numberOf(belt, "inner_edge"), numberOf(belt, "outer_edge")];
    if (inner === null || outer === null) return;
    this.create({ type: "Asteroid", parent: belt.id, values: { semi_major_axis: `${(inner + outer) / 2}:ASol` } });
  }

  protected addComet(): void {
    this.create({ type: "Comet", parent: String(this.belt()["parent_star"]), values: randomCometOrbit() });
  }

  private create(params: { type: string; parent: string; values: Record<string, string> }): void {
    this.world.create(params).catch((error: Error) => this.world.failure.set(error));
  }

  protected remove(id: string): void {
    this.world.remove(id).catch((error: Error) => this.world.failure.set(error));
  }
}
