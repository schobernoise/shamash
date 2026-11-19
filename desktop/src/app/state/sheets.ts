import { Injectable, signal } from "@angular/core";

@Injectable({ providedIn: "root" })
export class SheetState {
  readonly open = signal<"project" | "job" | "settings" | null>(null);
}
