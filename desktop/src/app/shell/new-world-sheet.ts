import { Component, computed, inject, input, output, signal } from "@angular/core";
import { ProjectState, type WorldNames } from "../state/project";
import { WorldState } from "../state/world";

export const DEFAULT_MAP_WIDTH = 10000;
const MIN_MAP_WIDTH = 512;

@Component({
  selector: "sh-map-width",
  template: `
    <label class="width">
      <span class="sh-micro">Map width</span>
      <input class="sh-pill" type="number" [min]="MIN" step="1" [value]="width()" (input)="width.set($any($event.target).valueAsNumber)" />
      <span class="sh-micro">px · moons 4096</span>
    </label>
    <button class="sh-button go" [disabled]="busy() || blocked() || !(width() >= MIN)" (click)="go()">{{ busy() ? "Starting the maps…" : label() }}</button>
  `,
  styles: `
    :host { display: grid; gap: 14px; justify-items: start; }
    .width { display: flex; align-items: center; gap: 10px; }
    input { width: 10ch; border: none; text-align: right; font: inherit; font-size: 13px; }
  `,
})
export class MapWidth {
  private readonly project = inject(ProjectState);
  private readonly world = inject(WorldState);
  readonly label = input("Start maps");
  readonly create = input(false);
  readonly names = input<WorldNames | null>(null);
  readonly blocked = input(false);
  readonly done = output();
  protected readonly MIN = MIN_MAP_WIDTH;
  protected readonly width = signal(DEFAULT_MAP_WIDTH);
  protected readonly busy = signal(false);

  protected go(): void {
    this.busy.set(true);
    (this.create() ? this.project.createWorld(this.width(), this.names()) : this.project.startMaps(this.width()))
      .then(() => this.done.emit())
      .catch((error: Error) => this.world.failure.set(error))
      .finally(() => this.busy.set(false));
  }
}

@Component({
  selector: "sh-new-world-sheet",
  imports: [MapWidth],
  template: `
    <div class="sheet bare" role="dialog" aria-label="New project">
      <h2>New project</h2>
      <div class="names">
        <span class="sh-micro">world</span>
        <span class="world"><span class="sh-pill">{{ project.info()?.name }}</span><button class="sh-chip" (click)="project.create()">Select…</button></span>
        @for (role of ROLES; track role.key) {
          <label class="sh-micro" [for]="'name-' + role.key">{{ role.label }}</label>
          <input class="sh-pill" type="text" [id]="'name-' + role.key" [value]="names()[role.key]" (input)="rename(role.key, $any($event.target).value)" />
        }
      </div>
      @if (problem()) { <p class="sh-micro bad">{{ problem() }}</p> }
      <sh-map-width label="Create the project" [create]="true" [names]="names()" [blocked]="!!problem()" />
    </div>
  `,
  styles: `
    .names { display: grid; grid-template-columns: max-content 22ch; gap: 8px 14px; align-items: center; margin-bottom: 18px; }
    .world { display: flex; gap: 8px; align-items: center; }
    input { border: none; font: inherit; font-size: 13px; }
    .bad { color: var(--bad); }
  `,
})
export class NewWorldSheet {
  protected readonly project = inject(ProjectState);
  protected readonly ROLES: { key: keyof WorldNames; label: string }[] = [
    { key: "galaxy", label: "galaxy" },
    { key: "star", label: "solar system" },
    { key: "planet", label: "planet" },
    { key: "moon", label: "moon" },
  ];
  protected readonly names = signal<WorldNames>({ galaxy: "Milky Way", star: "Sol", planet: "Earth", moon: "Moon" });
  protected readonly problem = computed(() => namesProblem(this.names()));

  protected rename(key: keyof WorldNames, value: string): void {
    this.names.update((names) => ({ ...names, [key]: value }));
  }
}

export function idFromName(name: string): string {
  const folded = name.normalize("NFKD").replace(/[^\x00-\x7f]/g, "");
  return folded.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
}

function namesProblem(names: WorldNames): string {
  const ids: WorldNames = { galaxy: idFromName(names.galaxy), star: idFromName(names.star), planet: idFromName(names.planet), moon: idFromName(names.moon) };
  const unnamed = (Object.keys(ids) as (keyof WorldNames)[]).filter((role) => !ids[role]);
  if (unnamed.length) return `the ${unnamed.join(" and the ")} needs a name with a letter or digit`;
  const all = [
    ...Object.values(ids),
    `${ids.star}_stable_habitable_orbit`,
    `${ids.planet}_stable_orbit_1`,
    ...["atmosphere", "biosphere", "magnetosphere", "tectonics"].map((part) => `${ids.planet}_${part}`),
  ];
  const taken = [...new Set(all.filter((id, index) => all.indexOf(id) !== index))].sort();
  return taken.length ? `two names give the same id: ${taken.join(", ")}` : "";
}
