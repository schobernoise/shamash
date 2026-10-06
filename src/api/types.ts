/**
 * The shapes that cross the wire.
 *
 * Kept hand-written and deliberately loose, mirroring shamash-server's `schemas.py`: the
 * envelope is fixed, an entity's contents are not. What a given key means is
 * answered by the generated entity schema, not by a type here.
 */

/** A dimensional value and the unit it is written in. `value` is a list for
 *  the (perihelion, aphelion) style pairs -- `habitable_zone`,
 *  `main_star_tidal_forces`, `apparent_size`. */
export interface Quantity {
  value: number | number[];
  unit: string;
}

export type EntityValue =
  | Quantity
  | number
  | string
  | boolean
  | null
  | unknown[]
  | Record<string, unknown>;

export interface Entity {
  type: string;
  id: string;
  /** Present only with `?diagnostics=true`: property name -> the error it
   *  raised. A property that raises is otherwise silently *omitted*, which is
   *  right for a file and a trap in a UI. */
  _unavailable?: Record<string, string>;
  [key: string]: EntityValue | undefined;
}

export interface World {
  name: string;
  description: string;
  entities: Entity[];
}

export interface Envelope {
  world: World;
}

export interface ErrorDetail {
  message: string;
  code: string;
  category: number;
  status: number;
  details: Record<string, unknown>;
}

export interface ErrorBody {
  error: ErrorDetail;
}

export function isQuantity(v: unknown): v is Quantity {
  return (
    typeof v === "object" &&
    v !== null &&
    !Array.isArray(v) &&
    "value" in v &&
    "unit" in v &&
    typeof (v as Quantity).unit === "string"
  );
}

/** `star_color` exports as [[r, g, b], "#RRGGBB"]. */
export function isColorPair(v: unknown): v is [number[], string] {
  return (
    Array.isArray(v) &&
    v.length === 2 &&
    Array.isArray(v[0]) &&
    typeof v[1] === "string" &&
    v[1].startsWith("#")
  );
}

export function isPlainRecord(v: unknown): v is Record<string, unknown> {
  return (
    typeof v === "object" && v !== null && !Array.isArray(v) && !isQuantity(v)
  );
}
