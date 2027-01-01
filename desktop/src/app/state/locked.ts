import type { Entity, EntityValue } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { metres, numberOf } from "../sigma/drawing";
import { seconds } from "../sigma/time";

const LOCKED_BELOW = 0.01;
const SUN_GM = 1.32712440018e20;

export function facesStar(planet: Entity | undefined): boolean {
  const days = planet ? numberOf(planet, "days_per_year") : null;
  return days !== null && days < LOCKED_BELOW;
}

function yearOf(planet: Entity, entities: Entity[]): number | null {
  const orbit = entities.find((e) => e.id === planet["parent_orbit"]);
  const star = entities.find((e) => e.id === orbit?.["parent_celestial_object"]);
  const mass = star?.["mass"];
  if (!orbit || !star || !isQuantity(mass) || mass.unit !== "MSol") return null;
  const year = 2 * Math.PI * Math.sqrt((metres(orbit, "semi_major_axis") ?? 0) ** 3 / (SUN_GM * (mass.value as number)));
  return Number.isFinite(year) && year > 0 ? year : null;
}

export function carriedRotations(before: Entity[], after: Entity[]): { entityId: string; value: EntityValue }[] {
  return before.flatMap((planet) => {
    const rotation = planet["rotation_period"];
    const turning = seconds(rotation);
    if (planet.type !== "Planet" || !turning || !isQuantity(rotation)) return [];
    const [year, next] = [yearOf(planet, before), yearOf(planet, after)];
    const locked = year !== null && Math.abs(year / turning - 1) < LOCKED_BELOW && (numberOf(planet, "axial_tilt") ?? 0) <= 90;
    if (!locked || next === null || next === year) return [];
    return [{ entityId: planet.id, value: { ...rotation, value: Number((((rotation.value as number) * next) / year).toPrecision(10)) } }];
  });
}
