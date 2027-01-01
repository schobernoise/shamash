import { Pin } from "../handles";
import { Component, computed, inject, input } from "@angular/core";
import type { Entity, EntityValue } from "@src/api/types";
import { isPlainRecord, isQuantity } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { clamp, live, normalized, numberOf, pt } from "../drawing";
import { FIGURE_HOST, FigureDefs, FigureFit, FigureDrag, dragNumbers, type Drag } from "./frame";

const CX = 320;
const CY = 330;
const R0 = 120;
const KPA_PER_ATM = 101.325;
const TINY_LABEL_GAP = 48;
const SMALLEST_SWEEP = 0.5;
const TINY_LABEL_STEP_Y = 24;
const PX_PER_KM = 0.9;
const SCALE_BAR_MIN = 60;
export const COLOURS: Record<string, string> = { n_2: "m-atmosphere", o_2: "m-biosphere", ar: "m-foundation", co_2: "m-tectonics", water_vapor: "m-hydrosphere" };
const SUBSCRIPT = "₀₁₂₃₄₅₆₇₈₉";
const ELEMENTS = new Set(["ar", "he", "ne", "kr", "xe"]);
const LAYERS: [string, number][] = [
  ["troposphere", 1.4],
  ["stratosphere", 6],
  ["mesosphere", 10],
];

const NITROGEN = "n_2";

const fmt = (value: number | null, digits = 3) => (value === null ? "—" : formatNumber(value, digits));
export const gasShare = (wanted: number, limit: number) => Math.min(Number(wanted.toPrecision(3)), Number(limit.toFixed(6)));

export const gasName = (key: string) => {
  if (key === "water_vapor") return "H₂O";
  if (ELEMENTS.has(key)) return key[0].toUpperCase() + key.slice(1);
  return key.toUpperCase().replace(/_(\d)/g, (_, d: string) => SUBSCRIPT[Number(d)]);
};
const thicknessOf = (kpa: number) => clamp(18 + 26 * Math.log10(1 + kpa / 10), 6, 110);

function valuesOf(entity: Entity, name: string): number[] {
  const value = entity[name];
  const raw = isQuantity(value) ? value.value : value;
  return Array.isArray(raw) ? raw.filter((v): v is number => typeof v === "number") : typeof raw === "number" ? [raw] : [];
}

@Component({
  selector: "sh-atmosphere-figure",
  imports: [FigureDefs, FigureFit, FigureDrag, Pin],
  styles: FIGURE_HOST,
  template: `
    @let f = figure();
    <svg class="fig" viewBox="0 0 640 640" shFit role="img" aria-label="Atmosphere drawing" shFigure #fig="figure" (dragged)="drag($event)">
      <defs shFigureDefs></defs>
      @if (f.sky) { <circle [attr.cx]="CX" [attr.cy]="CY" [attr.r]="f.outer" [attr.fill]="f.sky" opacity="0.22" /> }
      @for (layer of f.layers; track layer.name) {
        <circle [attr.cx]="CX" [attr.cy]="CY" [attr.r]="layer.r" class="faint dash" />
        <text [attr.x]="CX" [attr.y]="CY - layer.r - 4" text-anchor="middle" style="font-size: calc(8px * var(--k, 1))">{{ layer.name }} · {{ fmt(layer.km, 2) }} km</text>
      }
      <g class="day">
        <circle [attr.cx]="CX" [attr.cy]="CY" [attr.r]="R0" class="paper" />
        <circle [attr.cx]="CX" [attr.cy]="CY" [attr.r]="R0" fill="url(#stip)" opacity="0.25" />
        <circle [attr.cx]="CX" [attr.cy]="CY" [attr.r]="R0" class="ln15" />
      </g>
      @for (s of f.segments; track s.name) {
        <path [attr.d]="s.d" [attr.fill]="s.fill" opacity="0.85" />
        <path [attr.d]="s.d" fill="url(#hatch)" class="ln" opacity="0.5" />
        <path class="dim" [attr.d]="s.leader" />
        <text class="note" [attr.x]="s.label[0]" [attr.y]="s.label[1]" [attr.text-anchor]="s.anchor"><tspan class="name">{{ s.name }}</tspan> {{ fmt(s.share, 3) }} %</text>
      }
      @for (s of f.segments; track s.name) {
        @if (s.editable) { <g shPin [x]="s.handle[0]" [y]="s.handle[1]" [normal]="s.handleAngle" (pointerdown)="from = s; turn = 0; fig.grab($event, 'gas:' + s.key, s.handle)" /> }
      }
      <g class="day">
        <text class="big" [attr.x]="CX" [attr.y]="CY - 4" text-anchor="middle" style="font-size: calc(30px * var(--k, 1)); font-weight: 300">{{ fmt(f.pressure) }}</text>
        <text [attr.x]="CX" [attr.y]="CY + 18" text-anchor="middle">{{ f.unit }} at the surface</text>
        @if (f.temperature) { <text [attr.x]="CX" [attr.y]="CY + 36" text-anchor="middle">{{ f.temperature }}</text> }
      </g>
      @if (f.pressure !== null) {
        <g shPin [x]="f.handle[0]" [y]="f.handle[1]" [normal]="135" (pointerdown)="fig.grab($event, 'pressure', f.handle)" />
        <text class="note" [attr.x]="f.handle[0] - 14" [attr.y]="f.handle[1] + 26" text-anchor="end"><tspan class="name">pressure</tspan></text>
      }
      @if (f.scale; as bar) {
        <foreignObject x="416" y="572" [attr.width]="bar.end - 432 + 84" height="56"><div class="scale-card"></div></foreignObject>
        <path class="ln" [attr.d]="bar.d" />
        <text [attr.x]="bar.end + 8" y="604">{{ bar.km }} km</text>
      }
    </svg>
  `,
})
export class AtmosphereFigure {
  private readonly world = inject(WorldState);
  readonly entity = input.required<Entity>();
  protected readonly CX = CX;
  protected readonly CY = CY;
  protected readonly R0 = R0;
  protected readonly fmt = fmt;

  protected readonly figure = computed(() => {
    const e = live(this.world, this.entity());
    const pressure = numberOf(e, "atmospheric_pressure");
    const unit = isQuantity(e["atmospheric_pressure"]) ? e["atmospheric_pressure"].unit : "atm";
    const kpa = pressure === null ? 0 : unit === "atm" ? pressure * KPA_PER_ATM : pressure;
    const thick = pressure ? thicknessOf(kpa) : 0;
    const named = isPlainRecord(e["atm_composition"]) ? (Object.entries(e["atm_composition"]).filter(([, v]) => typeof v === "number") as [string, number][]) : [];
    const nitrogen = Math.max(0, 100 - named.reduce((sum, [, v]) => sum + v, 0));
    const shares = [...named, [NITROGEN, nitrogen] as [string, number]].filter(([, v]) => v > 0);
    const total = shares.reduce((sum, [, v]) => sum + v, 0) || 1;
    const scaled = shares.map(([, v]) => Math.max((v / total) * 360, 4));
    const sum = scaled.reduce((a, b) => a + b, 0) || 1;
    let a = -90;
    let lastTinyY = -Infinity;
    const segments = shares.map(([key, share], i) => {
      const sweep = (scaled[i] / sum) * 360;
      const [ri, ro, a1] = [R0 + 4, R0 + 4 + thick, a + sweep];
      const big = sweep > 180 ? 1 : 0;
      const d = `M${pt(CX, CY, ri, a).join(" ")}A${ri} ${ri} 0 ${big} 1 ${pt(CX, CY, ri, a1).join(" ")}L${pt(CX, CY, ro, a1).join(" ")}A${ro} ${ro} 0 ${big} 0 ${pt(CX, CY, ro, a).join(" ")}Z`;
      const mid = a + sweep / 2;
      const from = pt(CX, CY, ro + 8, mid);
      const tiny = sweep < 12;
      const right = tiny || Math.cos(mid * (Math.PI / 180)) >= 0;
      if (tiny) lastTinyY = Math.max(from[1], lastTinyY + TINY_LABEL_STEP_Y);
      const end: [number, number] = tiny ? [CX + ro + TINY_LABEL_GAP, lastTinyY] : pt(CX, CY, ro + 60, mid);
      const start = a;
      a = a1;
      return {
        key,
        start,
        sweep,
        editable: key !== NITROGEN,
        handle: pt(CX, CY, (ri + ro) / 2, a1),
        handleAngle: a1,
        name: gasName(key),
        share,
        d,
        fill: `var(--${COLOURS[key] ?? "ink-faint"})`,
        leader: `M${from.join(" ")}L${end.join(" ")}`,
        label: [end[0] + (right ? 6 : -6), end[1] + 5],
        anchor: right ? "start" : "end",
      };
    });
    const heights = valuesOf(e, "scale_height");
    const scaleHeight = heights.length ? heights.reduce((x, y) => x + y, 0) / heights.length : null;
    const layers = pressure && scaleHeight ? LAYERS.map(([name, k]) => ({ name, km: k * scaleHeight, r: R0 + 4 + thick + k * scaleHeight * PX_PER_KM })) : [];
    const km = scaleBarKm();
    const end = 440 + km * PX_PER_KM;
    const kelvin = valuesOf(e, "temperature");
    return {
      pressure,
      unit,
      segments,
      nitrogen,
      layers,
      sky: Array.isArray(e["sky_color"]) ? String(e["sky_color"][1]) : null,
      outer: layers.length ? layers[layers.length - 1].r + 12 : R0 + 4 + thick + 12,
      scale: layers.length ? { km, end, d: `M440 600h${km * PX_PER_KM}M440 595v10M${end} 595v10` } : null,
      temperature: kelvin.map((k) => `${fmt(k - 273.15, 3)} °C`).join(" … "),
      handle: pt(CX, CY, R0 + 4 + thick, 135),
    };
  });

  protected from = { share: 0, sweep: 1, handleAngle: 0 };
  protected turn = 0;

  protected drag({ handle, at: [x, y] }: Drag): void {
    if (handle.startsWith("gas:")) {
      this.dragGas(handle.slice(4), (Math.atan2(y - CY, x - CX) * 180) / Math.PI);
      return;
    }
    const t = clamp(Math.hypot(x - CX, y - CY) - R0 - 4, 6, 110);
    const kpa = clamp(10 * (10 ** ((t - 18) / 26) - 1), 0.1, 10000);
    dragNumbers(this.world, this.entity(), { atmospheric_pressure: this.figure().unit === "atm" ? kpa / KPA_PER_ATM : kpa });
  }

  private dragGas(key: string, pointer: number): void {
    const f = this.figure();
    const segment = f.segments.find((s) => s.key === key);
    const composition = live(this.world, this.entity())["atm_composition"];
    if (!segment || !isPlainRecord(composition)) return;
    this.turn += normalized(pointer - this.from.handleAngle - this.turn);
    const sweep = Math.max(this.from.sweep + this.turn, SMALLEST_SWEEP);
    const share = gasShare(this.from.share * (sweep / this.from.sweep), segment.share + f.nitrogen);
    this.world.edit(this.entity().id, { atm_composition: { ...composition, [key]: share } as EntityValue });
  }
}

function scaleBarKm(): number {
  for (let decade = 1; ; decade *= 10) {
    for (const step of [1, 2, 5]) if (step * decade * PX_PER_KM >= SCALE_BAR_MIN) return step * decade;
  }
}
