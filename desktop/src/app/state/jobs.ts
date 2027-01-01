import { Injectable, computed, inject, signal } from "@angular/core";
import type { BuildStep, Job, JobDone, JobLog, JobProgress, JobStep } from "@src/api/types";
import { request } from "../map/api";
import { LogState } from "./log";
import { verboseLog } from "./preferences";
import { ProjectState } from "./project";
import { WorldState } from "./world";

export interface Moment {
  snapshot_at?: number;
  remove_snapshot?: string;
  extend?: number;
  remove_snapshots?: boolean;
}

const BASE = "/v1/project/jobs";
const LOG_LIMIT = 1000;
const WORLD_CHANGED = "world.yml changed on disk since it was opened.";

@Injectable({ providedIn: "root" })
export class JobState {
  private readonly world = inject(WorldState);
  private readonly project = inject(ProjectState);
  private readonly notes = inject(LogState);
  readonly steps = signal<BuildStep[]>([]);
  readonly job = signal<Job | null>(null);
  readonly step = signal<JobStep | null>(null);
  readonly part = signal<JobProgress | null>(null);
  readonly log = signal<JobLog[]>([]);
  readonly running = computed(() => this.job()?.state === "running");
  readonly locked = computed(() => this.running() && this.job()?.steps?.[0] !== "export");
  readonly movesPlates = computed(() => {
    const steps = this.job()?.steps;
    return this.locked() && !steps?.every((name) => name !== "tectonics" && this.steps().some((step) => step.name === name));
  });
  readonly fraction = computed(() => {
    const [step, part] = [this.step(), this.part()];
    if (!step) return null;
    return (step.number - 1 + (part ? part.done / part.total : 0)) / step.total;
  });
  readonly status = computed(() => {
    const [step, part] = [this.step(), this.part()];
    if (!step) return "";
    const head = step.total > 1 ? `step ${step.number} of ${step.total} · ${step.label}` : step.label;
    return part ? `${head} · ${part.done}/${part.total} ${part.label ?? ""}`.trimEnd() : head;
  });
  readonly refusal = computed(() => {
    if (!this.project.info()) return "no project is open";
    if (this.running()) return "a build is running";
    if (this.project.conflict()) return WORLD_CHANGED;
    return null;
  });
  private source: EventSource | null = null;

  constructor() {
    this.report(request<BuildStep[]>("/v1/schema/build-steps").then(({ body }) => this.steps.set(body)));
    this.report(
      request<{ jobs: Job[] }>(BASE).then(({ body }) => {
        if (body.jobs.length) this.follow(body.jobs[0], false);
      }),
    );
  }

  start(steps: string[] | null, snapshot: string | null = null, plates = false, nextSnapshot = false, exportKind: string | null = null, body: string | null = null, repaintTexture = false, then: (() => void) | null = null, template: string | null = null, moment: Moment | null = null): void {
    const asked = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ steps, snapshot, plates, next_snapshot: nextSnapshot, export: exportKind, body, verbose: verboseLog(), repaint_texture: repaintTexture, template, ...moment }),
    };
    const saved = this.project.dirty() ? this.project.save() : Promise.resolve();
    this.report(
      saved.then(() => {
        if (this.project.conflict()) throw new Error(WORLD_CHANGED);
        return request<Job>(BASE, asked).then(({ body }) => this.follow(body, true, then));
      }),
    );
  }

  cancel(): void {
    this.report(request<Job>(`${BASE}/${this.job()!.id}:cancel`, { method: "POST" }));
  }

  private follow(job: Job, notify = true, then: (() => void) | null = null): void {
    this.source?.close();
    this.job.set(job);
    this.step.set(null);
    this.part.set(null);
    this.log.set([]);
    const source = new EventSource(`${BASE}/${job.id}/events`);
    source.addEventListener("step", (event) => {
      const step = JSON.parse(event.data) as JobStep;
      this.step.set(step);
      this.part.set(null);
      if (notify) this.notes.inform(`building ${step.number}/${step.total} · ${step.label}`);
    });
    source.addEventListener("progress", (event) => this.part.set(JSON.parse(event.data) as JobProgress));
    source.addEventListener("log", (event) => {
      const line = JSON.parse(event.data) as JobLog;
      this.log.update((lines) => [...lines, line].slice(-LOG_LIMIT));
      this.notes.build(line.level, line.message);
    });
    source.addEventListener("done", (event) => {
      const done = JSON.parse(event.data) as JobDone;
      this.job.update((current) => current && { ...current, state: done.state, exit_code: done.exit_code });
      source.close();
      if (done.state === "succeeded" && then) then();
      if (!notify) return;
      const error = [...this.log()].reverse().find((l) => l.level === "ERROR");
      if (done.state === "failed") this.notes.finished("failed", error ? `failed · ${error.message}` : "last job failed");
      else if (done.state === "succeeded") this.notes.finished("succeeded", "last job succeeded");
      else this.notes.inform(`last job ${done.state}`);
    });
    this.source = source;
  }

  private report(action: Promise<unknown>): void {
    action.catch((error: Error) => this.world.failure.set(error));
  }
}
