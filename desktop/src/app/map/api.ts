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
  layers: LayerInfo[];
}

export interface ProjectInfo {
  name: string;
  planet: string;
  bodies: BodyInfo[];
}

export interface GeoFeature {
  type: "Feature";
  id?: number;
  geometry: { type: string; coordinates: unknown };
  properties: Record<string, unknown>;
}

export interface Written {
  fid: number;
  etag: string;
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
  return `${bodyUrl(project.name, body.id)}/${kind}/${encodeURIComponent(name)}?${version}`;
}

export async function listProjects(): Promise<{ name: string; bodies: string[] }[]> {
  return (await request<{ projects: { name: string; bodies: string[] }[] }>(BASE)).body.projects;
}

export async function describeProject(project: string): Promise<ProjectInfo> {
  return (await request<ProjectInfo>(`${BASE}/${encodeURIComponent(project)}`)).body;
}

export interface StepVariants {
  numbers: number[];
  chosen: number;
  made_from: Record<string, number> | null;
}

export interface Variants {
  steps: Record<string, StepVariants>;
  mismatches: string[];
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
}

export interface StepState {
  step: string;
  state: "built" | "stale" | "ready" | "blocked" | "off";
  reason: string | null;
}

export async function readStates(project: string, body: string): Promise<StepState[]> {
  return (await request<{ states: StepState[] }>(`${bodyUrl(project, body)}/states`)).body.states;
}

export interface Preview {
  body: string;
  step: string;
  state: "running" | "done" | "failed" | "replaced";
  error: string | null;
}

export async function startPreview(body: string, step: string): Promise<Preview> {
  return (await request<Preview>(`/v1/project/previews/${encodeURIComponent(body)}/${encodeURIComponent(step)}`, { method: "POST" })).body;
}

export async function readPreviews(): Promise<Preview[]> {
  return (await request<{ previews: Preview[] }>("/v1/project/previews")).body.previews;
}

export async function readWells(project: string, body: string): Promise<Well[]> {
  return (await request<{ wells: Well[] }>(`${bodyUrl(project, body)}/wells`)).body.wells;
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

export function frameUrl(project: string, body: string, phase: string, time: number, layer: "plates" | "continents", version: number): string {
  return `${bodyUrl(project, body)}/tectonics/frames/${time}/${layer}?phase=${encodeURIComponent(phase)}&v=${version}`;
}

export async function removePhase(project: string, body: string, phase: string): Promise<Frames> {
  return (await request<Frames>(`${bodyUrl(project, body)}/tectonics/phases/${encodeURIComponent(phase)}`, { method: "DELETE" })).body;
}

const JSON_HEADERS = { "Content-Type": "application/json" };

export async function readVariants(project: string, body: string): Promise<Variants> {
  return (await request<Variants>(`${bodyUrl(project, body)}/variants`)).body;
}

export async function chooseVariant(project: string, body: string, step: string, number: number): Promise<Variants> {
  const init = { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify({ number }) };
  return (await request<Variants>(`${bodyUrl(project, body)}/variants/${step}`, init)).body;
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

export async function writeFeature(
  url: string,
  method: "POST" | "PUT" | "DELETE",
  etag: string,
  feature?: GeoFeature,
): Promise<Written> {
  return (
    await request<Written>(url, {
      method,
      headers: { "Content-Type": "application/json", "If-Match": etag },
      body: feature ? JSON.stringify(feature) : undefined,
    })
  ).body;
}
