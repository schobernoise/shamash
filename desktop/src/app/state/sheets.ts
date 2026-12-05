import { Injectable, signal } from "@angular/core";
import type { ExportKind } from "../phi/export-tabs";

@Injectable({ providedIn: "root" })
export class SheetState {
  readonly open = signal<"project" | "log" | "settings" | "docs" | null>(null);
  readonly docsPath = signal("");
  readonly exporting = signal<ExportKind | null>(null);
  readonly selectedSnapshot = signal<{ body: string; id: string; folder: string } | null>(null);

  toggleDocs(): void {
    if (this.open() === "docs") this.open.set(null);
    else this.docs();
  }

  docs(path = ""): void {
    this.docsPath.set(path);
    this.open.set("docs");
  }
}
