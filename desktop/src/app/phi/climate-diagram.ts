import { Component, computed, input } from "@angular/core";
import type { PointClimate } from "../map/api";

const [X0, X1, Y0, Y1] = [30, 234, 12, 96];
const MARKS: [number, [string, string]][] = [[0, ["Mar", "equinox"]], [90, ["Jun", "solstice"]], [180, ["Sep", "equinox"]], [270, ["Dec", "solstice"]]];

const arc = (from: number, to: number) => (((to - from) % 360) + 360) % 360;

function nearMonth(longitudes: number[], wanted: number): number {
  const after = longitudes.findIndex((longitude, i) => arc(longitudes.at(i - 1)!, wanted) <= arc(longitudes.at(i - 1)!, longitude));
  const from = longitudes.at(after - 1)!;
  const month = after - 1 + arc(from, wanted) / arc(from, longitudes[after]);
  return month < -0.5 ? month + 12 : month;
}

@Component({
  selector: "sh-climate-diagram",
  template: `
    @let v = view();
    <svg class="fig" viewBox="0 0 264 122" role="img" aria-label="Climate diagram">
      @for (bar of v.bars; track $index) { <rect class="rain" [attr.x]="bar.x" [attr.y]="bar.y" [attr.width]="v.width" [attr.height]="Y1 - bar.y" /> }
      @if (v.zero !== null) { <path class="dim dash" [attr.d]="'M' + X0 + ' ' + v.zero + 'H' + X1" /> }
      <path class="acc" [attr.d]="v.line" />
      <path class="ln" [attr.d]="'M' + X0 + ' ' + Y0 + 'V' + Y1 + 'H' + X1 + 'V' + Y0" />
      <text [attr.x]="X0 - 4" [attr.y]="Y0 + 4" text-anchor="end">{{ v.warmest }}°</text>
      <text [attr.x]="X0 - 4" [attr.y]="Y1" text-anchor="end">{{ v.coldest }}°</text>
      <text [attr.x]="X1 + 4" [attr.y]="Y0 + 4">{{ v.wettest }}</text>
      <text [attr.x]="X1 + 4" [attr.y]="Y1">0</text>
      @for (mark of v.marks; track mark.x) { <text><tspan [attr.x]="mark.x" [attr.y]="Y1 + 12">{{ mark.label[0] }}</tspan><tspan [attr.x]="mark.x" [attr.y]="Y1 + 21">{{ mark.label[1] }}</tspan></text> }
    </svg>
  `,
  styles: `:host { display: block; } svg { width: 100%; overflow: visible; } text { font-size: 7.5px; letter-spacing: 0; text-transform: none; } .rain { fill: var(--m-hydrosphere); opacity: 0.55; }`,
})
export class ClimateDiagram {
  readonly climate = input.required<PointClimate>();
  protected readonly X0 = X0;
  protected readonly X1 = X1;
  protected readonly Y0 = Y0;
  protected readonly Y1 = Y1;
  protected readonly view = computed(() => {
    const { temperature_c: celsius, precipitation_mm: rain, solar_longitude: longitudes } = this.climate();
    const [cold, warm, wet] = [Math.floor(Math.min(...celsius)), Math.ceil(Math.max(...celsius)), Math.ceil(Math.max(...rain, 1))];
    const step = (X1 - X0) / celsius.length;
    const yOf = (value: number) => Y1 - ((value - cold) / (warm - cold || 1)) * (Y1 - Y0);
    return {
      width: step - 3,
      bars: rain.map((mm, i) => ({ x: X0 + i * step + 1.5, y: Y1 - (mm / wet) * (Y1 - Y0) })),
      line: celsius.map((value, i) => `${i ? "L" : "M"}${X0 + (i + 0.5) * step} ${yOf(value)}`).join(""),
      zero: cold < 0 && warm > 0 ? yOf(0) : null,
      marks: MARKS.map(([longitude, label]) => ({ x: X0 + (nearMonth(longitudes, longitude) + 0.5) * step, label })),
      coldest: cold,
      warmest: warm,
      wettest: wet,
    };
  });
}
