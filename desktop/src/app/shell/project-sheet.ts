import { Component, inject, signal } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { Tip } from "./tooltip";
import { ProjectState, desktop } from "../state/project";
import { SheetState } from "../state/sheets";
import { WorldState } from "../state/world";

@Component({
  selector: "sh-project-sheet",
  imports: [Tip],
  template: `
    <div class="sh-page">
    <div class="sheet paged" role="dialog" aria-label="Project">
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
      } @else {
        @if (!bridge) {
          <div class="buttons">
            <button class="sh-button" (click)="run(project.loadSample())">Load the seed world</button>
            <label class="sh-button">Open .yml<input type="file" accept=".yml,.yaml" (change)="importYaml($event.target)" hidden /></label>
          </div>
        }
      }
      @if (bridge) {
        <section class="sh-card projects">
          <div class="sh-grid">
            <button class="sh-cell" aria-label="Open project…" shTip="Open project…" [innerHTML]="icons.open" (click)="run(project.open())"></button>
            <button class="sh-cell" aria-label="New project…" shTip="New project…" [innerHTML]="icons.create" (click)="run(project.create())"></button>
          </div>
          @for (folder of project.recent(); track folder) {
            <button class="recent" (click)="run(project.openRecent(folder))">{{ folder }}</button>
          }
        </section>
      }
      @if (problem()) { <p class="hint bad">{{ problem() }}</p> }
    </div>
    </div>
  `,
  styles: `
    .row .value { font-size: 13px; text-align: right; word-break: break-all; }
    .buttons { display: flex; flex-wrap: wrap; gap: 8px; }
    .recent { all: unset; cursor: pointer; font-size: 13px; color: var(--ink-dim); }
    .recent:hover { color: var(--accent-ink); }
    .warn { color: var(--warn); }
    .bad { color: var(--bad); }
    .projects { display: grid; gap: 8px; justify-items: start; }
    .projects .sh-cell { min-width: 38px; }
    .projects ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linejoin: round; stroke-linecap: round; }
  `,
  host: { "(document:keydown.escape)": "sheets.open.set(null)" },
})
export class ProjectSheet {
  protected readonly project = inject(ProjectState);
  protected readonly world = inject(WorldState);
  protected readonly sheets = inject(SheetState);
  protected readonly bridge = desktop;
  protected readonly problem = signal("");
  protected readonly icons = (() => {
    const trust = inject(DomSanitizer);
    return {
      open: trust.bypassSecurityTrustHtml('<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5V14.5h14V6.5H8.5L7 5z" /></svg>'),
      create: trust.bypassSecurityTrustHtml('<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M2 5V14.5h14V6.5H8.5L7 5z" /><path d="M9 8.5v4.5M6.75 10.75h4.5" /></svg>'),
    };
  })();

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
