import { Component, inject, signal } from "@angular/core";
import { ProjectState, desktop } from "../state/project";
import { SheetState } from "../state/sheets";
import { WorldState } from "../state/world";

@Component({
  selector: "sh-project-sheet",
  template: `
    <div class="sheet" role="dialog" aria-label="Project">
      <button class="sh-cell close" aria-label="Close" (click)="sheets.open.set(null)">✕</button>
      <h2>Project</h2>
      @if (project.info(); as info) {
        <div class="row"><span class="sh-micro">Folder</span><span class="value">{{ info.path }}</span></div>
        <div class="row"><span class="sh-micro">World</span><span class="value" [class.warn]="project.dirty()">world.yml{{ project.dirty() ? " · unsaved" : "" }}</span></div>
        <div class="row"><span class="sh-micro">Maps</span><span class="value">{{ info.has_map ? "a map.yml per body" : "none yet" }}</span></div>
        @if (project.conflict()) {
          <p class="hint bad">world.yml changed on disk since it was opened.</p>
          <div class="buttons">
            <button class="sh-button" (click)="run(project.reload())">Reload from disk</button>
            <button class="sh-button" (click)="run(project.save(true))">Overwrite with mine</button>
          </div>
        }
        <div class="buttons">
          <button class="sh-button go" [disabled]="!project.dirty()" (click)="run(project.save())">Save · ctrl+s</button>
          <label class="sh-button">Import .yml<input type="file" accept=".yml,.yaml" (change)="importYaml($event.target)" hidden /></label>
          <button class="sh-button" [disabled]="!world.draft()" (click)="run(project.exportYaml())">Export .yml</button>
          @if (bridge) { <button class="sh-button" (click)="reveal()">Show folder</button> }
        </div>
        <p class="hint">Saving writes world.yml as shamash -p prints it; an import replaces the draft until you save.</p>
      } @else {
        <p class="hint">No project is open. A project is a folder: its world is world.yml, each body's maps sit in a folder beside it.</p>
        @if (!bridge) {
          <div class="buttons">
            <button class="sh-button" (click)="run(project.loadSample())">Load the seed world</button>
            <label class="sh-button">Open .yml<input type="file" accept=".yml,.yaml" (change)="importYaml($event.target)" hidden /></label>
          </div>
        }
      }
      @if (bridge) {
        <div class="buttons">
          <button class="sh-button" (click)="run(project.open())">Open project…</button>
          <button class="sh-button" (click)="run(project.create())">New project…</button>
        </div>
        @for (folder of project.recent(); track folder) {
          <button class="recent" (click)="run(project.openRecent(folder))">{{ folder }}</button>
        }
      }
      @if (problem()) { <p class="hint bad">{{ problem() }}</p> }
    </div>
  `,
  styles: `
    .row .value { font-size: 13px; text-align: right; word-break: break-all; }
    .buttons { display: flex; flex-wrap: wrap; gap: 8px; }
    .recent { all: unset; cursor: pointer; font-size: 13px; color: var(--ink-dim); }
    .recent:hover { color: var(--accent-ink); }
    .warn { color: var(--warn); }
    .bad { color: var(--bad); }
  `,
})
export class ProjectSheet {
  protected readonly project = inject(ProjectState);
  protected readonly world = inject(WorldState);
  protected readonly sheets = inject(SheetState);
  protected readonly bridge = desktop;
  protected readonly problem = signal("");

  protected run(action: Promise<unknown>): void {
    this.problem.set("");
    action.catch((error: Error) => this.problem.set(error.message));
  }

  protected async importYaml(target: EventTarget | null): Promise<void> {
    const file = (target as HTMLInputElement).files?.[0];
    if (file) this.run(this.world.loadYaml(await file.text()));
  }

  protected reveal(): void {
    desktop!.openInProject(".").then((error) => this.problem.set(error));
  }
}
