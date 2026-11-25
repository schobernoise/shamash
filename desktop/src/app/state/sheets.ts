import { Injectable, signal } from "@angular/core";

@Injectable({ providedIn: "root" })
export class SheetState {
  readonly open = signal<"project" | "job" | "settings" | "docs" | null>(null);
  readonly docsPath = signal("");

  docs(path = ""): void {
    this.docsPath.set(path);
    this.open.set("docs");
  }
}
