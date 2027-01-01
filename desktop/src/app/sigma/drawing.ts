import type { WorldState } from "../state/world";
import { fieldsOf, type SpanSpec } from "@src/api/generated/entities";
import type { Entity } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { shareOf } from "../micro/gauge";

export interface Tick {
  d: string;
  long: boolean;
}

const DEG = Math.PI / 180;
export const FINE = 0.1;

export const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

export function pt(cx: number, cy: number, r: number, a: number): [number, number] {
  return [cx + r * Math.cos(a * DEG), cy + r * Math.sin(a * DEG)];
}

export const normalized = (angle: number) => ((((angle + 180) % 360) + 360) % 360) - 180;

export const flips = (angle: number) => Math.abs(normalized(angle)) > 90;

export function upright(angle: number): number {
  const a = normalized(angle);
  return flips(a) ? a - Math.sign(a) * 180 : a;
}

export function perihelionTime(longitude: number, e: number): number {
  const half = (Math.PI - longitude * DEG) / 2;
  const E = 2 * Math.atan2(Math.sqrt(1 - e) * Math.sin(half), Math.sqrt(1 + e) * Math.cos(half));
  return (((-(E - e * Math.sin(E)) / (2 * Math.PI)) % 1) + 1) % 1;
}

export function periapsisLongitude(time: number, e: number): number {
  const M = -normalized(time * 360) * DEG;
  let E = e < 0.8 ? M : Math.sign(M) * Math.PI;
  for (let i = 0; i < 50; i++) E -= (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E));
  const nu = 2 * Math.atan2(Math.sqrt(1 + e) * Math.sin(E / 2), Math.sqrt(1 - e) * Math.cos(E / 2));
  return (((180 - nu / DEG) % 360) + 360) % 360;
}

export function arcPath(cx: number, cy: number, r: number, a0: number, a1: number): string {
  const [x0, y0] = pt(cx, cy, r, a0);
  const [x1, y1] = pt(cx, cy, r, a1);
  return `M${x0} ${y0}A${r} ${r} 0 ${Math.abs(a1 - a0) > 180 ? 1 : 0} ${a1 > a0 ? 1 : 0} ${x1} ${y1}`;
}

export function sector(cx: number, cy: number, r: number, a0: number, a1: number): string {
  return `M${cx} ${cy}L${pt(cx, cy, r, a0).join(" ")}A${r} ${r} 0 0 1 ${pt(cx, cy, r, a1).join(" ")}Z`;
}

export function arcTicks(cx: number, cy: number, r: number, a0: number, a1: number, count: number, major: number): Tick[] {
  return Array.from({ length: count + 1 }, (_, i) => {
    const a = lerp(a0, a1, i / count);
    const long = i % major === 0;
    const [x0, y0] = pt(cx, cy, r, a);
    const [x1, y1] = pt(cx, cy, r + (long ? 9 : 5), a);
    return { d: `M${x0} ${y0}L${x1} ${y1}`, long };
  });
}

export function lineTicks(x0: number, y0: number, x1: number, y1: number, count: number, major: number): Tick[] {
  const length = Math.hypot(x1 - x0, y1 - y0);
  const [nx, ny] = [-(y1 - y0) / length, (x1 - x0) / length];
  return Array.from({ length: count + 1 }, (_, i) => {
    const [x, y] = [lerp(x0, x1, i / count), lerp(y0, y1, i / count)];
    const long = i % major === 0;
    const l = long ? 9 : 5;
    return { d: `M${x} ${y}L${x + nx * l} ${y + ny * l}`, long };
  });
}

export function ageAxisEnd(star: Entity): number {
  return Math.max(spanOf(star, "current_age")?.high ?? 13.8, numberOf(star, "current_age") ?? 0);
}

export function luminosityShare(solarLuminosities: number): number {
  return clamp(Math.log10(solarLuminosities / 1e-4) / 11, 0, 1);
}

export function share(value: number, span: SpanSpec): number {
  return clamp(shareOf(value, span), 0, 1);
}

export function valueAt(t: number, span: SpanSpec): number {
  return span.scale === "log" ? span.low * (span.high / span.low) ** t : lerp(span.low, span.high, t);
}

export function along(x0: number, y0: number, x1: number, y1: number, [x, y]: [number, number]): number {
  const [dx, dy] = [x1 - x0, y1 - y0];
  return clamp(((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy), 0, 1);
}

export function numberOf(entity: Entity, name: string): number | null {
  const value = entity[name];
  const raw = isQuantity(value) ? value.value : value;
  return typeof raw === "number" ? raw : null;
}

export const METRES: Record<string, number> = { m: 1, km: 1e3, ASol: 149_597_870_700 };

export function metres(entity: Entity, name: string): number | null {
  const value = entity[name];
  return isQuantity(value) && typeof value.value === "number" && value.unit in METRES ? value.value * METRES[value.unit] : null;
}

export const EARTH_RADIUS_KM = 6371;
const MOON_IN_EARTH_RADII = 0.2727;

export function earthRadii(body: Entity): number {
  return (numberOf(body, "radius") ?? 1) * (body.type === "Moon" ? MOON_IN_EARTH_RADII : 1);
}

export function meanOf(entity: Entity, name: string): number | null {
  const value = entity[name];
  const raw = isQuantity(value) ? value.value : value;
  const values = Array.isArray(raw) ? raw.filter((v): v is number => typeof v === "number") : typeof raw === "number" ? [raw] : [];
  return values.length ? values.reduce((a, b) => a + b, 0) / values.length : null;
}

export function spanOf(entity: Entity, name: string): SpanSpec | null {
  return entity._spans?.[name] ?? fieldsOf(entity.type).find((f) => f.name === name)?.span ?? null;
}

export function live(world: WorldState, entity: Entity): Entity {
  const draft = world.draftEntity(entity.id);
  return draft ? { ...entity, ...draft } : entity;
}

export function fromNorth(right: number, up: number): number {
  const angle = (Math.atan2(right, up) * 180) / Math.PI;
  return angle < -90 ? 180 : Math.max(angle, 0);
}
