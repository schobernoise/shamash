import { computed, inject, resource, type Signal } from "@angular/core";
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
}

export function lensData<T>(lens: string, entityId: Signal<string | null>) {
  const world = inject(WorldState);
  const data = resource({
    params: () => {
      const [snapshot, id] = [world.snapshot(), entityId()];
      return snapshot && id ? { envelope: toDraft(snapshot), id } : undefined;
    },
    loader: async ({ params }) =>
      (
        await request<T>(`/v1/world:lens?entity_id=${encodeURIComponent(params.id)}&lens=${lens}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(params.envelope),
        })
      ).body,
  });
  return computed(() => (data.hasValue() ? data.value() : null));
}
