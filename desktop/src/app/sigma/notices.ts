import type { Entity } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { numberOf } from "./drawing";

export const LONG_DAY = ["A day lasts as long as the year or longer.", "The climate is computed as if every place had day and night."];
export const INSIDE_ROCHE = "Inside the Roche limit. A loose moon would break apart here.";
const METRES: Record<string, number> = { m: 1, km: 1e3, ASol: 149_597_870_700 };

export function hasLongDay(planet: Entity | undefined): boolean {
  const days = planet ? numberOf(planet, "days_per_year") : null;
  return days !== null && days <= 1;
}

export function insideRoche(moon: Entity, orbit: Entity | undefined): boolean {
  const [limit, closest] = [metres(moon, "inner_moon_zone"), orbit ? metres(orbit, "perihelion_distance") : null];
  return limit !== null && closest !== null && closest < limit;
}

function metres(entity: Entity, name: string): number | null {
  const value = entity[name];
  return isQuantity(value) && typeof value.value === "number" && value.unit in METRES ? value.value * METRES[value.unit] : null;
}
