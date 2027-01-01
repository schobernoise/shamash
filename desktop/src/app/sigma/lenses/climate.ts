import { Component, computed, input } from "@angular/core";
import type { Entity } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { FIGURE_HOST, FigureDefs, FigureFit } from "../figures/frame";
import { LONG_DAY, hasLongDay } from "../notices";
import { lensData, type Climate } from "./lens-data";

const DISC = { cx: 170, cy: 300, r: 150 };
const [X0, X1] = [370, 610];
const LEGEND = { x: 40, y: 510, w: 260 };
const TEMPERATURE_STOPS: [number, string][] = [
  [-80, "#120833"],
  [-40, "#2c1a6b"],
  [-10, "#4f8fd0"],
  [0, "#e8f4ff"],
  [15, "#f7d26a"],
  [30, "#c0272d"],
  [60, "#560a1a"],
];
const LATITUDE_TICKS = [90, 60, 30, 0, -30, -60, -90];

const yOf = (lat: number) => DISC.cy - DISC.r * Math.sin((lat * Math.PI) / 180);

function colourOf(celsius: number): string {
  const stops = TEMPERATURE_STOPS;
  if (celsius <= stops[0][0]) return stops[0][1];
  const upper = stops.findIndex(([at]) => at >= celsius);
  if (upper < 0) return stops.at(-1)![1];
  const [[a, from], [b, to]] = [stops[upper - 1], stops[upper]];
  const t = (celsius - a) / (b - a);
  const channel = (hex: string, i: number) => parseInt(hex.slice(1 + 2 * i, 3 + 2 * i), 16);
  return `rgb(${[0, 1, 2].map((i) => Math.round(channel(from, i) + (channel(to, i) - channel(from, i)) * t)).join(",")})`;
}

function iceLines(climate: Climate): number[] {
  const lines: number[] = [];
  for (let i = 1; i < climate.ice.length; i++) {
    const [a, b] = [climate.ice[i - 1] - 0.5, climate.ice[i] - 0.5];
    if (a * b < 0) lines.push(climate.latitudes[i - 1] + ((climate.latitudes[i] - climate.latitudes[i - 1]) * a) / (a - b));
  }
  return lines;
}

@Component({
  selector: "sh-climate-figure",
  imports: [FigureDefs, FigureFit],
  styles: FIGURE_HOST,
  template: `
    <svg class="fig" viewBox="0 0 640 640" shFit role="img" aria-label="Climate drawing">
      <defs shFigureDefs></defs>
      <defs>
        <clipPath id="climate-disc"><circle [attr.cx]="DISC.cx" [attr.cy]="DISC.cy" [attr.r]="DISC.r" /></clipPath>
        <linearGradient id="climate-legend">
          @for (stop of legendStops; track stop.offset) { <stop [attr.offset]="stop.offset" [attr.stop-color]="stop.colour" /> }
        </linearGradient>
      </defs>
      @if (view(); as v) {
        <g clip-path="url(#climate-disc)">
          @for (band of v.bands; track $index) { <rect [attr.x]="DISC.cx - DISC.r" [attr.y]="band.y" [attr.width]="2 * DISC.r" [attr.height]="band.h + 0.5" [style.fill]="band.fill" /> }
        </g>
        <circle class="ln" [attr.cx]="DISC.cx" [attr.cy]="DISC.cy" [attr.r]="DISC.r" />
        @for (lat of v.ice; track $index) {
          <path class="ln dash" [attr.d]="'M' + (DISC.cx - v.half(lat)) + ' ' + y(lat) + 'H' + (DISC.cx + v.half(lat)) + 'M' + X0 + ' ' + y(lat) + 'H' + X1" />
          <text class="masked" [attr.x]="DISC.cx" [attr.y]="y(lat) + (lat > 0 ? -6 : 16)" text-anchor="middle"><tspan class="name">ice line</tspan> {{ fmt(lat, 2) }}°</text>
        }
        @for (lat of LATITUDE_TICKS; track lat) {
          <path class="dim" [attr.d]="'M' + X0 + ' ' + y(lat) + 'h-6'" />
          <text [attr.x]="X0 - 10" [attr.y]="y(lat) + 4" text-anchor="end">{{ lat === 0 ? "0°" : lat > 0 ? lat + "° N" : -lat + "° S" }}</text>
        }
        <path class="ln" [attr.d]="'M' + X0 + ' ' + y(90) + 'V' + y(-90) + 'H' + X1" />
        @for (tick of v.ticks; track tick.c) {
          <path class="dim" [attr.d]="'M' + tick.x + ' ' + y(-90) + 'v6'" />
          <text [attr.x]="tick.x" [attr.y]="y(-90) + 22" text-anchor="middle">{{ tick.c }}</text>
        }
        <text [attr.x]="X1" [attr.y]="y(-90) + 42" text-anchor="end">°C</text>
        @if (v.freezing !== null) { <path class="dim dash" [attr.d]="'M' + v.freezing + ' ' + y(90) + 'V' + y(-90)" /> }
        <path class="ln dash" [attr.d]="v.coldest" />
        <path class="ln" [attr.d]="v.warmest" />
        <path class="acc" [attr.d]="v.annual" />
        <text [attr.x]="X0" y="112"><tspan class="name">annual mean</tspan> in the accent, warmest month solid, coldest dashed</text>
        <text [attr.x]="DISC.cx" y="132" text-anchor="middle"><tspan class="name">mean</tspan> {{ fmt(v.mean) }} °C</text>
        <rect class="ln" [attr.x]="LEGEND.x" [attr.y]="LEGEND.y" [attr.width]="LEGEND.w" height="12" style="fill: url(#climate-legend)" />
        <text [attr.x]="LEGEND.x" [attr.y]="LEGEND.y + 30">−80 °C</text>
        <text [attr.x]="LEGEND.x + LEGEND.w" [attr.y]="LEGEND.y + 30" text-anchor="end">60 °C</text>
        <text [attr.x]="X0" [attr.y]="LEGEND.y + 30">{{ v.surface }}</text>
        @if (!v.converged) { <text [attr.x]="X0" [attr.y]="LEGEND.y + 52">the year did not settle; shown as it ended</text> }
        @if (longDay()) {
          @for (line of LONG_DAY; track line; let i = $index) { <text [attr.x]="LEGEND.x" [attr.y]="LEGEND.y + 82 + i * 20">{{ line }}</text> }
        }
      } @else {
        <text x="320" y="320" text-anchor="middle">balancing the year…</text>
      }
    </svg>
  `,
})
export class ClimateFigure {
  readonly planet = input.required<Entity>();
  protected readonly DISC = DISC;
  protected readonly X0 = X0;
  protected readonly X1 = X1;
  protected readonly LEGEND = LEGEND;
  protected readonly LATITUDE_TICKS = LATITUDE_TICKS;
  protected readonly LONG_DAY = LONG_DAY;
  protected readonly longDay = computed(() => hasLongDay(this.planet()));
  protected readonly y = yOf;
  protected readonly legendStops = TEMPERATURE_STOPS.map(([c, colour]) => ({ offset: (c + 80) / 140, colour }));
  protected readonly fmt = (v: number, d = 3) => formatNumber(v, d);
  private readonly data = lensData<Climate>("climate", computed(() => this.planet().id));

  protected readonly view = computed(() => {
    const climate = this.data();
    if (!climate) return null;
    const height = (2 * DISC.r) / climate.latitudes.length;
    const low = Math.floor(Math.min(...climate.coldest) / 10) * 10;
    const high = Math.ceil(Math.max(...climate.warmest) / 10) * 10;
    const step = high - low > 200 ? 50 : high - low > 40 ? 20 : 10;
    const xOf = (c: number) => X0 + ((c - low) / (high - low || 1)) * (X1 - X0);
    const line = (values: number[]) => values.map((c, i) => `${i ? "L" : "M"}${xOf(c).toFixed(1)} ${yOf(climate.latitudes[i]).toFixed(1)}`).join("");
    const ticks = [];
    for (let c = Math.ceil(low / step) * step; c <= high; c += step) ticks.push({ c, x: xOf(c) });
    return {
      bands: climate.annual.map((c, i) => ({ y: DISC.cy + DISC.r - (i + 1) * height, h: height, fill: colourOf(c) })),
      ice: iceLines(climate),
      half: (lat: number) => DISC.r * Math.cos((lat * Math.PI) / 180),
      annual: line(climate.annual),
      warmest: line(climate.warmest),
      coldest: line(climate.coldest),
      freezing: low < 0 && high > 0 ? xOf(0) : null,
      ticks,
      mean: climate.global_mean,
      converged: climate.converged,
      surface: climate.ocean ? `${Math.round(climate.land_fraction * 100)} % land in every band, the rest ocean` : "no ocean: every band is land",
    };
  });
}
