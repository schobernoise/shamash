import { Component, input } from "@angular/core";

export type SpecRow = [label: string, value: string];

@Component({
  selector: "sh-spec-table",
  template: `
    <table>
      @for (row of rows(); track row[0]) {
        <tr>
          <th class="sh-micro">{{ row[0] }}</th>
          <td class="sh-micro">{{ row[1] }}</td>
        </tr>
      }
    </table>
  `,
  styles: `
    table {
      border-collapse: collapse;
      border: var(--hairline) solid var(--hair-strong);
    }
    th,
    td {
      border: var(--hairline) solid var(--hair);
      padding: 4px 14px 4px 8px;
      text-align: left;
      font-weight: 300;
      white-space: nowrap;
    }
    td {
      color: var(--ink);
    }
  `,
})
export class SpecTable {
  readonly rows = input.required<SpecRow[]>();
}
