import { Component, inject, input } from "@angular/core";
import { WorldState } from "../state/world";

@Component({
  selector: "sh-editable",
  template: `<span class="editable" contenteditable="plaintext-only" spellcheck="false" [attr.data-placeholder]="placeholder()" [attr.aria-label]="field()"
    [textContent]="value()" (keydown.enter)="$event.preventDefault(); $any($event.target).blur()" (blur)="commit($any($event.target).textContent)"></span>`,
  styles: `
    .editable { outline: none; border-bottom: var(--hairline) dashed transparent; cursor: text; }
    .editable:hover { border-bottom-color: var(--hair-strong); }
    .editable:focus { border-bottom-color: var(--accent); }
    .editable:empty::before { content: attr(data-placeholder); color: var(--ink-faint); }
  `,
})
export class Editable {
  private readonly world = inject(WorldState);
  readonly entityId = input.required<string>();
  readonly field = input.required<string>();
  readonly value = input("");
  readonly placeholder = input("");

  protected commit(text: string | null): void {
    const value = (text ?? "").trim();
    if (value !== this.value()) this.world.edit(this.entityId(), { [this.field()]: value });
  }
}
