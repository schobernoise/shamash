import type { EntityValue } from "@src/api/types";
import { isQuantity } from "@src/api/types";

const SECONDS: Record<string, number> = { s: 1, min: 60, h: 3600, day: 86400, year: 31557600 };

export function seconds(value: EntityValue | undefined): number | null {
  if (typeof value === "number") return value;
  if (!isQuantity(value) || typeof value.value !== "number") return null;
  const factor = SECONDS[value.unit];
  if (factor === undefined) throw new Error(`no seconds for the time unit ${value.unit}`);
  return value.value * factor;
}

export const fraction = (t: number, period: number) => (((t / period) % 1) + 1) % 1;
