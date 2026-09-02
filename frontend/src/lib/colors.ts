/**
 * What colour to draw a body.
 *
 * Every colour here comes from the model where the model has one, and from a
 * stated convention where it does not. Nothing is invented per-render.
 */
import type { Entity } from "../api/types";
import { isColorPair } from "../api/types";

/** A moon with no modelled surface: the conventional grey. */
export const MOON_GREY = "#9AA0A6";
/** A planet with no atmosphere — darker, so the difference reads at a glance
 *  as "there is nothing here" rather than as a different rock. */
export const AIRLESS_GREY = "#5A5F63";
/** Anything whose type carries no colour rule at all. */
export const UNKNOWN_GREY = "#7A8087";

function hexOf(value: unknown): string | null {
  return isColorPair(value) ? value[1] : null;
}

/**
 * The Atmosphere wrapping a body, if it has one.
 *
 * Matched on `parent_moon_or_planet` rather than a link from the body, which
 * is the same direction `god.summons_companion` searches: wrappers point at
 * the body, never the other way round.
 */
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

/**
 * The colour to draw a body in.
 *
 * A star wears its own `star_color`; a planet wears its sky, which is the
 * colour someone standing on it would see overhead, and is the closest thing
 * the model has to "what that world looks like"; a moon is grey, and a planet
 * with no atmosphere is a darker grey — the absence is the information.
 */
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

/** The star's habitable zone as [inner, outer] in its own export unit, or
 *  null when it could not be computed. */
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
