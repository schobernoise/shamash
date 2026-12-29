import { Component, ElementRef, afterRenderEffect, input, output, viewChild } from "@angular/core";
import { clamp } from "../sigma/drawing";
import { Pin } from "../sigma/handles";
import { FigureDrag, type Drag } from "../sigma/figures/frame";

export interface Light {
  azimuth: number;
  shading: number;
}

const C = { x: 80, y: 88, r: 56 };
const TICK = 5;
const STILL = 1;
const PIXELS = 224;
const GROUND = [94, 114, 58];
const SUN = Math.SQRT1_2;
const STEEPEST = 0.75;
const RAD = Math.PI / 180;

const hillHeight = (x: number, y: number) =>
  0.42 * Math.exp(-((x + 0.25) ** 2 + (y - 0.25) ** 2) / 0.09) +
  0.34 * Math.exp(-(((x - 0.3) * 0.8 + (y + 0.3) * 0.6) ** 2 / 0.05 + ((y + 0.3) * 0.8 - (x - 0.3) * 0.6) ** 2 / 0.12));

function hillSlopes(): Float32Array {
  const slopes = new Float32Array(2 * PIXELS * PIXELS);
  const step = 1e-3;
  let steepest = 0;
  for (let i = 0; i < PIXELS * PIXELS; i++) {
    const [x, y] = [(((i % PIXELS) + 0.5) / PIXELS) * 2 - 1, 1 - ((Math.floor(i / PIXELS) + 0.5) / PIXELS) * 2];
    slopes[2 * i] = (hillHeight(x + step, y) - hillHeight(x - step, y)) / (2 * step);
    slopes[2 * i + 1] = (hillHeight(x, y + step) - hillHeight(x, y - step)) / (2 * step);
    steepest = Math.max(steepest, Math.hypot(slopes[2 * i], slopes[2 * i + 1]));
  }
  return slopes.map((slope) => (slope * STEEPEST) / steepest);
}

const SLOPES = hillSlopes();

@Component({
  selector: "sh-light-disc",
  imports: [FigureDrag, Pin],
  template: `
    <canvas #hill [attr.width]="PIXELS" [attr.height]="PIXELS" aria-hidden="true"></canvas>
    <svg viewBox="0 0 160 160" width="160" height="160" role="img" aria-label="The light over a sample hill" shFigure #fig="figure" (dragged)="drag($event)" (lostpointercapture)="moved && released.emit()">
      <circle class="ln" [attr.cx]="C.x" [attr.cy]="C.y" [attr.r]="C.r" />
      @for (tick of ticks; track $index) { <path class="ln" [attr.d]="tick" /> }
      <text [attr.x]="C.x" y="9" text-anchor="middle">N</text>
      <g shPin [x]="at()[0]" [y]="at()[1]" [normal]="azimuth() - 90" (pointerdown)="moved = false; fig.grab($event, 'light', at())" />
    </svg>
  `,
  styles: `
    :host { display: grid; justify-items: center; }
    svg, canvas { grid-area: 1 / 1; }
    canvas { width: 112px; height: 112px; margin-top: 32px; border-radius: 50%; }
    svg { touch-action: pan-y; overflow: visible; }
    .ln { fill: none; stroke: var(--ink); stroke-width: 1; }
    text { font-size: 9px; fill: var(--ink-dim); }
  `,
})
export class LightDisc {
  readonly azimuth = input.required<number>();
  readonly shading = input.required<number>();
  readonly turned = output<Light>();
  readonly released = output<void>();
  protected readonly C = C;
  protected readonly PIXELS = PIXELS;
  protected readonly ticks = Array.from({ length: 8 }, (_, i) => `M${this.towards(i * 45, C.r).join(" ")}L${this.towards(i * 45, C.r + TICK).join(" ")}`);
  protected moved = false;
  private readonly hill = viewChild.required<ElementRef<HTMLCanvasElement>>("hill");

  constructor() {
    afterRenderEffect(() => this.paint(this.hill().nativeElement, this.azimuth(), this.shading()));
  }

  protected at(): [number, number] {
    return this.towards(this.azimuth(), C.r * clamp(this.shading(), 0, 1));
  }

  private towards(azimuth: number, distance: number): [number, number] {
    return [C.x + distance * Math.sin(azimuth * RAD), C.y - distance * Math.cos(azimuth * RAD)];
  }

  protected drag({ at: [x, y] }: Drag): void {
    const [x0, y0] = this.at();
    if (!this.moved && x === x0 && y === y0) return;
    this.moved = true;
    const [east, north] = [x - C.x, C.y - y];
    const distance = Math.hypot(east, north);
    const bearing = (Math.round(Math.atan2(east, north) / RAD) + 360) % 360;
    this.turned.emit(distance < STILL ? { azimuth: this.azimuth(), shading: 0 } : { azimuth: bearing, shading: Number(clamp(distance / C.r, 0, 1).toFixed(2)) });
  }

  private paint(canvas: HTMLCanvasElement, azimuth: number, shading: number): void {
    const context = canvas.getContext("2d")!;
    const image = context.createImageData(PIXELS, PIXELS);
    const [east, north] = [Math.sin(azimuth * RAD) * SUN, Math.cos(azimuth * RAD) * SUN];
    for (let i = 0; i < PIXELS * PIXELS; i++) {
      const [dx, dy] = [SLOPES[2 * i], SLOPES[2 * i + 1]];
      const lit = clamp((SUN - dx * east - dy * north) / Math.hypot(dx, dy, 1), 0, 1) / SUN;
      GROUND.forEach((colour, channel) => (image.data[4 * i + channel] = colour * (1 + shading * (lit - 1))));
      image.data[4 * i + 3] = 255;
    }
    context.putImageData(image, 0, 0);
  }
}
