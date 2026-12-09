import type { Source } from "@src/api/generated/entities";
import type { Entity } from "@src/api/types";
import type { StellarObject } from "../model";

export interface Lens {
  key: string;
  name: string;
  glyph: string;
  entities: Entity[];
  fields: { inputs: string[][]; outputs: string[][] } | null;
  sources?: Source[];
}

const BERGER_1978: Source = {
  authors: "Berger",
  year: 1978,
  title: "Long-term variations of daily insolation and Quaternary climatic changes",
  link: "https://doi.org/10.1175/1520-0469(1978)035%3C2362:LTVODI%3E2.0.CO;2",
};

export function lensesOf(o: StellarObject, entities: Entity[]): Lens[] {
  const body = o.entity;
  const orbit = entities.find((e) => e.type === "Orbit" && e.id === body["parent_orbit"]);
  const companion = (type: string) => entities.find((e) => e.type === type && e["parent_moon_or_planet"] === body.id);
  if (o.kind === "belt") return [];
  if (o.kind === "star") return [{ key: "main-sequence", name: "Main sequence", glyph: "spectrum", entities: [body], fields: null }];
  if (o.kind === "moon") {
    return [
      {
        key: "tides",
        name: "Tides",
        glyph: "tides",
        entities: orbit ? [body, orbit] : [body],
        fields: {
          inputs: [["mass"], ["semi_major_axis", "eccentricity"]],
          outputs: [["main_planet_tidal_range", "main_planet_tidal_period", "main_planet_tidal_forces", "tidal_force", "months_per_year"], []],
        },
      },
    ];
  }
  const lenses: Lens[] = [
    {
      key: "seasons",
      name: "Seasons",
      glyph: "seasons",
      entities: orbit ? [body, orbit] : [body],
      fields: {
        inputs: [["axial_tilt"], ["eccentricity", "longitude_of_periapsis"]],
        outputs: [["tropic_latitude", "polar_circle_latitude", "main_star_apparent_brightness"], []],
      },
      sources: [BERGER_1978],
    },
  ];
  const biosphere = companion("Biosphere");
  if (biosphere) {
    const atmosphere = companion("Atmosphere");
    const star = entities.find((e) => e.type === "Star" && e.id === body["parent_star"]);
    const shown: [Entity | undefined, string[], string[]][] = [
      [biosphere, ["photosynthesis_type"], ["plant_color", "photon_flux_peak", "pigment_absorption_peak", "red_edge_wavelength", "photon_availability"]],
      [star, ["mass", "current_age"], []],
      [atmosphere, ["atmospheric_pressure", "atm_composition"], ["sky_color"]],
    ];
    const present = shown.filter((entry): entry is [Entity, string[], string[]] => entry[0] !== undefined);
    lenses.push({
      key: "plant-colour",
      name: "Plant color",
      glyph: "plant-colour",
      entities: present.map(([entity]) => entity),
      fields: { inputs: present.map(([, inputs]) => inputs), outputs: present.map(([, , outputs]) => outputs) },
    });
  }
  return lenses;
}
