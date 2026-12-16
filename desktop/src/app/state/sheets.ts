import { Injectable, signal } from "@angular/core";
import type { MapArea } from "../map/editor";

@Injectable({ providedIn: "root" })
export class SheetState {
  readonly open = signal<"project" | "log" | "settings" | "docs" | "export" | "import" | "build" | null>(null);
  readonly docsPath = signal("");
  readonly selectedSnapshot = signal<{ body: string; id: string; folder: string } | null>(null);
  readonly mapArea = signal<(() => MapArea | null) | null>(null);

  toggleDocs(): void {
    if (this.open() === "docs") this.open.set(null);
    else this.docs();
  }

  docs(path = ""): void {
    this.docsPath.set(path);
    this.open.set("docs");
  }
}
