import type { Extent } from "ol/extent";
import ImageCanvasSource from "ol/source/ImageCanvas";

const RIM_DARKENING = 0.35;
const POLE_DARKENING = 0.25;

export function oceanSource(projection: string, disc: number | null, colour: string): ImageCanvasSource {
  return new ImageCanvasSource({
    projection,
    ratio: 1,
    canvasFunction: (extent, _resolution, _pixelRatio, size) => drawOcean(extent, size, disc, colour),
  });
}

function drawOcean(extent: Extent, size: number[], disc: number | null, colour: string): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [Math.round(size[0]), Math.round(size[1])];
  const context = canvas.getContext("2d")!;
  const scale = canvas.width / (extent[2] - extent[0]);
  const pixel = (x: number, y: number): [number, number] => [(x - extent[0]) * scale, (extent[3] - y) * scale];
  const dark = darker(colour, disc === null ? POLE_DARKENING : RIM_DARKENING);
  if (disc === null) {
    const [left, top] = pixel(-180, 90);
    const [right, bottom] = pixel(180, -90);
    const shade = context.createLinearGradient(0, top, 0, bottom);
    shade.addColorStop(0, dark);
    shade.addColorStop(0.5, colour);
    shade.addColorStop(1, dark);
    context.fillStyle = shade;
    context.fillRect(left, top, right - left, bottom - top);
    return canvas;
  }
  const [cx, cy] = pixel(0, 0);
  const r = disc * scale;
  const shade = context.createRadialGradient(cx - r / 3, cy - r / 3, 0, cx, cy, r);
  shade.addColorStop(0, colour);
  shade.addColorStop(1, dark);
  context.fillStyle = shade;
  context.beginPath();
  context.arc(cx, cy, r, 0, 2 * Math.PI);
  context.fill();
  return canvas;
}

function darker(hex: string, by: number): string {
  const channels = [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * (1 - by)));
  return `rgb(${channels.join(",")})`;
}
