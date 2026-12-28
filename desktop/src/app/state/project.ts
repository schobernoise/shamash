import { Injectable, computed, effect, inject, signal, untracked } from "@angular/core";
import { Router } from "@angular/router";
import { ApiError } from "@src/api/client";
import type { Envelope } from "@src/api/types";
import { request } from "../map/api";
import { WatchState } from "./watch";
import { WorldState } from "./world";
import { PRESETS, type Preset } from "./presets";

const SAVE_AS = "shamash-desktop.save-as";
const PRESET = "shamash-desktop.preset";
const AUTO_SAVE_MS = 1000;

export interface DesktopBridge {
  openProject(): Promise<boolean>;
  newProject(): Promise<boolean>;
  recentProjects(): Promise<string[]>;
  openRecent(folder: string): Promise<boolean>;
  closeProject(): Promise<boolean>;
  openInProject(relative: string): Promise<string>;
  exportFromProject(relative: string): Promise<{ path: string | null; error?: string }>;
  savePdf(name: string): Promise<string | null>;
  setTitleBar(color: string, symbolColor: string): void;
}

export interface WorldNames {
  galaxy: string;
  star: string;
  planet: string;
  moon: string;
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
  private readonly watch = inject(WatchState);
  private readonly router = inject(Router);
  private readonly busy = signal(false);
  readonly info = signal<ProjectInfo | null>(null);
  readonly recent = signal<string[]>([]);
  readonly conflict = signal<string | null>(null);
  readonly welcome = signal(false);
  readonly needsWorld = signal(false);
  private readonly etag = signal<string | null>(null);
  private readonly saved = signal<Envelope | null>(null);
  private discarding = false;
  // The stream reports world.yml up to a second late, so right after our own
  // save it still carries the old ETag; only a value it has not reported
  // before is a change on disk (round 0.3: the stale one reloaded the world
  // several times after every autosave and cleared the History).
  private seenOutside: string | null = null;

  readonly dirty = computed(() => this.world.draft() !== this.saved());
  readonly created = computed(() => !!this.info()?.has_world && !this.needsWorld());

  constructor() {
    effect((onCleanup) => {
      const [draft, info, conflict, busy] = [this.world.draft(), this.info(), this.conflict(), this.busy()];
      if (!info || conflict || busy || draft === this.saved()) return;
      const timer = setTimeout(() => this.save().catch((error: Error) => this.world.failure.set(error)), AUTO_SAVE_MS);
      onCleanup(() => clearTimeout(timer));
    });
    window.addEventListener("beforeunload", (event) => {
      if (this.dirty() && !this.discarding) event.preventDefault();
    });
    effect(() => {
      const outside = this.watch.fingerprint()?.world;
      const [known, busy, conflict] = [this.etag(), this.busy(), this.conflict()];
      if (!outside || !known || busy || outside === this.seenOutside) return;
      this.seenOutside = outside;
      if (outside === known || outside === conflict) return;
      untracked(() => (this.dirty() ? this.conflict.set(outside) : this.reload().catch((error: Error) => this.world.failure.set(error))));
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
    if (!info) return desktop ? this.welcome.set(true) : this.loadSample();
    if (!info.has_world) {
      if (!sessionStorage.getItem(SAVE_AS)) return this.needsWorld.set(true);
      await request(`${BASE}:create`, { method: "POST" });
      this.info.set({ ...info, has_world: true });
    }
    await this.opened();
  }

  readonly preset = signal<Preset | null>(PRESETS.find((preset) => preset.key === sessionStorage.getItem(PRESET)) ?? null);

  async createFrom(preset: Preset): Promise<boolean> {
    sessionStorage.setItem(PRESET, preset.key);
    const went = await this.create();
    if (!went) sessionStorage.removeItem(PRESET);
    return went;
  }

  async createWorld(width: number, names: WorldNames | null = null): Promise<void> {
    const preset = this.preset()?.key ?? null;
    await request(`${BASE}:create`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ width, names, preset }) });
    sessionStorage.removeItem(PRESET);
    this.info.update((info) => info && { ...info, has_world: true, has_map: true });
    this.needsWorld.set(false);
    await this.opened();
    const star = this.world.entities().find((entity) => entity.type === "Star");
    await this.router.navigate(star ? ["/sigma", star.id, "foundation"] : ["/sigma"]);
  }

  async openTemplate(names: WorldNames): Promise<void> {
    sessionStorage.removeItem(PRESET);
    this.info.update((info) => info && { ...info, has_world: true, has_map: true });
    this.needsWorld.set(false);
    await this.opened();
    await this.world.addLocalGroup();
    for (const galaxy of (this.world.draft()?.world.entities ?? []).filter((entity) => entity.type === "Galaxy" && entity.id !== "milky_way")) await this.world.remove(galaxy.id);
    this.world.draft.update((draft) => draft && { ...draft, world: { ...draft.world, name: this.info()?.name ?? draft.world.name } });
    const ids: Record<keyof WorldNames, string> = { galaxy: "milky_way", star: "sol", planet: "earth", moon: "earth_moon_1" };
    for (const role of Object.keys(ids) as (keyof WorldNames)[]) this.world.edit(ids[role], { name: names[role] });
    await this.save();
    await this.router.navigate(["/sigma", ids.star, "foundation"]);
  }

  async startMaps(width: number): Promise<void> {
    await request(`${BASE}/maps`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ width }) });
    this.info.update((info) => info && { ...info, has_map: true });
  }

  private async opened(): Promise<void> {
    await this.reload();
    await this.takeStashedDraft();
    this.watch.follow();
  }

  async loadSample(): Promise<void> {
    await this.world.loadDefault();
    this.saved.set(this.world.draft());
  }

  async saveAs(): Promise<boolean> {
    sessionStorage.setItem(SAVE_AS, JSON.stringify(this.world.draft()));
    this.discarding = true;
    const went = await desktop!.newProject();
    this.discarding = went;
    if (!went) sessionStorage.removeItem(SAVE_AS);
    return went;
  }

  private async takeStashedDraft(): Promise<void> {
    const stashed = sessionStorage.getItem(SAVE_AS);
    if (!stashed) return;
    await this.world.load(Promise.resolve(JSON.parse(stashed) as Envelope));
    await this.save();
    sessionStorage.removeItem(SAVE_AS);
  }

  async reload(): Promise<void> {
    this.busy.set(true);
    try {
      const { body, etag } = await request<Envelope>(`${BASE}/world`);
      await this.world.load(Promise.resolve(body));
      this.etag.set(etag);
      this.saved.set(this.world.draft());
      this.conflict.set(null);
    } finally {
      this.busy.set(false);
    }
  }

  async save(overwrite = false): Promise<void> {
    const draft = this.world.draft();
    if (!this.info() || !draft) return;
    const etag = overwrite ? this.conflict() : this.etag();
    this.busy.set(true);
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
    } finally {
      this.busy.set(false);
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

  async close(): Promise<boolean> {
    this.discarding = true;
    const went = await desktop!.closeProject();
    this.discarding = went;
    return went;
  }

  private async leave(go: () => Promise<boolean>): Promise<boolean> {
    if (this.dirty() && !confirm(`${this.info() ? "world.yml" : "This world"} has unsaved changes. Discard them?`)) return false;
    this.discarding = true;
    const went = await go();
    this.discarding = went;
    return went;
  }
}
