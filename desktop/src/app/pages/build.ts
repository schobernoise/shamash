import { Component, ElementRef, computed, effect, inject, signal, viewChild } from "@angular/core";
import { JobState } from "../state/jobs";
import { ProjectState } from "../state/project";

@Component({
  selector: "sh-build",
  template: `
    <section class="bracket steps">
      <h2>build</h2>
      @for (step of jobs.steps(); track step.name) {
        <label class="micro">
          <input type="checkbox" [checked]="chosen().has(step.name)" (change)="toggle(step.name)" />
          {{ step.name }} <span class="label">{{ step.label }}</span>
        </label>
      }
      <div class="actions">
        <button class="key-button micro" [disabled]="!!blocked()" (click)="jobs.start(null)">build everything</button>
        <button class="key-button micro" [disabled]="!!blocked() || !chosen().size" (click)="jobs.start(ordered())">
          build chosen
        </button>
        <button class="key-button micro" [disabled]="!jobs.running()" (click)="jobs.cancel()">cancel</button>
      </div>
      @if (blocked(); as reason) {
        <p class="micro">{{ reason }}</p>
      }
    </section>
    <section class="bracket run">
      @if (jobs.job(); as job) {
        <div class="micro state" [class.bad]="job.state === 'failed'">
          job {{ job.id }} · {{ job.state }}
          @if (jobs.step(); as step) {
            · {{ step.number }}/{{ step.total }} {{ step.label }}
          }
          @if (job.exit_code) {
            · exit code {{ job.exit_code }}
          }
        </div>
        <div class="ruler"><div class="done" [style.width.%]="progress()"></div></div>
        <pre #log>@for (line of jobs.log(); track $index) {<span [class]="line.level">{{ prefix(line.level) }}{{ line.message }}
</span>}</pre>
      } @else {
        <p class="micro">no build since the server started</p>
      }
    </section>
  `,
  styles: `
    :host {
      display: grid;
      grid-template-columns: 400px 1fr;
      gap: 24px;
      height: 100%;
      min-height: 0;
    }
    h2 {
      margin: 0 0 16px;
      font-weight: 400;
    }
    .steps label {
      display: block;
      padding: 3px 0;
      cursor: pointer;
    }
    input {
      accent-color: var(--accent);
    }
    .key-button {
      white-space: nowrap;
    }
    .label {
      color: var(--ink-dim);
      text-transform: none;
      letter-spacing: 0;
    }
    .actions {
      display: flex;
      gap: 8px;
      margin: 20px 0 12px;
    }
    .run {
      display: grid;
      grid-template-rows: auto auto 1fr;
      gap: 10px;
      min-height: 0;
    }
    .state.bad {
      color: var(--bad);
    }
    .ruler {
      position: relative;
    }
    .done {
      position: absolute;
      inset: 0 auto 0 0;
      background: var(--accent);
      opacity: 0.35;
    }
    pre {
      margin: 0;
      overflow: auto;
      font-family: var(--font-micro);
      font-size: 11px;
      line-height: 1.5;
      white-space: pre-wrap;
      word-break: break-all;
      user-select: text;
    }
    .DEBUG {
      color: var(--ink-dim);
    }
    .WARNING {
      color: var(--warn);
    }
    .ERROR,
    .CRITICAL {
      color: var(--bad);
    }
  `,
})
export class BuildPage {
  protected readonly jobs = inject(JobState);
  private readonly project = inject(ProjectState);
  protected readonly chosen = signal<ReadonlySet<string>>(new Set());
  private readonly logView = viewChild<ElementRef<HTMLElement>>("log");

  protected readonly ordered = computed(() =>
    this.jobs
      .steps()
      .map((step) => step.name)
      .filter((name) => this.chosen().has(name)),
  );

  protected readonly blocked = computed(() => {
    if (!this.project.info()) return "open a project first: F4";
    if (this.jobs.running()) return "a build is running";
    if (this.project.dirty()) return "world.yml has unsaved changes, and a build reads the file: ctrl+s first";
    return null;
  });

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

  protected toggle(name: string): void {
    this.chosen.update((chosen) => {
      const next = new Set(chosen);
      if (!next.delete(name)) next.add(name);
      return next;
    });
  }

  protected prefix(level: string): string {
    return level === "WARNING" ? "! " : "";
  }
}
