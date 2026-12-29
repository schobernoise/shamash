import type { Control } from "./setting-control";

export const TECHNICAL = ["resolution", "area", "steps", "step"];

export const LABELS: Record<string, string> = { fresh: "Re-use/add" };

export const CONTROLS: Record<string, Record<string, Control>> = {
  tectonics: { duration: "stepper", step: "stepper", seed: "dice", resolution: "stepper", drawn: "switch" },
  terrain: { resolution: "stepper", seed: "dice", area: "dropdown", continents: "switch", fresh: "switch", clip: "switch" },
  climate: { resolution: "stepper", itcz_reach: "knob", dry_damping: "knob", rainfall: "knob", humidity: "knob", inland_scale: "knob", mixed_layer: "knob" },
  erosion: { duration: "stepper", erodibility: "knob", deposition: "knob", glacial: "knob", steps: "stepper", area: "dropdown" },
  hydrology: { river_discharge: "knob", area: "dropdown" },
  deserts: { area: "dropdown" },
  networks: { cities: "stepper", largest: "knob", zipf: "knob", spacing: "knob", seed: "dice", navigable: "knob", sea_lanes: "switch", area: "dropdown" },
  texture: { seed: "dice", noise: "knob", shading: "stepper", azimuth: "stepper", saturation: "knob" },
};
