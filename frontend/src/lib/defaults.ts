/**
 * Pre-fill values for the creation dialogs, lifted from `default.yml`'s
 * Earth/Moon/Earth-atmosphere entries -- already-calibrated numbers (see
 * `CLAUDE.md`'s Earth baseline) rather than zeros, so a freshly created
 * Planet/Moon/Atmosphere is something worth looking at before it's tuned.
 * Only fields that need a real starting value are listed here; anything
 * absent falls back to a plain 0/"" in `CreateEntityForm`.
 */
import type { EntityValue } from "../api/types";

const PLANET: Record<string, EntityValue> = {
  mass: { value: 1.0, unit: "MEarth" },
  density: { value: 5514, unit: "kg/m³" },
  albedo_bond: 0.306,
  greenhouse_effect: 0.615,
  height_observer: { value: 1.8, unit: "m" },
  rotation_period: { value: 23.9345, unit: "h" },
  subsolar_longitude: { value: 0.0, unit: "deg" },
};

const MOON: Record<string, EntityValue> = {
  mass: { value: 1.0, unit: "MMoon" },
  density: { value: 3344, unit: "kg/m³" },
  albedo_bond: 0.11,
  albedo_gemoetric: 0.12,
};

const ATMOSPHERE: Record<string, EntityValue> = {
  atmospheric_pressure: { value: 1.0, unit: "atm" },
  atm_composition: { o_2: 20.95, co_2: 0.04, ar: 0.93, water_vapor: 0.4 },
};

const ORBIT: Record<string, EntityValue> = {
  eccentricity: 0.0167,
  inclination: { value: 0.00005, unit: "deg" },
  longitude_of_periapsis: { value: 102.94719, unit: "deg" },
};

const BY_TYPE: Record<string, Record<string, EntityValue>> = {
  Planet: PLANET,
  Moon: MOON,
  Atmosphere: ATMOSPHERE,
  Magnetosphere: {},
  Biosphere: {},
  Orbit: ORBIT,
};

export function defaultsFor(type: string): Record<string, EntityValue> {
  return BY_TYPE[type] ?? {};
}
