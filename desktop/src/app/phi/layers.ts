import type { LayerInfo } from "../map/api";

export interface StackLayer {
  id: string;
  name: string;
  lenses: string[];
  perSnapshot: boolean;
}

export const STACK: StackLayer[] = [
  { id: "tectonics", name: "Tectonics", lenses: ["flow", "plates", "plate-continents"], perSnapshot: false },
  { id: "terrain", name: "Terrain", lenses: ["dem", "terrain-dem", "continents", "areas"], perSnapshot: true },
  { id: "climate", name: "Climate", lenses: ["koppen", "temperature", "precipitation", "currents", "winds-summer", "winds-winter"], perSnapshot: true },
  { id: "hydrology", name: "Hydrology", lenses: ["rivers", "lakes"], perSnapshot: true },
  { id: "deserts", name: "Deserts", lenses: ["ergs", "crests"], perSnapshot: true },
  { id: "networks", name: "Networks", lenses: ["roads", "cities", "suitability", "fixed-cities"], perSnapshot: true },
  { id: "texture", name: "Texture", lenses: ["texture"], perSnapshot: true },
];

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
