/**
 * Rendering numbers for a dense matrix.
 *
 * Values here span `5e-5` (an orbital inclination in degrees) to `1.989e+30`
 * (a stellar mass in kilograms), so a single fixed format is unreadable at one
 * end or the other. The rule is: switch to exponential once a fixed rendering
 * would be wider than the column, and keep the mantissa width constant so the
 * decimal points still line up in a monospace column.
 */
import type { EntityValue, Quantity } from "../api/types";
import { isColorPair, isPlainRecord, isQuantity } from "../api/types";

export const EMPTY = "—"; // em dash: a value that is genuinely absent

export function formatNumber(n: number, precision = 6): string {
  if (!Number.isFinite(n)) return n > 0 ? "∞" : Number.isNaN(n) ? "NaN" : "-∞";
  if (n === 0) return "0";
  const magnitude = Math.abs(n);
  if (magnitude >= 1e6 || magnitude < 1e-3) {
    return n.toExponential(4).replace("e", "e");
  }
  const fixed = n.toPrecision(precision);
  // toPrecision keeps trailing zeros ("1.00000"); a dense grid does not want
  // them, but the column alignment does want the decimal point kept.
  return fixed.includes(".") ? fixed.replace(/\.?0+$/, "") : fixed;
}

/** The number part of a value, for the right-aligned numeric column. */
export function formatScalar(value: unknown): string {
  if (value === null || value === undefined) return EMPTY;
  if (typeof value === "number") return formatNumber(value);
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "string") return value === "" ? EMPTY : value;
  return String(value);
}

/** The full display text of any exported value, unit excluded. */
export function formatValue(value: EntityValue | undefined): string {
  if (value === null || value === undefined) return EMPTY;
  if (isQuantity(value)) return formatQuantityValue(value);
  if (isColorPair(value)) return value[1];
  if (Array.isArray(value)) {
    if (value.length === 0) return EMPTY;
    return value.map((v) => formatScalar(v)).join("  ");
  }
  if (isPlainRecord(value)) {
    return `{${Object.keys(value).length}}`;
  }
  return formatScalar(value);
}

export function formatQuantityValue(q: Quantity): string {
  return Array.isArray(q.value)
    ? q.value.map((v) => formatNumber(v)).join(" … ")
    : formatNumber(q.value);
}

/** The unit label shown beside a value.
 *
 *  Always taken from the *response*, never from the schema, because
 *  `export_unit` may be context-dependent -- an orbit around a star reads in
 *  ASol, the same orbit around a planet in km, and the schema reports that as
 *  unresolvable rather than guessing. The response has already resolved it. */
export function unitOf(value: EntityValue | undefined): string {
  return isQuantity(value) ? value.unit : "";
}

/** `main_star_apparent_size` -> `main star apparent size`. Field names are the
 *  Python identifiers; underscores read as noise in a dense grid. */
export function labelOf(name: string): string {
  return name.replace(/_/g, " ");
}

export function formatPercent(n: number): string {
  return `${(n * 100).toFixed(1)}%`;
}
