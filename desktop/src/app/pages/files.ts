import { Component, computed, inject } from "@angular/core";
import { SpecTable, type SpecRow } from "../micro/spec-table";
import { ProjectState, desktop } from "../state/project";
import { WorldState } from "../state/world";

@Component({
  selector: "sh-files",
  imports: [SpecTable],
  template: `
    @if (project.info(); as info) {
      <section class="bracket">
        <h2>project</h2>
        <sh-spec-table [rows]="projectRows()" />
        @if (project.conflict()) {
          <p class="micro bad">world.yml changed on disk since it was opened</p>
          <div class="actions">
            <button class="key-button micro" (click)="run(project.reload())">reload from disk</button>
            <button class="key-button micro" (click)="run(project.save(true))">overwrite with mine</button>
          </div>
        }
        <div class="actions">
          <button class="key-button micro" [disabled]="!project.dirty()" (click)="run(project.save())">save · ctrl+s</button>
          <label class="key-button micro">
            import .yml
            <input type="file" accept=".yml,.yaml" (change)="importYaml($event.target)" hidden />
          </label>
          <button class="key-button micro" [disabled]="!world.draft()" (click)="exportYaml()">export .yml</button>
        </div>
        <p class="micro">saving writes world.yml in this folder as shamash -p prints it; import replaces the draft until you save</p>
      </section>
    } @else if (desktop) {
      <section class="bracket">
        <h2>no project open</h2>
        <p class="micro">a project is a folder: its world is world.yml, its maps sit beside it</p>
      </section>
    }
    @if (desktop) {
      <section class="bracket">
        <h2>projects</h2>
        <div class="actions">
          <button class="key-button micro" (click)="run(project.open())">open project…</button>
          <button class="key-button micro" (click)="run(project.create())">new project…</button>
        </div>
        @for (folder of project.recent(); track folder) {
          <button class="recent micro" (click)="run(project.openRecent(folder))">{{ folder }}</button>
        }
      </section>
    } @else if (!project.info()) {
      <section class="bracket">
        <h2>world file</h2>
        <sh-spec-table [rows]="worldRows()" />
        <div class="actions">
          <button class="key-button micro" (click)="world.loadDefault()">load seed world</button>
          <label class="key-button micro">
            open .yml
            <input type="file" accept=".yml,.yaml" (change)="importYaml($event.target)" hidden />
          </label>
          <button class="key-button micro" [disabled]="!world.draft()" (click)="exportYaml()">save .yml</button>
        </div>
        <p class="micro">saving writes what the engine computes from the current draft, as shamash -p would</p>
      </section>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: 24px;
      align-content: start;
    }
    section {
      max-width: 640px;
    }
    h2 {
      margin: 0 0 16px;
      font-weight: 400;
    }
    .actions {
      display: flex;
      gap: 8px;
      margin: 20px 0 12px;
    }
    .bad {
      color: var(--bad);
    }
    .recent {
      display: block;
      background: none;
      border: none;
      color: inherit;
      padding: 4px 0;
      cursor: pointer;
      text-align: left;
    }
    .recent:hover {
      color: var(--accent);
    }
  `,
})
export class FilesPage {
  protected readonly world = inject(WorldState);
  protected readonly project = inject(ProjectState);
  protected readonly desktop = desktop;

  protected readonly worldRows = computed<SpecRow[]>(() => {
    const world = this.world.draft()?.world;
    return [
      ["name", world?.name || "—"],
      ["description", world?.description || "—"],
      ["entities", String(world?.entities.length ?? 0)],
    ];
  });

  protected readonly projectRows = computed<SpecRow[]>(() => {
    const info = this.project.info();
    return [
      ["folder", info?.path ?? "—"],
      ["world", this.project.dirty() ? "world.yml · unsaved" : "world.yml"],
      ["map", info?.has_map ? "a map.yml per body" : "none yet"],
      ...this.worldRows(),
    ];
  });

  protected run(action: Promise<unknown>): void {
    action.catch((error: Error) => this.world.failure.set(error));
  }

  protected async importYaml(target: EventTarget | null): Promise<void> {
    const file = (target as HTMLInputElement).files?.[0];
    if (file) this.run(this.world.loadYaml(await file.text()));
  }

  protected exportYaml(): void {
    this.world.saveAsYaml().then(
      (yaml) => {
        const link = document.createElement("a");
        link.href = URL.createObjectURL(new Blob([yaml], { type: "application/yaml" }));
        link.download = `${this.world.draft()?.world.name || "world"}.yml`;
        link.click();
        URL.revokeObjectURL(link.href);
      },
      (error: Error) => this.world.failure.set(error),
    );
  }
}
