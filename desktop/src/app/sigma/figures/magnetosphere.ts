import { Crosshair } from "../handles";
import { Component, computed, inject, input } from "@angular/core";
import type { Entity } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { earthRadii, fromNorth, live, numberOf, pt } from "../drawing";
import { FIGURE_HOST, FigureDefs, FigureFit, FigureDrag, dragNumbers, type Drag } from "./frame";

const CX = 400;
const CY = 320;
const SHELLS = [0.17, 0.25, 0.38, 0.57, 0.84];
const DEG = Math.PI / 180;
const SHOCK_LABEL_LEFT = 12;
const SHOCK_LABEL_WIDTH = 150;
const OVAL_LABEL_DROP = 150;
const MAGNETOPAUSE_DRAWN = 200;
const UNSHIELDED_DRAWN = 150;
const POLE_REACH = 215;
const TAIL_LABEL_CLEAR = 60;
const TAIL_STRETCH = 1.14;
const SCALE_BAR_MIN = 80;

const fmt = (value: number | null, digits = 3) => (value === null ? "—" : formatNumber(value, digits));

function rangeOf(entity: Entity, name: string): number[] {
  const value = entity[name];
  const raw = value && typeof value === "object" && "value" in value ? value.value : value;
  return Array.isArray(raw) ? raw.filter((v): v is number => typeof v === "number") : typeof raw === "number" ? [raw] : [];
}

@Component({
  selector: "sh-magnetosphere-figure",
  imports: [FigureDefs, FigureFit, FigureDrag, Crosshair],
  styles: FIGURE_HOST,
  template: `
    @let f = figure();
    <svg class="fig" viewBox="0 0 640 640" shFit role="img" aria-label="Magnetosphere drawing" shFigure #fig="figure" (dragged)="drag($event)">
      <defs shFigureDefs></defs>
      @for (line of f.wind; track $index) {
        <path class="acc bleed" [attr.d]="line.d" opacity="0.8" />
        <path class="accfill" [attr.d]="line.arrow" />
      }
      @if (f.standoff !== null) {
        <path [attr.d]="f.shock" class="dim dash bleed" />
        <path [attr.d]="f.pause" class="ln15 bleed" />
        @for (d of f.lines; track $index) { <path class="bleed" [attr.d]="d" fill="none" stroke="var(--m-magnetosphere)" stroke-width="1.2" /> }
      }
      <g class="day">
        <circle [attr.cx]="CX" [attr.cy]="CY" [attr.r]="f.pr" class="paper" />
        <circle [attr.cx]="CX" [attr.cy]="CY" [attr.r]="f.pr" class="ln15" />
        <path [attr.d]="f.night" class="inkfill" opacity="0.8" />
      </g>
      @for (mark of f.ovals; track $index) { <path [attr.d]="mark" class="acc" stroke-width="3" /> }
      <path class="ln dash" [attr.d]="f.axis" />
      <g shCrosshair [x]="f.axisTop[0]" [y]="f.axisTop[1]" (pointerdown)="fig.grab($event, 'offset', f.axisTop)" />
      <text class="big" [attr.x]="f.axisTop[0] + 14" [attr.y]="f.axisTop[1] - 6">{{ fmt(f.offset) }}°</text>
      <text class="note" [attr.x]="f.axisTop[0] + 14" [attr.y]="f.axisTop[1] - 26"><tspan class="name">magnetic pole offset</tspan></text>
      @if (f.standoff !== null) {
        <path id="pause-label-path" class="bleed" [attr.d]="f.pauseLabelPath" fill="none" />
        <text class="note halo" dy="-8"><textPath href="#pause-label-path" startOffset="6%"><tspan class="name">magnetopause standoff</tspan> {{ fmt(f.standoff) }} R⊕</textPath></text>
        <text class="note" dy="-8"><textPath href="#pause-label-path" startOffset="6%"><tspan class="name">magnetopause standoff</tspan> {{ fmt(f.standoff) }} R⊕</textPath></text>
        @if (f.bow !== null) {
          <path class="dim" [attr.d]="f.shockLeader" />
          <text class="note" [attr.x]="f.shockLabel[0]" [attr.y]="f.shockLabel[1]"><tspan class="name">bow shock distance</tspan><tspan [attr.x]="f.shockLabel[0]" dy="24">{{ fmt(f.bow) }} R⊕</tspan></text>
        }
        @if (f.tail !== null) { <text class="note" x="620" [attr.y]="f.tailY" text-anchor="end"><tspan class="name">magnetotail length</tspan><tspan x="620" dy="24">{{ fmt(f.tail) }} R⊕ →</tspan></text> }
        <foreignObject x="416" y="572" [attr.width]="f.scaleEnd - 432 + 84" height="56"><div class="scale-card"></div></foreignObject>
        <path class="ln" [attr.d]="f.scaleBar" />
        <text [attr.x]="f.scaleEnd + 8" y="604">{{ f.scaleLength }} R⊕</text>
      } @else {
        <text class="note" [attr.x]="CX - f.pr" [attr.y]="CY + f.pr + 60">{{ f.shielded === false ? "no shield · the wind reaches the surface" : "no standoff · the star has no wind data" }}</text>
      }
      <text class="note" x="24" y="50">@if (f.wind_kms !== null) {<tspan class="name">wind velocity</tspan> {{ fmt(f.wind_kms) }} km/s} @else {<tspan class="name">stellar wind</tspan>}@if (f.pressure !== null) { · <tspan class="name">stellar wind pressure</tspan> {{ fmt(f.pressure) }} nPa} →</text>
      @if (f.ovalText) {
        <path class="dim" [attr.d]="f.ovalLeader" />
        <text class="note" [attr.x]="CX" [attr.y]="CY + f.ovalDrop + 18" text-anchor="middle"><tspan class="name">auroral oval</tspan> {{ f.ovalText }}</text>
      }
    </svg>
  `,
})
export class MagnetosphereFigure {
  private readonly world = inject(WorldState);
  readonly entity = input.required<Entity>();
  protected readonly CX = CX;
  protected readonly CY = CY;
  protected readonly fmt = fmt;

  protected readonly figure = computed(() => {
    const e = live(this.world, this.entity());
    const byId = this.world.byId();
    const body = byId.get(String(e["parent_moon_or_planet"]));
    const star = body ? byId.get(String(body["parent_star"] ?? "")) : undefined;
    const radius = body ? earthRadii(body) : 1;
    const standoff = e["shielded"] === false ? null : numberOf(e, "magnetopause_standoff");
    const bow = numberOf(e, "bow_shock_distance");
    const offset = numberOf(e, "magnetic_pole_offset") ?? 0;
    const scale = standoff ? Math.min(MAGNETOPAUSE_DRAWN / standoff, 22) : Math.min(UNSHIELDED_DRAWN / radius, 18);
    const scaleLength = scaleBarLength(scale);
    const pr = Math.max(scale * radius, 6);
    const ovalDrop = Math.max(OVAL_LABEL_DROP, pr + 34);
    const mp = (standoff ?? 0) * scale;
    const bs = (bow ?? (standoff ?? 0) * 1.32) * scale;
    const axisAngle = -90 + offset;
    const axisTop = pt(CX, CY, pr + Math.min(60, POLE_REACH - pr), axisAngle);
    const lines = standoff
      ? SHELLS.map((share) => share * standoff).flatMap((shell) =>
          [-1, 1].map((side) => {
            let d = "";
            for (let th = 6; th <= 174; th += 4) {
              const rr = shell * Math.sin(th * DEG) ** 2;
              let x = side * rr * Math.sin(th * DEG);
              const y = -rr * Math.cos(th * DEG);
              x *= side < 0 ? Math.min(1, (standoff * 0.92) / (shell + 0.01)) : 1 + TAIL_STRETCH * (shell / standoff);
              const [rx, ry] = rotate(x * scale, y * scale, offset);
              d += `${d ? "L" : "M"}${CX + rx} ${CY + ry}`;
            }
            return d;
          }),
        )
      : [];
    const wind = Array.from({ length: 7 }, (_, i) => {
      const y = CY - 250 + (i * 500) / 6;
      const reach = standoff ? CX - bs + ((y - CY) / (1.9 * bs)) ** 2 * (560 + bs) - 12 : CX - pr - 10;
      return {
        d: `M20 ${y}L${Math.min(reach, 620)} ${y}`,
        arrow: `M${Math.min(120 + (i % 2) * 60, reach - 24)} ${y - 3.5}l8 3.5-8 3.5z`,
      };
    });
    const ovals = rangeOf(e, "auroral_oval");
    const ovalMarks = ovals.length
      ? [-1, 1].map((pole) => {
          const from = pt(CX, CY, pr, axisAngle + (pole < 0 ? 180 : 0) - (90 - ovals[ovals.length - 1]));
          const to = pt(CX, CY, pr, axisAngle + (pole < 0 ? 180 : 0) + (90 - ovals[ovals.length - 1]));
          return `M${from.join(" ")}A${pr} ${pr} 0 0 1 ${to.join(" ")}`;
        })
      : [];
    const pressure = numberOf(e, "stellar_wind_pressure");
    const windSpeed = star ? numberOf(star, "wind_velocity") : null;
    return {
      standoff,
      bow,
      tail: numberOf(e, "magnetotail_length"),
      shielded: e["shielded"],
      offset,
      pr,
      ovalDrop,
      tailY: pr > TAIL_LABEL_CLEAR ? CY + pr + 4 : CY + 5,
      lines,
      wind,
      wind_kms: windSpeed === null ? null : windSpeed / 1000,
      pressure: pressure === null ? null : pressure * 1e9,
      pause: `M${CX + 560} ${CY - mp * 1.7}C${CX - mp * 0.4} ${CY - mp * 1.6} ${CX - mp * 1.02} ${CY - mp * 0.9} ${CX - mp} ${CY}S${CX - mp * 0.4} ${CY + mp * 1.6} ${CX + 560} ${CY + mp * 1.7}`,
      shock: `M${CX + 560} ${CY - bs * 1.9}C${CX - bs * 0.45} ${CY - bs * 1.75} ${CX - bs * 1.02} ${CY - bs * 0.9} ${CX - bs} ${CY}S${CX - bs * 0.45} ${CY + bs * 1.75} ${CX + 560} ${CY + bs * 1.9}`,
      pauseLabelPath: `M${CX - mp} ${CY}C${CX - mp * 1.02} ${CY - mp * 0.9} ${CX - mp * 0.4} ${CY - mp * 1.6} ${CX + 560} ${CY - mp * 1.7}`,
      shockLeader: `M${CX - bs} ${CY + 30}L${Math.max(SHOCK_LABEL_LEFT, CX - bs - 46 - SHOCK_LABEL_WIDTH) + 20} ${CY + 150}`,
      shockLabel: [Math.max(SHOCK_LABEL_LEFT, CX - bs - 46 - SHOCK_LABEL_WIDTH), CY + 170],
      ovalLeader: `M${pt(CX, CY, pr, axisAngle + 180).join(" ")}L${CX} ${CY + ovalDrop}`,
      night: `M${CX} ${CY - pr}a${pr} ${pr} 0 0 1 0 ${2 * pr}z`,
      ovals: ovalMarks,
      ovalText: ovals.length ? `${ovals.map((v) => fmt(v, 3)).join(" – ")}° from the equator` : "",
      axis: `M${pt(CX, CY, pr + 40, axisAngle + 180).join(" ")}L${axisTop.join(" ")}`,
      axisTop,
      scaleBar: `M440 600h${scale * scaleLength}M440 595v10M${440 + scale * scaleLength} 595v10`,
      scaleEnd: 440 + scale * scaleLength,
      scaleLength,
    };
  });

  protected drag({ at: [x, y] }: Drag): void {
    dragNumbers(this.world, this.entity(), { magnetic_pole_offset: fromNorth(x - CX, CY - y) });
  }
}

function rotate(x: number, y: number, degrees: number): [number, number] {
  const [c, s] = [Math.cos(degrees * DEG), Math.sin(degrees * DEG)];
  return [x * c - y * s, x * s + y * c];
}

function scaleBarLength(pixelsPerRadius: number): number {
  for (let decade = 1; ; decade *= 10) {
    for (const step of [1, 2, 5]) if (step * decade * pixelsPerRadius >= SCALE_BAR_MIN) return step * decade;
  }
}
