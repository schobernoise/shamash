import { formatNumber } from "@src/lib/format";
import { frameUrl, readFrames, request } from "./api";

const WIDTH = 1920;
const HEIGHT = 960;
const FRAME_MS = 250;
const GOLDEN_ANGLE = 137.508;

type Ring = number[][];
interface Geometry {
  type: string;
  coordinates: unknown;
}
interface Collection {
  features: { geometry: Geometry | null; properties: Record<string, unknown> | null }[];
}

export interface VideoFrame {
  snapshot: string;
  time: number;
  years: number;
}

export async function videoFrames(project: string, body: string): Promise<VideoFrame[]> {
  const frames = await readFrames(project, body);
  const end = frames.start + (frames.snapshots.at(-1)?.duration ?? 0) * 1e6;
  const all = frames.snapshots.flatMap((p) => p.times.map((time) => ({ snapshot: p.snapshot, time, years: Math.round(end - (time + p.offset) * 1e6) })));
  const seen = new Set<number>();
  return all.sort((a, b) => a.years - b.years).filter((frame) => !seen.has(frame.years) && !!seen.add(frame.years));
}

function css(name: string, fallback: string): string {
  return getComputedStyle(document.body).getPropertyValue(name).trim() || fallback;
}

function polygons(geometry: Geometry | null): Ring[][] {
  if (!geometry) return [];
  if (geometry.type === "Polygon") return [geometry.coordinates as Ring[]];
  if (geometry.type === "MultiPolygon") return geometry.coordinates as Ring[][];
  return [];
}

function unwrapped(ring: Ring): Ring {
  const out: Ring = [];
  let shift = 0;
  ring.forEach(([lon, lat], i) => {
    if (i) {
      const previous = ring[i - 1][0];
      if (lon - previous > 180) shift -= 360;
      else if (previous - lon > 180) shift += 360;
    }
    out.push([lon + shift, lat]);
  });
  const span = out.length ? out[out.length - 1][0] - out[0][0] : 0;
  if (Math.abs(span) < 180) return out;
  const pole = out.reduce((sum, [, lat]) => sum + lat, 0) > 0 ? 90 : -90;
  return [...out, [out[out.length - 1][0], pole], [out[0][0], pole]];
}

function fillCollection(context: CanvasRenderingContext2D, collection: Collection, fill: (properties: Record<string, unknown>) => string | null, stroke: string | null): void {
  for (const feature of collection.features) {
    for (const polygon of polygons(feature.geometry)) {
      for (const offset of [-360, 0, 360]) {
        const trace = (closed: boolean) => {
          context.beginPath();
          for (const ring of polygon) {
            const points = unwrapped(ring);
            (closed ? points : points.slice(0, ring.length)).forEach(([lon, lat], i) => {
              const [x, y] = [((lon + offset + 180) / 360) * WIDTH, ((90 - lat) / 180) * HEIGHT];
              if (i) context.lineTo(x, y);
              else context.moveTo(x, y);
            });
            if (closed || points.length === ring.length) context.closePath();
          }
        };
        const colour = fill(feature.properties ?? {});
        if (colour) {
          trace(true);
          context.fillStyle = colour;
          context.fill("evenodd");
        }
        if (stroke) {
          trace(false);
          context.strokeStyle = stroke;
          context.lineWidth = 1.5;
          context.stroke();
        }
      }
    }
  }
}

function paint(context: CanvasRenderingContext2D, plates: Collection, continents: Collection, label: string): void {
  context.fillStyle = css("--m-hydrosphere", "#4a78a8");
  context.fillRect(0, 0, WIDTH, HEIGHT);
  fillCollection(context, continents, () => css("--m-foundation", "#c9b68a"), null);
  fillCollection(
    context,
    plates,
    (properties) => (typeof properties["PLATEID1"] === "number" ? `hsla(${((properties["PLATEID1"] as number) * GOLDEN_ANGLE) % 360}, 55%, 55%, 0.22)` : null),
    css("--m-tectonics", "#c0392b"),
  );
  context.font = "500 28px 'IBM Plex Mono', monospace";
  context.fillStyle = "rgba(0, 0, 0, 0.55)";
  context.fillRect(16, HEIGHT - 60, context.measureText(label).width + 28, 44);
  context.fillStyle = "#ffffff";
  context.fillText(label, 30, HEIGHT - 28);
}

export function videoLabel(body: string, years: number): string {
  return `${body} · ${formatNumber(years / 1e9, 5)} Ga`;
}

export async function recordWebm(project: string, body: string, frames: VideoFrame[], merged: boolean, progress: (done: number, total: number) => void): Promise<Blob> {
  if (!frames.length) throw new Error(`${body} has no reconstruction to record`);
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [WIDTH, HEIGHT];
  const context = canvas.getContext("2d")!;
  const stream = canvas.captureStream(0);
  const track = stream.getVideoTracks()[0] as CanvasCaptureMediaStreamTrack;
  const type = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"].find((t) => MediaRecorder.isTypeSupported(t));
  if (!type) throw new Error("this browser cannot record WebM");
  const recorder = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: 8_000_000 });
  const chunks: Blob[] = [];
  recorder.ondataavailable = (event) => event.data.size && chunks.push(event.data);
  const stopped = new Promise<void>((resolve) => (recorder.onstop = () => resolve()));
  const load = (frame: VideoFrame, layer: "plates" | "continents") => request<Collection>(frameUrl(project, body, frame.snapshot, frame.time, layer, 0, merged && layer === "continents")).then(
      ({ body }) => body,
      (): Collection => ({ features: [] }),
    );
  const loaded = frames.map((frame) => Promise.all([load(frame, "plates"), load(frame, "continents")]));
  paint(context, { features: [] }, { features: [] }, videoLabel(body, frames[0].years));
  recorder.start();
  try {
    for (const [i, frame] of frames.entries()) {
      const [plates, continents] = await loaded[i];
      paint(context, plates, continents, videoLabel(body, frame.years));
      track.requestFrame();
      progress(i + 1, frames.length);
      await new Promise((resolve) => setTimeout(resolve, FRAME_MS));
    }
  } finally {
    recorder.stop();
    await stopped;
  }
  return new Blob(chunks, { type: "video/webm" });
}

export async function mp4Offered(): Promise<boolean> {
  return (await request<{ mp4: boolean }>("/v1/video")).body.mp4;
}

export async function toMp4(webm: Blob): Promise<Blob> {
  const response = await fetch("/v1/video:mp4", { method: "POST", headers: { "Content-Type": "video/webm" }, body: webm });
  if (!response.ok) throw new Error(((await response.json()) as { error: { message: string } }).error.message);
  return response.blob();
}
