/**
 * Helpers for the object-creation flows: what already exists, and what a
 * new id/orbit radius should be.
 */
import type { Entity } from "../api/types";
import { isQuantity } from "../api/types";

/**
 * The Atmosphere/Magnetosphere/Biosphere companion of a body, if it has
 * one. Matches `parent_moon_or_planet`, the same direction
 * `god.summons_companion` searches -- generalizes `lib/colors.ts`'s
 * `atmosphereOf` to any companion type, for the "disable if one already
 * exists" creation-button rule.
 */
export function companionOf(
  parentId: string,
  entities: Iterable<Entity>,
  type: string,
): Entity | undefined {
  for (const entity of entities) {
    if (entity.type === type && entity.parent_moon_or_planet === parentId) {
      return entity;
    }
  }
  return undefined;
}

/** Orbits around `parentId` that nothing's `parent_orbit` currently points
 *  at -- free slots a new Planet/Moon could occupy. */
export function unoccupiedOrbitsFor(parentId: string, entities: Entity[]): Entity[] {
  const occupied = new Set(
    entities
      .map((e) => e.parent_orbit)
      .filter((id): id is string => typeof id === "string"),
  );
  return entities.filter(
    (e) =>
      e.type === "Orbit" &&
      e.parent_celestial_object === parentId &&
      !occupied.has(e.id),
  );
}

/** A fresh id like "planet_2" that doesn't collide with what's already in
 *  the draft. */
export function slugId(type: string, entities: Entity[]): string {
  const existing = new Set(entities.map((e) => e.id));
  const base = type.toLowerCase();
  let n = 1;
  let id = `${base}_${n}`;
  while (existing.has(id)) {
    n += 1;
    id = `${base}_${n}`;
  }
  return id;
}

/** m per unit, for the two non-SI units `semi_major_axis` ever exports in
 *  (`orbital_distance_unit`: ASol around a Star, km around a Planet).
 *  Matches naturedynamics.utils.units.to_si exactly (verified against a
 *  live import, not approximated) -- getting this wrong here would mean
 *  silently mis-seeding every "+ Orbit"/"+ Planet"/"+ Moon" default by 11
 *  orders of magnitude, which is exactly the bug this fixes. */
const TO_METRES: Record<string, number> = {
  m: 1,
  km: 1000,
  ASol: 149_597_870_700,
};

function radiusOf(orbit: Entity): number | null {
  const v = orbit.semi_major_axis;
  if (isQuantity(v)) {
    if (typeof v.value !== "number") return null;
    const factor = TO_METRES[v.unit];
    // An unrecognised unit means don't guess -- filtered out by the
    // caller, which falls back to a hardcoded default radius instead.
    return factor === undefined ? null : v.value * factor;
  }
  // A draft entity's value is already SI (the loader converts on load),
  // so a bare number needs no conversion.
  return typeof v === "number" ? v : null;
}

/** A sensible semi_major_axis (metres) for the next orbit around
 *  `parentId` -- one resonance step beyond the furthest existing orbit, or
 *  `base` when there are none yet. */
export function nextOrbitRadius(
  parentId: string,
  entities: Entity[],
  base: number,
  ratio = 2.0,
): number {
  const radii = entities
    .filter((e) => e.type === "Orbit" && e.parent_celestial_object === parentId)
    .map(radiusOf)
    .filter((r): r is number => r !== null);
  if (radii.length === 0) return base;
  return Math.max(...radii) * ratio;
}
