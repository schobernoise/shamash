import { Component, computed, inject } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { SheetState } from "../state/sheets";

@Component({
  selector: "sh-docs-sheet",
  template: `
    <div class="sh-page docs" role="dialog" aria-label="Docs">
      <button class="sh-cell close" aria-label="Close" (click)="sheets.open.set(null)">✕</button>
      <iframe [src]="source()" title="Docs"></iframe>
    </div>
  `,
  styles: `
    .docs { display: flex; padding: 0; }
    iframe { flex: 1; min-height: 0; border: none; }
    .close { position: fixed; right: max(20px, calc(50vw - 320px)); top: calc(var(--top-row) + 22px); }
  `,
  host: { "(document:keydown.escape)": "sheets.open.set(null)" },
})
export class DocsSheet {
  protected readonly sheets = inject(SheetState);
  private readonly trust = inject(DomSanitizer);
  protected readonly source = computed(() => {
    localStorage.setItem("theme", document.documentElement.dataset["theme"] === "dark" ? "dark" : "light");
    return this.trust.bypassSecurityTrustResourceUrl(`/docs/${this.sheets.docsPath()}`);
  });
}
