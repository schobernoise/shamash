import { Injectable, signal } from "@angular/core";
import { isQuantity, type Entity } from "@src/api/types";
import { formatSnapshotId } from "@src/lib/format";
import { starOf } from "../sigma/model";

export interface Fingerprint {
  world: string;
  bodies: Record<string, { map: string; phases: string[]; snapshots: string[]; layers: Record<string, string> }>;
}

export const ageLocked = (newest: string) => `Read-only while snapshots exist: the age is the newest one's, ${formatSnapshotId(newest)}.`;

export function newestSnapshot(fingerprint: Fingerprint | null, entities: Entity[], starId: string): string | null {
  const years = (id: string) => Number(id.slice(id.lastIndexOf("-") + 1));
  const newest =
    Object.entries(fingerprint?.bodies ?? {})
      .filter(([id]) => starOf(entities, entities.find((e) => e.id === id))?.id === starId)
      .flatMap(([, body]) => body.snapshots)
      .sort((a, b) => years(a) - years(b))
      .at(-1) ?? null;
  const age = entities.find((e) => e.id === starId)?.["current_age"];
  return newest && isQuantity(age) && Math.round(Number(age.value) * 1e9) === years(newest) ? newest : null;
}

@Injectable({ providedIn: "root" })
export class WatchState {
  readonly fingerprint = signal<Fingerprint | null>(null);
  private source: EventSource | null = null;

  follow(): void {
    if (this.source) return;
    this.source = new EventSource("/v1/project/changes");
    for (const type of ["state", "changed"]) {
      this.source.addEventListener(type, (event) => this.fingerprint.set(JSON.parse((event as MessageEvent<string>).data) as Fingerprint));
    }
  }
}
