import { ApiError } from "@web/api/client";
import type { ErrorBody } from "@web/api/types";

export interface LayerInfo {
  name: string;
  kind: "raster" | "vector";
  editable: boolean;
  geometry: "MULTIPOLYGON" | "POINT" | null;
  columns: { name: string; type: "TEXT" | "INTEGER" | "REAL" }[];
  file: string;
  etag: string | null;
  step: string | null;
}

export interface BodyInfo {
  id: string;
  name: string;
  radius_m: number;
  grid: { major: number; minor: number };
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
