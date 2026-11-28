import { Component, inject } from "@angular/core";
import { LogState } from "../state/log";

@Component({
  selector: "sh-notices",
  template: `
    @for (entry of log.shown(); track entry.id) {
      <div [class]="entry.weight" [attr.role]="entry.weight === 'major' ? 'alert' : 'status'">{{ entry.text }}</div>
    }
  `,
  styles: `
    :host { position: fixed; right: 20px; bottom: calc(var(--foot-row) + 20px); z-index: 95; display: flex; flex-direction: column; align-items: flex-end; gap: 8px; pointer-events: none; }
    .major { width: 340px; padding: 12px 14px 12px 16px; border-radius: 6px; background: var(--surface-raised); box-shadow: var(--shadow-float), inset 3px 0 0 var(--bad), inset 0 0 0 1px var(--hair); font-size: 13px; color: var(--ink); }
    .minor { max-width: 340px; padding: 6px 10px; border-radius: 4px; background: var(--surface-raised); box-shadow: var(--shadow-raise), inset 0 0 0 1px var(--hair); font-family: var(--font-micro); font-size: 10px; letter-spacing: 0.06em; color: var(--ink-dim); }
  `,
})
export class Notices {
  protected readonly log = inject(LogState);
}
