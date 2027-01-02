import { Component, DestroyRef, ElementRef, computed, inject, input, signal } from "@angular/core";
import type { Entity } from "@src/api/types";
import { EMPTY, formatNumber } from "@src/lib/format";
import { fitted, noteFont } from "./tide-chart";
import { lensAnswer, type GasLimit, type Life } from "./lens-data";

const KINDS: Record<string, string> = { single_cells: "single cells", complex_cells: "complex cells", animals: "animals", humans: "humans" };
const COLUMNS = ["water", "temperature", "oxygen", "carbon dioxide"];
const WITHIN = "within limits";
const WIDE = 690;
const KIND_PX = 17;
const LIST_TEXT_X = 112;
const NOTE_HEIGHT = 20;
const TITLE_WIDTH = 110;
const GAP = 6;
const CELL_HEIGHT = 46;
const [TITLE_HEIGHT, LINE_HEIGHT, BLOCK_GAP] = [22, 18, 10];

interface Cell {
  name: string;
  text: string;
  limit: string;
  share: number | null;
}

const atmospheres = (v: number) => `${Number(v.toPrecision(4))}`;

function limitText(low: number | null, high: number | null, unit: string): string {
  if (low === null && high === null) return "";
  if (low !== null && high !== null) return `${low} … ${high} ${unit}`.replaceAll("-", "−");
  return low !== null ? `≥ ${low} ${unit}` : `≤ ${high} ${unit}`;
}

function gasCell(name: string, { low, high, verdict }: GasLimit): Cell {
  return { name, text: verdict ?? EMPTY, limit: limitText(low, high, "atm"), share: verdict === null ? null : Number(verdict === WITHIN) };
}

interface Row {
  title: string;
  cells: Cell[];
}

function asTable(rows: Row[], W: number) {
  const width = (W - TITLE_WIDTH - 3 * GAP - 2) / COLUMNS.length;
  const placed = rows.map(({ title, cells }, r) => {
    const y = 1 + r * (CELL_HEIGHT + GAP);
    return {
      title: fitted(title, TITLE_WIDTH - GAP, KIND_PX),
      x: 1,
      y: y + CELL_HEIGHT / 2 + 5,
      cells: cells.map((cell) => {
        const x = TITLE_WIDTH + 1 + COLUMNS.indexOf(cell.name) * (width + GAP);
        const lines = r
          ? [{ text: cell.text, value: true, x: x + 8, y: y + (cell.limit ? 20 : 28) }, { text: cell.limit, value: false, x: x + 8, y: y + 36 }]
          : [{ text: cell.name, value: false, x: x + 8, y: y + 17 }, { text: cell.text, value: true, x: x + 8, y: y + 34 }];
        return { ...cell, x, y, width, height: CELL_HEIGHT, lines: lines.map((line) => ({ ...line, anchor: "start" })) };
      }),
    };
  });
  return { W, H: rows.length * (CELL_HEIGHT + GAP) - GAP + 2, rows: placed };
}

function asList(rows: Row[], W: number) {
  let top = 1;
  const placed = rows.map(({ title, cells: all }) => {
    const cells = all.filter((cell) => cell.text);
    const first = top + TITLE_HEIGHT;
    top = first + cells.length * LINE_HEIGHT + BLOCK_GAP;
    return {
      title: fitted(title, W - 2, KIND_PX),
      x: 1,
      y: first - 7,
      cells: cells.map((cell, i) => {
        const y = first + i * LINE_HEIGHT;
        const lines = [
          { text: cell.name, value: false, x: 7, y: y + 12.5, anchor: "start" },
          { text: cell.text, value: true, x: LIST_TEXT_X, y: y + 13, anchor: "start" },
          { text: cell.limit, value: false, x: W - 7, y: y + 12.5, anchor: "end" },
        ];
        return { ...cell, x: 1, y, width: W - 2, height: LINE_HEIGHT, lines };
      }),
    };
  });
  return { W, H: top - BLOCK_GAP + 1, rows: placed };
}

@Component({
  selector: "sh-life-table",
  styles: `
    :host { display: block; width: 100%; min-width: 0; max-height: 100%; box-sizing: border-box; overflow-y: auto; }
    svg { width: 100%; display: block; }
    .cell { fill: none; stroke: var(--hair-strong); stroke-width: 1; }
    .share { fill: var(--m-biosphere); fill-opacity: 0.4; }
    .failed { stroke: var(--warn); }
    text { font-family: var(--font-micro); font-size: 10px; letter-spacing: 0.06em; fill: var(--ink); }
    :host svg text { stroke: none; }
    text.kind { font-family: var(--font-note); font-style: italic; font-size: 17px; letter-spacing: 0; fill: var(--ink); }
    text.value { font-family: var(--font-ui); font-size: 12.5px; letter-spacing: 0; fill: var(--ink); }
    .hint { text-align: center; }
  `,
  template: `
    @if (view(); as v) {
      <svg [attr.viewBox]="'0 0 ' + v.W + ' ' + v.H" [attr.height]="v.H" role="img" aria-label="Life table">
        @for (row of v.rows; track $index) {
          <text class="kind" [attr.x]="row.x" [attr.y]="row.y">{{ row.title }}</text>
          @for (c of row.cells; track c.name) {
            @if (c.share) { <rect class="share" [attr.x]="c.x" [attr.y]="c.y" [attr.width]="c.width * c.share" [attr.height]="c.height" /> }
            <rect class="cell" [class.failed]="c.share === 0" [attr.x]="c.x" [attr.y]="c.y" [attr.width]="c.width" [attr.height]="c.height" />
            @for (line of c.lines; track $index) { <text [class.value]="line.value" [attr.x]="line.x" [attr.y]="line.y" [attr.text-anchor]="line.anchor">{{ line.text }}</text> }
          }
        }
        @if (v.noteY) { <text x="1" [attr.y]="v.noteY">the year did not settle; shown as it ended</text> }
      </svg>
    } @else {
      <p class="hint">{{ answer.problem() ?? "computing the climate…" }}</p>
    }
  `,
})
export class LifeTable {
  readonly biosphere = input.required<Entity>();
  readonly planet = input.required<string>();
  protected readonly answer = lensAnswer<Life>("life", computed(() => this.biosphere().id));
  private readonly width = signal(0);
  private readonly fontLoaded = signal(false);

  constructor() {
    const host: HTMLElement = inject(ElementRef).nativeElement;
    const resize = new ResizeObserver(() => this.width.set(host.clientWidth));
    resize.observe(host);
    document.fonts.load(noteFont(KIND_PX)).then(() => this.fontLoaded.set(true));
    inject(DestroyRef).onDestroy(() => resize.disconnect());
  }

  private readonly rows = computed((): Row[] | null => {
    const life = this.answer.body();
    if (!life) return null;
    const own = ["", `${formatNumber(life.temperature, 3).replace("-", "−")} °C`, `${atmospheres(life.oxygen)} atm`, `${atmospheres(life.carbon_dioxide)} atm`];
    return [
      { title: this.planet(), cells: COLUMNS.map((name, i) => ({ name, text: own[i], limit: "", share: null })) },
      ...life.rows.map((row) => ({
        title: KINDS[row.kind],
        cells: [
          { name: "water", text: row.water, limit: "", share: Number(row.water === WITHIN) },
          { name: "temperature", text: `${Math.round(row.temperature.share * 100)} % of the surface`, limit: limitText(row.temperature.low, row.temperature.high, "°C"), share: row.temperature.share },
          gasCell("oxygen", row.oxygen),
          gasCell("carbon dioxide", row.carbon_dioxide),
        ],
      })),
    ];
  });

  protected readonly view = computed(() => {
    const [rows, W] = [this.rows(), this.width()];
    if (!rows || !W) return null;
    this.fontLoaded();
    const drawn = W >= WIDE ? asTable(rows, W) : asList(rows, W);
    return this.answer.body()!.converged ? { ...drawn, noteY: null } : { ...drawn, H: drawn.H + NOTE_HEIGHT, noteY: drawn.H + 15 };
  });
}
