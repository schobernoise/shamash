import { Component, computed, input } from "@angular/core";
import { Field } from "./field";
import { cardsOf, INPUT_GROUPS, OUTPUT_GROUPS } from "./groups";
import { Readout } from "./readout";
import type { Row } from "./rows";

@Component({
  selector: "sh-cards",
  imports: [Field, Readout],
  template: `
    @for (card of cards(); track card.title) {
      <section class="sh-card">
        <span class="title sh-micro">{{ card.title }}</span>
        @for (row of card.rows; track row.entityId + row.name) {
          @if (dependent()) { <sh-readout [row]="row" [lead]="row === lead()" /> } @else { <sh-field [row]="row" /> }
        }
      </section>
    }
  `,
  styles: `:host { display: grid; }`,
})
export class Cards {
  readonly rows = input.required<Row[]>();
  readonly type = input.required<string>();
  readonly dependent = input(false);
  readonly lead = input<Row | undefined>(undefined);
  protected readonly cards = computed(() => cardsOf(this.rows(), (this.dependent() ? OUTPUT_GROUPS : INPUT_GROUPS)[this.type()]));
}
