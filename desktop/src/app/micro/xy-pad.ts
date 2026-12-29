import { Component, computed, input, output, signal } from "@angular/core";
import type { SpanSpec } from "@src/api/generated/entities";
import { formatNumber } from "@src/lib/format";
import { shareOf } from "./gauge";
import { FINE } from "../sigma/drawing";

export interface PadPoint {
  x: number;
  y: number;
  label?: string;
  highlight?: boolean;
}

export interface PadReference extends PadPoint {
  name: string;
  hollow?: boolean;
}

export interface PadBand {
  from: number;
  to: number;
  color: string;
  label: string;
}

export interface CurvePick {
  index: number;
  t: number;
}

const W = 640;
const H = 360;
const LEFT = 52;
const RIGHT = 16;
const TOP = 22;
const BOTTOM = 34;
const INNER_W = W - LEFT - RIGHT;
const INNER_H = H - TOP - BOTTOM;
const BRACKET_SPACE = 52;
const WHOLE: Frame = { x: [0, 1], y: [0, 1] };
const ZOOM_STEP = 1.2;
const NARROWEST = 0.02;
const WIDEST = 1;
const LABEL_CHAR_W = 6.2;
const LABEL_LINE = 12;
const DOT_REACH = 5;
const BAND_LABEL_W = 10;
const GRAB_RADIUS = 12;
const CLICK_SLOP = 3;
const DOUBLE_CLICK_MS = 250;

interface Frame {
  x: [number, number];
  y: [number, number];
}

function zoomed([from, to]: [number, number], at: number, factor: number): [number, number] {
  const width = Math.min(WIDEST, Math.max(NARROWEST, (to - from) * factor));
  const scale = width / (to - from);
  return [at - (at - from) * scale, at + (to - at) * scale];
}

function within([from, to]: [number, number]): [number, number] {
  const shift = from < 0 ? -from : to > 1 ? 1 - to : 0;
  return [from + shift, to + shift];
}

interface Box {
  x: number;
  y: number;
  width: number;
}

function clashes(a: Box, b: Box): boolean {
  return a.x < b.x + b.width && b.x < a.x + a.width && Math.abs(a.y - b.y) < LABEL_LINE;
}

function visible(span: SpanSpec, [from, to]: [number, number]): SpanSpec {
  return { ...span, low: valueAt(from, span), high: valueAt(to, span) };
}

function valueAt(share: number, span: SpanSpec): number {
  return span.scale === "log"
    ? span.low * (span.high / span.low) ** share
    : span.low + share * (span.high - span.low);
}

function ticks(span: SpanSpec): number[] {
  if (span.scale === "log") {
    const from = Math.floor(Math.log10(span.low));
    const to = Math.ceil(Math.log10(span.high));
    const steps = to - from <= 2 ? [1, 2, 5] : [1];
    const every = Math.max(1, Math.ceil((to - from + 1) / 8));
    return Array.from({ length: to - from + 1 }, (_, i) => from + i)
      .filter((_, i) => i % every === 0)
      .flatMap((e) => steps.map((m) => m * 10 ** e))
      .filter((v) => v >= span.low && v <= span.high);
  }
  return Array.from({ length: 6 }, (_, i) => span.low + (i * (span.high - span.low)) / 5);
}

function tickLabel(value: number, span: SpanSpec): string {
  if (span.scale !== "log") return formatNumber(value, 3);
  const exponent = Math.floor(Math.log10(value) + 1e-9);
  const mantissa = Math.round(value / 10 ** exponent);
  if (exponent >= -2 && exponent <= 2) return formatNumber(value, 3);
  return mantissa === 1 ? `1e${exponent}` : `${mantissa}e${exponent}`;
}

@Component({
  selector: "sh-xy-pad",
  template: `
    <svg [attr.viewBox]="'0 0 ' + W + ' ' + (H + (bracket() ? BRACKET_SPACE : 0))" tabindex="0" [class]="grabbing() ?? 'idle'"
         (pointerdown)="press($event)" (pointermove)="move($event)" (pointerup)="release($event)" (pointercancel)="grabbing.set(null)"
         (dblclick)="reset()" (wheel)="wheel($event)" (mouseleave)="info.set('')" (keydown)="key($event)">
      <defs>
        <clipPath id="pad-area"><rect [attr.x]="LEFT" [attr.y]="TOP" [attr.width]="INNER_W" [attr.height]="INNER_H" /></clipPath>
      </defs>
      <g clip-path="url(#pad-area)">
        @for (band of bandRects(); track band.label + band.x) {
          <rect class="band" [attr.x]="band.x" [attr.y]="TOP" [attr.width]="band.width" [attr.height]="INNER_H"
                [attr.fill]="band.color" />
          <text class="band-label" [attr.x]="band.x + band.width / 2" [attr.y]="TOP + 12 + band.row * 14">{{ band.label }}</text>
        }
        @for (tick of xTicks(); track tick.at) {
          <line class="grid" [attr.x1]="tick.at" [attr.y1]="TOP" [attr.x2]="tick.at" [attr.y2]="TOP + INNER_H" />
        }
        @for (tick of yTicks(); track tick.at) {
          <line class="grid" [attr.x1]="LEFT" [attr.y1]="tick.at" [attr.x2]="LEFT + INNER_W" [attr.y2]="tick.at" />
        }
        @if (curvePath()) {
          <path class="curve" [attr.d]="curvePath()" />
          <path class="curve highlight" [attr.d]="highlightPath()" />
        }
        @for (ref of placedReferences(); track ref.name) {
          <circle class="reference" [class.hollow]="ref.hollow" [attr.cx]="ref.px" [attr.cy]="ref.py" r="3.2" />
          <line class="leader" [attr.x1]="ref.px" [attr.y1]="ref.py" [attr.x2]="ref.px + 10 * ref.side" [attr.y2]="ref.ly + 2" />
          <text class="reference-label" [class.flipped]="ref.side < 0" [attr.x]="ref.px + 12 * ref.side" [attr.y]="ref.ly">{{ ref.name }}</text>
        }
        @if (placedPoint(); as p) {
          <circle class="point-ring" [attr.cx]="p.px" [attr.cy]="p.py" r="8" />
          <circle class="point" [attr.cx]="p.px" [attr.cy]="p.py" r="4" />
        }
      </g>
      <rect class="frame" [attr.x]="LEFT" [attr.y]="TOP" [attr.width]="INNER_W" [attr.height]="INNER_H" />
      @for (tick of xTicks(); track tick.at) {
        <line class="tick" [attr.x1]="tick.at" [attr.y1]="TOP + INNER_H" [attr.x2]="tick.at" [attr.y2]="TOP + INNER_H + 4" />
        <text class="axis" [attr.x]="tick.at" [attr.y]="TOP + INNER_H + 15">{{ tick.label }}</text>
      }
      @for (tick of yTicks(); track tick.at) {
        <line class="tick" [attr.x1]="LEFT - 4" [attr.y1]="tick.at" [attr.x2]="LEFT" [attr.y2]="tick.at" />
        <text class="axis y" [attr.x]="LEFT - 7" [attr.y]="tick.at + 3">{{ tick.label }}</text>
      }
      <text class="axis-title" [attr.x]="LEFT + INNER_W / 2" [attr.y]="H - 4">{{ xLabel() }}</text>
      <text class="axis-title" [attr.x]="12" [attr.y]="TOP + INNER_H / 2"
            [attr.transform]="'rotate(-90 12 ' + (TOP + INNER_H / 2) + ')'">{{ yLabel() }}</text>
      @if (bracket(); as b) {
        <line class="drop" [attr.x1]="b.x0" [attr.y1]="b.y0" [attr.x2]="b.x0" [attr.y2]="H + 10" />
        <line class="drop" [attr.x1]="b.x1" [attr.y1]="b.y1" [attr.x2]="b.x1" [attr.y2]="H + 10" />
        <path class="bracket" [attr.d]="'M' + b.x0 + ' ' + (H + 10) + 'V' + (H + 18) + 'H' + b.x1 + 'V' + (H + 10) + 'M' + (b.x0 + b.x1) / 2 + ' ' + (H + 18) + 'v6'" />
        <text class="highlight-label" [attr.x]="(b.x0 + b.x1) / 2" [attr.y]="H + 42" text-anchor="middle">{{ highlightLabel() }}</text>
      }
      <text class="info" [attr.x]="LEFT + INNER_W - 6" [attr.y]="TOP + INNER_H - 8">{{ info() }}</text>
    </svg>
  `,
  styles: `
    :host {
      display: block;
    }
    svg {
      display: block;
      width: 100%;
      max-width: 760px;
      cursor: crosshair;
      outline: none;
      touch-action: none;
    }
    svg.star {
      cursor: grabbing;
    }
    svg.pan {
      cursor: move;
    }
    svg:focus .frame {
      stroke: var(--accent);
    }
    .frame {
      fill: none;
      stroke: var(--hair-strong);
    }
    .grid {
      stroke: var(--hair);
      stroke-dasharray: 2 4;
    }
    .tick {
      stroke: var(--hair-strong);
    }
    text {
      font-family: var(--font-micro);
      font-weight: 300;
      font-size: 9px;
      letter-spacing: 0.08em;
      fill: var(--ink-dim);
    }
    .axis {
      text-anchor: middle;
    }
    .axis.y {
      text-anchor: end;
    }
    .axis-title {
      text-anchor: middle;
      text-transform: uppercase;
      letter-spacing: 0.14em;
    }
    .band {
      opacity: 0.13;
    }
    .band-label {
      text-anchor: middle;
      font-family: var(--font-ui);
      font-size: 13px;
      fill: var(--ink-dim);
    }
    .curve {
      fill: none;
      stroke: var(--ink-dim);
      stroke-width: 1.5;
    }
    .drop { stroke: var(--ink-dim); stroke-width: 1; stroke-dasharray: 2 3; }
    .bracket { fill: none; stroke: var(--accent); stroke-width: 1.2; }
    .highlight-label {
      font-family: var(--font-note);
      font-style: italic;
      font-size: 18px;
      fill: var(--ink-dim);
    }
    .curve.highlight {
      stroke: var(--accent);
      stroke-width: 4;
      opacity: 0.55;
    }
    .reference {
      fill: var(--ink);
    }
    .reference.hollow {
      fill: var(--ground);
      stroke: var(--ink-dim);
    }
    .leader {
      stroke: var(--hair-strong);
    }
    .reference-label {
      fill: var(--ink);
    }
    .reference-label.flipped {
      text-anchor: end;
    }
    .point {
      fill: var(--accent);
    }
    .point-ring {
      fill: none;
      stroke: var(--accent);
    }
    .info {
      text-anchor: end;
      fill: var(--ink);
    }
  `,
})
export class XyPad {
  protected readonly W = W;
  protected readonly H = H;
  protected readonly BRACKET_SPACE = BRACKET_SPACE;
  protected readonly LEFT = LEFT;
  protected readonly TOP = TOP;
  protected readonly INNER_W = INNER_W;
  protected readonly INNER_H = INNER_H;

  readonly xSpan = input.required<SpanSpec>();
  readonly ySpan = input.required<SpanSpec>();
  readonly xReversed = input(false);
  readonly xLabel = input("");
  readonly yLabel = input("");
  readonly curve = input<PadPoint[]>([]);
  readonly bands = input<PadBand[]>([]);
  readonly references = input<PadReference[]>([]);
  readonly point = input<PadPoint | null>(null);
  readonly highlightLabel = input("");
  readonly describe = input<(x: number, y: number) => string>((x, y) => `${formatNumber(x, 3)} · ${formatNumber(y, 3)}`);

  readonly picked = output<PadPoint>();
  readonly pickedOnCurve = output<CurvePick>();
  readonly pickedReference = output<number>();

  protected readonly info = signal("");
  protected readonly grabbing = signal<"star" | "pan" | null>(null);
  private readonly frame = signal<Frame>(WHOLE);
  private pressedAt: { x: number; y: number; frame: Frame; moved: boolean; pointer: [number, number]; star: [number, number] } | null = null;
  private pendingClick: ReturnType<typeof setTimeout> | null = null;

  private px(x: number): number {
    const [from, to] = this.frame().x;
    const share = (shareOf(x, this.xSpan()) - from) / (to - from);
    return LEFT + (this.xReversed() ? 1 - share : share) * INNER_W;
  }

  private py(y: number): number {
    const [from, to] = this.frame().y;
    return TOP + (1 - (shareOf(y, this.ySpan()) - from) / (to - from)) * INNER_H;
  }

  private xShareAt(px: number): number {
    const [from, to] = this.frame().x;
    const u = (px - LEFT) / INNER_W;
    return from + (this.xReversed() ? 1 - u : u) * (to - from);
  }

  private yShareAt(py: number): number {
    const [from, to] = this.frame().y;
    return from + (1 - (py - TOP) / INNER_H) * (to - from);
  }

  private placed = <T extends PadPoint>(p: T) => ({ ...p, px: this.px(p.x), py: this.py(p.y) });

  protected readonly xTicks = computed(() => {
    const span = visible(this.xSpan(), this.frame().x);
    return ticks(span).map((v) => ({ at: this.px(v), label: tickLabel(v, span) }));
  });
  protected readonly yTicks = computed(() => {
    const span = visible(this.ySpan(), this.frame().y);
    return ticks(span).map((v) => ({ at: this.py(v), label: tickLabel(v, span) }));
  });
  private readonly placedCurve = computed(() => this.curve().map(this.placed));
  protected readonly curvePath = computed(() =>
    this.placedCurve().map((p, i) => `${i ? "L" : "M"}${p.px.toFixed(1)},${p.py.toFixed(1)}`).join(""),
  );
  protected readonly highlightPath = computed(() =>
    this.placedCurve()
      .map((p, i, all) => (p.highlight ? `${i && all[i - 1].highlight ? "L" : "M"}${p.px.toFixed(1)},${p.py.toFixed(1)}` : ""))
      .join(""),
  );
  protected readonly bracket = computed(() => {
    const lit = this.placedCurve().filter((p) => p.highlight);
    if (!this.highlightLabel() || !lit.length) return null;
    const [first, last] = [lit[0], lit[lit.length - 1]];
    const [left, right] = first.px < last.px ? [first, last] : [last, first];
    const inside = (v: number, low: number, high: number) => Math.min(high, Math.max(low, v));
    const [x0, x1] = [inside(left.px, LEFT, LEFT + INNER_W), inside(right.px, LEFT, LEFT + INNER_W)];
    if (x1 - x0 < 1) return null;
    return { x0, y0: inside(left.py, TOP, TOP + INNER_H), x1, y1: inside(right.py, TOP, TOP + INNER_H) };
  });
  protected readonly placedReferences = computed(() => {
    const placed = this.references().map(this.placed).map((ref) => ({ ...ref, side: ref.px > LEFT + INNER_W - 110 ? -1 : 1, ly: ref.py - 12 }));
    const taken: Box[] = placed.map((ref) => ({ x: ref.px - DOT_REACH, y: ref.py + DOT_REACH, width: 2 * DOT_REACH }));
    for (const ref of [...placed].sort((a, b) => b.py - a.py)) {
      const width = ref.name.length * LABEL_CHAR_W;
      const x = ref.side > 0 ? ref.px + 12 : ref.px - 12 - width;
      while (taken.some((box) => clashes(box, { x, y: ref.ly, width }))) ref.ly -= LABEL_LINE;
      taken.push({ x, y: ref.ly, width });
    }
    return placed;
  });
  protected readonly placedPoint = computed(() => {
    const point = this.point();
    return point ? this.placed(point) : null;
  });
  protected readonly bandRects = computed(() => {
    const rowEnds: number[] = [];
    const rects = this.bands().map((band) => {
      const [a, b] = [this.px(band.from), this.px(band.to)];
      return { x: Math.min(a, b), width: Math.abs(b - a), color: band.color, label: band.label, row: 0 };
    });
    for (const rect of [...rects].sort((a, b) => a.x + a.width / 2 - (b.x + b.width / 2))) {
      const left = rect.x + rect.width / 2 - BAND_LABEL_W / 2;
      const row = rowEnds.findIndex((end) => end <= left);
      rect.row = row < 0 ? rowEnds.length : row;
      rowEnds[rect.row] = left + BAND_LABEL_W + 2;
    }
    return rects;
  });

  private local(event: MouseEvent): { x: number; y: number } {
    const svg = event.currentTarget as SVGSVGElement;
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM()!.inverse());
    return { x: point.x, y: point.y };
  }

  private nearestOnCurve(x: number, y: number): CurvePick & { distance: number } {
    const curve = this.placedCurve();
    let best = { index: 0, t: 0, distance: Infinity };
    for (let i = 0; i < curve.length - 1; i++) {
      const [a, b] = [curve[i], curve[i + 1]];
      const [dx, dy] = [b.px - a.px, b.py - a.py];
      const length = dx * dx + dy * dy;
      const t = length ? Math.min(1, Math.max(0, ((x - a.px) * dx + (y - a.py) * dy) / length)) : 0;
      const distance = Math.hypot(a.px + t * dx - x, a.py + t * dy - y);
      if (distance < best.distance) best = { index: i, t, distance };
    }
    return best;
  }

  protected press(event: PointerEvent): void {
    if (event.button !== 0) return;
    const { x, y } = this.local(event);
    const point = this.placedPoint();
    const onStar = !!point && Math.hypot(point.px - x, point.py - y) <= GRAB_RADIUS;
    (event.currentTarget as SVGSVGElement).setPointerCapture(event.pointerId);
    this.pressedAt = { x, y, frame: this.frame(), moved: false, pointer: [x, y], star: [point?.px ?? x, point?.py ?? y] };
    this.grabbing.set(onStar ? "star" : "pan");
  }

  protected move(event: PointerEvent): void {
    const pressed = this.pressedAt;
    const mode = this.grabbing();
    if (!pressed || !mode) return this.hover(event);
    const { x, y } = this.local(event);
    if (!pressed.moved && Math.hypot(x - pressed.x, y - pressed.y) < CLICK_SLOP) return;
    pressed.moved = true;
    if (mode === "star") {
      const scale = event.shiftKey ? FINE : 1;
      pressed.star = [pressed.star[0] + (x - pressed.pointer[0]) * scale, pressed.star[1] + (y - pressed.pointer[1]) * scale];
      pressed.pointer = [x, y];
      const { index, t } = this.nearestOnCurve(...pressed.star);
      this.pickedOnCurve.emit({ index, t });
      this.info.set(this.curve()[t < 0.5 ? index : index + 1].label ?? "");
      return;
    }
    const { x: [x0, x1], y: [y0, y1] } = pressed.frame;
    const dx = ((x - pressed.x) / INNER_W) * (x1 - x0) * (this.xReversed() ? 1 : -1);
    const dy = ((y - pressed.y) / INNER_H) * (y1 - y0);
    this.frame.set({ x: within([x0 + dx, x1 + dx]), y: within([y0 + dy, y1 + dy]) });
  }

  protected release(event: PointerEvent): void {
    const pressed = this.pressedAt;
    this.pressedAt = null;
    this.grabbing.set(null);
    if (!pressed || pressed.moved) return;
    const at = this.local(event);
    if (this.pendingClick) clearTimeout(this.pendingClick);
    this.pendingClick = setTimeout(() => {
      this.pendingClick = null;
      this.click(at);
    }, DOUBLE_CLICK_MS);
  }

  protected reset(): void {
    if (this.pendingClick) clearTimeout(this.pendingClick);
    this.pendingClick = null;
    this.frame.set(WHOLE);
  }

  protected wheel(event: WheelEvent): void {
    event.preventDefault();
    const { x, y } = this.local(event);
    const factor = event.deltaY > 0 ? ZOOM_STEP : 1 / ZOOM_STEP;
    const frame = this.frame();
    this.frame.set({ x: within(zoomed(frame.x, this.xShareAt(x), factor)), y: within(zoomed(frame.y, this.yShareAt(y), factor)) });
  }

  private click({ x, y }: { x: number; y: number }): void {
    const hit = this.placedReferences().findIndex((ref) => !ref.hollow && Math.hypot(ref.px - x, ref.py - y) <= 6);
    if (hit >= 0) {
      this.pickedReference.emit(hit);
      return;
    }
    if (this.curve().length > 1) {
      const { index, t } = this.nearestOnCurve(x, y);
      this.pickedOnCurve.emit({ index, t });
      return;
    }
    if (x < LEFT || x > LEFT + INNER_W || y < TOP || y > TOP + INNER_H) return;
    this.picked.emit({ x: valueAt(this.xShareAt(x), this.xSpan()), y: valueAt(this.yShareAt(y), this.ySpan()) });
  }

  protected hover(event: MouseEvent): void {
    const { x, y } = this.local(event);
    if (this.curve().length > 1) {
      const { index, t } = this.nearestOnCurve(x, y);
      this.info.set(this.curve()[t < 0.5 ? index : index + 1].label ?? "");
      return;
    }
    this.info.set(
      x < LEFT || x > LEFT + INNER_W || y < TOP || y > TOP + INNER_H
        ? ""
        : this.describe()(valueAt(this.xShareAt(x), this.xSpan()), valueAt(this.yShareAt(y), this.ySpan())),
    );
  }

  protected key(event: KeyboardEvent): void {
    const point = this.placedPoint();
    const curve = this.placedCurve();
    if (!point || curve.length < 2) return;
    const [first, last] = [curve[0], curve[curve.length - 1]];
    const rightward = Math.sign(last.px - first.px);
    const upward = Math.sign(first.py - last.py);
    const step = { ArrowRight: rightward, ArrowLeft: -rightward, ArrowUp: upward, ArrowDown: -upward }[event.key];
    if (step === undefined) return;
    event.preventDefault();
    const { index, t } = this.nearestOnCurve(point.px, point.py);
    const next = Math.min(curve.length - 1, Math.max(0, (t < 0.5 ? index : index + 1) + step));
    this.pickedOnCurve.emit({ index: next, t: 0 });
    this.info.set(this.curve()[next].label ?? "");
  }
}
