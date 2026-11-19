import { Injectable, computed, inject, signal } from "@angular/core";
import { ApiError } from "@web/api/client";
import type { Envelope } from "@web/api/types";
import { request } from "../map/api";
import { WorldState } from "./world";

export interface DesktopBridge {
  openProject(): Promise<boolean>;
  newProject(): Promise<boolean>;
  recentProjects(): Promise<string[]>;
  openRecent(folder: string): Promise<boolean>;
  openInProject(relative: string): Promise<string>;
  setTitleBar(color: string, symbolColor: string): void;
}

export interface ProjectInfo {
  name: string;
  path: string;
  has_world: boolean;
  has_map: boolean;
}

const BASE = "/v1/project";

export const desktop = (window as unknown as { shamashDesktop?: DesktopBridge }).shamashDesktop;

@Injectable({ providedIn: "root" })
export class ProjectState {
  private readonly world = inject(WorldState);
  readonly info = signal<ProjectInfo | null>(null);
  readonly recent = signal<string[]>([]);
  readonly conflict = signal<string | null>(null);
  private readonly etag = signal<string | null>(null);
  private readonly saved = signal<Envelope | null>(null);
  private discarding = false;

  readonly dirty = computed(() => this.info() !== null && this.world.draft() !== this.saved());

  constructor() {
    window.addEventListener("beforeunload", (event) => {
      if (this.dirty() && !this.discarding) event.preventDefault();
    });
  }

  async start(): Promise<void> {
    const info = await request<ProjectInfo>(BASE).then(
      ({ body }) => body,
      (error: Error) => {
        if (error instanceof ApiError && error.code === "PROJECT_NOT_OPEN") return null;
        throw error;
      },
    );
    this.info.set(info);
    if (desktop) this.recent.set(await desktop.recentProjects());
    if (!info) return desktop ? undefined : this.world.loadDefault();
    if (!info.has_world) {
      await request(`${BASE}:create`, { method: "POST" });
      this.info.set({ ...info, has_world: true });
    }
    await this.reload();
  }

  async reload(): Promise<void> {
    const { body, etag } = await request<Envelope>(`${BASE}/world`);
    await this.world.load(Promise.resolve(body));
    this.etag.set(etag);
    this.saved.set(this.world.draft());
    this.conflict.set(null);
  }

  async save(overwrite = false): Promise<void> {
    const draft = this.world.draft();
    if (!this.info() || !draft) return;
    const etag = overwrite ? this.conflict() : this.etag();
    try {
      const { body } = await request<{ etag: string }>(`${BASE}/world`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", "If-Match": etag ?? "" },
        body: JSON.stringify(draft),
      });
      this.etag.set(body.etag);
      this.saved.set(draft);
      this.conflict.set(null);
    } catch (error) {
      if (error instanceof ApiError && error.code === "WORLD_CHANGED") {
        this.conflict.set(String(error.details["etag"]));
        return;
      }
      throw error;
    }
  }

  async exportYaml(): Promise<void> {
    const yaml = await this.world.saveAsYaml();
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([yaml], { type: "application/yaml" }));
    link.download = `${this.world.draft()?.world.name || "world"}.yml`;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  open(): Promise<boolean> {
    return this.leave(() => desktop!.openProject());
  }

  create(): Promise<boolean> {
    return this.leave(() => desktop!.newProject());
  }

  openRecent(folder: string): Promise<boolean> {
    return this.leave(() => desktop!.openRecent(folder));
  }

  private async leave(go: () => Promise<boolean>): Promise<boolean> {
    if (this.dirty() && !confirm("world.yml has unsaved changes. Discard them?")) return false;
    this.discarding = true;
    const went = await go();
    this.discarding = went;
    return went;
  }
}
