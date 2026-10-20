import type { Entity } from "../api/types";
import { isQuantity } from "../api/types";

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
    return factor === undefined ? null : v.value * factor;
  }
  return typeof v === "number" ? v : null;
}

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
