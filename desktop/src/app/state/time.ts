import { Injectable, computed, effect, inject, signal, untracked } from "@angular/core";
import type { Entity, EntityValue } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { request } from "../map/api";
import { seconds } from "../sigma/time";
import { facesStar } from "./locked";
import { ProjectState } from "./project";
import { WorldState } from "./world";

export const YEAR = 31557600;
const SAVE_MS = 500;
const URL = "/v1/project/time";

export interface Instant {
  years: number;
  seconds: number;
}

export interface StarTime {
  epoch?: Instant | null;
  moment?: Instant | null;
}

export const FORMATION: Instant = { years: 0, seconds: 0 };

export function normalised(years: number, secs: number): Instant {
  const carry = Math.floor(secs / YEAR);
  return { years: years + carry, seconds: secs - carry * YEAR };
}

export const compare = (a: Instant, b: Instant) => a.years - b.years || a.seconds - b.seconds;

export function shifted(at: Instant, years: number, secs: number): Instant {
  const moved = normalised(at.years + years, at.seconds + secs);
  return moved.years < 0 ? FORMATION : moved;
}

export function fromYears(years: number): Instant {
  const whole = Math.floor(years);
  return normalised(whole, (years - whole) * YEAR);
}

export const toSeconds = (at: Instant) => at.years * YEAR + at.seconds;
export const toYears = (at: Instant) => at.years + at.seconds / YEAR;

export function ageOf(value: EntityValue | undefined): Instant | null {
  if (!isQuantity(value) || typeof value.value !== "number") return null;
  const years = { Gyr: 1e9, Myr: 1e6, kyr: 1e3, year: 1 }[value.unit];
  if (years !== undefined) return fromYears(Math.round(value.value * years * 1e6) / 1e6);
  const secs = seconds(value);
  return secs === null ? null : normalised(0, secs);
}

export interface Calendar {
  year: number;
  day: number;
}

export const JULIAN: Calendar = { year: YEAR, day: 86400 };

export function calendarOf(planet: Entity | undefined, entities: Entity[]): Calendar {
  if (!planet) return JULIAN;
  const orbit = entities.find((e) => e.id === planet["parent_orbit"]);
  const year = seconds(orbit?.["orbital_period"]) ?? YEAR;
  const rotation = seconds(planet["rotation_period"]);
  const days = planet["days_per_year"];
  const day = typeof days === "number" && !facesStar(planet) ? year / days : (rotation ?? 86400);
  return { year, day };
}

export type Unit = "Ga" | "Ma" | "ka" | "a" | "d" | "h" | "min" | "s";
export const UNITS: Unit[] = ["Ga", "Ma", "ka", "a", "d", "h", "min", "s"];
const HALF_SHOWN = 0.0005;
const WHOLE_YEARS: Partial<Record<Unit, number>> = { Ga: 1e9, Ma: 1e6, ka: 1e3 };

export function unitSeconds(unit: Unit, calendar: Calendar): number {
  return { a: calendar.year, d: calendar.day, h: 3600, min: 60, s: 1 }[unit as "a"] ?? 0;
}

export interface Offset {
  sign: 1 | -1;
  parts: Record<Unit, number>;
}

export function offsetOf(moment: Instant, epoch: Instant, calendar: Calendar): Offset {
  const sign = compare(moment, epoch) < 0 ? -1 : 1;
  const [late, early] = sign > 0 ? [moment, epoch] : [epoch, moment];
  const gap = normalised(late.years - early.years, late.seconds - early.seconds);
  const parts = {} as Record<Unit, number>;
  let years = gap.years;
  for (const unit of ["Ga", "Ma", "ka"] as Unit[]) {
    parts[unit] = Math.floor(years / WHOLE_YEARS[unit]!);
    years -= parts[unit] * WHOLE_YEARS[unit]!;
  }
  let rest = years * YEAR + gap.seconds;
  for (const unit of ["a", "d", "h", "min"] as Unit[]) {
    parts[unit] = Math.floor((rest + HALF_SHOWN) / unitSeconds(unit, calendar));
    rest = Math.max(0, rest - parts[unit] * unitSeconds(unit, calendar));
  }
  parts.s = Math.round(rest * 1000) / 1000;
  return { sign, parts };
}

export function momentOf(epoch: Instant, offset: Offset, calendar: Calendar): Instant {
  const years = (["Ga", "Ma", "ka"] as Unit[]).reduce((sum, unit) => sum + offset.parts[unit] * WHOLE_YEARS[unit]!, 0);
  const secs = (["a", "d", "h", "min", "s"] as Unit[]).reduce((sum, unit) => sum + offset.parts[unit] * unitSeconds(unit, calendar), 0);
  return shifted(epoch, offset.sign * years, offset.sign * secs);
}

export function step(at: Instant, unit: Unit, by: number, calendar: Calendar): Instant {
  const whole = WHOLE_YEARS[unit];
  return whole ? shifted(at, by * whole, 0) : shifted(at, 0, by * unitSeconds(unit, calendar));
}

export function formatOffset(offset: Offset): string {
  const shown = UNITS.filter((unit) => offset.parts[unit] !== 0).slice(0, 2);
  if (!shown.length) return "±0";
  return (offset.sign < 0 ? "−" : "+") + shown.map((unit) => `${offset.parts[unit]} ${unit}`).join(" ");
}

export function formatAge(at: Instant): string {
  const gyr = toYears(at) / 1e9;
  return `${Number(gyr.toPrecision(6))} Ga`;
}

@Injectable({ providedIn: "root" })
export class TimeState {
  private readonly project = inject(ProjectState);
  private readonly world = inject(WorldState);
  readonly stars = signal<Record<string, StarTime>>({});
  private loadedFor: string | null = null;
  private dirty = false;

  constructor() {
    effect(() => {
      const [info, created] = [this.project.info(), this.project.created()];
      const key = info && created ? info.path : null;
      if (key === this.loadedFor) return;
      this.loadedFor = key;
      untracked(() => {
        this.stars.set({});
        if (key) request<{ stars: Record<string, StarTime> }>(URL).then(({ body }) => this.dirty || this.stars.set(body.stars), (error: Error) => this.world.failure.set(error));
      });
    });
    effect((onCleanup) => {
      const stars = this.stars();
      if (!this.dirty || !this.loadedFor) return;
      const timer = setTimeout(() => {
        this.dirty = false;
        request(URL, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ stars }) }).catch((error: Error) => this.world.failure.set(error));
      }, SAVE_MS);
      onCleanup(() => clearTimeout(timer));
    });
  }

  ageOf(starId: string): Instant {
    const star = this.world.draftEntity(starId) ?? this.world.byId().get(starId);
    return ageOf(star?.["current_age"]) ?? FORMATION;
  }

  epochOf(starId: string): Instant {
    return this.stars()[starId]?.epoch ?? FORMATION;
  }

  momentOf(starId: string): Instant {
    return this.stars()[starId]?.moment ?? this.ageOf(starId);
  }

  readonly epoch = computed(() => {
    const star = this.world.activeStar();
    return star ? this.epochOf(star.id) : FORMATION;
  });

  readonly moment = computed(() => {
    const star = this.world.activeStar();
    return star ? this.momentOf(star.id) : FORMATION;
  });

  readonly sinceEpoch = computed(() => {
    const [moment, epoch] = [this.moment(), this.epoch()];
    return (moment.years - epoch.years) * YEAR + moment.seconds - epoch.seconds;
  });

  setMoment(starId: string, moment: Instant): void {
    if (compare(moment, this.momentOf(starId)) === 0) return;
    this.change(starId, { moment });
  }

  setEpoch(starId: string, epoch: Instant): void {
    if (compare(epoch, this.epochOf(starId)) === 0) return;
    this.change(starId, { epoch });
  }

  private change(starId: string, part: StarTime): void {
    this.dirty = true;
    this.stars.update((stars) => ({ ...stars, [starId]: { ...stars[starId], ...part } }));
  }
}
