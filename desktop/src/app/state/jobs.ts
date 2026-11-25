import { Injectable, computed, inject, signal } from "@angular/core";
import type { BuildStep, Job, JobDone, JobLog, JobStep } from "@src/api/types";
import { request } from "../map/api";
import { ProjectState } from "./project";
import { WorldState } from "./world";

const BASE = "/v1/project/jobs";
const LOG_LIMIT = 1000;

@Injectable({ providedIn: "root" })
export class JobState {
  private readonly world = inject(WorldState);
  private readonly project = inject(ProjectState);
  readonly steps = signal<BuildStep[]>([]);
  readonly job = signal<Job | null>(null);
  readonly step = signal<JobStep | null>(null);
  readonly log = signal<JobLog[]>([]);
  readonly running = computed(() => this.job()?.state === "running");
  readonly refusal = computed(() => {
    if (!this.project.info()) return "no project is open";
    if (this.running()) return "a build is running";
    if (this.project.dirty()) return "world.yml has unsaved changes, and a build reads the file: save first (ctrl+s)";
    return null;
  });
  private source: EventSource | null = null;

  constructor() {
    this.report(request<BuildStep[]>("/v1/schema/build-steps").then(({ body }) => this.steps.set(body)));
    this.report(
      request<{ jobs: Job[] }>(BASE).then(({ body }) => {
        if (body.jobs.length) this.follow(body.jobs[0]);
      }),
    );
  }

  start(steps: string[] | null, snapshot: number | null = null, plates = false, nextPhase = false, exportKind: string | null = null, body: string | null = null): void {
    const asked = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ steps, snapshot, plates, next_phase: nextPhase, export: exportKind, body }),
    };
    this.report(request<Job>(BASE, asked).then(({ body }) => this.follow(body)));
  }

  cancel(): void {
    this.report(request<Job>(`${BASE}/${this.job()!.id}:cancel`, { method: "POST" }));
  }

  private follow(job: Job): void {
    this.source?.close();
    this.job.set(job);
    this.step.set(null);
    this.log.set([]);
    const source = new EventSource(`${BASE}/${job.id}/events`);
    source.addEventListener("step", (event) => this.step.set(JSON.parse(event.data) as JobStep));
    source.addEventListener("log", (event) =>
      this.log.update((lines) => [...lines, JSON.parse(event.data) as JobLog].slice(-LOG_LIMIT)),
    );
    source.addEventListener("done", (event) => {
      const done = JSON.parse(event.data) as JobDone;
      this.job.update((current) => current && { ...current, state: done.state, exit_code: done.exit_code });
      source.close();
    });
    this.source = source;
  }

  private report(action: Promise<unknown>): void {
    action.catch((error: Error) => this.world.failure.set(error));
  }
}
