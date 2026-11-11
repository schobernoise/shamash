type Position = number[];

export const WIDEST_EDGE_DEGREES = 180;

function rings(type: string, coordinates: unknown): Position[][] {
  if (type === "Polygon") return coordinates as Position[][];
  if (type === "MultiPolygon") return (coordinates as Position[][][]).flat();
  return [];
}

export function widestEdge(type: string, coordinates: unknown): number {
  let widest = 0;
  for (const ring of rings(type, coordinates)) {
    for (let i = 1; i < ring.length; i++) {
      widest = Math.max(widest, Math.abs(ring[i][0] - ring[i - 1][0]));
    }
  }
  return widest;
}

function mapPositions(coordinates: unknown, change: (p: Position) => Position): unknown {
  const nested = coordinates as unknown[];
  return typeof nested[0] === "number" ? change(nested as Position) : nested.map((c) => mapPositions(c, change));
}

export function folded(coordinates: unknown): unknown {
  return mapPositions(coordinates, ([lon, lat]) => [((((lon + 180) % 360) + 360) % 360) - 180, lat]);
}

function unwrappedRing(ring: Position[]): Position[] {
  const out: Position[] = [];
  for (const [lon, lat] of ring) {
    const previous = out.at(-1);
    let next = lon;
    if (previous) {
      while (next - previous[0] > 180) next -= 360;
      while (next - previous[0] < -180) next += 360;
    }
    out.push([next, lat]);
  }
  return out;
}

export function unwrapped(type: string, coordinates: unknown): unknown {
  if (type === "Polygon") return (coordinates as Position[][]).map(unwrappedRing);
  if (type === "MultiPolygon") return (coordinates as Position[][][]).map((p) => p.map(unwrappedRing));
  return coordinates;
}

export function asLayerGeometry(layerGeometry: string, type: string, coordinates: unknown): { type: string; coordinates: unknown } {
  if (layerGeometry === "MULTIPOLYGON" && type === "Polygon") return { type: "MultiPolygon", coordinates: [coordinates] };
  return { type, coordinates };
}
