/**
 * The world, laid out for printing.
 *
 * Read-only by construction: fields are shown with `ReadRow`, the same
 * component `EntityPanel` uses for its `computed` half, rather than
 * `EditRow` -- an exported datasheet showing editable-looking inputs would
 * be its own lie. `_unavailable` properties are left blank (an em dash via
 * `ReadRow`'s own fallback) rather than annotated: diagnostics are a
 * debugging aid for the matrix tab, not something a shared PDF should
 * surface.
 *
 * Every capturable block carries `data-pdf-section` -- `lib/pdfExport.ts`
 * rasterizes each one independently and flows them across pages, the same
 * way text would wrap, rather than screenshotting the whole sheet as one
 * tall image and forcing a single page to hold an entire world.
 */
import type { Entity } from "../api/types";
import { fieldsOf, computedOf } from "../api/generated/entities";
import { ReadRow } from "./values";
import { ColorCard } from "./ColorCard";
import { OrbitDiagram } from "./OrbitDiagram";
import { SystemView } from "./SystemView";
import { atmosphereOf } from "../lib/colors";

/** Narrative order, matching `Overview.tsx` -- orbits are handled
 *  separately below since each needs its parent/occupant looked up. */
const PRINT_ORDER = ["Star", "Planet", "Atmosphere", "Biosphere", "Magnetosphere", "Moon"];

function EntityCard({ entity, entities }: { entity: Entity; entities: Entity[] }) {
  const fields = fieldsOf(entity.type);
  const computed = computedOf(entity.type);
  const skyAtmosphere =
    entity.type === "Planet" || entity.type === "Moon"
      ? atmosphereOf(entity.id, entities)
      : undefined;

  return (
    <section className="panel pdf-card" data-pdf-section>
      <header>
        <span className="type">{entity.type}</span>
        <span className="id">{entity.id}</span>
        <span className="spacer" />
        {typeof entity.name === "string" && entity.name ? (
          <span className="id">{entity.name}</span>
        ) : null}
      </header>
      {entity.type === "Star" ? (
        <ColorCard entity={entity} keyName="star_color" title="Starlight" />
      ) : null}
      {entity.type === "Biosphere" ? (
        <ColorCard entity={entity} keyName="plant_color" title="Plant Color" />
      ) : null}
      {skyAtmosphere ? (
        <ColorCard entity={skyAtmosphere} keyName="sky_color" title="Sky Color" />
      ) : null}
      <div className="rows">
        {fields.map((spec) => (
          <ReadRow
            key={spec.name}
            name={spec.name}
            type={entity.type}
            entityId={entity.id}
            value={entity[spec.name]}
            required={spec.required}
          />
        ))}
        {computed.map((spec) => (
          <ReadRow
            key={spec.name}
            name={spec.name}
            type={entity.type}
            entityId={entity.id}
            value={entity[spec.name]}
            computed
          />
        ))}
      </div>
    </section>
  );
}

function OrbitCard({
  orbit,
  parent,
  body,
  entities,
}: {
  orbit: Entity;
  parent: Entity | undefined;
  body: Entity | undefined;
  entities: Entity[];
}) {
  return (
    <section className="panel pdf-card" data-pdf-section>
      <header>
        <span className="type">Orbit</span>
        <span className="id">{orbit.id}</span>
        <span className="spacer" />
        <span className="id">
          {body?.id ?? "—"} ↻ {parent?.id ?? "—"}
        </span>
      </header>
      <OrbitDiagram orbit={orbit} parent={parent} body={body} entities={entities} />
      <div className="rows">
        {fieldsOf("Orbit").map((spec) => (
          <ReadRow
            key={spec.name}
            name={spec.name}
            type="Orbit"
            entityId={orbit.id}
            value={orbit[spec.name]}
            required={spec.required}
          />
        ))}
        {computedOf("Orbit").map((spec) => (
          <ReadRow
            key={spec.name}
            name={spec.name}
            type="Orbit"
            entityId={orbit.id}
            value={orbit[spec.name]}
            computed
          />
        ))}
      </div>
    </section>
  );
}

export function DatasheetPrintView({
  worldName,
  entities,
}: {
  worldName: string;
  entities: Entity[];
}) {
  const byId = new Map(entities.map((e) => [e.id, e]));
  // Same direction `god.summons_companion` searches: an orbit is found by
  // whichever body's `parent_orbit` points at it, never the other way round.
  const occupantOf = (orbitId: string) =>
    entities.find((e) => e.parent_orbit === orbitId);
  const orbits = entities.filter((e) => e.type === "Orbit");

  return (
    <div className="pdf-sheet">
      <div className="pdf-title" data-pdf-section>
        <h1>{worldName || "world"}</h1>
        <p>Generated {new Date().toLocaleString()}</p>
      </div>

      <div className="pdf-diagram" data-pdf-section>
        <SystemView entities={entities} />
      </div>

      {PRINT_ORDER.flatMap((type) =>
        entities
          .filter((entity) => entity.type === type)
          .map((entity) => (
            <EntityCard key={entity.id} entity={entity} entities={entities} />
          )),
      )}

      {orbits.map((orbit) => {
        const parentId =
          typeof orbit.parent_celestial_object === "string"
            ? orbit.parent_celestial_object
            : "";
        return (
          <OrbitCard
            key={orbit.id}
            orbit={orbit}
            parent={byId.get(parentId)}
            body={occupantOf(orbit.id)}
            entities={entities}
          />
        );
      })}
    </div>
  );
}
