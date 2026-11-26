import { Component, inject, input } from "@angular/core";
import { SheetState } from "../state/sheets";
import { Tip } from "./tooltip";

@Component({
  selector: "sh-info",
  imports: [Tip],
  template: `<span class="sh-info" [class.linked]="!!docs()" tabindex="0" role="note" [attr.aria-label]="text()" [shTip]="text()" (click)="open($event)">i</span>`,
  styles: `:host { display: inline; } .linked { cursor: pointer; }`,
})
export class Info {
  readonly text = input.required<string>();
  readonly docs = input<string | null>(null);
  private readonly sheets = inject(SheetState);

  protected open(event: Event): void {
    const docs = this.docs();
    if (!docs) return;
    event.preventDefault();
    event.stopPropagation();
    this.sheets.docs(docs);
  }
}
