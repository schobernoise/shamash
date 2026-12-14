import { Component, computed, effect, inject, signal } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { formatSnapshotId } from "@src/lib/format";
import { listProjects, readSnapshots, readStates, type StepState } from "../map/api";
import { STACK, worded } from "../phi/layers";
import { stellarObjects } from "../sigma/model";
import { JobState } from "../state/jobs";
import { SheetState } from "../state/sheets";
import { WorldState } from "../state/world";
import { MODE_GLYPH } from "./glyphs";
import { Tip } from "./tooltip";

const UNBUILT = ["ready", "stale", "blocked"];
const BUILDABLE = new Set([...STACK.map((layer) => layer.id), "erosion"]);

interface BodyBuild {
  id: string;
  name: string;
  snapshot: string | null;
  states: StepState[];
}

@Component({
  selector: "sh-build-page",
  imports: [Tip],
  template: `
    <div class="sh-page">
    <div class="sheet paged build-page" role="dialog" aria-label="Build">
      <button class="sh-cell close" aria-label="Close" (click)="sheets.open.set(null)">✕</button>
      <h2>Build</h2>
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
      <div class="cards">
        @for (body of bodies(); track body.id) {
          <section class="sh-card">
            <header>
              <h3>{{ body.name }}</h3>
              <span class="sh-micro">{{ body.snapshot ? format(body.snapshot) : "no snapshot" }}</span>
            </header>
            @for (row of rowsOf(body); track row.id) {
              <div class="row">
                <i class="dot" [class]="'dot ' + row.dot"></i>
                <span class="name">{{ row.name }}</span>
                <span class="state sh-micro">{{ row.state }}</span>
                <span class="reason">{{ row.reason }}</span>
                <button class="sh-cell hammer" [attr.aria-label]="row.label" [shTip]="row.label" [disabled]="!!row.refusal" [innerHTML]="hammer" (click)="build(body, row.steps)"></button>
              </div>
            }
            <div class="all">
              <button class="sh-button" [disabled]="!!allRefusal(body)" [shTip]="allRefusal(body) ?? ''" (click)="build(body, allSteps(body))">Build all</button>
            </div>
          </section>
        }
      </div>
    </div>
    </div>
  `,
  styles: `
    .bar { height: 3px; border-radius: var(--radius-pill); background: var(--surface-inset); overflow: hidden; }
    .bar i { display: block; height: 100%; background: var(--accent); }
    .bad { color: var(--bad); }
    .buttons { display: flex; gap: 8px; }
    .hint { color: var(--ink-dim); font-size: 13px; margin: 0; }
    .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 16px; }
    header { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin-bottom: 6px; }
    h3 { margin: 0; font-size: 14px; font-weight: 600; }
    .row { display: grid; grid-template-columns: 10px 84px 56px 1fr 28px; align-items: center; gap: 8px; min-height: 30px; }
    .dot { width: 9px; height: 9px; border-radius: 50%; border: 1.5px solid var(--ink); box-sizing: border-box; }
    .dot.built { background: var(--accent); border-color: var(--accent); }
    .dot.stale { background: var(--ink); }
    .dot.ready { background: var(--ground); }
    .dot.off { background: var(--ground); border-color: var(--ink-faint); }
    .name { font-size: 13px; }
    .state { color: var(--ink-dim); }
    .reason { font-size: 12px; color: var(--ink-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .hammer { width: 28px; height: 24px; padding: 0; }
    .hammer ::ng-deep svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 1.3; }
    .all { display: flex; justify-content: flex-end; margin-top: 8px; }
  `,
  host: { "(document:keydown.escape)": "sheets.open.set(null)" },
})
export class BuildPage {
  protected readonly jobs = inject(JobState);
  protected readonly sheets = inject(SheetState);
  private readonly world = inject(WorldState);
  protected readonly hammer = inject(DomSanitizer).bypassSecurityTrustHtml(MODE_GLYPH.build);
  protected readonly format = formatSnapshotId;
  private readonly project = signal<{ name: string; bodies: string[] } | null>(null);
  protected readonly bodies = signal<BodyBuild[]>([]);
  private readonly order = computed(() => stellarObjects(this.world.entities()).map((o) => ({ id: o.entity.id, name: o.name })));

  protected readonly progress = computed(() => {
    if (this.jobs.job()?.state === "succeeded") return 100;
    return 100 * (this.jobs.fraction() ?? 0);
  });

  constructor() {
    listProjects()
      .then(([first]) => this.project.set(first ?? null))
      .catch((error: Error) => this.world.failure.set(error));
    effect(() => {
      const [project, order] = [this.project(), this.order()];
      this.jobs.job()?.state;
      if (project) void this.load(project, order);
    });
  }

  protected rowsOf(body: BodyBuild) {
    return STACK.map((layer) => {
      const state = body.states.find((s) => s.step === layer.id);
      const steps = this.stepsFor(body, layer.id);
      const refusal = this.jobs.refusal() ?? (state?.state === "off" ? (state.reason ?? `${layer.name} is off`) : this.startRefusal(body, steps));
      const label = refusal ?? `Build ${steps.join(", ")} for ${formatSnapshotId(body.snapshot!)}`;
      return { id: layer.id, name: layer.name, state: state?.state ?? "", reason: state?.reason ? worded(state.reason) : "", dot: dotOf(state), steps, refusal, label };
    });
  }

  protected allSteps(body: BodyBuild): string[] {
    return body.states.filter((s) => BUILDABLE.has(s.step) && s.state !== "off").map((s) => s.step);
  }

  protected allRefusal(body: BodyBuild): string | null {
    return this.jobs.refusal() ?? this.startRefusal(body, this.allSteps(body));
  }

  private startRefusal(body: BodyBuild, steps: string[]): string | null {
    if (body.snapshot === null) return "no snapshot yet";
    const first = body.states.find((s) => s.step === steps[0]);
    return first?.state === "blocked" ? worded(first.reason ?? `${first.step} is blocked`) : null;
  }

  protected build(body: BodyBuild, steps: string[]): void {
    this.jobs.start(steps, body.snapshot);
  }

  private stepsFor(body: BodyBuild, step: string): string[] {
    const end = body.states.findIndex((s) => s.step === step);
    const before = body.states.slice(0, end).filter((s) => BUILDABLE.has(s.step) && UNBUILT.includes(s.state)).map((s) => s.step);
    return [...before, step];
  }

  private async load(project: { name: string; bodies: string[] }, order: { id: string; name: string }[]): Promise<void> {
    try {
      const mapped = order.filter((o) => project.bodies.includes(o.id));
      this.bodies.set(
        await Promise.all(
          mapped.map(async ({ id, name }) => {
            const { latest } = await readSnapshots(project.name, id);
            return { id, name, snapshot: latest, states: await readStates(project.name, id, latest) };
          }),
        ),
      );
    } catch (error) {
      this.world.failure.set(error as Error);
    }
  }
}

function dotOf(state: StepState | undefined): string {
  if (state?.state === "stale") return "stale";
  if (state?.state === "off" || state?.state === "blocked") return "off";
  return state?.state === "built" ? "built" : "ready";
}
