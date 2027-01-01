import type { FeatureLike } from "ol/Feature";
import { LineString, MultiLineString, MultiPolygon, Point, Polygon } from "ol/geom";
import { asArray } from "ol/color";
import { Circle, Fill, Stroke, Style, Text } from "ol/style";

export interface Tokens {
  ink: string;
  inkDim: string;
  hair: string;
  hairStrong: string;
  ground: string;
  tectonics: string;
  atmosphere: string;
  hydrosphere: string;
  foundation: string;
}

export const GENERATED_COLOUR: Record<string, keyof Tokens> = {
  flow: "tectonics",
  currents: "hydrosphere",
  "winds-summer": "atmosphere",
  "winds-winter": "atmosphere",
};

export const PX_PER_MM = 96 / 25.4;

export interface Kind {
  name: string;
  colour: string;
  mm?: number;
  dashed?: boolean;
}

export const KINDS: Record<string, Kind[]> = {
  rivers: [{ name: "rivers", colour: "#2e5ca0", mm: 0.12 }],
  lakes: [
    { name: "lake", colour: "#2e5ca0" },
    { name: "terminal lake", colour: "#568cbe" },
    { name: "salt flat", colour: "#ece2c8" },
  ],
  ergs: [
    { name: "transverse", colour: "rgba(224, 184, 96, 0.43)" },
    { name: "linear", colour: "rgba(214, 150, 70, 0.43)" },
    { name: "star", colour: "rgba(190, 110, 60, 0.43)" },
  ],
  crests: [{ name: "crests", colour: "#78501e", mm: 0.2 }],
  roads: [
    { name: "highway", colour: "#8a2a1a", mm: 1 },
    { name: "road", colour: "#a0522d", mm: 0.6 },
    { name: "track", colour: "#8a6a4a", mm: 0.3 },
    { name: "lane", colour: "#2a5a9a", mm: 0.4, dashed: true },
  ],
  cities: [{ name: "cities", colour: "#f0e0c0" }],
};
const KIND_PROPERTY: Record<string, string> = { lakes: "kind", ergs: "dune_type", roads: "class" };
const ERG_OUTLINE = new Stroke({ color: "#8c6428", width: 0.3 * PX_PER_MM });
const CITY_INK = "#402010";
const CITY_MM = { least: 1, grown: 6 };

const ARROWS = ["flow", "currents", "winds-summer", "winds-winter"];
const BARB_PX = 5;
const BARB_ANGLE = Math.PI / 7;
const LEADER_PX = 14;
const SHELF_PX = 70;
const MICRO_FONT = '300 10px "IBM Plex Mono", monospace';

export function readTokens(): Tokens {
  const css = getComputedStyle(document.documentElement);
  const token = (name: string) => css.getPropertyValue(name).trim();
  return {
    ink: token("--ink"),
    inkDim: token("--ink-dim"),
    hair: token("--hair"),
    hairStrong: token("--hair-strong"),
    ground: token("--ground"),
    tectonics: token("--m-tectonics"),
    atmosphere: token("--m-atmosphere"),
    hydrosphere: token("--m-hydrosphere"),
    foundation: token("--m-foundation"),
  };
}

function anchorOf(feature: FeatureLike): number[] | null {
  const geometry = feature.getGeometry();
  if (geometry instanceof Point) return geometry.getCoordinates();
  if (geometry instanceof Polygon) return geometry.getInteriorPoint().getCoordinates();
  if (geometry instanceof MultiPolygon) {
    const points = geometry.getInteriorPoints().getCoordinates();
    return points.length ? points[0] : null;
  }
  return null;
}

function leaderLabel(anchor: number[], text: string, colour: string, resolution: number): Style[] {
  const [x, y] = anchor;
  const bend = [x + LEADER_PX * resolution, y + LEADER_PX * resolution];
  const end = [bend[0] + SHELF_PX * resolution, bend[1]];
  return [
    new Style({ geometry: new LineString([anchor, bend, end]), stroke: new Stroke({ color: colour, width: 1 }) }),
    new Style({
      geometry: new Point(bend),
      text: new Text({
        text: text.toUpperCase(),
        font: MICRO_FONT,
        fill: new Fill({ color: colour }),
        textAlign: "left",
        textBaseline: "bottom",
        offsetX: 2,
        offsetY: -3,
      }),
    }),
  ];
}

export function labelOf(layer: string, feature: FeatureLike): string {
  const properties = feature.getProperties();
  const name = properties["name"] ?? "";
  if (layer === "plates") return `${properties["plate_id"] ?? ""} ${name}`.trim();
  if (layer === "areas") return `${feature.getId() ?? ""} ${name}`.trim();
  return String(name);
}

export function drawingStyle(tokens: () => Tokens, layer: string) {
  return (feature: FeatureLike, resolution: number): Style[] => {
    const t = tokens();
    const colour = t.ink;
    const shape = new Style({
      stroke: new Stroke({ color: colour, width: 1, lineDash: layer === "areas" ? [4, 4] : undefined }),
      fill: new Fill({ color: "rgba(0,0,0,0)" }),
      image: new Circle({ radius: 3, fill: new Fill({ color: colour }), stroke: new Stroke({ color: t.ground, width: 1 }) }),
    });
    const anchor = anchorOf(feature);
    const label = labelOf(layer, feature);
    return anchor && label ? [shape, ...leaderLabel(anchor, label, colour, resolution)] : [shape];
  };
}

function kindStyle(layer: string, { colour, mm, dashed }: Kind, times: number): Style {
  if (!mm) return new Style({ fill: new Fill({ color: colour }), stroke: layer === "ergs" ? ERG_OUTLINE : undefined });
  const width = mm * times * PX_PER_MM;
  return new Style({ stroke: new Stroke({ color: colour, width, lineDash: dashed ? [4 * width, 2 * width] : undefined, lineCap: dashed ? "butt" : "round" }) });
}

export const cityName = ({ name, rank }: { name: string | null; rank: number }) => name ?? `city ${rank}`;

function cityStyle(city: FeatureLike, largest: number): Style {
  const radius = ((CITY_MM.least + CITY_MM.grown * Math.sqrt(city.get("population") / largest)) * PX_PER_MM) / 2;
  const colour = KINDS["cities"][0].colour;
  return new Style({
    image: new Circle({ radius, fill: new Fill({ color: colour }), stroke: new Stroke({ color: CITY_INK, width: 1 }), declutterMode: "none" }),
    text: new Text({
      text: cityName({ name: city.get("name"), rank: city.get("rank") }),
      font: MICRO_FONT,
      fill: new Fill({ color: CITY_INK }),
      stroke: new Stroke({ color: colour, width: 3 }),
      textAlign: "left",
      offsetX: radius + 3,
    }),
  });
}

export function generatedStyle(tokens: () => Tokens, layer: string, largestCity: () => number) {
  const kinds = KINDS[layer];
  const styles = new Map<string, Style>();
  const styleOf = (feature: FeatureLike): Style => {
    const [name, order] = [feature.get(KIND_PROPERTY[layer]), feature.get("order") ?? 1];
    const key = `${name}/${order}`;
    if (!styles.has(key)) styles.set(key, kindStyle(layer, kinds.find((kind) => kind.name === name) ?? kinds[0], order));
    return styles.get(key)!;
  };
  if (layer === "cities") return (feature: FeatureLike): Style[] => [cityStyle(feature, largestCity())];
  if (kinds) return (feature: FeatureLike): Style[] => [styleOf(feature)];
  return (feature: FeatureLike, resolution: number): Style[] => {
    const t = tokens();
    const colour = t[GENERATED_COLOUR[layer] ?? "hairStrong"];
    const stroke = new Stroke({ color: colour, width: 1 });
    const shape = new Style({
      stroke,
      fill: new Fill({ color: "rgba(0,0,0,0)" }),
      image: new Circle({ radius: 1.5, fill: new Fill({ color: colour }) }),
    });
    const line = feature.getGeometry();
    return ARROWS.includes(layer) && line instanceof LineString ? [shape, new Style({ geometry: arrowhead(line, resolution), stroke })] : [shape];
  };
}

function arrowhead(line: LineString, resolution: number): MultiLineString {
  const [[x0, y0], [x1, y1]] = [line.getFirstCoordinate(), line.getLastCoordinate()];
  const length = Math.min(BARB_PX * resolution, Math.hypot(x1 - x0, y1 - y0) / 2);
  const back = Math.atan2(y0 - y1, x0 - x1);
  return new MultiLineString([-BARB_ANGLE, BARB_ANGLE].map((turn) => [[x1 + length * Math.cos(back + turn), y1 + length * Math.sin(back + turn)], [x1, y1]]));
}

const GOLDEN_ANGLE = 137.508;

export function frameStyle(tokens: () => Tokens, colour: keyof Tokens, filled: boolean) {
  return (feature: FeatureLike): Style => {
    const t = tokens();
    const plate = feature.get("PLATEID1");
    const [r, g, b] = asArray(t[colour]);
    const fill = !filled || (colour === "tectonics" && typeof plate !== "number") ? "rgba(0,0,0,0)" : colour === "tectonics" ? `hsla(${(plate * GOLDEN_ANGLE) % 360}, 55%, 55%, 0.22)` : `rgba(${r}, ${g}, ${b}, 0.45)`;
    return new Style({ stroke: new Stroke({ color: t[colour], width: 1.2 }), fill: new Fill({ color: fill }) });
  };
}

export function wellStyle(tokens: () => Tokens) {
  return (feature: FeatureLike): Style => {
    const t = tokens();
    const colour = feature.get("kind") === "up" ? t.tectonics : t.hydrosphere;
    return new Style({
      image: new Circle({ radius: 7, fill: new Fill({ color: colour }), stroke: new Stroke({ color: t.ground, width: 2 }) }),
    });
  };
}

export function pointStyle(tokens: Tokens): Style[] {
  return [[tokens.ground, 4], [tokens.ink, 1.5]].map(([color, width]) => new Style({ image: new Circle({ radius: 6, stroke: new Stroke({ color: color as string, width: width as number }) }) }));
}

export function graticuleStroke(tokens: Tokens): Stroke {
  return new Stroke({ color: tokens.hair, width: 1, lineDash: [2, 4] });
}

export function graticuleLabel(tokens: Tokens): Text {
  return new Text({ font: MICRO_FONT, fill: new Fill({ color: tokens.inkDim }), textBaseline: "bottom" });
}
