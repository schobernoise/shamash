import { Injectable, signal } from "@angular/core";
import { systemNotifications } from "./preferences";

export type Weight = "major" | "minor" | "build";
export type Outcome = "succeeded" | "failed";

export interface LogEntry {
  id: number;
  at: Date;
  weight: Weight;
  level: string;
  text: string;
}

const SHOWN_MS: Record<"major" | "minor", number> = { major: 7000, minor: 4000 };
const KEPT = 2000;

@Injectable({ providedIn: "root" })
export class LogState {
  readonly entries = signal<LogEntry[]>([]);
  readonly shown = signal<LogEntry[]>([]);
  readonly outcome = signal<Outcome | null>(null);
  readonly alert = signal(false);
  private next = 0;

  fail(text: string): void {
    if (this.shown().some((entry) => entry.text === text)) {
      this.add("major", "ERROR", text);
      return;
    }
    this.notify(text, "major", "ERROR");
    this.system(text);
  }

  finished(outcome: Outcome, text: string): void {
    if (outcome === "failed") this.fail(text);
    else {
      this.inform(text);
      this.system(text);
    }
    this.outcome.set(outcome);
  }

  inform(text: string): void {
    this.notify(text, "minor", "INFO");
  }

  build(level: string, text: string): void {
    this.add("build", level, text);
    if (level === "WARNING" || level === "ERROR" || level === "CRITICAL") this.alert.set(true);
  }

  seen(): void {
    this.alert.set(false);
  }

  outcomeSeen(): void {
    this.outcome.set(null);
  }

  private notify(text: string, weight: "major" | "minor", level: string): void {
    const entry = this.add(weight, level, text);
    if (weight === "major") this.alert.set(true);
    this.shown.update((shown) => [...shown, entry]);
    setTimeout(() => this.shown.update((shown) => shown.filter((e) => e !== entry)), SHOWN_MS[weight]);
  }

  private system(text: string): void {
    if (!systemNotifications() || typeof Notification === "undefined" || document.hasFocus()) return;
    if (Notification.permission === "granted") new Notification("shamash", { body: text });
  }

  private add(weight: Weight, level: string, text: string): LogEntry {
    const entry = { id: this.next++, at: new Date(), weight, level, text };
    this.entries.update((entries) => [...entries, entry].slice(-KEPT));
    return entry;
  }
}
