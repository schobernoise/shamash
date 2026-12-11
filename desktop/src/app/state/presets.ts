export interface Preset {
  key: string;
  name: string;
  line: string;
}

export const PRESETS: Preset[] = [
  { key: "desert", name: "Desert planet", line: "Hot and dry, two thirds land" },
  { key: "hothouse", name: "Hothouse planet", line: "Like Venus, its oceans boiled off" },
  { key: "ice", name: "Ice planet", line: "A snowball, ice from pole to pole" },
  { key: "ocean", name: "Ocean planet", line: "Islands in a world ocean" },
  { key: "jungle", name: "Jungle planet", line: "Hot and wet, rainforest around the equator" },
];
