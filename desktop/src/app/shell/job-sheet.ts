import { Component, ElementRef, computed, effect, inject, viewChild } from "@angular/core";
import { JobState } from "../state/jobs";
import { SheetState } from "../state/sheets";

@Component({
  selector: "sh-job-sheet",
  template: `
    <div class="sheet" role="dialog" aria-label="Build">
      <button class="sh-cell close" aria-label="Close" (click)="sheets.open.set(null)">✕</button>
      <h2>Build</h2>
      @if (jobs.job(); as job) {
        <div class="sh-micro" [class.bad]="job.state === 'failed'">
          job {{ job.id }} · {{ job.state }}{{ job.steps ? " · " + job.steps.join(", ") : " · everything" }}
          @if (jobs.step(); as step) { · {{ step.number }}/{{ step.total }} {{ step.label }} }
        </div>
        <div class="bar"><i [style.width.%]="progress()"></i></div>
        <pre #log>@for (line of jobs.log(); track $index) {<span [class]="line.level">{{ line.level === "WARNING" ? "! " : "" }}{{ line.message }}
</span>}</pre>
      } @else {
        <p class="hint">No build since the app started.</p>
      }
      <div class="buttons">
        <button class="sh-button go" [disabled]="!!jobs.refusal()" (click)="jobs.start(null)">Build everything</button>
        <button class="sh-button" [disabled]="!jobs.running()" (click)="jobs.cancel()">Cancel</button>
      </div>
      @if (jobs.refusal(); as reason) { <p class="hint">{{ reason }}</p> }
    </div>
  `,
  styles: `
    .sheet { width: min(640px, calc(100% - 24px)); }
    .bar { height: 3px; border-radius: var(--radius-pill); background: var(--surface-inset); overflow: hidden; }
    .bar i { display: block; height: 100%; background: var(--accent); }
    pre { margin: 0; max-height: 46vh; overflow: auto; font-family: var(--font-micro); font-size: 11px; line-height: 1.5; white-space: pre-wrap; word-break: break-all; user-select: text; }
    .DEBUG { color: var(--ink-dim); }
    .WARNING { color: var(--warn); }
    .ERROR, .CRITICAL, .bad { color: var(--bad); }
    .buttons { display: flex; gap: 8px; }
  `,
})
export class JobSheet {
  protected readonly jobs = inject(JobState);
  protected readonly sheets = inject(SheetState);
  private readonly logView = viewChild<ElementRef<HTMLElement>>("log");

  protected readonly progress = computed(() => {
    const [job, step] = [this.jobs.job(), this.jobs.step()];
    if (job?.state === "succeeded") return 100;
    return step ? (100 * (step.number - 1)) / step.total : 0;
  });

  constructor() {
    effect(() => {
      this.jobs.log();
      const view = this.logView()?.nativeElement;
      if (view) queueMicrotask(() => (view.scrollTop = view.scrollHeight));
    });
  }
}
