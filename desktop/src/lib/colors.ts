import type { Entity } from "../api/types";
import { isColorPair } from "../api/types";

export const MOON_GREY = "#9AA0A6";
export const AIRLESS_GREY = "#5A5F63";
export const UNKNOWN_GREY = "#7A8087";

function hexOf(value: unknown): string | null {
  return isColorPair(value) ? value[1] : null;
}

export function skyOf(atmosphere: Entity | undefined): string | null {
  return hexOf(atmosphere?.sky_color);
}

export function atmosphereOf(
  bodyId: string,
  entities: Iterable<Entity>,
): Entity | undefined {
  for (const entity of entities) {
    if (entity.type === "Atmosphere" && entity.parent_moon_or_planet === bodyId) {
      return entity;
    }
  }
  return undefined;
}

export function bodyColor(entity: Entity, entities: Iterable<Entity>): string {
  if (entity.type === "Star") {
    return hexOf(entity.star_color) ?? UNKNOWN_GREY;
  }
  if (entity.type === "Planet") {
    const atmosphere = atmosphereOf(entity.id, entities);
    if (!atmosphere) return AIRLESS_GREY;
    return hexOf(atmosphere.sky_color) ?? AIRLESS_GREY;
  }
  if (entity.type === "Moon") {
    const atmosphere = atmosphereOf(entity.id, entities);
    return hexOf(atmosphere?.sky_color) ?? MOON_GREY;
  }
  return UNKNOWN_GREY;
}

export function habitableZone(star: Entity | undefined): [number, number] | null {
  const zone = star?.habitable_zone;
  if (
    typeof zone !== "object" ||
    zone === null ||
    !("value" in zone) ||
    !Array.isArray((zone as { value: unknown }).value)
  ) {
    return null;
  }
  const [inner, outer] = (zone as { value: number[] }).value;
  return typeof inner === "number" && typeof outer === "number"
    ? [inner, outer]
    : null;
}
