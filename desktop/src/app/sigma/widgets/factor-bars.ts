import { Component, computed, input } from "@angular/core";
import type { EntityValue } from "@src/api/types";
import { isPlainRecord } from "@src/api/types";
import { formatNumber, labelOf } from "@src/lib/format";

@Component({
  selector: "sh-factor-bars",
  template: `
    @for (factor of factors(); track factor.name) {
      <div class="factor" [class.low]="factor.score < 1" [class.none]="factor.score <= 0">
        <span>{{ factor.name }}</span><output>{{ factor.shown }}</output>
        <i><b [style.width.%]="factor.score * 100"></b></i>
      </div>
    }
  `,
  styles: `
    :host { display: grid; gap: 8px; font-size: 12px; }
    .factor { display: grid; grid-template-columns: 1fr auto; gap: 3px 8px; }
    output { font-variant-numeric: tabular-nums; }
    i { grid-column: 1 / 3; height: 3px; background: var(--hair); }
    b { display: block; height: 100%; background: var(--ink); }
    .low output { color: var(--warn); }
    .low b { background: var(--warn); }
    .none output { color: var(--bad); }
    .none i { background: var(--bad); }
  `,
})
export class FactorBars {
  readonly scores = input.required<EntityValue | undefined>();
  protected readonly factors = computed(() => {
    const scores = this.scores();
    return isPlainRecord(scores) ? Object.entries(scores).map(([name, score]) => ({ name: labelOf(name), score: Number(score), shown: formatNumber(Number(score), 2) })) : [];
  });
}
