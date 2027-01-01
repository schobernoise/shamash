import { formatNumber } from "@src/lib/format";
import { describeProject, frameUrl, readFrames, readRender, readRendered, request, startRender } from "./api";
import { MapEditor, WHOLE_GLOBE, type MapArea } from "./editor";

const FRAME_MS = 250;
const RENDER_POLL_MS = 1000;

export interface VideoFrame {
  phase: string;
  time: number;
  years: number;
  age: number;
}

export interface VideoOptions {
  area: MapArea | null;
  longEdge: number;
  plates: boolean;
  continents: boolean;
  topography: boolean;
  climate: boolean;
  merged: boolean;
}

export async function videoFrames(project: string, body: string): Promise<VideoFrame[]> {
  const frames = await readFrames(project, body);
  const end = frames.start + (frames.phases.at(-1)?.duration ?? 0) * 1e6;
  const all = frames.phases.flatMap((p) =>
    p.times.map((time) => {
      const years = Math.round(end - (time + p.offset) * 1e6);
      return { phase: p.phase, time, years, age: Math.round((end - years) / 1e6) };
    }),
  );
  const seen = new Set<number>();
  return all.sort((a, b) => a.years - b.years).filter((frame) => !seen.has(frame.years) && !!seen.add(frame.years));
}

export function videoLabel(body: string, years: number): string {
  return `${body} · ${formatNumber(years / 1e9, 5)} Ga`;
}

export async function renderForVideo(body: string, frames: VideoFrame[], options: VideoOptions, progress: (stage: string) => void): Promise<void> {
  const ages = frames.map((f) => f.age).filter((age) => age > 0);
  if (!ages.length || !(options.topography || options.climate)) return;
  const step = options.climate ? "climate" : "terrain";
  const [first, last] = [Math.max(...ages), Math.min(...ages)];
  await startRender(body, step, first, last, ages.length);
  for (;;) {
    await new Promise((resolve) => setTimeout(resolve, RENDER_POLL_MS));
    const render = await readRender();
    if (!render || render.state === "done") return;
    if (render.state !== "running") throw new Error(`the ${step} render ${render.state}${render.error ? `: ${render.error}` : ""}`);
    progress(render.total ? `rendering ${step} ${render.done}/${render.total}` : `rendering ${step}…`);
  }
}

export async function recordVideo(project: string, body: string, frames: VideoFrame[], options: VideoOptions, progress: (stage: string) => void): Promise<Blob> {
  if (!frames.length) throw new Error(`${body} has no reconstruction to record`);
  const [terrainAt, climateAt] = await Promise.all([readRendered(body, "terrain"), readRendered(body, "climate")]).then((lists) => lists.map((list) => new Set([0, ...list])));
  const aspect = options.area?.aspect ?? 2;
  const even = (value: number) => 2 * Math.round(value / 2);
  const [width, height] = aspect >= 1 ? [even(options.longEdge), even(options.longEdge / aspect)] : [even(options.longEdge * aspect), even(options.longEdge)];
  const ratio = devicePixelRatio;
  const host = document.createElement("div");
  Object.assign(host.style, { position: "fixed", left: "-100000px", top: "0", width: `${width / ratio}px`, height: `${height / ratio}px` });
  document.body.append(host);
  let failure: Error | null = null;
  const editor = new MapEditor(host, { failed: (error) => (failure ??= error), cursor: () => undefined, recentred: () => undefined, picked: () => undefined });
  const shots: Blob[] = [];
  try {
    for (const [i, frame] of frames.entries()) {
      const info = await describeProject(project, null, frame.age || null);
      const found = info.bodies.find((b) => b.id === body);
      if (!found) throw new Error(`${body} is not mapped`);
      if (i === 0) {
        editor.show(info, found, options.area?.view ?? "equirectangular", options.area?.centre);
        editor.setOcean(Boolean(found.ocean) && found.view.ocean !== false);
        editor.frameTo(options.area?.extent ?? WHOLE_GLOBE);
      } else editor.refresh(info, found);
      const url = (layer: "plates" | "continents") => frameUrl(project, body, frame.phase, frame.time, layer, 0, options.merged && layer === "continents");
      editor.setFrame({ plates: options.plates ? url("plates") : null, continents: options.continents ? url("continents") : null, merged: options.merged });
      editor.setBasemap(options.topography && terrainAt.has(frame.age) ? "dem" : null, 1);
      editor.setOverlay(options.climate && climateAt.has(frame.age) ? "koppen" : null);
      await editor.settled();
      if (failure) throw failure;
      const picture = editor.composite(ratio);
      if (!picture) throw new Error("the map has no size");
      label(picture, videoLabel(body, frame.years));
      shots.push(await new Promise<Blob>((resolve, reject) => picture.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("a frame could not be encoded"))), "image/webp", 0.95)));
      progress(`drawing ${i + 1}/${frames.length}`);
    }
  } finally {
    editor.dispose();
    host.remove();
  }
  return encode(shots, width, height, progress);
}

function label(canvas: HTMLCanvasElement, text: string): void {
  const context = canvas.getContext("2d")!;
  const size = Math.max(14, Math.round(canvas.height / 34));
  context.font = `500 ${size}px 'IBM Plex Mono', monospace`;
  context.fillStyle = "rgba(0, 0, 0, 0.55)";
  context.fillRect(size * 0.6, canvas.height - size * 2.2, context.measureText(text).width + size, size * 1.6);
  context.fillStyle = "#ffffff";
  context.fillText(text, size * 1.1, canvas.height - size);
}

async function encode(shots: Blob[], width: number, height: number, progress: (stage: string) => void): Promise<Blob> {
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [width, height];
  const context = canvas.getContext("2d")!;
  const stream = canvas.captureStream(0);
  const track = stream.getVideoTracks()[0] as CanvasCaptureMediaStreamTrack;
  const type = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"].find((t) => MediaRecorder.isTypeSupported(t));
  if (!type) throw new Error("this browser cannot record WebM");
  const recorder = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: 8_000_000 });
  const chunks: Blob[] = [];
  recorder.ondataavailable = (event) => event.data.size && chunks.push(event.data);
  const stopped = new Promise<void>((resolve) => (recorder.onstop = () => resolve()));
  let next = createImageBitmap(shots[0]);
  context.drawImage(await next, 0, 0);
  recorder.start();
  try {
    for (let i = 0; i < shots.length; i++) {
      const bitmap = await next;
      if (i + 1 < shots.length) next = createImageBitmap(shots[i + 1]);
      context.drawImage(bitmap, 0, 0);
      bitmap.close();
      track.requestFrame();
      progress(`recording ${i + 1}/${shots.length}`);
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
