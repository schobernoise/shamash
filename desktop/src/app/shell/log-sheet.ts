import { Component, ElementRef, computed, effect, inject, viewChild } from "@angular/core";
import { JobState } from "../state/jobs";
import { LogState } from "../state/log";
import { SheetState } from "../state/sheets";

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
          @if (jobs.step(); as step) { · {{ step.number }}/{{ step.total }} {{ step.label }} }
        </div>
        <div class="bar"><i [style.width.%]="progress()"></i></div>
      }
      <div class="buttons">
        <button class="sh-button go" [disabled]="!!jobs.refusal()" (click)="jobs.start(null)">Build everything</button>
        <button class="sh-button" [disabled]="!jobs.running()" (click)="jobs.cancel()">Cancel</button>
      </div>
      @if (jobs.refusal(); as reason) { <p class="hint">{{ reason }}</p> }
      <pre #list>@for (entry of log.entries(); track entry.id) {<span [class]="entry.weight + ' ' + entry.level"><span class="at">{{ time(entry.at) }}</span>{{ entry.level === "WARNING" ? "! " : "" }}{{ entry.text }}
</span>}</pre>
    </div>
    </div>
  `,
  styles: `
    .bar { height: 3px; border-radius: var(--radius-pill); background: var(--surface-inset); overflow: hidden; }
    .bar i { display: block; height: 100%; background: var(--accent); }
    pre { margin: 0; max-height: 64vh; overflow: auto; font-family: var(--font-micro); font-size: 11px; line-height: 1.5; white-space: pre-wrap; word-break: break-all; user-select: text; }
    .at { display: inline-block; width: 9ch; color: var(--ink-faint); }
    .major, .minor { font-family: var(--font-ui); font-size: 12px; }
    .DEBUG { color: var(--ink-dim); }
    .WARNING { color: var(--warn); }
    .ERROR, .CRITICAL, .bad { color: var(--bad); }
    .buttons { display: flex; gap: 8px; }
  `,
  host: { "(document:keydown.escape)": "sheets.open.set(null)" },
})
export class LogSheet {
  protected readonly jobs = inject(JobState);
  protected readonly log = inject(LogState);
  protected readonly sheets = inject(SheetState);
  private readonly listView = viewChild<ElementRef<HTMLElement>>("list");

  protected readonly progress = computed(() => {
    const [job, step] = [this.jobs.job(), this.jobs.step()];
    if (job?.state === "succeeded") return 100;
    return step ? (100 * (step.number - 1)) / step.total : 0;
  });

  constructor() {
    this.log.seen();
    effect(() => {
      this.log.entries();
      const view = this.listView()?.nativeElement;
      if (view) queueMicrotask(() => (view.scrollTop = view.scrollHeight));
    });
  }

  protected time(at: Date): string {
    return at.toTimeString().slice(0, 8);
  }
}
