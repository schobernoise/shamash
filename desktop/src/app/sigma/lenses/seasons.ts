import { Component, computed, inject, input } from "@angular/core";
import type { Entity } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { clamp, live, numberOf, perihelionTime, periapsisLongitude } from "../drawing";
import { FIGURE_HOST, FigureDefs, FigureDrag, FigureFit, dragNumbers, type Drag } from "../figures/frame";
import { facesStar } from "../../state/locked";
import { Pin } from "../handles";
import { SAME_FACE } from "../notices";
import { lensData, type Seasons } from "./lens-data";

const [X0, X1, Y0, Y1] = [90, 600, 70, 430];
const MARKS: [number, string][] = [
  [0, "Mar equinox"],
  [90, "Jun solstice"],
  [180, "Sep equinox"],
  [270, "Dec solstice"],
];

const yOf = (lat: number) => Y0 + ((90 - lat) / 180) * (Y1 - Y0);

function ramp(seasons: Seasons, star: string): { url: string; max: number } {
  const { insolation, steps, latitudes } = seasons;
  const max = Math.max(...insolation.flat());
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [steps, latitudes.length];
  const context = canvas.getContext("2d")!;
  const image = context.createImageData(steps, latitudes.length);
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(star.slice(i, i + 2), 16));
  for (let step = 0; step < steps; step++) {
    for (let row = 0; row < latitudes.length; row++) {
      const share = max > 0 ? insolation[step][latitudes.length - 1 - row] / max : 0;
      const at = (row * steps + step) * 4;
      image.data.set([r * share, g * share, b * share, 255], at);
    }
  }
  context.putImageData(image, 0, 0);
  return { url: canvas.toDataURL(), max };
}

@Component({
  selector: "sh-seasons-figure",
  imports: [FigureDefs, FigureDrag, FigureFit, Pin],
  styles: FIGURE_HOST,
  template: `
    <svg class="fig" viewBox="0 0 640 640" shFit role="img" aria-label="Seasons drawing" shFigure #fig="figure" (dragged)="drag($event)">
      <defs shFigureDefs></defs>
      @if (view(); as v) {
        <image [attr.href]="v.url" [attr.x]="X0" [attr.y]="Y0" [attr.width]="X1 - X0" [attr.height]="Y1 - Y0" preserveAspectRatio="none" style="image-rendering: pixelated" />
        <rect [attr.x]="X0" [attr.y]="Y0" [attr.width]="X1 - X0" [attr.height]="Y1 - Y0" class="ln" />
        @for (line of v.latitudes; track line.label) {
          <path [class]="line.dash ? 'dim dash' : 'dim'" [attr.d]="'M' + X0 + ' ' + line.y + 'H' + X1" />
          <text [attr.x]="X0 - 8" [attr.y]="line.y + 3" text-anchor="end">{{ line.label }}</text>
        }
        @for (mark of v.marks; track mark.label) {
          <path class="dim" [attr.d]="'M' + mark.x + ' ' + Y0 + 'V' + (Y1 + 8)" />
          <text [attr.x]="mark.x" [attr.y]="Y1 + 22" text-anchor="middle">{{ mark.label }}</text>
        }
        <circle class="accfill" [attr.cx]="v.peak.x" [attr.cy]="v.peak.y" r="4" />
        <path class="dim" [attr.d]="'M' + v.peak.x + ' ' + v.peak.y + 'L' + v.peak.x + ' ' + (Y0 - 18)" />
        <text class="note" [attr.x]="v.peak.x" [attr.y]="Y0 - 24" [attr.text-anchor]="v.peak.x > 400 ? 'end' : 'start'"><tspan class="name">most light</tspan> {{ fmt(v.max) }} W/m² at {{ fmt(v.peak.lat, 2) }}°</text>
        <defs>
          <linearGradient id="season-legend"><stop offset="0" stop-color="#000" /><stop offset="1" [attr.stop-color]="v.star" /></linearGradient>
        </defs>
        <rect [attr.x]="X0" y="488" [attr.width]="LEGEND_W" height="12" style="fill: url(#season-legend)" class="ln" />
        <text [attr.x]="X0" y="520">{{ v.polarNight ? "polar night" : "0 W/m²" }}</text>
        <text [attr.x]="X0 + LEGEND_W" y="520" text-anchor="end">{{ fmt(v.max) }} W/m²</text>
        @if (v.tilt === null) { <text class="note" [attr.x]="X0" y="552">no axial tilt in the world, drawn with 0°</text> }
        @if (sameFace()) {
          @for (line of SAME_FACE; track line; let i = $index) { <text class="note" [attr.x]="X0" y="552" [attr.dy]="(v.tilt === null ? i + 1 : i) * 1.7 + 'em'">{{ line }}</text> }
        }
        @if (perihelion(); as x) {
          <path class="acc dash" [attr.d]="'M' + x + ' ' + Y0 + 'V' + (Y1 + 30)" />
          <text [attr.x]="x" [attr.y]="Y1 + 44" text-anchor="middle">perihelion</text>
          <g shPin [x]="x" [y]="Y0" [normal]="-90" (pointerdown)="fig.grab($event, 'perihelion', [x, Y0])" />
        }
        <g shPin [x]="X1" [y]="yOf(tropic())" [normal]="0" (pointerdown)="turned = tilt() > 90; fig.grab($event, 'tropic', [X1, yOf(tropic())])" />
      } @else {
        <text class="note" x="320" y="320" text-anchor="middle">computing the year…</text>
      }
    </svg>
  `,
})
export class SeasonsFigure {
  private readonly world = inject(WorldState);
  readonly planet = input.required<Entity>();
  readonly orbit = input.required<Entity | null>();
  protected readonly X0 = X0;
  protected readonly X1 = X1;
  protected readonly Y0 = Y0;
  protected readonly Y1 = Y1;
  protected readonly LEGEND_W = 240;
  protected readonly SAME_FACE = SAME_FACE;
  protected readonly sameFace = computed(() => facesStar(this.planet()));
  protected readonly fmt = (v: number, d = 3) => formatNumber(v, d);
  protected readonly yOf = yOf;
  protected turned = false;
  protected readonly tilt = computed(() => numberOf(live(this.world, this.planet()), "axial_tilt") ?? 0);
  protected readonly tropic = computed(() => Math.min(this.tilt(), 180 - this.tilt()));
  private readonly eccentricity = computed(() => numberOf(live(this.world, this.orbit()!), "eccentricity") ?? 0);
  protected readonly perihelion = computed(() => {
    const [seasons, orbit] = [this.data(), this.orbit()];
    const longitude = orbit && numberOf(live(this.world, orbit), "longitude_of_periapsis");
    if (!seasons || longitude === null) return null;
    return X0 + ((perihelionTime(longitude, this.eccentricity()) + 0.5 / seasons.steps) % 1) * (X1 - X0);
  });
  private readonly data = lensData<Seasons>("seasons", computed(() => this.planet().id));

  protected readonly view = computed(() => {
    const seasons = this.data();
    if (!seasons) return null;
    const star = getComputedStyle(document.documentElement).getPropertyValue("--star").trim() || "#f5c232";
    const { url, max } = ramp(seasons, star);
    const xOf = (step: number) => X0 + ((step + 0.5) / seasons.steps) * (X1 - X0);
    let peak = { step: 0, row: 0 };
    seasons.insolation.forEach((row, step) => row.forEach((v, i) => v > seasons.insolation[peak.step][peak.row] && (peak = { step, row: i })));
    const nearest = (target: number) =>
      seasons.solar_longitude.reduce((best, lon, i) => (Math.abs(((lon - target + 540) % 360) - 180) < Math.abs(((seasons.solar_longitude[best] - target + 540) % 360) - 180) ? i : best), 0);
    const tilt = seasons.tilt;
    const tropic = Math.min(tilt ?? 0, 180 - (tilt ?? 0));
    const latitudes = [{ y: yOf(0), label: "0°", dash: false }];
    if (tropic) {
      latitudes.push({ y: yOf(tropic), label: `${formatNumber(tropic, 3)}°`, dash: true }, { y: yOf(-tropic), label: `−${formatNumber(tropic, 3)}°`, dash: true });
      latitudes.push({ y: yOf(90 - tropic), label: `${formatNumber(90 - tropic, 3)}°`, dash: true }, { y: yOf(tropic - 90), label: `−${formatNumber(90 - tropic, 3)}°`, dash: true });
    }
    latitudes.push({ y: yOf(90), label: "90° N", dash: false }, { y: yOf(-90), label: "90° S", dash: false });
    return {
      url,
      max,
      star,
      tilt,
      latitudes,
      marks: MARKS.map(([lon, label]) => ({ x: xOf(nearest(lon)), label })),
      peak: { x: xOf(peak.step), y: yOf(seasons.latitudes[peak.row]), lat: seasons.latitudes[peak.row] },
      polarNight: seasons.insolation.some((row) => row.some((v) => v <= 0)),
    };
  });

  protected drag({ handle, at: [x, y] }: Drag): void {
    if (handle === "tropic") {
      const latitude = clamp(90 - ((y - Y0) / (Y1 - Y0)) * 180, 0, 90);
      return dragNumbers(this.world, this.planet(), { axial_tilt: this.turned ? 180 - latitude : latitude });
    }
    const time = (x - X0) / (X1 - X0) - 0.5 / this.data()!.steps;
    dragNumbers(this.world, this.orbit()!, { longitude_of_periapsis: periapsisLongitude(time, this.eccentricity()) });
  }
}
