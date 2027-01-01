import type { EntityValue, Quantity } from "../api/types";
import { isColorPair, isPlainRecord, isQuantity } from "../api/types";

export const EMPTY = "—";
const GROUP = "\u202f";
const GROUPED_FROM = 1e4;

export function formatNumber(n: number, precision = 6): string {
  if (!Number.isFinite(n)) return n > 0 ? "∞" : Number.isNaN(n) ? "NaN" : "-∞";
  if (n === 0) return "0";
  const magnitude = Math.abs(n);
  if (magnitude >= 1e6 || magnitude < 1e-3) {
    return n.toExponential(4);
  }
  const text = String(Number(n.toPrecision(precision)));
  return magnitude >= GROUPED_FROM ? grouped(text) : text;
}

export function grouped(text: string): string {
  const [whole, fraction] = text.split(".");
  return whole.replace(/\B(?=(\d{3})+(?!\d))/g, GROUP) + (fraction === undefined ? "" : `.${fraction}`);
}

export function parseNumber(text: string): number {
  const spaceless = text.replace(/[\s\u202f\u2009]/g, "");
  const bare = spaceless.includes(".") ? spaceless : spaceless.replace(",", ".");
  return bare === "" ? NaN : Number(bare);
}

export function formatSnapshotId(id: string): string {
  const match = /^(.*)-(\d{7,})$/.exec(id);
  return match ? `${match[1]}-${Number(match[2]).toExponential().replace("e+", "e")}` : id;
}

export function formatScalar(value: unknown): string {
  if (value === null || value === undefined) return EMPTY;
  if (typeof value === "number") return formatNumber(value);
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "string") return value === "" ? EMPTY : value;
  return String(value);
}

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

export function unitOf(value: EntityValue | undefined): string {
  return isQuantity(value) ? value.unit : "";
}

const AMERICAN: Record<string, string> = { centre: "center", colour: "color" };

export function labelOf(name: string): string {
  return name.split("_").map((word) => AMERICAN[word] ?? word).join(" ");
}

export function formatPercent(n: number): string {
  return `${(n * 100).toFixed(1)}%`;
}

export function showPlain(field: HTMLInputElement, text: string): void {
  const selected = field.value !== "" && field.selectionStart === 0 && field.selectionEnd === field.value.length;
  field.value = text;
  if (selected) field.select();
}
