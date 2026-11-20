import type { LayerInfo } from "../map/api";

export interface StackLayer {
  id: string;
  name: string;
  lenses: string[];
  variants: boolean;
}

export const STACK: StackLayer[] = [
  { id: "tectonics", name: "Tectonics", lenses: ["flow", "plates", "plate-continents"], variants: false },
  { id: "terrain", name: "Terrain", lenses: ["dem", "continents", "areas"], variants: true },
  { id: "climate", name: "Climate", lenses: ["koppen", "temperature", "precipitation", "currents", "winds-summer", "winds-winter"], variants: true },
  { id: "erosion", name: "Erosion", lenses: ["dem"], variants: true },
  { id: "hydrology", name: "Hydrology", lenses: ["rivers", "lakes"], variants: true },
  { id: "deserts", name: "Deserts", lenses: ["ergs", "crests"], variants: true },
  { id: "networks", name: "Networks", lenses: ["roads", "cities", "suitability", "fixed-cities"], variants: true },
  { id: "texture", name: "Texture", lenses: ["texture"], variants: true },
  { id: "painted", name: "Painted", lenses: ["map", "height", "water", "night", "clouds"], variants: false },
];

export const BASEMAP_PREFERENCE = ["dem", "height", "map"];

export function stackOf(layer: LayerInfo): string {
  if (layer.name === "areas") return "terrain";
  return layer.step ?? "painted";
}

export function lensesOf(stack: StackLayer, layers: LayerInfo[]): LayerInfo[] {
  const mine = layers.filter((l) => stackOf(l) === stack.id);
  return stack.lenses.flatMap((name) => mine.filter((l) => l.name === name));
}
