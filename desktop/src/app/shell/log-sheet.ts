import { Component, ElementRef, computed, effect, inject, signal, viewChild } from "@angular/core";
import { JobState } from "../state/jobs";
import { LogState } from "../state/log";
import { SheetState } from "../state/sheets";
import { type LogFilter, logFilter, setLogFilter } from "../state/preferences";

const RANK: Record<string, number> = { DEBUG: 0, INFO: 1, WARNING: 2, ERROR: 3, CRITICAL: 3 };
const LEAST: Record<LogFilter, number> = { all: 0, warnings: 2, errors: 3 };
const FILTERS: [LogFilter, string][] = [["all", "All"], ["warnings", "Warnings"], ["errors", "Errors"]];

@Component({
  selector: "sh-log-sheet",
  template: `
    <div class="sh-page">
    <div class="sheet paged" role="dialog" aria-label="Log">
      <button class="sh-cell close" aria-label="Close" (click)="sheets.open.set(null)">✕</button>
      <h2>Log</h2>
      @if (jobs.job(); as job) {
        <div class="sh-micro" [class.bad]="job.state === 'failed'">
          job {{ job.id }} · {{ job.state }}{{ job.steps ? " · " + job.steps.join(", ") : " · everything" }}
          @if (jobs.status(); as status) { · {{ status }} }
        </div>
        <div class="bar"><i [style.width.%]="progress()"></i></div>
      }
      <div class="buttons">
        <button class="sh-button go" [disabled]="!!jobs.refusal()" (click)="jobs.start(null)">Build everything</button>
        <button class="sh-button" [disabled]="!jobs.running()" (click)="jobs.cancel()">Cancel</button>
      </div>
      @if (jobs.refusal(); as reason) { <p class="hint">{{ reason }}</p> }
      <div class="sh-grid filter" role="group" aria-label="Show">
        @for (f of filters; track f[0]) {
          <button class="sh-cell" [attr.data-filter]="f[0]" [attr.aria-pressed]="filter() === f[0]" (click)="choose(f[0])">{{ f[1] }}</button>
        }
      </div>
      <pre #list>@for (entry of shown(); track entry.id) {<span [class]="entry.weight + ' ' + entry.level"><span class="at">{{ time(entry.at) }}</span>{{ entry.level === "WARNING" ? "! " : "" }}{{ entry.text }}
</span>}</pre>
    </div>
    </div>
  `,
  styles: `
    .bar { height: 3px; border-radius: var(--radius-pill); background: var(--surface-inset); overflow: hidden; }
    .bar i { display: block; height: 100%; background: var(--accent); }
    pre { margin: 0; max-height: 64vh; overflow: auto; font-family: var(--font-micro); font-size: 11px; line-height: 1.5; white-space: pre-wrap; word-break: break-all; }
    .at { display: inline-block; width: 9ch; color: var(--ink-faint); }
    .major, .minor { font-family: var(--font-ui); font-size: 12px; }
    .DEBUG { color: var(--ink-dim); }
    .WARNING { color: var(--warn); }
    .ERROR, .CRITICAL, .bad { color: var(--bad); }
    .buttons { display: flex; gap: 8px; }
    .filter { display: flex; align-self: flex-start; width: max-content; }
    .filter button { padding: 3px 10px; font-family: var(--font-micro); font-size: 10px; letter-spacing: 0.06em; }
    .filter button[data-filter="warnings"][aria-pressed="true"] { box-shadow: var(--shadow-press), inset 0 0 0 1.5px var(--warn); }
    .filter button[data-filter="errors"][aria-pressed="true"] { box-shadow: var(--shadow-press), inset 0 0 0 1.5px var(--bad); }
  `,
  host: { "(document:keydown.escape)": "sheets.open.set(null)" },
})
export class LogSheet {
  protected readonly jobs = inject(JobState);
  protected readonly log = inject(LogState);
  protected readonly sheets = inject(SheetState);
  private readonly listView = viewChild<ElementRef<HTMLElement>>("list");

  protected readonly filters = FILTERS;
  protected readonly filter = signal(logFilter());
  protected readonly shown = computed(() => {
    const least = LEAST[this.filter()];
    return this.log.entries().filter((entry) => (RANK[entry.level] ?? 1) >= least);
  });

  protected choose(filter: LogFilter): void {
    this.filter.set(filter);
    setLogFilter(filter);
  }

  protected readonly progress = computed(() => {
    if (this.jobs.job()?.state === "succeeded") return 100;
    return 100 * (this.jobs.fraction() ?? 0);
  });

  constructor() {
    this.log.seen();
    effect(() => {
      this.shown();
      const view = this.listView()?.nativeElement;
      if (view) queueMicrotask(() => (view.scrollTop = view.scrollHeight));
    });
  }

  protected time(at: Date): string {
    return at.toTimeString().slice(0, 8);
  }
}
