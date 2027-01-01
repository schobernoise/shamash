import type { Source } from "@src/api/generated/entities";
import { ApiError } from "@src/api/client";
import type { ErrorBody } from "@src/api/types";

export interface LayerInfo {
  name: string;
  kind: "raster" | "vector";
  editable: boolean;
  geometry: "MULTIPOLYGON" | "POINT" | null;
  columns: { name: string; type: "TEXT" | "INTEGER" | "REAL" }[];
  file: string;
  etag: string | null;
  step: string | null;
  preview: boolean;
}

export interface BodyInfo {
  id: string;
  name: string;
  radius_m: number;
  grid: { major: number; minor: number };
  painter: "inkscape" | "photoshop";
  ocean: boolean;
  boiled: { surface_c: number; boiling_c: number; pressure_bar: number; critical: boolean; critical_c: number } | null;
  view: View;
  drawn_land: boolean;
  layers: LayerInfo[];
}

export interface ProjectInfo {
  name: string;
  planet: string;
  bodies: BodyInfo[];
  snapshot?: string | null;
  at?: number | null;
}

export interface GeoFeature {
  type: "Feature";
  id?: number;
  geometry: { type: string; coordinates: unknown };
  properties: Record<string, unknown>;
}

const BASE = "/v1/projects";

export async function request<T>(url: string, init?: RequestInit): Promise<{ body: T; etag: string | null }> {
  const response = await fetch(url, init);
  const text = await response.text();
  if (!response.ok) {
    const parsed = JSON.parse(text) as ErrorBody;
    throw new ApiError(parsed.error);
  }
  return { body: JSON.parse(text) as T, etag: response.headers.get("etag") };
}

export function bodyUrl(project: string, body: string): string {
  return `${BASE}/${encodeURIComponent(project)}/bodies/${encodeURIComponent(body)}`;
}

export function layerUrl(project: ProjectInfo, body: BodyInfo, kind: "raster" | "vector", name: string): string {
  const layer = body.layers.find((l) => l.name === name);
  const version = `file=${encodeURIComponent(layer?.file ?? "")}&v=${encodeURIComponent(layer?.etag ?? "")}`;
  const snapshot = project.snapshot ? `&snapshot=${encodeURIComponent(project.snapshot)}` : "";
  const at = project.at ? `&at=${project.at}` : "";
  return `${bodyUrl(project.name, body.id)}/${kind}/${encodeURIComponent(name)}?${version}${snapshot}${at}`;
}

export async function listProjects(): Promise<{ name: string; bodies: string[] }[]> {
  return (await request<{ projects: { name: string; bodies: string[] }[] }>(BASE)).body.projects;
}

export async function describeProject(project: string, snapshot: string | null = null, at: number | null = null): Promise<ProjectInfo> {
  const query = new URLSearchParams();
  if (snapshot) query.set("snapshot", snapshot);
  if (at) query.set("at", String(at));
  const given = query.size ? `?${query}` : "";
  return { ...(await request<ProjectInfo>(`${BASE}/${encodeURIComponent(project)}${given}`)).body, snapshot, at };
}

export interface SnapshotBuilds {
  snapshot: string;
  years: number;
  steps: string[];
  folder: string;
  phase: string | null;
  present: boolean;
}

export interface Snapshots {
  latest: string;
  snapshots: SnapshotBuilds[];
}

export async function readSnapshots(project: string, body: string): Promise<Snapshots> {
  return (await request<Snapshots>(`${bodyUrl(project, body)}/snapshots`)).body;
}

export interface KoppenClass {
  code: number;
  name: string;
  description?: string;
  rgb: [number, number, number];
  present: boolean;
}

export async function readKoppen(project: string, body: string, snapshot: string | null, at: number | null = null): Promise<KoppenClass[]> {
  const query = snapshot ? `?snapshot=${encodeURIComponent(snapshot)}` : at ? `?at=${at}` : "";
  return (await request<KoppenClass[]>(`${bodyUrl(project, body)}/koppen${query}`)).body;
}

export interface PointClimate {
  temperature_c: number[];
  precipitation_mm: number[];
  solar_longitude: number[];
  koppen: { name: string; description: string } | null;
}

export interface PointValues {
  lon: number;
  lat: number;
  height_m: number | null;
  climate: PointClimate | null;
  plate: { id: number; name: string | null } | null;
  crust: { thickness_km: number | null; age_myr: number | null } | null;
  river: { order: number; discharge: number; km: number } | null;
  city: { name: string | null; population: number; rank: number; km: number } | null;
}

export async function readPoint(project: string, body: string, [lon, lat]: [number, number], snapshot: string | null, at: number | null): Promise<PointValues> {
  const query = new URLSearchParams({ lon: String(lon), lat: String(lat) });
  if (snapshot) query.set("snapshot", snapshot);
  if (at) query.set("at", String(at));
  return (await request<PointValues>(`${bodyUrl(project, body)}/point?${query}`)).body;
}

export type Settings = Record<string, Record<string, number>>;

export interface Well {
  lon: number;
  lat: number;
  kind: "up" | "down";
}

export interface PhaseFrames {
  phase: string;
  duration: number | null;
  offset: number;
  times: number[];
}

export interface Frames {
  phase: string;
  times: number[];
  preview: boolean;
  phases: PhaseFrames[];
  start: number;
}

export interface StepState {
  step: string;
  state: "built" | "stale" | "ready" | "blocked" | "off";
  reason: string | null;
  imported: string | null;
  results: Record<string, number | boolean> | null;
}

export async function readStates(project: string, body: string, snapshot: string | null = null): Promise<StepState[]> {
  const query = snapshot ? `?snapshot=${encodeURIComponent(snapshot)}` : "";
  return (await request<{ states: StepState[] }>(`${bodyUrl(project, body)}/states${query}`)).body.states;
}

export interface Preview {
  body: string;
  step: string;
  at: number | null;
  state: "running" | "done" | "failed" | "replaced";
  error: string | null;
  started: number;
}

export async function startPreview(body: string, step: string, at: number | null = null): Promise<Preview> {
  const query = at ? `?at=${at}` : "";
  return (await request<Preview>(`/v1/project/previews/${encodeURIComponent(body)}/${encodeURIComponent(step)}${query}`, { method: "POST" })).body;
}

export async function readPreviews(): Promise<Preview[]> {
  return (await request<{ previews: Preview[] }>("/v1/project/previews")).body.previews;
}

export async function readWells(project: string, body: string): Promise<Well[]> {
  return (await request<{ wells: Well[] }>(`${bodyUrl(project, body)}/wells`)).body.wells;
}

export interface RenderMarkers {
  start: number | null;
  end: number | null;
  frames: number | null;
}

export interface View {
  ocean: boolean;
  merged: boolean;
  live: boolean;
  render: RenderMarkers;
}

export interface Render extends Preview {
  start: number;
  end: number;
  frames: number;
  done: number;
  total: number | null;
}

export async function startRender(body: string, step: string, start: number, end: number, frames: number): Promise<Render> {
  const query = `?start=${start}&end=${end}&frames=${frames}`;
  return (await request<Render>(`/v1/project/renders/${encodeURIComponent(body)}/${encodeURIComponent(step)}${query}`, { method: "POST" })).body;
}

export async function readRender(): Promise<Render | null> {
  return (await request<{ render: Render | null }>("/v1/project/render")).body.render;
}

export async function stopRender(): Promise<void> {
  await request<{ render: Render | null }>("/v1/project/render", { method: "DELETE" });
}

export async function readRendered(body: string, step: string): Promise<number[]> {
  return (await request<{ rendered: number[] }>(`/v1/project/renders/${encodeURIComponent(body)}/${encodeURIComponent(step)}`)).body.rendered;
}

export async function writeView(project: string, body: string, view: Partial<View>): Promise<void> {
  const init = { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(view) };
  await request<Partial<View>>(`${bodyUrl(project, body)}/view`, init);
}

export async function writePainter(project: string, body: string, painter: string): Promise<void> {
  const init = { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ painter }) };
  await request<{ painter: string }>(`${bodyUrl(project, body)}/painter`, init);
}

export async function writeWells(project: string, body: string, wells: Well[]): Promise<Well[]> {
  const init = { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ wells }) };
  return (await request<{ wells: Well[] }>(`${bodyUrl(project, body)}/wells`, init)).body.wells;
}

export async function readFrames(project: string, body: string): Promise<Frames> {
  return (await request<Frames>(`${bodyUrl(project, body)}/tectonics/frames`)).body;
}

export function frameUrl(project: string, body: string, phase: string, time: number, layer: "plates" | "continents", version: number, merged = false): string {
  return `${bodyUrl(project, body)}/tectonics/frames/${time}/${layer}?phase=${encodeURIComponent(phase)}&v=${version}${merged ? "&merged=true" : ""}`;
}


const JSON_HEADERS = { "Content-Type": "application/json" };


export interface SettingSpec {
  description: string | null;
  unit: string | null;
  span: { low: number; high: number; scale: string; plausible: boolean } | null;
  choices: [number, string][] | null;
  presets: number[] | null;
}

export async function readMapSources(): Promise<Record<string, Source[]>> {
  return (await request<Record<string, Source[]>>("/v1/schema/map-sources")).body;
}

export interface Ramp {
  unit: string;
  stops: [number, string][];
}

export async function readMapRamps(): Promise<Record<string, Ramp>> {
  return (await request<Record<string, Ramp>>("/v1/schema/map-ramps")).body;
}

export async function readSettingSpecs(): Promise<Record<string, Record<string, SettingSpec>>> {
  return (await request<Record<string, Record<string, SettingSpec>>>("/v1/schema/map-settings")).body;
}

export async function readSettings(project: string, body: string): Promise<Settings> {
  return (await request<Settings>(`${bodyUrl(project, body)}/settings`)).body;
}

export async function changeSettings(project: string, body: string, section: string, values: Record<string, number>): Promise<Settings> {
  const init = { method: "PATCH", headers: JSON_HEADERS, body: JSON.stringify({ values }) };
  return (await request<Settings>(`${bodyUrl(project, body)}/settings/${section}`, init)).body;
}

export async function readVector(url: string): Promise<{ collection: object; etag: string | null }> {
  const { body, etag } = await request<object>(url);
  return { collection: body, etag };
}

export interface ImportLayer {
  name: string;
  kind: string;
  fields: string[];
  count: number;
}

export interface ImportGiven {
  intent: "land" | "plates" | "texture" | null;
  layer: string | null;
  continentsLayer: string | null;
  fields: Record<string, string>;
  snapshot?: string | null;
}

export interface ImportFound {
  layers?: ImportLayer[];
  report: (Record<string, unknown> & { needs_tectonics?: boolean; seconds?: number; generated?: boolean; problems?: string[]; problem?: string | null }) | null;
  lines: string[];
  repairs: string[];
}

const IMPORTS = "/v1/project/imports";

function importUrl(body: string, action: "check" | "place", file: File, given: ImportGiven, build = false, duration: number | null = null, giveMotion = false): string {
  const query = new URLSearchParams({ name: file.name });
  if (given.intent) query.set("intent", given.intent);
  if (given.layer) query.set("layer", given.layer);
  if (given.continentsLayer) query.set("continents_layer", given.continentsLayer);
  for (const [field, column] of Object.entries(given.fields)) query.append("field", `${field}=${column}`);
  if (given.snapshot) query.set("snapshot", given.snapshot);
  if (build) query.set("build", "true");
  if (duration !== null) query.set("duration", String(duration));
  if (giveMotion) query.set("give_motion", "true");
  return `${IMPORTS}/${encodeURIComponent(body)}:${action}?${query}`;
}

export async function checkImport(body: string, file: File, given: ImportGiven): Promise<ImportFound> {
  return (await request<ImportFound>(importUrl(body, "check", file, given), { method: "POST", body: file })).body;
}

export async function placeImport(body: string, file: File, given: ImportGiven, build: boolean, duration: number | null = null, giveMotion = false): Promise<ImportFound> {
  return (await request<ImportFound>(importUrl(body, "place", file, given, build, duration, giveMotion), { method: "POST", body: file })).body;
}

export function skeletonUrl(body: string): string {
  return `${IMPORTS}/${encodeURIComponent(body)}/skeleton`;
}

export async function readPreviewCache(): Promise<number> {
  return (await request<{ bytes: number }>("/v1/project/preview-cache")).body.bytes;
}

export async function clearPreviewCache(): Promise<number> {
  return (await request<{ bytes: number }>("/v1/project/preview-cache", { method: "DELETE" })).body.bytes;
}
