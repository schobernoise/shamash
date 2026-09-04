/**
 * Generate the typed client, from the two places the API describes itself.
 *
 * `/openapi.json` is only half the story here, and the half it covers is the
 * smaller one. `api/schemas.py` types `Entity` as `type` + `id` +
 * `extra="allow"` deliberately -- restating every dataclass field in pydantic
 * would be a second declaration of the same fact, which is the exact drift
 * failure `CLAUDE.md` records for the old `EXPORT_UNITS` table. So OpenAPI
 * gives us the envelope, the `Quantity` shape and the error body, and *zero*
 * entity fields.
 *
 * The per-type schema lives at `/v1/schema/entities`, derived at request time
 * from the dataclass metadata and `@PropertyMeta`. That is what this script
 * turns into TypeScript: which fields exist, which are required, and what unit
 * each carries. It is the whole reason a generic dense matrix is ~200 lines
 * instead of ~180 hand-written cells.
 *
 * Run against a live API:  npm run gen   (or `make ui-gen` from the repo root)
 */
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const API = process.env.SHAMASH_API_URL ?? "http://127.0.0.1:8000";
const OUT = resolve(import.meta.dirname, "../src/api/generated");

interface UnitSpec {
  dimension: string | null;
  si_unit: string | null;
  export_unit: string | null;
  export_unit_is_context_dependent?: boolean;
  description: string | null;
}
type FieldSpec = UnitSpec & { name: string; required: boolean };
type ComputedSpec = UnitSpec & { name: string };
type Schema = Record<string, { fields: FieldSpec[]; computed: ComputedSpec[] }>;

async function main() {
  mkdirSync(OUT, { recursive: true });

  // 1. The envelope and the error body, straight from OpenAPI.
  console.log(`openapi-typescript  <- ${API}/openapi.json`);
  execFileSync(
    "npx",
    ["openapi-typescript", `${API}/openapi.json`, "-o", `${OUT}/openapi.ts`],
    { stdio: "inherit" },
  );

  // 2. The part OpenAPI structurally cannot describe.
  console.log(`entity schema       <- ${API}/v1/schema/entities`);
  const res = await fetch(`${API}/v1/schema/entities`, {
    headers: { Accept: "application/json" },
  });
  if (!res.ok) throw new Error(`${res.status} from /v1/schema/entities`);
  const { entities } = (await res.json()) as { entities: Schema };

  const types = Object.keys(entities).sort();
  const body = `${HEADER}
export const ENTITY_SCHEMA = ${JSON.stringify(entities, null, 2)} as const;

export type EntityType = keyof typeof ENTITY_SCHEMA;

/** Every loadable type, in a stable order for tab and menu rendering. */
export const ENTITY_TYPES = [${types.map((t) => JSON.stringify(t)).join(", ")}] as const;

/** The names a request may set on this type. */
export type FieldName<T extends EntityType> =
  (typeof ENTITY_SCHEMA)[T]["fields"][number]["name"];

/** The names that come back computed and cannot be set. */
export type ComputedName<T extends EntityType> =
  (typeof ENTITY_SCHEMA)[T]["computed"][number]["name"];

export type AnyFieldName = FieldName<EntityType>;
export type AnyComputedName = ComputedName<EntityType>;

/** A widened view of the frozen literal above, for lookups by string.
 *  The \`as const\` shape is what gives \`FieldName<T>\` its literal union;
 *  \`.find\` across that union of tuple types is not worth the cast noise at
 *  every call site, so it is done once, here. */
const VIEW = ENTITY_SCHEMA as unknown as Record<
  string,
  { fields: FieldSpec[]; computed: ComputedSpec[] }
>;

/** Field specs by name, for the type a given entity declares. */
export function fieldSpec(type: string, name: string): FieldSpec | undefined {
  return VIEW[type]?.fields.find((f) => f.name === name);
}

export function computedSpec(type: string, name: string): ComputedSpec | undefined {
  return VIEW[type]?.computed.find((f) => f.name === name);
}

/** Whichever of the two declares this key -- fields first, since a request
 *  can only ever set one of those. */
export function unitSpec(type: string, name: string): UnitSpec | undefined {
  return fieldSpec(type, name) ?? computedSpec(type, name);
}

export function isKnownType(type: string): type is EntityType {
  return type in VIEW;
}

export function isComputed(type: string, name: string): boolean {
  return computedSpec(type, name) !== undefined;
}

export function fieldsOf(type: string): FieldSpec[] {
  return VIEW[type]?.fields ?? [];
}

export function computedOf(type: string): ComputedSpec[] {
  return VIEW[type]?.computed ?? [];
}

export function requiredFields(type: string): string[] {
  return fieldsOf(type).filter((f) => f.required).map((f) => f.name);
}

export interface UnitSpec {
  dimension: string | null;
  si_unit: string | null;
  export_unit: string | null;
  export_unit_is_context_dependent?: boolean;
  description: string | null;
}
export interface FieldSpec extends UnitSpec {
  name: string;
  required: boolean;
}
export interface ComputedSpec extends UnitSpec {
  name: string;
}
`;

  writeFileSync(`${OUT}/entities.ts`, body);
  const counts = types
    .map((t) => `${t} ${entities[t].fields.length}/${entities[t].computed.length}`)
    .join(", ");
  console.log(`wrote ${OUT}/entities.ts  (type fields/computed: ${counts})`);
}

const HEADER = `/* eslint-disable */
/**
 * GENERATED by scripts/generate.ts from GET /v1/schema/entities. Do not edit.
 *
 * Regenerate with \`make ui-gen\` after changing any model's dataclass fields
 * or \`@PropertyMeta\` annotations. This file is committed so a cold clone
 * builds without a running API.
 */
`;

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
