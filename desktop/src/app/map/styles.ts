import type { FeatureLike } from "ol/Feature";
import { LineString, MultiLineString, MultiPolygon, Point, Polygon } from "ol/geom";
import { asArray } from "ol/color";
import { Circle, Fill, Stroke, Style, Text } from "ol/style";

export interface Tokens {
  ink: string;
  inkDim: string;
  hair: string;
  hairStrong: string;
  accent: string;
  ground: string;
  tectonics: string;
  atmosphere: string;
  hydrosphere: string;
  hydrosphereLight: string;
  foundation: string;
}

export const GENERATED_COLOUR: Record<string, keyof Tokens> = {
  flow: "tectonics",
  currents: "hydrosphere",
  "winds-summer": "atmosphere",
  "winds-winter": "atmosphere",
  rivers: "hydrosphere",
  lakes: "hydrosphereLight",
  ergs: "foundation",
  crests: "foundation",
  roads: "ink",
  cities: "accent",
};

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
    accent: token("--accent"),
    ground: token("--ground"),
    tectonics: token("--m-tectonics"),
    atmosphere: token("--m-atmosphere"),
    hydrosphere: token("--m-hydrosphere"),
    hydrosphereLight: token("--m-hydrosphere-light"),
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

export function generatedStyle(tokens: () => Tokens, layer: string) {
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

export function frameStyle(tokens: () => Tokens, colour: keyof Tokens, filled = false) {
  return (feature: FeatureLike): Style => {
    const t = tokens();
    const plate = feature.get("PLATEID1");
    const [r, g, b] = asArray(t[colour]);
    const fill = colour === "tectonics" && typeof plate === "number" ? `hsla(${(plate * GOLDEN_ANGLE) % 360}, 55%, 55%, 0.22)` : filled ? `rgba(${r}, ${g}, ${b}, 0.45)` : "rgba(0,0,0,0)";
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

export function graticuleStroke(tokens: Tokens): Stroke {
  return new Stroke({ color: tokens.hair, width: 1, lineDash: [2, 4] });
}

export function graticuleLabel(tokens: Tokens): Text {
  return new Text({ font: MICRO_FONT, fill: new Fill({ color: tokens.inkDim }), textBaseline: "bottom" });
}
