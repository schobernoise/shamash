/**
 * A big swatch is the honest way to show a colour that a whole modelling
 * pipeline exists to produce. Originally local to `Overview.tsx`
 * (`star_color`, `plant_color`); shared here so `EntityPanel` can use the
 * same rendering for a Planet/Moon's Sky Color.
 */
import { ReadRow } from "./values";
import type { Entity } from "../api/types";
import { isColorPair } from "../api/types";

export function ColorCard({
  entity,
  keyName,
  title,
}: {
  entity: Entity | undefined;
  keyName: string;
  title: string;
}) {
  const value = entity?.[keyName];
  if (!isColorPair(value)) return null;
  return (
    <section className="panel">
      <header>
        <span className="type">{title}</span>
        <span className="id">{entity?.id}</span>
      </header>
      <div style={{ display: "flex", alignItems: "stretch", gap: 0 }}>
        <div style={{ background: value[1], width: 84, minHeight: 62 }} />
        <div className="rows" style={{ flex: 1 }}>
          <ReadRow name={keyName} type={entity?.type} value={value} computed />
          <ReadRow name="rgb" value={value[0]} computed />
        </div>
      </div>
    </section>
  );
}
