import { Component, inject, input, output, signal } from "@angular/core";
import { ProjectState } from "../state/project";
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
    <button class="sh-button go" [disabled]="busy() || !(width() >= MIN)" (click)="go()">{{ busy() ? "Starting the maps…" : label() }}</button>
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
  readonly done = output();
  protected readonly MIN = MIN_MAP_WIDTH;
  protected readonly width = signal(DEFAULT_MAP_WIDTH);
  protected readonly busy = signal(false);

  protected go(): void {
    this.busy.set(true);
    (this.create() ? this.project.createWorld(this.width()) : this.project.startMaps(this.width()))
      .then(() => this.done.emit())
      .catch((error: Error) => this.world.failure.set(error))
      .finally(() => this.busy.set(false));
  }
}

@Component({
  selector: "sh-new-world-sheet",
  imports: [MapWidth],
  template: `
    <div class="sheet" role="dialog" aria-label="New project">
      <h2>New project</h2>
      <p class="hint">{{ project.info()?.path }} gets Sol, Earth and the Moon as world.yml, and maps for Earth and its moon at this width.</p>
      <sh-map-width label="Create the project" [create]="true" />
    </div>
  `,
})
export class NewWorldSheet {
  protected readonly project = inject(ProjectState);
}
