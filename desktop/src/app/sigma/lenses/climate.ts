import { Component, DestroyRef, computed, effect, inject, input, viewChild } from "@angular/core";
import type { Entity } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { Tip } from "../../shell/tooltip";
import { WorldState } from "../../state/world";
import { seconds } from "../time";
import { arcPath, arcTicks, clamp, fromNorth, live, numberOf, pt, share, spanOf, valueAt } from "../drawing";
import { FIGURE_HOST, FigureDefs, FigureDrag, FigureFit, dragNumbers, held, type Drag } from "../figures/frame";
import { Pin } from "../handles";
import { LONG_DAY, hasLongDay } from "../notices";
import { ClimateTarget, type Aiming } from "./climate-target";
import type { Climate } from "./lens-data";

const DISC = { cx: 170, cy: 300, r: 150 };
const [X0, X1] = [370, 610];
const LEGEND = { x: 40, y: 510, w: 260 };
const TILT = { r: DISC.r + 18, label: { x: 95, y: 116 } };
const TILT_TICKS = arcTicks(DISC.cx, DISC.cy, TILT.r, -90, -270, 12, 6);
const ROTATION_Y = LEGEND.y + 64;
const COLDEST_TARGET = -270;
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
const SNAP = 5;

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
  imports: [FigureDefs, FigureDrag, FigureFit, Pin, Tip],
  styles: FIGURE_HOST,
  template: `
    <svg class="fig" viewBox="0 0 640 640" shFit role="img" aria-label="Climate drawing" shFigure #fig="figure" (dragged)="drag($event)" (released)="release($event)">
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
        @if (v.ocean) { <path [attr.d]="land().area" fill="url(#hatch)" opacity="0.5" /><path class="ln" [attr.d]="land().edge" /> }
        <circle class="ln" [attr.cx]="DISC.cx" [attr.cy]="DISC.cy" [attr.r]="DISC.r" />
        @for (lat of v.ice; track $index) {
          <path class="ln dash" [attr.d]="'M' + (DISC.cx - v.half(lat)) + ' ' + y(lat) + 'H' + (DISC.cx + v.half(lat)) + 'M' + X0 + ' ' + y(lat) + 'H' + X1" />
          <text class="masked" [attr.x]="DISC.cx" [attr.y]="y(lat) + (lat > 0 ? -6 : 16)" text-anchor="middle"><tspan class="name">ice line</tspan> {{ fmt(v.locked ? 90 - lat : lat, v.locked ? 3 : 2) }}°</text>
        }
        @for (lat of LATITUDE_TICKS; track lat) {
          <path class="dim" [attr.d]="'M' + X0 + ' ' + y(lat) + 'h-6'" />
          <text [attr.x]="X0 - 10" [attr.y]="y(lat) + 4" text-anchor="end">{{ v.locked ? 90 - lat + "°" : lat === 0 ? "0°" : lat > 0 ? lat + "° N" : -lat + "° S" }}</text>
        }
        @if (v.locked) { <text [attr.x]="X0 - 10" y="132" text-anchor="end">from the point under the star</text> }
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
        <path class="acc dash" [attr.d]="'M' + v.meanX + ' ' + y(90) + 'V' + y(-90)" />
        <text [attr.x]="v.meanX + (v.meanX > 560 ? -12 : 12)" y="140" [attr.text-anchor]="v.meanX > 560 ? 'end' : null"><tspan class="name">mean</tspan> {{ fmt(v.mean) }} °C</text>
        <g shPin [x]="v.meanX" [y]="y(90)" [normal]="-90" (pointerdown)="aiming = { change: null }; fig.grab($event, 'mean', [v.meanX, y(90)])" />
        @if (!v.locked) {
          <path class="dim" [attr.d]="TILT_ARC" />
          @for (tick of TILT_TICKS; track tick.d) { <path class="dim" [attr.d]="tick.d" /> }
          <text [attr.x]="DISC.cx - 6" [attr.y]="DISC.cy - TILT.r - 12" text-anchor="end">0°</text>
          <text [attr.x]="DISC.cx - TILT.r - 14" [attr.y]="DISC.cy + 4" text-anchor="end">90°</text>
          <text [attr.x]="DISC.cx - 6" [attr.y]="DISC.cy + TILT.r + 20" text-anchor="end">180°</text>
          <text [attr.x]="TILT.label.x" [attr.y]="TILT.label.y" text-anchor="end"><tspan class="name">axial tilt</tspan> {{ fmt(tilt().value) }}°</text>
          <g shPin [x]="tilt().x" [y]="tilt().y" [normal]="tilt().normal" (pointerdown)="fig.grab($event, 'tilt', [tilt().x, tilt().y])" />
        }
        @if (v.ocean) {
          <text class="masked" [attr.x]="land().x + (land().share > 0.65 ? -12 : 20)" [attr.y]="DISC.cy - 8" [attr.text-anchor]="land().share > 0.65 ? 'end' : null"><tspan class="name">land</tspan> {{ fmt(land().share * 100) }} %</text>
          <g shPin [x]="land().x" [y]="DISC.cy" [normal]="0" [class.locked]="!tectonics()" [shTip]="tectonics() ? null : 'Add Tectonics to set the land share'"
             (pointerdown)="tectonics() && fig.grab($event, 'land', [land().x, DISC.cy])" />
        }
        @if (rotation(); as r) {
          <path class="dim" [attr.d]="'M' + LEGEND.x + ' ' + (ROTATION_Y - 4) + 'v8m0 -4h' + LEGEND.w + 'm0 -4v8'" />
          <text [attr.x]="LEGEND.x" [attr.y]="ROTATION_Y - 10"><tspan class="name">rotation period</tspan> {{ fmt(r.hours) }} h</text>
          <text [attr.x]="LEGEND.x + LEGEND.w - 8" [attr.y]="ROTATION_Y + 4" dy="1.2em" text-anchor="end">{{ fmt(r.span.high, 4) }} h</text>
          <g shPin [x]="r.x" [y]="ROTATION_Y" [normal]="90" (pointerdown)="fig.grab($event, 'rotation', [r.x, ROTATION_Y])" />
        }
        <rect class="ln" [attr.x]="LEGEND.x" [attr.y]="LEGEND.y" [attr.width]="LEGEND.w" height="12" style="fill: url(#climate-legend)" />
        <text [attr.x]="LEGEND.x" [attr.y]="LEGEND.y + 30">−80 °C</text>
        <text [attr.x]="LEGEND.x + LEGEND.w" [attr.y]="LEGEND.y + 30" text-anchor="end">60 °C</text>
        <text [attr.x]="X0" [attr.y]="LEGEND.y + 30">{{ v.surface }}</text>
        @if (!v.converged) { <text [attr.x]="X0" [attr.y]="LEGEND.y + 52">the year did not settle; shown as it ended</text> }
        @if (longDay()) {
          @for (line of LONG_DAY; track line; let i = $index) { <text [attr.x]="LEGEND.x" [attr.y]="LEGEND.y + 126 + i * 20">{{ line }}</text> }
        }
      } @else {
        <text x="320" y="320" text-anchor="middle">balancing the year…</text>
      }
    </svg>
  `,
})
export class ClimateFigure {
  private readonly world = inject(WorldState);
  private readonly target = inject(ClimateTarget);
  private readonly figure = viewChild<FigureDrag>("fig");
  readonly planet = input.required<Entity>();
  readonly tectonics = input.required<Entity | null>();
  protected aiming: Aiming = { change: null };
  protected readonly DISC = DISC;
  protected readonly X0 = X0;
  protected readonly X1 = X1;
  protected readonly LEGEND = LEGEND;
  protected readonly TILT = TILT;
  protected readonly TILT_TICKS = TILT_TICKS;
  protected readonly TILT_ARC = arcPath(DISC.cx, DISC.cy, TILT.r, -90, -270);
  protected readonly ROTATION_Y = ROTATION_Y;
  protected readonly LATITUDE_TICKS = LATITUDE_TICKS;
  protected readonly LONG_DAY = LONG_DAY;
  protected readonly longDay = computed(() => hasLongDay(this.planet()));
  protected readonly y = yOf;
  protected readonly legendStops = TEMPERATURE_STOPS.map(([c, colour]) => ({ offset: (c + 80) / 140, colour }));
  protected readonly fmt = (v: number, d = 3) => formatNumber(v, d);

  protected readonly tilt = computed(() => {
    const value = numberOf(live(this.world, this.planet()), "axial_tilt") ?? 0;
    const [x, y] = pt(DISC.cx, DISC.cy, TILT.r, -90 - value);
    return { value, x, y, normal: -90 - value };
  });
  protected readonly land = computed(() => {
    const tectonics = this.tectonics();
    const share = (tectonics && numberOf(live(this.world, tectonics), "continental_fraction")) ?? this.target.climate()?.land_fraction ?? 0;
    const { cx, cy, r } = DISC;
    const edge = `A${Math.abs(2 * share - 1) * r} ${r} 0 0 ${share < 0.5 ? 1 : 0} ${cx} ${cy - r}`;
    return { share, x: cx + (2 * share - 1) * r, area: `M${cx} ${cy - r}A${r} ${r} 0 0 0 ${cx} ${cy + r}${edge}Z`, edge: `M${cx} ${cy + r}${edge}` };
  });
  protected readonly rotation = computed(() => {
    const planet = live(this.world, this.planet());
    const [hours, span] = [numberOf(planet, "rotation_period"), spanOf(planet, "rotation_period")];
    return hours !== null && span ? { hours, span, x: LEGEND.x + share(hours, span) * LEGEND.w } : null;
  });
  private readonly axis = held(this.figure, () => {
    const climate = this.target.climate();
    return climate && { low: Math.floor(Math.min(...climate.coldest) / 10) * 10, high: Math.ceil(Math.max(...climate.warmest) / 10) * 10 };
  });

  constructor() {
    effect(() => this.target.planet.set(this.planet().id));
    inject(DestroyRef).onDestroy(() => {
      this.target.moving = false;
      this.target.planet.set(null);
    });
  }

  protected drag({ handle, at: [x, y] }: Drag): void {
    if (handle === "tilt") dragNumbers(this.world, this.planet(), { axial_tilt: fromNorth(DISC.cx - x, DISC.cy - y) });
    else if (handle === "land") dragNumbers(this.world, this.tectonics()!, { continental_fraction: clamp((x - DISC.cx + DISC.r) / (2 * DISC.r), 0, 1) });
    else if (handle === "rotation") dragNumbers(this.world, this.planet(), { rotation_period: this.rotationAt(x) });
    else this.target.aim(this.aiming, this.meanAt(x), true);
  }

  protected release(handle: string): void {
    if (handle === "mean" && this.target.moving) this.target.aim(this.aiming, this.target.mean()!);
  }

  private rotationAt(x: number): number {
    const span = this.rotation()!.span;
    const year = seconds(this.world.byId().get(String(this.planet()["parent_orbit"]))?.["orbital_period"]);
    const hours = (year ?? 0) / 3600;
    const snaps = hours >= span.low && hours <= span.high && Math.abs(x - LEGEND.x - share(hours, span) * LEGEND.w) < SNAP;
    return snaps ? hours : valueAt(clamp((x - LEGEND.x) / LEGEND.w, 0, 1), span);
  }

  private meanAt(x: number): number {
    const { low, high } = this.axis()!;
    return Math.max(COLDEST_TARGET, low + ((x - X0) / (X1 - X0)) * (high - low));
  }

  protected readonly view = computed(() => {
    const [climate, axis] = [this.target.climate(), this.axis()];
    if (!climate || !axis) return null;
    const height = (2 * DISC.r) / climate.latitudes.length;
    const { low, high } = axis;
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
      mean: this.target.mean()!,
      meanX: xOf(this.target.mean()!),
      ocean: climate.ocean,
      locked: climate.locked,
      converged: climate.converged,
      surface: climate.ocean ? `${Math.round(climate.land_fraction * 100)} % land in every band, the rest ocean` : "no ocean: every band is land",
    };
  });
}
