import type { Entity } from "@src/api/types";
import { facesStar } from "../state/locked";
import { metres, numberOf } from "./drawing";

export const LONG_DAY = ["A day lasts as long as the year or longer.", "The climate is computed as if every place had day and night."];
export const SAME_FACE = ["This planet always shows its star the same face.", "The picture shows it as if it had days."];
export const NO_DAYS = "This planet always shows its star the same face, so it has no days to count.";
export const INSIDE_ROCHE = "Inside the Roche limit. A loose moon would break apart here.";

export function hasLongDay(planet: Entity | undefined): boolean {
  const days = planet ? numberOf(planet, "days_per_year") : null;
  return days !== null && days <= 1 && !facesStar(planet);
}

export function insideRoche(moon: Entity, orbit: Entity | undefined): boolean {
  const [limit, closest] = [metres(moon, "inner_moon_zone"), orbit ? metres(orbit, "perihelion_distance") : null];
  return limit !== null && closest !== null && closest < limit;
}
