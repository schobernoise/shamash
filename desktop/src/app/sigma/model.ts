import type { Entity } from "@src/api/types";
import { childTypes } from "../pages/create-form";

export type Kind = "star" | "planet" | "moon" | "belt";

export interface StellarObject {
  entity: Entity;
  kind: Kind;
  name: string;
  morphs: Morph[];
}

export interface Morph {
  key: string;
  name: string;
  colour: string;
  entities: Entity[];
}

export const MORPH_TYPES: [string, string][] = [
  ["Magnetosphere", "magnetosphere"],
  ["Atmosphere", "atmosphere"],
  ["Tectonics", "tectonics"],
  ["Biosphere", "biosphere"],
];

const KINDS: Record<string, Kind> = { Star: "star", Planet: "planet", Moon: "moon", AsteroidBelt: "belt" };

export const nameOf = (entity: Entity): string => (typeof entity.name === "string" && entity.name) || entity.id;

export function stellarObjects(entities: Entity[], starId?: string): StellarObject[] {
  const of = (type: string, link: string, parent: string) => entities.filter((e) => e.type === type && e[link] === parent);
  return entities
    .filter((e) => e.type === "Star" && (starId === undefined || e.id === starId))
    .flatMap((star) => [
      star,
      ...of("Planet", "parent_star", star.id).flatMap((planet) => [planet, ...of("Moon", "parent_planet", planet.id)]),
      ...of("AsteroidBelt", "parent_star", star.id),
    ])
    .map((entity) => ({ entity, kind: KINDS[entity.type], name: nameOf(entity), morphs: morphsOf(entities, entity) }));
}

export function starOf(entities: Entity[], body: Entity | undefined): Entity | undefined {
  const find = (id: unknown) => entities.find((e) => e.id === id);
  if (body?.type === "Star") return body;
  if (body?.type === "Planet" || body?.type === "AsteroidBelt") return find(body["parent_star"]);
  if (body?.type === "Moon") return find(find(body["parent_planet"])?.["parent_star"]);
  return undefined;
}

export function morphsOf(entities: Entity[], body: Entity): Morph[] {
  const orbit = entities.find((e) => e.type === "Orbit" && e.id === body["parent_orbit"]);
  const foundation: Morph = { key: "foundation", name: "Foundation", colour: "m-foundation", entities: orbit ? [body, orbit] : [body] };
  const parts = MORPH_TYPES.flatMap(([type, key]) =>
    entities
      .filter((e) => e.type === type && e["parent_moon_or_planet"] === body.id)
      .map((entity) => ({ key, name: type, colour: `m-${key}`, entities: [entity] })),
  );
  return [foundation, ...parts];
}

export function addableTypes(entities: Entity[], body: Entity): string[] {
  const present = new Set(morphsOf(entities, body).map((m) => m.name));
  const allowed = new Set(childTypes(body.type));
  return MORPH_TYPES.map(([type]) => type).filter((type) => allowed.has(type) && !present.has(type));
}
