import { Tip } from "../shell/tooltip";
import { SheetState } from "../state/sheets";
import { Component, computed, inject, signal } from "@angular/core";
import { unitSpec } from "@src/api/generated/entities";
import { labelOf } from "@src/lib/format";
import { WorldState } from "../state/world";
import { COLUMNS, buildRows, type Column, type Row } from "./matrix-rows";

function compare(a: Row, b: Row, column: Column): number {
  if (column === "text" && a.numeric !== null && b.numeric !== null) return a.numeric - b.numeric;
  return a[column].localeCompare(b[column]);
}

@Component({
  imports: [Tip],
  selector: "sh-matrix-lens",
  template: `
    <div class="toolbar">
      <input class="filter" placeholder="filter: entity, key, unit, dimension…" [value]="filter()" (input)="filter.set($any($event.target).value)" />
      <label class="sh-micro"><input type="checkbox" [checked]="hideUnavailable()" (change)="hideUnavailable.set($any($event.target).checked)" /> hide unavailable</label>
      <span class="sh-micro count">{{ shown().length }} / {{ rows().length }} values</span>
    </div>
    <div class="wrap">
      <table>
        <thead>
          <tr>
            @for (c of columns; track c[0]) {
              <th class="sh-micro" (click)="sortBy(c[0])">{{ c[1] }}{{ sort()?.column === c[0] ? (sort()!.descending ? " ▼" : " ▲") : "" }}</th>
            }
          </tr>
        </thead>
        <tbody>
          @for (row of shown(); track row.entity + row.key + row.source) {
            <tr [class.unavailable]="row.source === 'unavailable'">
              <td>{{ row.entity }}</td>
              <td>{{ row.type }}</td>
              <td>
                @if (described(row); as description) { <a [href]="'/docs/development/definitions/properties/' + page(row)" (click)="$event.preventDefault(); sheets.docs('development/definitions/properties/' + page(row))" [shTip]="description">{{ label(row.key) }}</a> }
                @else { {{ label(row.key) }} }
              </td>
              <td class="dim">{{ row.source }}</td>
              <td [class.num]="row.numeric !== null">{{ row.text }}</td>
              <td class="dim">{{ row.unit }}</td>
              <td class="dim">{{ row.dimension }}</td>
            </tr>
          }
        </tbody>
      </table>
    </div>
  `,
  styles: `
    :host { display: flex; flex-direction: column; gap: 12px; height: 100%; min-height: 0; }
    .toolbar { display: flex; gap: 16px; align-items: center; }
    .filter { flex: 0 1 420px; font: inherit; color: inherit; background: var(--surface-inset); border: 1px solid var(--hair); border-radius: var(--radius-pill); padding: 6px 12px; }
    .count { color: var(--ink-dim); }
    .wrap { flex: 1; min-height: 0; overflow: auto; }
    table { border-collapse: collapse; width: 100%; font-size: 12px; }
    th { position: sticky; top: 0; background: var(--ground); text-align: left; cursor: pointer; padding: 6px 10px; border-bottom: 1px solid var(--hair-strong); white-space: nowrap; }
    td { padding: 4px 10px; border-bottom: 1px solid var(--hair); vertical-align: top; }
    td.num { font-variant-numeric: tabular-nums; text-align: right; }
    td.dim, .unavailable td { color: var(--ink-dim); }
    a { color: inherit; text-decoration: underline dotted; }
  `,
})
export class MatrixLens {
  protected readonly sheets = inject(SheetState);
  private readonly world = inject(WorldState);
  protected readonly columns = COLUMNS;
  protected readonly filter = signal("");
  protected readonly hideUnavailable = signal(false);
  protected readonly sort = signal<{ column: Column; descending: boolean } | null>(null);
  protected readonly label = labelOf;

  protected readonly rows = computed(() => buildRows(this.world.entities()));
  protected readonly shown = computed(() => {
    const words = this.filter().toLowerCase().split(/\s+/).filter(Boolean);
    const sort = this.sort();
    const rows = this.rows().filter(
      (row) =>
        !(this.hideUnavailable() && row.source === "unavailable") &&
        words.every((word) => [row.entity, row.type, row.key, row.source, row.text, row.unit, row.dimension].some((cell) => cell.toLowerCase().includes(word))),
    );
    return sort ? rows.sort((a, b) => compare(a, b, sort.column) * (sort.descending ? -1 : 1)) : rows;
  });

  protected described(row: Row): string | null {
    return unitSpec(row.type, row.key)?.description ?? null;
  }

  protected page(row: Row): string | undefined {
    return unitSpec(row.type, row.key)?.docs;
  }

  protected sortBy(column: Column): void {
    const sort = this.sort();
    this.sort.set(sort?.column === column ? (sort.descending ? null : { column, descending: true }) : { column, descending: false });
  }
}
