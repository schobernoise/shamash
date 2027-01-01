import Feature from "ol/Feature";
import type { Extent } from "ol/extent";
import { LineString } from "ol/geom";
import ImageCanvasSource from "ol/source/ImageCanvas";

const MAX_SOURCE_WIDTH = 4096;
const SMOOTH_SOURCE_WIDTH = 2000;
const DEG = Math.PI / 180;

export function globeRaster(url: string, radius: number, centre: () => [number, number], projection: string, failed: () => void): ImageCanvasSource {
  let pixels: ImageData | null = null;
  const source = new ImageCanvasSource({
    projection,
    ratio: 1,
    canvasFunction: (extent, _resolution, _pixelRatio, size) => drawGlobe(pixels, extent, size, radius, centre()),
  });
  const settle = () => {
    source.loading = false;
    source.changed();
  };
  source.loading = true;
  const image = new Image();
  image.onload = () => {
    pixels = resized(image);
    settle();
  };
  image.onerror = () => {
    failed();
    settle();
  };
  image.src = url;
  return source;
}

function resized(image: HTMLImageElement): ImageData {
  const scale = Math.min(Math.max(1, SMOOTH_SOURCE_WIDTH / image.naturalWidth), MAX_SOURCE_WIDTH / image.naturalWidth);
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [Math.round(image.naturalWidth * scale), Math.round(image.naturalHeight * scale)];
  const context = canvas.getContext("2d", { willReadFrequently: true })!;
  if (scale > 1) context.drawImage(wrapped(image), -scale, 0, canvas.width + 2 * scale, canvas.height);
  else context.drawImage(image, 0, 0, canvas.width, canvas.height);
  return context.getImageData(0, 0, canvas.width, canvas.height);
}

function wrapped(image: HTMLImageElement): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [image.naturalWidth + 2, image.naturalHeight];
  const context = canvas.getContext("2d")!;
  for (const x of [1 - image.naturalWidth, 1, 1 + image.naturalWidth]) context.drawImage(image, x, 0);
  return canvas;
}

function drawGlobe(pixels: ImageData | null, extent: Extent, size: number[], radius: number, [lon0, lat0]: [number, number]): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [Math.round(size[0]), Math.round(size[1])];
  if (!pixels) return canvas;
  const context = canvas.getContext("2d")!;
  const out = context.createImageData(canvas.width, canvas.height);
  const [sinLat0, cosLat0] = [Math.sin(lat0 * DEG), Math.cos(lat0 * DEG)];
  const [stepX, stepY] = [(extent[2] - extent[0]) / canvas.width, (extent[3] - extent[1]) / canvas.height];
  for (let row = 0; row < canvas.height; row++) {
    const y = extent[3] - (row + 0.5) * stepY;
    for (let column = 0; column < canvas.width; column++) {
      const x = extent[0] + (column + 0.5) * stepX;
      const rho = Math.hypot(x, y);
      if (rho >= radius) continue;
      const c = Math.asin(rho / radius);
      const [sinC, cosC] = [Math.sin(c), Math.cos(c)];
      const lat = rho === 0 ? lat0 * DEG : Math.asin(cosC * sinLat0 + (y * sinC * cosLat0) / rho);
      const lon = lon0 * DEG + Math.atan2(x * sinC, rho * cosC * cosLat0 - y * sinC * sinLat0);
      const u = Math.floor(((((lon / DEG + 180) / 360) % 1) + 1) % 1 * pixels.width);
      const v = Math.min(pixels.height - 1, Math.floor(((90 - lat / DEG) / 180) * pixels.height));
      const from = (v * pixels.width + u) * 4;
      const to = (row * canvas.width + column) * 4;
      out.data[to] = pixels.data[from];
      out.data[to + 1] = pixels.data[from + 1];
      out.data[to + 2] = pixels.data[from + 2];
      out.data[to + 3] = pixels.data[from + 3];
    }
  }
  context.putImageData(out, 0, 0);
  return canvas;
}

export function globeGraticule(radius: number, [lon0, lat0]: [number, number], step: number): Feature[] {
  const [sinLat0, cosLat0] = [Math.sin(lat0 * DEG), Math.cos(lat0 * DEG)];
  const project = (lon: number, lat: number): [number, number] | null => {
    const dLon = (lon - lon0) * DEG;
    const [sinLat, cosLat] = [Math.sin(lat * DEG), Math.cos(lat * DEG)];
    if (sinLat0 * sinLat + cosLat0 * cosLat * Math.cos(dLon) < 0) return null;
    return [radius * cosLat * Math.sin(dLon), radius * (cosLat0 * sinLat - sinLat0 * cosLat * Math.cos(dLon))];
  };
  const visibleRuns = (points: [number, number][]): Feature[] => {
    const runs: [number, number][][] = [[]];
    for (const [lon, lat] of points) {
      const xy = project(lon, lat);
      if (xy) runs[runs.length - 1].push(xy);
      else if (runs[runs.length - 1].length) runs.push([]);
    }
    return runs.filter((run) => run.length > 1).map((run) => new Feature(new LineString(run)));
  };
  const range = (from: number, to: number, by: number) => Array.from({ length: Math.round((to - from) / by) + 1 }, (_, i) => from + i * by);
  const meridians = range(-180, 180 - step, step).flatMap((lon) => visibleRuns(range(-90, 90, 1).map((lat) => [lon, lat])));
  const parallels = range(-90 + step, 90 - step, step).flatMap((lat) => visibleRuns(range(-180, 180, 1).map((lon) => [lon, lat])));
  const horizon = new Feature(new LineString(range(0, 360, 2).map((a) => [radius * Math.cos(a * DEG), radius * Math.sin(a * DEG)])));
  return [...meridians, ...parallels, horizon];
}
