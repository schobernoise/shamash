type Position = number[];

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
