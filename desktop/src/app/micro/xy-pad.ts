import { Component, computed, input, output, signal } from "@angular/core";
import type { SpanSpec } from "@src/api/generated/entities";
import { formatNumber } from "@src/lib/format";
import { shareOf } from "./gauge";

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
    <svg [attr.viewBox]="'0 0 ' + W + ' ' + (H + (bracket() ? BRACKET_SPACE : 0))" tabindex="0" (click)="click($event)" (mousemove)="hover($event)"
         (mouseleave)="info.set('')" (keydown)="key($event)">
      <defs>
        <clipPath id="pad-area"><rect [attr.x]="LEFT" [attr.y]="TOP" [attr.width]="INNER_W" [attr.height]="INNER_H" /></clipPath>
      </defs>
      <g clip-path="url(#pad-area)">
        @for (band of bandRects(); track band.label + band.x) {
          <rect class="band" [attr.x]="band.x" [attr.y]="TOP" [attr.width]="band.width" [attr.height]="INNER_H"
                [attr.fill]="band.color" />
          <text class="band-label" [attr.x]="band.x + band.width / 2" [attr.y]="TOP + 12">{{ band.label }}</text>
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
          <line class="leader" [attr.x1]="ref.px" [attr.y1]="ref.py" [attr.x2]="ref.px + 10 * ref.side" [attr.y2]="ref.py - 10" />
          <text class="reference-label" [class.flipped]="ref.side < 0" [attr.x]="ref.px + 12 * ref.side" [attr.y]="ref.py - 12">{{ ref.name }}</text>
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

  private px(x: number): number {
    const share = shareOf(x, this.xSpan());
    return LEFT + (this.xReversed() ? 1 - share : share) * INNER_W;
  }

  private py(y: number): number {
    return TOP + (1 - shareOf(y, this.ySpan())) * INNER_H;
  }

  private placed = <T extends PadPoint>(p: T) => ({ ...p, px: this.px(p.x), py: this.py(p.y) });

  protected readonly xTicks = computed(() =>
    ticks(this.xSpan()).map((v) => ({ at: this.px(v), label: tickLabel(v, this.xSpan()) })),
  );
  protected readonly yTicks = computed(() =>
    ticks(this.ySpan()).map((v) => ({ at: this.py(v), label: tickLabel(v, this.ySpan()) })),
  );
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
    return { x0: left.px, y0: left.py, x1: right.px, y1: right.py };
  });
  protected readonly placedReferences = computed(() =>
    this.references()
      .map(this.placed)
      .map((ref) => ({ ...ref, side: ref.px > LEFT + INNER_W - 110 ? -1 : 1 })),
  );
  protected readonly placedPoint = computed(() => {
    const point = this.point();
    return point ? this.placed(point) : null;
  });
  protected readonly bandRects = computed(() =>
    this.bands().map((band) => {
      const [a, b] = [this.px(band.from), this.px(band.to)];
      return { x: Math.min(a, b), width: Math.abs(b - a), color: band.color, label: band.label };
    }),
  );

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

  protected click(event: MouseEvent): void {
    const { x, y } = this.local(event);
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
    const xs = (x - LEFT) / INNER_W;
    const ys = 1 - (y - TOP) / INNER_H;
    if (xs < 0 || xs > 1 || ys < 0 || ys > 1) return;
    this.picked.emit({ x: valueAt(this.xReversed() ? 1 - xs : xs, this.xSpan()), y: valueAt(ys, this.ySpan()) });
  }

  protected hover(event: MouseEvent): void {
    const { x, y } = this.local(event);
    if (this.curve().length > 1) {
      const { index, t } = this.nearestOnCurve(x, y);
      this.info.set(this.curve()[t < 0.5 ? index : index + 1].label ?? "");
      return;
    }
    const xs = (x - LEFT) / INNER_W;
    const ys = 1 - (y - TOP) / INNER_H;
    this.info.set(
      xs < 0 || xs > 1 || ys < 0 || ys > 1
        ? ""
        : this.describe()(valueAt(this.xReversed() ? 1 - xs : xs, this.xSpan()), valueAt(ys, this.ySpan())),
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
