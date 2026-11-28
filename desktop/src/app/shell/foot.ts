import { Component, computed, inject } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { JobState } from "../state/jobs";
import { LogState } from "../state/log";
import { SheetState } from "../state/sheets";
import { MODE_GLYPH } from "./glyphs";

@Component({
  selector: "sh-foot",
  template: `
    <div class="sh-mode sh-grid" role="group" aria-label="Docs">
      <button [attr.aria-pressed]="sheets.open() === 'docs'" aria-label="Docs" [innerHTML]="docs" (click)="sheets.toggleDocs()"></button>
    </div>
    <button class="latest" aria-label="Log" [attr.aria-pressed]="sheets.open() === 'log'" (click)="openLog()">
      @if (jobs.running()) { <i class="log-spin" aria-hidden="true"></i> } @else if (log.unseenFailure()) { <i class="log-dot" aria-hidden="true"></i> }
      <span class="text" [class.bad]="latest()?.weight === 'major'">{{ latest()?.text }}</span>
    </button>
  `,
  styles: `
    :host { display: flex; align-items: center; gap: 12px; height: var(--foot-row); padding: 0 8px; border-top: var(--hairline) solid var(--hair); }
    .sh-mode button { width: 28px; height: 24px; }
    .sh-mode ::ng-deep svg { width: 14px; height: 15px; }
    .latest { all: unset; flex: 1; min-width: 0; height: 100%; display: flex; align-items: center; justify-content: flex-end; gap: 8px; cursor: pointer; font-family: var(--font-micro); font-size: 10px; letter-spacing: 0.06em; color: var(--ink-dim); }
    .latest[aria-pressed="true"] { color: var(--accent-ink); }
    .text { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
    .bad { color: var(--bad); }
    .log-spin { flex: none; width: 10px; height: 10px; border-radius: 50%; border: 1.5px solid transparent; border-top-color: var(--accent); border-right-color: var(--accent); animation: log-turn 1s linear infinite; }
    .log-dot { flex: none; width: 7px; height: 7px; border-radius: 50%; background: var(--bad); }
    @keyframes log-turn { to { transform: rotate(360deg); } }
    @media (prefers-reduced-motion: reduce) { .log-spin { animation: none; } }
  `,
})
export class Foot {
  protected readonly sheets = inject(SheetState);
  protected readonly jobs = inject(JobState);
  protected readonly log = inject(LogState);
  protected readonly docs = inject(DomSanitizer).bypassSecurityTrustHtml(MODE_GLYPH.docs);
  protected readonly latest = computed(() => this.log.entries().filter((e) => e.weight !== "build").at(-1));

  protected openLog(): void {
    this.log.seen();
    this.sheets.open.set(this.sheets.open() === "log" ? null : "log");
  }
}
