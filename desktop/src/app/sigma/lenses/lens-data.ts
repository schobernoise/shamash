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

interface Asked {
  envelope: Envelope;
  id: string;
}

export function lensData<T>(lens: string, entityId: Signal<string | null>) {
  const world = inject(WorldState);
  const asked = signal<Asked | undefined>(undefined);
  const data = resource({
    params: asked,
    loader: async ({ params }) => {
      const { body } = await request<T>(`/v1/world:lens?entity_id=${encodeURIComponent(params.id)}&lens=${lens}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(params.envelope),
      });
      return { id: params.id, body };
    },
  });
  const wanted = computed((): Asked | undefined => {
    const [snapshot, id] = [world.snapshot(), entityId()];
    return snapshot && id ? { envelope: toDraft(snapshot), id } : undefined;
  });
  effect(() => {
    if (!data.isLoading()) asked.set(wanted());
  });
  const last = linkedSignal<{ id: string; body: T } | undefined, { id: string; body: T } | undefined>({
    source: () => (data.hasValue() ? data.value() : undefined),
    computation: (next, previous) => next ?? (data.error() ? undefined : previous?.value),
  });
  return computed(() => (last()?.id === entityId() ? last()!.body : null));
}
