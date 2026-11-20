import { Component, input } from "@angular/core";

@Component({
  selector: "sh-info",
  template: `<span class="sh-info" tabindex="0" role="note" [attr.aria-label]="text()">i<span class="bubble" aria-hidden="true">{{ text() }}</span></span>`,
  styles: `:host { display: inline; }`,
})
export class Info {
  readonly text = input.required<string>();
}
