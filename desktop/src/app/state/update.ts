import { Injectable, inject, signal } from "@angular/core";
import desktopPackage from "../../../package.json";
import { LogState } from "./log";
import { setUpdateCheck, updateCheck } from "./preferences";
import { desktop } from "./project";

export const REPOSITORY = "https://codeberg.org/schobernoise/shamash";
const RELEASES = "https://codeberg.org/api/v1/repos/schobernoise/shamash/releases?limit=50";
const FOUND = "shamash-desktop.update";
const TIMEOUT_MS = 10_000;

interface Release {
  tag_name: string;
  assets: { name: string }[];
}

export interface Update {
  version: string;
  url: string;
}

function installers(): string[] {
  if (navigator.userAgent.includes("Windows")) return [".exe"];
  if (navigator.userAgent.includes("Mac OS")) return [".dmg"];
  return [".AppImage", ".flatpak"];
}

function newer(a: string, b: string): boolean {
  const [left, right] = [a, b].map((version) => version.split("-")[0].split(".").map(Number));
  const at = left.findIndex((part, i) => part !== right[i]);
  return at === -1 ? !a.includes("-") && b.includes("-") : left[at] > right[at];
}

export function newestUpdate(releases: Release[], current: string, endings: string[]): Update | null {
  const newest = releases
    .filter((release) => /^desktop-v\d+\.\d+\.\d+$/.test(release.tag_name))
    .filter((release) => release.assets.some((asset) => endings.some((ending) => asset.name.endsWith(ending))))
    .map((release) => release.tag_name.slice("desktop-v".length))
    .reduce((best, version) => (newer(version, best) ? version : best), current);
  return newest === current ? null : { version: newest, url: `${REPOSITORY}/releases/tag/desktop-v${newest}` };
}

@Injectable({ providedIn: "root" })
export class UpdateState {
  private readonly log = inject(LogState);
  readonly current = desktopPackage.version;
  readonly available = signal<Update | null>(null);

  async start(): Promise<void> {
    if (!desktop || !updateCheck()) return;
    // Opening a project reloads the page: one check and one "Later" hold for the whole run.
    const found = sessionStorage.getItem(FOUND);
    if (found) this.available.set(JSON.parse(found));
    else await this.check();
  }

  dismiss(): void {
    this.keep(null);
  }

  async turn(on: boolean): Promise<void> {
    setUpdateCheck(on);
    if (on) await this.check();
    else this.keep(null);
  }

  private async check(): Promise<void> {
    try {
      const response = await fetch(RELEASES, { signal: AbortSignal.timeout(TIMEOUT_MS), referrerPolicy: "no-referrer" });
      if (!response.ok) throw new Error(`Codeberg answered ${response.status}`);
      const update = newestUpdate(await response.json(), this.current, installers());
      if (updateCheck()) this.keep(update);
    } catch (error) {
      this.log.build("INFO", `Update check failed: ${(error as Error).message}`);
    }
  }

  private keep(update: Update | null): void {
    sessionStorage.setItem(FOUND, JSON.stringify(update));
    this.available.set(update);
  }
}
