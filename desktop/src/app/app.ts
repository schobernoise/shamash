import { Component, computed, effect, inject, untracked } from "@angular/core";
import { RouterOutlet } from "@angular/router";
import { Welcome } from "./pages/welcome";
import { DocsSheet } from "./shell/docs-sheet";
import { ExportPage } from "./shell/export-page";
import { ImportSheet } from "./shell/import-sheet";
import { Foot } from "./shell/foot";
import { BuildPage } from "./shell/build-page";
import { LogSheet } from "./shell/log-sheet";
import { NewWorldSheet } from "./shell/new-world-sheet";
import { Notices } from "./shell/notices";
import { ProjectSheet } from "./shell/project-sheet";
import { SettingsSheet } from "./shell/settings-sheet";
import { TopEdge, applyTheme, followSystemTheme, themeChoice } from "./shell/top-edge";
import { LogState } from "./state/log";
import { ProjectState, desktop } from "./state/project";
import { applyShadows, shadowsOn } from "./state/preferences";
import { SheetState } from "./state/sheets";
import { UpdateState } from "./state/update";
import { ViewportState } from "./state/viewport";
import { WorldState } from "./state/world";

@Component({
  selector: "sh-root",
  imports: [BuildPage, DocsSheet, ExportPage, Foot, ImportSheet, LogSheet, NewWorldSheet, Notices, ProjectSheet, RouterOutlet, SettingsSheet, TopEdge, Welcome],
  template: `
    @if (project.welcome()) {
      <sh-welcome />
      @if (sheets.open() === "docs") { <sh-docs-sheet style="--top-row: 0px" /> }
    } @else {
    <sh-top-edge />
    <main class="stage">
      <router-outlet />
      @if (project.needsWorld()) { <sh-new-world-sheet /> }
      @if (sheets.open() === "project") { <sh-project-sheet /> }
      @if (sheets.open() === "log") { <sh-log-sheet /> }
      @if (sheets.open() === "settings") { <sh-settings-sheet /> }
      @if (sheets.open() === "docs") { <sh-docs-sheet /> }
      @if (sheets.open() === "export") { <sh-export-page /> }
      @if (sheets.open() === "import") { <sh-import-sheet /> }
      @if (sheets.open() === "build") { <sh-build-page /> }
    </main>
    @if (viewport.compact()) { <sh-foot /> }
    }
    <sh-notices />
    @if (status(); as text) { <div class="status sh-micro">{{ text }}</div> }
  `,
  styles: `
    .status { position: fixed; right: 16px; bottom: calc(var(--foot-row) + 8px); z-index: 5; pointer-events: none; max-width: 60vw; text-align: right; animation: status-in 1ms 300ms both; }
    @keyframes status-in { from { visibility: hidden; } }
  `,
  host: { "(document:keydown)": "onKey($event)", "(document:pointerup)": "$event.isPrimary && world.released()", "(document:pointercancel)": "$event.isPrimary && world.released()" },
})
export class App {
  protected readonly world = inject(WorldState);
  protected readonly project = inject(ProjectState);
  private readonly log = inject(LogState);
  protected readonly sheets = inject(SheetState);
  protected readonly viewport = inject(ViewportState);

  protected readonly status = computed(() => {
    if (this.world.computing()) return "computing";
    return this.world.snapshot() ? "" : "no world";
  });

  constructor() {
    document.addEventListener("pointerdown", (event) => event.isPrimary && event.button === 0 && this.world.pressed(), { capture: true });
    applyTheme(themeChoice());
    applyShadows(shadowsOn());
    effect(() => {
      this.viewport.compact();
      untracked(() => applyTheme(themeChoice()));
    });
    followSystemTheme();
    let lastError = "";
    effect(() => {
      if (this.world.computing()) return;
      const message = this.world.error()?.message ?? "";
      if (message && message !== lastError) untracked(() => this.log.fail(message));
      lastError = message;
    });
    effect(() => {
      if (this.project.conflict()) untracked(() => this.log.fail("world.yml changed on disk: reload or overwrite in the project sheet"));
    });
    inject(UpdateState).start();
    this.project.start().catch((error: Error) => this.world.failure.set(error));
  }

  protected onKey(event: KeyboardEvent): void {
    if (event.key === "s" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      (this.project.info() || !desktop ? this.project.save() : this.project.saveAs()).catch((error: Error) => this.world.failure.set(error));
    }
    const key = event.key.toLowerCase();
    if ((key === "z" || key === "y") && (event.ctrlKey || event.metaKey) && !event.altKey && !typing(event.target)) {
      event.preventDefault();
      if (key === "y" || event.shiftKey) this.world.redo();
      else this.world.undo();
    }
  }
}

// Text fields and contenteditable titles keep the browser's own undo.
function typing(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  if (target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement) return true;
  return target instanceof HTMLInputElement && !["range", "checkbox", "radio", "button"].includes(target.type);
}
