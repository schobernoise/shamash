import { Component, computed, inject, signal } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import desktopPackage from "../../../package.json";
import { LOGO_FULL } from "../shell/glyphs";
import { ProjectState } from "../state/project";
import { SheetState } from "../state/sheets";
import { WorldState } from "../state/world";
import { PRESETS, type Preset } from "../state/presets";
import { TemplateState } from "../state/templates";

const GUIDE = "guides/general-desktop-guide";

@Component({
  selector: "sh-welcome",
  host: { "[class.draggable]": "!sheets.open()" },
  template: `
    <div class="welcome">
      <header>
        <h1 class="logo" aria-label="shamash" [innerHTML]="logo"></h1>
      </header>
      <div class="actions">
        <button class="sh-button go" (click)="run(project.create())">New project…</button>
        <button class="sh-button" (click)="run(project.open())">Open project…</button>
        <button class="sh-button" (click)="sheets.docs(GUIDE)">Documentation</button>
      </div>
      <section class="sh-card">
        <span class="title">Templates</span>
        <div class="scroller">
        <div class="presets" #list role="group" aria-label="Templates" (scroll)="scrolled.set(list.scrollTop)">
        @for (preset of PRESETS; track preset.key) {
          <button class="preset" [disabled]="downloading()" (click)="run(choose(preset))">
            <img [src]="'presets/' + preset.key + '.webp'" alt="" />
            <span class="name">{{ preset.name }}</span>
            <span class="line">{{ preset.line }}</span>
            @if (preset.template && templates.status(); as status) {
              @if (status.state === "running") {
                <span class="line">Downloading · {{ status.done_mb }} of {{ status.total_mb ?? "…" }} MB</span>
                <span class="bar"><i [style.width.%]="status.total_mb ? (100 * status.done_mb) / status.total_mb : 0"></i></span>
              } @else if (status.state === "failed") {
                <span class="line bad">Download failed · {{ status.error }}</span>
              }
            }
          </button>
        }
        </div>
        @if (PRESET_ROWS > 1) {
          <div class="arrows">
            <button class="sh-cell" aria-label="Previous row" [disabled]="scrolled() < 1" (click)="step(list, -1)"><svg viewBox="0 0 12 12" width="12" height="12"><path d="M2 8l4-4 4 4" /></svg></button>
            <button class="sh-cell" aria-label="Next row" [disabled]="scrolled() >= (PRESET_ROWS - 1) * list.clientHeight - 1" (click)="step(list, 1)"><svg viewBox="0 0 12 12" width="12" height="12"><path d="M2 4l4 4 4-4" /></svg></button>
          </div>
        }
        </div>
      </section>
      @if (project.recent().length) {
        <section class="sh-card">
          <span class="title">Recent</span>
          <div class="rows">
            @for (folder of project.recent(); track folder) {
              <button class="recent" (click)="run(project.openRecent(folder))">{{ folder }}</button>
            }
          </div>
        </section>
      }
    </div>
    <span class="version sh-micro">{{ version }}</span>
  `,
  styles: `
    :host { display: grid; place-items: center; height: 100vh; }
    :host(.draggable) { app-region: drag; }
    button, section { app-region: no-drag; }
    .welcome { display: grid; gap: 28px; justify-items: center; width: min(520px, calc(100vw - 32px)); }
    header { display: flex; align-items: center; gap: 18px; }
    .logo { margin: 0; color: var(--ink); line-height: 0; }
    .logo ::ng-deep svg { width: min(360px, calc(100vw - 32px)); height: auto; }
    .actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; }
    .presets { display: grid; grid-template-columns: repeat(3, 1fr); grid-auto-rows: var(--preset-row); gap: 0 10px; max-height: var(--preset-row); overflow-y: auto; scroll-snap-type: y mandatory; scrollbar-width: none; overscroll-behavior: contain; --preset-row: 176px; }
    .scroller { display: grid; grid-template-columns: 1fr auto; gap: 8px; align-items: center; }
    .arrows { display: grid; gap: 6px; }
    .arrows svg { fill: none; stroke: currentColor; stroke-width: 1.5; }
    .arrows button:disabled { opacity: 0.3; }
    .preset { all: unset; box-sizing: border-box; scroll-snap-align: start; scroll-snap-stop: always; overflow: hidden; border-radius: var(--radius-cell); display: grid; justify-items: center; align-content: start; gap: 4px; padding: 12px 10px; cursor: pointer; text-align: center; }
    .preset:hover { background: var(--hover-wash); }
    .preset:focus-visible { outline: 2px solid var(--accent-ink); }
    .preset img { width: 96px; height: 96px; }
    .preset .name { font-size: 13px; color: var(--ink); }
    .preset .line { font-size: 11px; color: var(--ink-dim); line-height: 1.35; }
    .preset .bad { color: var(--bad); }
    .preset .bar { width: 100%; height: 3px; border-radius: var(--radius-pill); background: var(--surface-inset); overflow: hidden; }
    .preset .bar i { display: block; height: 100%; background: var(--accent); }
    .version { position: fixed; left: 16px; bottom: 8px; text-transform: none; }
    section { gap: 4px; width: min(520px, 100%); box-sizing: border-box; }
    .rows { display: grid; max-height: calc(8 * var(--recent-row)); overflow-y: auto; scrollbar-width: thin; scrollbar-color: var(--hair-strong) transparent; --recent-row: 25px; }
    .recent { all: unset; cursor: pointer; padding: 4px 0; height: calc(var(--recent-row) - 8px); line-height: calc(var(--recent-row) - 8px); font-size: 13px; color: var(--ink-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .recent:hover { color: var(--accent-ink); }
  `,
})
export class Welcome {
  protected readonly project = inject(ProjectState);
  protected readonly sheets = inject(SheetState);
  protected readonly version = desktopPackage.version;
  protected readonly GUIDE = GUIDE;
  protected readonly PRESETS = PRESETS;
  protected readonly PRESET_ROWS = Math.ceil(PRESETS.length / 3);
  protected readonly scrolled = signal(0);
  protected readonly templates = inject(TemplateState);
  protected readonly downloading = computed(() => this.templates.status()?.state === "running");
  private readonly world = inject(WorldState);
  protected readonly logo = inject(DomSanitizer).bypassSecurityTrustHtml(LOGO_FULL);

  protected async choose(preset: Preset): Promise<void> {
    if (preset.template && !(await this.templates.downloaded(preset.key))) return;
    await this.project.createFrom(preset);
  }

  protected step(list: HTMLElement, rows: number): void {
    list.scrollBy({ top: rows * list.clientHeight, behavior: "smooth" });
  }

  protected run(action: Promise<unknown>): void {
    action.catch((error: Error) => this.world.failure.set(error));
  }
}
