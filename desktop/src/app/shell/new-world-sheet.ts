import { NgTemplateOutlet } from "@angular/common";
import { Component, computed, inject, input, output, signal } from "@angular/core";
import { ProjectState, type WorldNames } from "../state/project";
import { Tip } from "./tooltip";
import { WorldState } from "../state/world";
import { JobState } from "../state/jobs";

export const DEFAULT_MAP_WIDTH = 10000;
const MIN_MAP_WIDTH = 512;

@Component({
  selector: "sh-map-width",
  imports: [NgTemplateOutlet],
  template: `
    @if (advanced()) {
      <details>
        <summary class="sh-micro">show advanced settings</summary>
        <ng-container *ngTemplateOutlet="widthRow" />
      </details>
    } @else {
      <ng-container *ngTemplateOutlet="widthRow" />
    }
    <ng-template #widthRow>
      <label class="width">
        <span class="sh-micro">Map width</span>
        <input class="sh-pill" type="number" [min]="MIN" step="1" [value]="width()" (input)="width.set($any($event.target).valueAsNumber)" />
        <span class="sh-micro">px · moons 4096</span>
      </label>
    </ng-template>
    <button class="sh-button go" [disabled]="busy() || blocked() || !(width() >= MIN)" (click)="go()">{{ busy() ? "Starting the maps…" : label() }}</button>
  `,
  styles: `
    :host { display: grid; gap: 14px; justify-items: start; }
    summary { cursor: pointer; list-style: none; color: var(--ink-dim); }
    summary::before { content: "▸ "; }
    details[open] summary { margin-bottom: 10px; }
    details[open] summary::before { content: "▾ "; }
    .width { display: flex; align-items: center; gap: 10px; }
    input { width: 10ch; border: none; text-align: right; font: inherit; font-size: 13px; }
  `,
})
export class MapWidth {
  private readonly project = inject(ProjectState);
  private readonly world = inject(WorldState);
  private readonly jobs = inject(JobState);
  readonly label = input("Start maps");
  readonly create = input(false);
  readonly advanced = input(false);
  readonly names = input<WorldNames | null>(null);
  readonly blocked = input(false);
  readonly done = output();
  protected readonly MIN = MIN_MAP_WIDTH;
  protected readonly width = signal(DEFAULT_MAP_WIDTH);
  protected readonly busy = signal(false);

  protected go(): void {
    this.busy.set(true);
    const preset = this.create() ? this.project.preset() : null;
    (this.create() ? this.project.createWorld(this.width(), this.names()) : this.project.startMaps(this.width()))
      .then(() => {
        if (preset) this.jobs.start(null, null, true, false, null, null, false, () => this.jobs.start(null));
        this.done.emit();
      })
      .catch((error: Error) => this.world.failure.set(error))
      .finally(() => this.busy.set(false));
  }
}

@Component({
  selector: "sh-new-world-sheet",
  imports: [MapWidth, Tip],
  template: `
    <div class="sheet bare" role="dialog" aria-label="New project">
      <h2>New project{{ project.preset() ? " · " + project.preset()!.name : "" }}</h2>
      <div class="names">
        <span class="sh-micro">world</span>
        <span class="world"><span class="sh-pill">{{ project.info()?.name }}</span><button class="sh-chip" (click)="project.create()">Select…</button></span>
        @for (role of ROLES; track role.key) {
          <label class="sh-micro" [for]="'name-' + role.key">{{ role.label }}</label>
          <input class="sh-pill" type="text" [id]="'name-' + role.key" [value]="names()[role.key]" [class.clash]="!!problems()[role.key]" [shTip]="problems()[role.key]" (input)="rename(role.key, $any($event.target).value)" />
        }
      </div>
      @if (!project.preset()?.template) {
        <sh-map-width label="Create the project" [create]="true" [advanced]="true" [names]="names()" [blocked]="blocked()" />
      } @else if (jobs.running()) {
        <div class="unpacking" role="status">
          <div class="bar"><i [style.width.%]="100 * (jobs.fraction() ?? 0)"></i></div>
          @if (jobs.status(); as status) { <span class="sh-micro">{{ status }}</span> }
          <button class="sh-button" (click)="jobs.cancel()">Cancel</button>
        </div>
      } @else {
        <button class="sh-button go" [disabled]="blocked()" (click)="unpack()">Create the project</button>
      }
    </div>
  `,
  styles: `
    .names { display: grid; grid-template-columns: max-content 22ch; gap: 8px 14px; align-items: center; margin-bottom: 18px; }
    .world { display: flex; gap: 8px; align-items: center; }
    input { border: none; font: inherit; font-size: 13px; }
    .clash { box-shadow: inset 0 0 0 1.5px var(--bad); }
    .unpacking { display: grid; gap: 8px; justify-items: start; }
    .bar { width: 100%; height: 3px; border-radius: var(--radius-pill); background: var(--surface-inset); overflow: hidden; }
    .bar i { display: block; height: 100%; background: var(--accent); }
  `,
})
export class NewWorldSheet {
  protected readonly project = inject(ProjectState);
  protected readonly jobs = inject(JobState);
  private readonly world = inject(WorldState);
  protected readonly ROLES: { key: keyof WorldNames; label: string }[] = [
    { key: "galaxy", label: "galaxy" },
    { key: "star", label: "solar system" },
    { key: "planet", label: "planet" },
    { key: "moon", label: "moon" },
  ];
  protected readonly names = signal<WorldNames>({ galaxy: "Milky Way", star: "Sol", planet: "Earth", moon: "Moon" });
  protected readonly problems = computed(() => (this.project.preset()?.template ? blankNames(this.names()) : namesProblems(this.names())));
  protected readonly blocked = computed(() => Object.keys(this.problems()).length > 0);

  protected unpack(): void {
    const [template, names] = [this.project.preset()!.key, this.names()];
    this.jobs.start(null, null, false, false, null, null, false, () => this.project.openTemplate(names).catch((error: Error) => this.world.failure.set(error)), template);
  }

  protected rename(key: keyof WorldNames, value: string): void {
    this.names.update((names) => ({ ...names, [key]: value }));
  }
}

export function idFromName(name: string): string {
  const folded = name.normalize("NFKD").replace(/[^\x00-\x7f]/g, "");
  return folded.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
}

function blankNames(names: WorldNames): Partial<Record<keyof WorldNames, string>> {
  return Object.fromEntries((Object.keys(names) as (keyof WorldNames)[]).filter((role) => !idFromName(names[role])).map((role) => [role, "needs a name with a letter or digit"]));
}

function namesProblems(names: WorldNames): Partial<Record<keyof WorldNames, string>> {
  const ids: WorldNames = { galaxy: idFromName(names.galaxy), star: idFromName(names.star), planet: idFromName(names.planet), moon: idFromName(names.moon) };
  const owned: Record<keyof WorldNames, string[]> = {
    galaxy: [ids.galaxy],
    star: [ids.star, `${ids.star}_stable_habitable_orbit`],
    planet: [ids.planet, `${ids.planet}_stable_orbit_1`, ...["atmosphere", "biosphere", "magnetosphere", "tectonics"].map((part) => `${ids.planet}_${part}`)],
    moon: [ids.moon],
  };
  const all = Object.values(owned).flat();
  const roles = Object.keys(ids) as (keyof WorldNames)[];
  return Object.fromEntries(
    roles.flatMap((role) => {
      if (!ids[role]) return [[role, "needs a name with a letter or digit"]];
      const taken = owned[role].filter((id) => all.indexOf(id) !== all.lastIndexOf(id));
      return taken.length ? [[role, `gives the same id as another name: ${taken.join(", ")}`]] : [];
    }),
  );
}
