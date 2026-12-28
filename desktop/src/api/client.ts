import type { SpanSpec } from "./generated/entities";
import type { Envelope, ErrorBody, ErrorDetail } from "./types";

const JSON_TYPE = "application/json";
const YAML_TYPE = "application/yaml";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly category: number;
  readonly details: Record<string, unknown>;
  readonly fieldKeys: ReadonlySet<string>;

  constructor(detail: ErrorDetail) {
    super(detail.message);
    this.name = "ApiError";
    this.code = detail.code;
    this.status = detail.status;
    this.category = detail.category;
    this.details = detail.details ?? {};
    this.fieldKeys = flattenFieldKeys(this.details);
  }

  get isServerFault(): boolean {
    return this.status >= 500;
  }
}

function flattenFieldKeys(details: Record<string, unknown>): Set<string> {
  const keys = new Set<string>();
  const id = typeof details.entity_id === "string" ? details.entity_id : null;
  if (!id) return keys;
  if (typeof details.field === "string") keys.add(`${id}.${details.field}`);
  if (Array.isArray(details.missing)) {
    for (const m of details.missing) {
      if (typeof m === "string") keys.add(`${id}.${m}`);
    }
  }
  return keys;
}

async function toError(res: Response): Promise<ApiError> {
  const text = await res.text();
  try {
    const body = JSON.parse(text) as ErrorBody;
    if (body?.error?.message) return new ApiError(body.error);
  } catch {
  }
  return new ApiError({
    message: text.slice(0, 500) || `${res.status} ${res.statusText}`,
    code: "UNKNOWN",
    category: 0,
    status: res.status,
    details: {},
  });
}

function query(diagnostics: boolean, spans = false): string {
  const q = [diagnostics && "diagnostics=true", spans && "spans=true"].filter(Boolean);
  return q.length ? `?${q.join("&")}` : "";
}

export async function fetchDefaultWorld(diagnostics = true): Promise<Envelope> {
  const res = await fetch(`/v1/world/default${query(diagnostics)}`, {
    headers: { Accept: JSON_TYPE },
  });
  if (!res.ok) throw await toError(res);
  return (await res.json()) as Envelope;
}

export async function computeWorld(
  envelope: Envelope,
  diagnostics = true,
  spans = false,
): Promise<Envelope> {
  const res = await fetch(`/v1/world:compute${query(diagnostics, spans)}`, {
    method: "POST",
    headers: { "Content-Type": JSON_TYPE, Accept: JSON_TYPE },
    body: JSON.stringify(envelope),
  });
  if (!res.ok) throw await toError(res);
  return (await res.json()) as Envelope;
}

export async function computeWorldAsYaml(
  envelope: Envelope,
  diagnostics = false,
): Promise<string> {
  const res = await fetch(`/v1/world:compute${query(diagnostics)}`, {
    method: "POST",
    headers: { "Content-Type": JSON_TYPE, Accept: YAML_TYPE },
    body: JSON.stringify(envelope),
  });
  if (!res.ok) throw await toError(res);
  return await res.text();
}

export async function computeYamlText(
  yaml: string,
  diagnostics = false,
): Promise<string> {
  const res = await fetch(`/v1/world:compute${query(diagnostics)}`, {
    method: "POST",
    headers: { "Content-Type": YAML_TYPE, Accept: YAML_TYPE },
    body: yaml,
  });
  if (!res.ok) throw await toError(res);
  return await res.text();
}

export interface CreateOrbitParams {
  parentId: string;
  orbitId: string;
  semiMajorAxis: number;
  eccentricity?: number;
  inclination?: number;
  longitudeOfPeriapsis?: number;
  strategy?: "add" | "reuse_first" | "regenerate";
  orbitResonance?: number;
}

export async function createOrbit(
  envelope: Envelope,
  params: CreateOrbitParams,
): Promise<Envelope> {
  const q = new URLSearchParams({
    parent_id: params.parentId,
    orbit_id: params.orbitId,
    semi_major_axis: String(params.semiMajorAxis),
  });
  if (params.eccentricity !== undefined) q.set("eccentricity", String(params.eccentricity));
  if (params.inclination !== undefined) q.set("inclination", String(params.inclination));
  if (params.longitudeOfPeriapsis !== undefined) {
    q.set("longitude_of_periapsis", String(params.longitudeOfPeriapsis));
  }
  if (params.strategy) q.set("strategy", params.strategy);
  if (params.orbitResonance !== undefined) {
    q.set("orbit_resonance", String(params.orbitResonance));
  }
  const res = await fetch(`/v1/world:create-orbit?${q.toString()}`, {
    method: "POST",
    headers: { "Content-Type": JSON_TYPE, Accept: JSON_TYPE },
    body: JSON.stringify(envelope),
  });
  if (!res.ok) throw await toError(res);
  return (await res.json()) as Envelope;
}

export interface CreateEntityParams {
  type: string;
  parent?: string;
  id?: string;
  values: Record<string, string>;
  answers?: Record<string, string>;
}

function pairs(q: URLSearchParams, key: string, values: Record<string, string>): void {
  for (const [name, value] of Object.entries(values)) q.append(key, `${name}=${value}`);
}

async function postWorld(route: string, q: URLSearchParams, envelope: Envelope): Promise<Envelope> {
  const res = await fetch(`${route}?${q.toString()}`, {
    method: "POST",
    headers: { "Content-Type": JSON_TYPE, Accept: JSON_TYPE },
    body: JSON.stringify(envelope),
  });
  if (!res.ok) throw await toError(res);
  return (await res.json()) as Envelope;
}

export function createEntity(envelope: Envelope, params: CreateEntityParams): Promise<Envelope> {
  const q = new URLSearchParams({ type: params.type });
  if (params.parent) q.set("parent", params.parent);
  if (params.id) q.set("id", params.id);
  pairs(q, "set", params.values);
  pairs(q, "answer", params.answers ?? {});
  return postWorld("/v1/world:create", q, envelope);
}

export function addLocalGroup(envelope: Envelope): Promise<Envelope> {
  return postWorld("/v1/world:local-group", new URLSearchParams(), envelope);
}

export function deleteEntity(envelope: Envelope, id: string, cascade = false): Promise<Envelope> {
  return postWorld("/v1/world:delete", new URLSearchParams({ id, cascade: String(cascade) }), envelope);
}

export interface MainSequenceSample {
  mass: number;
  temperature: number;
  luminosity: number;
  star_class: string | null;
  color: string;
  supports_life: boolean;
}

export interface ReferenceStar {
  name: string;
  mass: number;
  temperature: number;
  luminosity: number;
  main_sequence: boolean;
}

export interface MainSequence {
  units: { mass: string; temperature: string; luminosity: string };
  axes: { temperature: SpanSpec; luminosity: SpanSpec };
  age: number;
  samples: MainSequenceSample[];
  references: ReferenceStar[];
}

export async function fetchMainSequence(age: number): Promise<MainSequence> {
  const res = await fetch(`/v1/schema/main-sequence?age=${age}`, { headers: { Accept: JSON_TYPE } });
  if (!res.ok) throw await toError(res);
  return (await res.json()) as MainSequence;
}

export interface ConfigFieldSpec {
  name: string;
  type: "int" | "float";
  default: number;
  description: string | null;
  docs: string;
}

export async function fetchConfigSchema(): Promise<ConfigFieldSpec[]> {
  const res = await fetch("/v1/schema/config", { headers: { Accept: JSON_TYPE } });
  if (!res.ok) throw await toError(res);
  const body = (await res.json()) as { fields: ConfigFieldSpec[] };
  return body.fields;
}

export async function fetchSettings(): Promise<Record<string, number>> {
  const res = await fetch("/v1/settings", { headers: { Accept: JSON_TYPE } });
  if (!res.ok) throw await toError(res);
  const body = (await res.json()) as { config: Record<string, number> };
  return body.config;
}

export async function saveSettings(
  config: Record<string, number>,
): Promise<Record<string, number>> {
  const res = await fetch("/v1/settings", {
    method: "PUT",
    headers: { "Content-Type": JSON_TYPE, Accept: JSON_TYPE },
    body: JSON.stringify({ config }),
  });
  if (!res.ok) throw await toError(res);
  const body = (await res.json()) as { config: Record<string, number> };
  return body.config;
}

export async function yamlToEnvelope(yaml: string): Promise<Envelope> {
  const res = await fetch("/v1/world:compute", {
    method: "POST",
    headers: { "Content-Type": YAML_TYPE, Accept: JSON_TYPE },
    body: yaml,
  });
  if (!res.ok) throw await toError(res);
  return (await res.json()) as Envelope;
}
