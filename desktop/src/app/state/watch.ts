import { Injectable, signal } from "@angular/core";

export interface Fingerprint {
  world: string;
  bodies: Record<string, { map: string; layers: Record<string, string> }>;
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
