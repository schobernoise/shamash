import { Component, computed, inject } from "@angular/core";
import { Router, RouterOutlet } from "@angular/router";
import { KEYS } from "./app.routes";
import { THEME_KEY, TopEdge, applyTheme } from "./shell/top-edge";
import { JobState } from "./state/jobs";
import { ProjectState, desktop } from "./state/project";
import { WorldState } from "./state/world";

@Component({
  selector: "sh-root",
  imports: [RouterOutlet, TopEdge],
  template: `
    <sh-top-edge />
    <main class="stage"><router-outlet /></main>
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
  private readonly router = inject(Router);

  protected readonly status = computed(() => {
    const error = this.world.error();
    if (error) return { tone: "bad", text: error.message };
    if (this.project.conflict()) return { tone: "bad", text: "world.yml changed on disk: reload or overwrite in Files" };
    if (this.jobs.running()) return { tone: "", text: this.building() };
    if (this.world.computing()) return { tone: "", text: "computing" };
    return { tone: "", text: this.world.snapshot() ? "" : "no world" };
  });

  private building(): string {
    const step = this.jobs.step();
    return step ? `building ${step.number}/${step.total} · ${step.label}` : "building";
  }

  constructor() {
    applyTheme(localStorage.getItem(THEME_KEY) ?? "dark");
    this.project.start().then(
      () => {
        if (desktop && !this.project.info()) this.router.navigate(["/files"]);
      },
      (error: Error) => this.world.failure.set(error),
    );
  }

  protected onKey(event: KeyboardEvent): void {
    const path = KEYS[event.key];
    if (path) {
      event.preventDefault();
      this.router.navigateByUrl(path);
    }
    if (event.key === "s" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      this.project.save().catch((error: Error) => this.world.failure.set(error));
    }
  }
}
