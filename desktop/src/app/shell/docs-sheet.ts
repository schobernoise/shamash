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
    .docs { display: flex; padding: calc(env(titlebar-area-height, 0px) + 56px) 24px 24px; box-sizing: border-box; }
    iframe { flex: 1; min-height: 0; border: none; border-radius: 6px; background: var(--surface-raised); box-shadow: inset 0 0 0 1px var(--hair); }
    .close { position: absolute; top: calc(env(titlebar-area-height, 0px) + 10px); right: 24px; }
  `,
  host: { "(document:keydown.escape)": "sheets.open.set(null)" },
})
export class DocsSheet {
  protected readonly sheets = inject(SheetState);
  private readonly trust = inject(DomSanitizer);
  protected readonly source = computed(() =>
    this.trust.bypassSecurityTrustResourceUrl(`/docs/?theme=${document.documentElement.dataset["theme"]}#/${this.sheets.docsPath()}`),
  );
}
