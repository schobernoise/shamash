import type { LayerInfo } from "../map/api";

export interface StackLayer {
  id: string;
  name: string;
  lenses: string[];
  perSnapshot: boolean;
}

export const STACK: StackLayer[] = [
  { id: "tectonics", name: "Tectonics", lenses: ["flow", "plates", "plate-continents", "seafloor-age", "crust-thickness"], perSnapshot: false },
  { id: "terrain", name: "Terrain", lenses: ["dem", "terrain-dem", "erosion-change", "continents", "areas"], perSnapshot: true },
  { id: "climate", name: "Climate", lenses: ["koppen", "temperature", "warmest-month", "coldest-month", "precipitation", "sea-ice", "currents", "winds-summer", "winds-winter"], perSnapshot: true },
  { id: "hydrology", name: "Hydrology", lenses: ["rivers", "lakes", "runoff"], perSnapshot: true },
  { id: "deserts", name: "Deserts", lenses: ["ergs", "crests"], perSnapshot: true },
  { id: "networks", name: "Networks", lenses: ["roads", "cities", "suitability", "fixed-cities"], perSnapshot: true },
  { id: "texture", name: "Texture", lenses: ["texture"], perSnapshot: true },
];

export const NOT_ON_PLANES = ["seafloor-age", "crust-thickness", "runoff"];
export const BASEMAP_PREFERENCE = ["dem", "height", "map"];

export function stackOf(layer: LayerInfo): string {
  if (layer.name === "areas" || layer.step === "erosion") return "terrain";
  return layer.step ?? "painted";
}

export function lensesOf(stack: StackLayer, layers: LayerInfo[]): LayerInfo[] {
  const mine = layers.filter((l) => stackOf(l) === stack.id);
  return stack.lenses.flatMap((name) => mine.filter((l) => l.name === name));
}

export const MERGED_INTO: Record<string, string> = { erosion: "terrain" };

export const stackIdOf = (step: string): string => MERGED_INTO[step] ?? step;

const COMMAND = /`shamash (map [a-z-]+|create)[^`]*`/g;
const COMMANDS: Record<string, string> = {
  "map plates": "Regenerate plates on Tectonics",
  "map tectonics": "Reconstruct on Tectonics",
  "map terrain": "Generate on Terrain",
  "map climate": "Generate on Climate",
  "map erosion": "Generate on Erosion",
  "map hydrology": "Generate on Hydrology",
  "map deserts": "Generate on Deserts",
  "map networks": "Generate on Networks",
  "map build": "Build… in the logo menu",
  create: "Σ's + on the body",
};

export const worded = (reason: string): string => reason.replace(COMMAND, (found, name: string) => COMMANDS[name] ?? found);
