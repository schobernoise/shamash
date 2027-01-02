import { Component, DestroyRef, ElementRef, Injectable, computed, inject, linkedSignal, signal } from "@angular/core";
import { formatNumber } from "@src/lib/format";
import { Select } from "../../shell/select";
import { TimeState } from "../../state/time";
import { WorldState } from "../../state/world";
import { clamp } from "../drawing";
import { lastGood, lensAnswer, type Tides } from "./lens-data";

const [X0, Y0] = [48, 52];
const WIDE = 620;
const PHASE_R = 5;
const PHASES = 8;
const LABEL_PX = 9;
const DAY_PX = 20;
const LABEL_ROOM = 34;
const MARKER_ROOM = 10;
const NAME_PX = 15;
const [HOUR, DAY] = [3600, 86400];

@Injectable({ providedIn: "root" })
export class TideView {
  private readonly world = inject(WorldState);
  private readonly time = inject(TimeState);
  readonly planet = signal<string | null>(null);
  readonly open = signal(false);
  readonly onMoon = signal<string | null>(null);
  readonly picked = linkedSignal<string | null, string | null>({ source: this.planet, computation: () => null });
  private readonly answer = lensAnswer<Tides>("tides", computed(() => (this.open() ? this.planet() : null)), () => {
    const moon = this.onMoon() ?? this.picked();
    return { moon: moon && this.world.byId().has(moon) ? moon : null, moment: this.time.sinceEpoch() };
  });
  readonly tides = this.answer.body;
  readonly problem = this.answer.problem;
  readonly good = lastGood(this.planet, this.tides);
}

export const noteFont = (px: number) => `italic ${px}px ${getComputedStyle(document.documentElement).getPropertyValue("--font-note")}`;
const pen = document.createElement("canvas").getContext("2d")!;

export function fitted(name: string, width: number, px = 14): string {
  pen.font = noteFont(px);
  if (pen.measureText(name).width <= width) return name;
  let length = name.length;
  while (length > 1 && pen.measureText(`${name.slice(0, length)}…`).width > width) length--;
  return `${name.slice(0, length)}…`;
}

function spread(wanted: number[], gap: number, lowest: number): number[] {
  const order = wanted.map((_, i) => i).sort((a, b) => wanted[a] - wanted[b]);
  const placed = [...wanted];
  order.forEach((i, k) => k && (placed[i] = Math.max(placed[i], placed[order[k - 1]] + gap)));
  order.reverse().forEach((i, k) => (placed[i] = Math.min(placed[i], k ? placed[order[k - 1]] - gap : lowest)));
  return placed;
}

function niceStep(extent: number, steps: number): number {
  const raw = extent / steps;
  const power = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw * 0.999) ?? 10 * power;
}

function phasePath(cx: number, cy: number, phase: number): string {
  const lit = Math.cos(phase * 2 * Math.PI);
  const rx = Math.abs(lit) * PHASE_R;
  const waxing = phase < 0.5;
  const outer = waxing ? 1 : 0;
  const inner = lit > 0 === waxing ? 0 : 1;
  return `M${cx} ${cy - PHASE_R}A${PHASE_R} ${PHASE_R} 0 0 ${outer} ${cx} ${cy + PHASE_R}A${rx} ${PHASE_R} 0 0 ${inner} ${cx} ${cy - PHASE_R}Z`;
}

const remainder = (a: number, b: number) => ((a % b) + b) % b;

function repeated(first: number, period: number, span: number): number[] {
  const slack = period * 1e-6;
  const start = remainder(first + slack, period) - slack;
  return Array.from({ length: Math.max(0, Math.floor((span + slack - start) / period) + 1) }, (_, i) => clamp(start + i * period, 0, span));
}

@Component({
  selector: "sh-tide-chart",
  styles: `
    :host { display: block; width: 100%; min-width: 0; }
    svg { width: 100%; display: block; }
    .night { fill: var(--ink); opacity: 0.07; }
    .water { fill: var(--m-hydrosphere); fill-opacity: 0.35; stroke: var(--m-hydrosphere); stroke-width: 1.5; }
    .body { fill: none; stroke: var(--ink); stroke-width: 0.8; opacity: 0.7; }
    .dense .body { stroke-width: 0.5; opacity: 0.25; }
    .grid { stroke: var(--hair); stroke-width: 1; }
    .zero { stroke: var(--hair-strong); }
    .high { fill: var(--ink); }
    .low { fill: var(--label-mask); stroke: var(--ink); stroke-width: 0.8; }
    .moon-disc { fill: var(--surface-inset); stroke: var(--ink-faint); stroke-width: 0.6; }
    .moon-lit { fill: var(--star); }
    .moment { stroke: var(--accent); stroke-width: 1.5; stroke-dasharray: 4 3; }
    text { font-family: var(--font-micro); font-size: 10px; letter-spacing: 0.06em; fill: var(--ink-dim); }
    text.level { font-size: 8px; letter-spacing: 0; stroke-width: 2px; }
    text.note { font-family: var(--font-note); font-style: italic; font-size: 14px; letter-spacing: 0; fill: var(--ink); }
    text.accent { fill: var(--accent-ink); }
    .hint { text-align: center; }
  `,
  template: `
    @if (view(); as v) {
      <svg [class.dense]="!v.labelled" [attr.viewBox]="'0 0 ' + v.W + ' ' + v.H" [attr.height]="v.H" role="img" aria-label="Tide chart">
        @for (n of v.nights; track $index) { <rect class="night" [attr.x]="n.x" [attr.y]="Y0" [attr.width]="n.width" [attr.height]="v.Y1 - Y0" /> }
        @for (t of v.ticks; track t.y) {
          <line class="grid" [class.zero]="t.label === '0'" [attr.x1]="X0" [attr.x2]="v.X1" [attr.y1]="t.y" [attr.y2]="t.y" />
          <text [attr.x]="X0 - 8" [attr.y]="t.y + 3" text-anchor="end">{{ t.label }}</text>
          @if (v.wide) { <text [attr.x]="v.X1 + 8" [attr.y]="t.y + 3">{{ t.label }}</text> }
        }
        <text [attr.x]="X0 - 8" [attr.y]="Y0 - 14" text-anchor="end">m</text>
        @if (v.wide) { <text [attr.x]="v.X1 + 8" [attr.y]="Y0 - 14">m</text> }
        <path class="water" [attr.d]="v.water" />
        @for (b of v.bodies; track b.id) {
          <path class="body" [attr.d]="b.d" />
          <text class="note" [attr.x]="v.nameX" [attr.y]="b.labelY">{{ b.name }}</text>
        }
        @for (e of v.extremes; track $index) {
          <path [class]="e.high ? 'high' : 'low'" [attr.d]="e.marker" />
          @if (v.labelled) { <text class="level" [attr.transform]="e.transform" [attr.text-anchor]="e.high ? 'start' : 'end'">{{ e.label }}</text> }
        }
        @for (p of v.phases; track $index) {
          <circle class="moon-disc" [attr.cx]="p.x" [attr.cy]="Y0 - 18" [attr.r]="PHASE_R" />
          <path class="moon-lit" [attr.d]="p.lit" />
          @if (p.label) { <text [attr.x]="p.x" [attr.y]="Y0 - 30" text-anchor="middle">{{ p.label }}</text> }
        }
        @for (d of v.days; track $index) { <text [attr.x]="d.x" [attr.y]="v.Y1 + 16" text-anchor="middle">{{ d.label }}</text> }
        <text [attr.x]="X0 - 8" [attr.y]="v.Y1 + 16" text-anchor="end">{{ v.unit }}</text>
        <line class="moment" [attr.x1]="v.momentX" [attr.x2]="v.momentX" [attr.y1]="Y0" [attr.y2]="v.Y1" />
        <text class="note accent" [attr.x]="v.momentX" [attr.y]="v.Y1 + 36" [attr.text-anchor]="v.momentX < X0 + 30 ? 'start' : 'middle'">Moment</text>
      </svg>
    } @else {
      <p class="hint">{{ tides.problem() ?? "computing the tides…" }}</p>
    }
  `,
})
export class TideChart {
  protected readonly tides = inject(TideView);
  protected readonly X0 = X0;
  protected readonly Y0 = Y0;
  protected readonly PHASE_R = PHASE_R;
  private readonly width = signal(0);
  private readonly fontLoaded = signal(false);

  constructor() {
    const host: HTMLElement = inject(ElementRef).nativeElement;
    const resize = new ResizeObserver(() => this.width.set(host.clientWidth));
    resize.observe(host);
    document.fonts.load(noteFont(14)).then(() => this.fontLoaded.set(true));
    inject(DestroyRef).onDestroy(() => resize.disconnect());
  }

  protected readonly view = computed(() => {
    const [c, W] = [this.tides.tides(), this.width()];
    if (!c || !W) return null;
    const wide = W >= WIDE;
    const H = Math.round(clamp(W * 0.45, 260, 400));
    const [X1, Y1] = [W - (wide ? 146 : 84), H - 44];
    const reach = Math.max(1e-6, ...c.total.map(Math.abs), ...c.bodies.flatMap((b) => b.levels.map(Math.abs)));
    const step = niceStep(2 * reach, 4);
    const top = Math.ceil((reach / step) * 0.999) * step;
    const x = (t: number) => X0 + (t / c.span) * (X1 - X0);
    const highs = c.extremes.filter((e) => e.high).length;
    const labelled = (X1 - X0) / Math.max(1, highs) >= LABEL_PX;
    const room = labelled ? LABEL_ROOM : MARKER_ROOM;
    const y = (level: number) => Y0 + room + ((top - level) / (2 * top)) * (Y1 - Y0 - 2 * room);
    const line = (levels: number[]) => levels.map((v, i) => `${i ? "L" : "M"}${x(c.times[i]).toFixed(1)} ${y(v).toFixed(1)}`).join("");

    const count = Math.round(top / step);
    const ticks = Array.from({ length: 2 * count + 1 }, (_, i) => ({ y: y((i - count) * step), label: formatNumber((i - count) * step, 3) }));

    const day = c.local_day;
    const nights = (day ? repeated(c.first_midnight!, day, c.span + day) : []).flatMap((midnight) => {
      const [a, b] = [Math.max(0, midnight - day! / 4), Math.min(c.span, midnight + day! / 4)];
      return b > a ? [{ x: x(a), width: x(b) - x(a) }] : [];
    });

    const counted = day !== null && c.span >= 2 * day;
    const unit = counted ? day : c.span < 2 * DAY ? HOUR : DAY;
    const every = niceStep(((DAY_PX / (X1 - X0)) * c.span) / unit, 1);
    const days = counted
      ? repeated(c.first_midnight! - day / 2, day, c.span).flatMap((noon, k) => (k % Math.max(1, every) ? [] : [{ x: x(noon), label: `${k + 1}` }]))
      : repeated(0, niceStep(c.span / unit, 6) * unit, c.span).map((t) => ({ x: x(t), label: formatNumber(t / unit, 3) }));

    const phases: { x: number; lit: string; label: string }[] = [];
    const disc = (t: number, label: string) => phases.push({ x: x(t), lit: phasePath(x(t), Y0 - 18, remainder((c.start + t) / c.month!, 1)), label });
    if (c.month) {
      const named = [...repeated(-c.start, c.month, c.span).map((t) => [t, "new"] as const), ...repeated(c.month / 2 - c.start, c.month, c.span).map((t) => [t, "full"] as const)];
      const gap = (3 * PHASE_R * c.span) / (X1 - X0);
      if (named.length * gap * 2 < c.span) named.forEach(([t, label]) => disc(t, label));
      const between = day && day < c.month / PHASES ? day * Math.ceil(gap / day) : Math.max(gap, c.month / PHASES);
      for (const t of repeated(day ? c.first_midnight! - day / 2 : 0, between, c.span)) if (named.every(([at]) => Math.abs(at - t) > gap)) disc(t, "");
    }

    const extremes = c.extremes.map((e) => {
      const [ex, ey] = [x(e.time), y(e.level)];
      const marker = e.high ? `M${ex - 3} ${ey - 2}L${ex + 3} ${ey - 2}L${ex} ${ey - 7}Z` : `M${ex - 3} ${ey + 2}L${ex + 3} ${ey + 2}L${ex} ${ey + 7}Z`;
      return { high: e.high, marker, label: formatNumber(e.level, 2), transform: `translate(${(ex + 3).toFixed(1)} ${(ey + (e.high ? -10 : 10)).toFixed(1)}) rotate(-90)` };
    });

    this.fontLoaded();
    const nameX = X1 + (wide ? 44 : 8);
    const labels = spread(c.bodies.map((b) => y(b.levels.at(-1)!) + 4), NAME_PX, H - 4);
    const bodies = c.bodies.map((b, i) => ({ id: b.id, name: fitted(b.name, W - nameX - 4), d: line(b.levels), labelY: labels[i] }));

    return {
      W, H, X1, Y1, wide, ticks, nights, days, phases, labelled, extremes, bodies,
      unit: counted ? "day" : unit === HOUR ? "h" : "d",
      nameX,
      water: `${line(c.total)}L${X1} ${Y1}L${X0} ${Y1}Z`,
      momentX: x(c.moment),
    };
  });
}

@Component({
  selector: "sh-tide-settings",
  imports: [Select],
  styles: `:host { display: contents; }`,
  template: `
    @if (moons().length > 1) {
      <section class="sh-card"><span class="title sh-micro">Moon</span><sh-select label="Moon" [options]="moons()" [value]="tides.picked() ?? tides.good()!.moon" (changed)="tides.picked.set($event)" /></section>
    }
  `,
})
export class TideSettings {
  protected readonly tides = inject(TideView);
  protected readonly moons = computed(() => (this.tides.good()?.moons ?? []).map((m): [string, string] => [m.id, m.name]));
}

@Component({
  selector: "sh-tide-summary",
  styles: `
    :host { display: contents; }
    .row { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 6px 10px; }
  `,
  template: `
    @if (tides.tides(); as c) {
      <section class="sh-card">
        <span class="title sh-micro">Tides</span>
        @for (b of c.bodies; track b.id) {
          <div class="row"><span class="sh-micro">{{ b.name }}</span><span class="sh-pill">{{ fmt(b.range) }}<small>m</small>@if (b.period) { · {{ fmt(b.period / 3600) }}<small>h</small> }</span></div>
        }
        @if (c.spring !== null) { <div class="row"><span class="sh-micro">Spring tide</span><span class="sh-pill">{{ fmt(c.spring) }}<small>m</small></span></div> }
        @if (c.neap !== null) { <div class="row"><span class="sh-micro">Neap tide</span><span class="sh-pill">{{ fmt(c.neap) }}<small>m</small></span></div> }
      </section>
    }
  `,
})
export class TideSummary {
  protected readonly tides = inject(TideView);
  protected readonly fmt = (v: number) => formatNumber(v, 3);
}
