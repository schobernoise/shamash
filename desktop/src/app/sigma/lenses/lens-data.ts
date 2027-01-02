import { computed, effect, inject, linkedSignal, resource, signal, type Signal } from "@angular/core";
import type { Envelope } from "@src/api/types";
import { WorldState, toDraft } from "../../state/world";
import { request } from "../../map/api";

export interface Seasons {
  steps: number;
  latitudes: number[];
  solar_longitude: number[];
  insolation: number[][];
  tilt: number | null;
}

export interface PlantColour {
  wavelengths_nm: number[];
  top_of_atmosphere: number[];
  surface: number[];
  photon_flux: number[];
  leaf_reflectance: number[];
}

export interface Climate {
  latitudes: number[];
  annual: number[];
  warmest: number[];
  coldest: number[];
  ice: number[];
  global_mean: number;
  land_fraction: number;
  ocean: boolean;
  open_albedo: number;
  converged: boolean;
  tilt: number | null;
  locked: boolean;
}

export interface Tides {
  start: number;
  span: number;
  moment: number;
  local_day: number | null;
  first_midnight: number | null;
  month: number | null;
  moon: string | null;
  moons: { id: string; name: string }[];
  times: number[];
  total: number[];
  bodies: { id: string; name: string; range: number; period: number | null; levels: number[] }[];
  extremes: { time: number; level: number; high: boolean }[];
  spring: number | null;
  neap: number | null;
}

export interface CalendarYear {
  year: number;
  kind: string;
  kinds: string[];
  year_start: string;
  length: number;
  months: { start: number; length: number; leap: boolean }[];
  leap: string | null;
  seasons: { key: string; day: number }[];
  new_moons: { day: number; eclipse: boolean }[];
  full_moons: { day: number; eclipse: boolean }[];
  sky: { new_moons: number; full_moons: number; solar_eclipses: number; lunar_eclipses: number };
  rule: { leaps: number; years: number; mean_year: number; target: number; off_by_one_day_in: number | null };
  offset: number;
  days_per_year: number;
  days_per_month: number | null;
  moon: string | null;
  moons: { id: string; name: string }[];
}

export interface GasLimit {
  low: number | null;
  high: number | null;
  verdict: string | null;
}

export interface Life {
  water: boolean;
  converged: boolean;
  temperature: number;
  oxygen: number;
  carbon_dioxide: number;
  rows: { kind: string; water: string; temperature: { low: number; high: number; share: number }; oxygen: GasLimit; carbon_dioxide: GasLimit }[];
}

export function lastGood<T>(planet: Signal<string | null>, body: Signal<T | null>) {
  return linkedSignal<{ planet: string | null; body: T | null }, T | null>({
    source: () => ({ planet: planet(), body: body() }),
    computation: (now, before) => now.body ?? (before?.source.planet === now.planet ? before.value : null),
  });
}

export type LensOptions = Record<string, string | number | null>;

interface Asked {
  envelope: Envelope;
  id: string;
  options: LensOptions;
}

export function lensData<T>(lens: string, entityId: Signal<string | null>) {
  return lensAnswer<T>(lens, entityId).body;
}

export function lensAnswer<T>(lens: string, entityId: Signal<string | null>, options: () => LensOptions = () => ({})) {
  const world = inject(WorldState);
  const asked = signal<Asked | undefined>(undefined);
  const data = resource({
    params: asked,
    loader: async ({ params }) => {
      const given = Object.entries(params.options).flatMap(([name, value]) => (value === null ? [] : [[name, String(value)]]));
      const { body } = await request<T>(`/v1/world:lens?${new URLSearchParams([["entity_id", params.id], ["lens", lens], ...given])}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(params.envelope),
      });
      return { id: params.id, body };
    },
  });
  const wanted = computed((): Asked | undefined => {
    const [snapshot, id] = [world.snapshot(), entityId()];
    return snapshot && id ? { envelope: toDraft(snapshot), id, options: options() } : undefined;
  });
  effect(() => {
    if (!data.isLoading()) asked.set(wanted());
  });
  const last = linkedSignal<{ id: string; body: T } | undefined, { id: string; body: T } | undefined>({
    source: () => (data.hasValue() ? data.value() : undefined),
    computation: (next, previous) => next ?? (data.error() ? undefined : previous?.value),
  });
  return {
    body: computed(() => (last()?.id === entityId() ? last()!.body : null)),
    problem: computed(() => (data.error() as Error | undefined)?.message ?? null),
  };
}
