/**
 * Talking to the API.
 *
 * Both notations are used, for the reasons `payload.py` offers them: JSON for
 * the structured UI, YAML for the editor tab, where the response is
 * byte-identical to what `shamash -p` writes.
 */
import type { Envelope, ErrorBody, ErrorDetail } from "./types";

const JSON_TYPE = "application/json";
const YAML_TYPE = "application/yaml";

/**
 * A failure the API described in its own error body.
 *
 * Branch on `code`, never on `message`. `fieldKeys` flattens `details` into
 * the `entityId.field` form the matrix highlights by -- the API names the
 * offending field as either `field` (INVALID_UNIT, INVALID_VALUE) or
 * `missing` (MISSING_REQUIRED_FIELD, MISSING_MODEL_DATA).
 */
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

  /** Ours, not the caller's: a 5xx means the deployment is broken. */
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
    /* not JSON -- fall through to the generic shape below */
  }
  return new ApiError({
    message: text.slice(0, 500) || `${res.status} ${res.statusText}`,
    code: "UNKNOWN",
    category: 0,
    status: res.status,
    details: {},
  });
}

function query(diagnostics: boolean): string {
  return diagnostics ? "?diagnostics=true" : "";
}

/** The seed world, computed. What the draft is seeded from. */
export async function fetchDefaultWorld(diagnostics = true): Promise<Envelope> {
  const res = await fetch(`/v1/world/default${query(diagnostics)}`, {
    headers: { Accept: JSON_TYPE },
  });
  if (!res.ok) throw await toError(res);
  return (await res.json()) as Envelope;
}

/** World in, computed world out. The `-w` flag over HTTP. */
export async function computeWorld(
  envelope: Envelope,
  diagnostics = true,
): Promise<Envelope> {
  const res = await fetch(`/v1/world:compute${query(diagnostics)}`, {
    method: "POST",
    headers: { "Content-Type": JSON_TYPE, Accept: JSON_TYPE },
    body: JSON.stringify(envelope),
  });
  if (!res.ok) throw await toError(res);
  return (await res.json()) as Envelope;
}

/** The same compute, rendered as YAML -- byte-identical to `shamash -p`. */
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

/** A world file posted as-is, the way `--data-binary @default.yml` does. */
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
  /** Required once `parentId` already has orbit(s) -- omit to probe: a
   *  collision comes back as an ApiError with code ORBIT_COLLISION and
   *  `details.existing_orbit_ids`. */
  strategy?: "add" | "reuse_first" | "regenerate";
  orbitResonance?: number;
}

/** World in, world out, with one orbit created around `parentId` --
 *  `CreateOrbitDialog`'s call to `POST /v1/world:create-orbit`. */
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

export interface ConfigFieldSpec {
  name: string;
  type: "int" | "float";
  default: number;
  description: string | null;
}

/** `Settings.Config`'s schema, derived from the dataclass -- what the
 *  Settings page renders its form from. Fetched at runtime rather than
 *  generated: it's tiny, and unlike `entities.ts` nothing needs it at
 *  compile time for a cold-clone build. */
export async function fetchConfigSchema(): Promise<ConfigFieldSpec[]> {
  const res = await fetch("/v1/schema/config", { headers: { Accept: JSON_TYPE } });
  if (!res.ok) throw await toError(res);
  const body = (await res.json()) as { fields: ConfigFieldSpec[] };
  return body.fields;
}

/** The live simulation settings. */
export async function fetchSettings(): Promise<Record<string, number>> {
  const res = await fetch("/v1/settings", { headers: { Accept: JSON_TYPE } });
  if (!res.ok) throw await toError(res);
  const body = (await res.json()) as { config: Record<string, number> };
  return body.config;
}

/** Persist an edit -- a merge, not a strict replace: only the fields
 *  passed here change, and an out-of-range one comes back as an ApiError
 *  with code INVALID_CONFIG. */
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

/** Parse a YAML world into the structured draft, by round-tripping it through
 *  the API -- there is no YAML parser on the client, and adding one would be a
 *  second implementation of the loader's opinions. */
export async function yamlToEnvelope(yaml: string): Promise<Envelope> {
  const res = await fetch("/v1/world:compute", {
    method: "POST",
    headers: { "Content-Type": YAML_TYPE, Accept: JSON_TYPE },
    body: yaml,
  });
  if (!res.ok) throw await toError(res);
  return (await res.json()) as Envelope;
}
