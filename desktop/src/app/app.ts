import { Component, computed, inject } from "@angular/core";
import { RouterOutlet } from "@angular/router";
import { Welcome } from "./pages/welcome";
import { DocsSheet } from "./shell/docs-sheet";
import { JobSheet } from "./shell/job-sheet";
import { NewWorldSheet } from "./shell/new-world-sheet";
import { ProjectSheet } from "./shell/project-sheet";
import { SettingsSheet } from "./shell/settings-sheet";
import { TopEdge, applyTheme, followSystemTheme, themeChoice } from "./shell/top-edge";
import { JobState } from "./state/jobs";
import { ProjectState, desktop } from "./state/project";
import { SheetState } from "./state/sheets";
import { WorldState } from "./state/world";

@Component({
  selector: "sh-root",
  imports: [DocsSheet, JobSheet, NewWorldSheet, ProjectSheet, RouterOutlet, SettingsSheet, TopEdge, Welcome],
  template: `
    @if (project.welcome()) {
      <sh-welcome />
    } @else {
    <sh-top-edge />
    <main class="stage">
      <router-outlet />
      @if (project.needsWorld()) { <sh-new-world-sheet /> }
      @if (sheets.open() === "project") { <sh-project-sheet /> }
      @if (sheets.open() === "job") { <sh-job-sheet /> }
      @if (sheets.open() === "settings") { <sh-settings-sheet /> }
      @if (sheets.open() === "docs") { <sh-docs-sheet /> }
    </main>
    }
    <div class="status sh-micro" [class.bad]="status().tone === 'bad'">{{ status().text }}</div>
  `,
  styles: `
    .status { position: fixed; right: 16px; bottom: 8px; z-index: 5; pointer-events: none; max-width: 60vw; text-align: right; }
    .status.bad { color: var(--bad); text-transform: none; letter-spacing: 0; }
  `,
  host: { "(document:keydown)": "onKey($event)" },
})
export class App {
  protected readonly world = inject(WorldState);
  protected readonly project = inject(ProjectState);
  private readonly jobs = inject(JobState);
  protected readonly sheets = inject(SheetState);

  protected readonly status = computed(() => {
    const error = this.world.error();
    if (error) return { tone: "bad", text: error.message };
    if (this.project.conflict()) return { tone: "bad", text: "world.yml changed on disk: reload or overwrite in the project sheet" };
    if (this.jobs.running()) return { tone: "", text: this.building() };
    if (this.world.computing()) return { tone: "", text: "computing" };
    return { tone: "", text: this.world.snapshot() ? "" : "no world" };
  });

  private building(): string {
    const step = this.jobs.step();
    return step ? `building ${step.number}/${step.total} · ${step.label}` : "building";
  }

  constructor() {
    applyTheme(themeChoice());
    followSystemTheme();
    this.project.start().catch((error: Error) => this.world.failure.set(error));
  }

  protected onKey(event: KeyboardEvent): void {
    if (event.key === "s" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      (this.project.info() || !desktop ? this.project.save() : this.project.saveAs()).catch((error: Error) => this.world.failure.set(error));
    }
  }
}
