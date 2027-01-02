import type { Source } from "@src/api/generated/entities";
import type { Entity } from "@src/api/types";
import type { StellarObject } from "../model";

export interface Lens {
  key: string;
  name: string;
  glyph: string;
  entities: Entity[];
  fields: { inputs: string[][]; outputs: string[][] } | null;
  lead?: string;
  sources?: Source[];
}

const BERGER_1978: Source = {
  authors: "Berger",
  year: 1978,
  title: "Long-term variations of daily insolation and Quaternary climatic changes",
  link: "https://doi.org/10.1175/1520-0469(1978)035%3C2362:LTVODI%3E2.0.CO;2",
};

const NORTH_COAKLEY_1979: Source = {
  authors: "North & Coakley",
  year: 1979,
  title: "Differences between seasonal and mean annual energy balance model calculations of climate and climate sensitivity",
  link: "https://doi.org/10.1175/1520-0469(1979)036%3C1189:DAOSCM%3E2.0.CO;2",
};

const KASPI_SHOWMAN_2015: Source = {
  authors: "Kaspi & Showman",
  year: 2015,
  title: "Atmospheric dynamics of terrestrial exoplanets over a wide range of orbital and atmospheric parameters",
  link: "https://arxiv.org/abs/1407.6349",
};

const HAQQ_MISRA_2026: Source = {
  authors: "Haqq-Misra",
  year: 2026,
  title: "Exploring TRAPPIST-1 Climate States with an Energy Balance Model",
  link: "https://doi.org/10.33232/001c.165290",
};

const WORLDBUILDING_PASTA_2024: Source = {
  authors: "Worldbuilding Pasta",
  year: 2024,
  title: "Hurried thoughts: multiple moon tides",
  link: "https://worldbuildingpasta.blogspot.com/2024/05/hurried-thoughts-multiple-moon-tides.html",
};

const REINGOLD_DERSHOWITZ_2018: Source = {
  authors: "Reingold & Dershowitz",
  year: 2018,
  title: "Calendrical Calculations",
  link: "https://doi.org/10.1017/9781107415058",
};

const CLARKE_2014: Source = {
  authors: "Clarke",
  year: 2014,
  title: "The thermal limits to life on Earth",
  link: "https://doi.org/10.1017/S1473550413000438",
};

const SILVA_2017: Source = {
  authors: "Silva et al.",
  year: 2017,
  title: "From climate models to planetary habitability: temperature constraints for complex life",
  link: "https://arxiv.org/abs/1604.08864",
};

const MILLS_2014: Source = {
  authors: "Mills et al.",
  year: 2014,
  title: "Oxygen requirements of the earliest animals",
  link: "https://doi.org/10.1073/pnas.1400547111",
};

const NIOSH_2004: Source = {
  authors: "NIOSH",
  year: 2004,
  title: "NIOSH Respirator Selection Logic",
  link: "https://www.cdc.gov/niosh/docs/2005-100/",
};

const NASA_2023: Source = {
  authors: "NASA",
  year: 2023,
  title: "Habitable Atmosphere, technical brief OCHMO-TB-003",
  link: "https://www.nasa.gov/wp-content/uploads/2023/12/ochmo-tb-003-habitable-atmosphere.pdf",
};

const SCHWIETERMAN_2019: Source = {
  authors: "Schwieterman et al.",
  year: 2019,
  title: "A Limited Habitable Zone for Complex Life",
  link: "https://arxiv.org/abs/1902.04720",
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
        lead: "tidal_range_on_planet",
        fields: {
          inputs: [["mass"], ["semi_major_axis", "eccentricity"]],
          outputs: [["tidal_range_on_planet", "main_planet_tidal_period", "main_planet_tidal_forces", "tidal_force_on_planet", "months_per_year"], []],
        },
        sources: [WORLDBUILDING_PASTA_2024],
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
  const star = entities.find((e) => e.type === "Star" && e.id === body["parent_star"]);
  const climate: [Entity | undefined, string[], string[]][] = [
    [body, ["albedo_bond", "axial_tilt", "rotation_period"], ["surface_temperature", "greenhouse_effect", "habitable_zone_orbit"]],
    [star, ["mass", "current_age"], ["habitable_zone"]],
    [companion("Atmosphere"), ["atmospheric_pressure", "atm_composition"], ["infrared_optical_depth"]],
    [companion("Tectonics"), ["continental_fraction"], []],
    [orbit, ["semi_major_axis", "eccentricity"], []],
  ];
  const climatePresent = climate.filter((entry): entry is [Entity, string[], string[]] => entry[0] !== undefined);
  lenses.push({
    key: "climate",
    name: "Climate",
    glyph: "climate",
    entities: climatePresent.map(([entity]) => entity),
    fields: { inputs: climatePresent.map(([, inputs]) => inputs), outputs: climatePresent.map(([, , outputs]) => outputs) },
    sources: [NORTH_COAKLEY_1979, KASPI_SHOWMAN_2015, HAQQ_MISRA_2026],
  });
  const biosphere = companion("Biosphere");
  if (biosphere) {
    const atmosphere = companion("Atmosphere");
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
    const living: [Entity | undefined, string[], string[]][] = [
      [body, ["albedo_bond"], ["habitability", "surface_temperature"]],
      [atmosphere, ["atmospheric_pressure", "atm_composition"], []],
      [orbit, ["semi_major_axis"], []],
    ];
    const livingPresent = living.filter((entry): entry is [Entity, string[], string[]] => entry[0] !== undefined);
    lenses.push({
      key: "life",
      name: "Life",
      glyph: "life",
      entities: [biosphere, ...livingPresent.map(([entity]) => entity)],
      fields: { inputs: [[], ...livingPresent.map(([, inputs]) => inputs)], outputs: [[], ...livingPresent.map(([, , outputs]) => outputs)] },
      sources: [CLARKE_2014, SILVA_2017, MILLS_2014, NIOSH_2004, NASA_2023, SCHWIETERMAN_2019],
    });
  }
  lenses.push(
    {
      key: "tides",
      name: "Tides",
      glyph: "tides",
      entities: [body],
      fields: { inputs: [["rotation_period"]], outputs: [[]] },
      sources: [WORLDBUILDING_PASTA_2024],
    },
    {
      key: "calendar",
      name: "Calendar",
      glyph: "calendar",
      entities: [body],
      fields: { inputs: [["rotation_period"]], outputs: [["days_per_year"]] },
      sources: [REINGOLD_DERSHOWITZ_2018],
    },
  );
  return lenses;
}
