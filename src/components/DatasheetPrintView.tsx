import type { Entity } from "../api/types";
import { fieldsOf, computedOf } from "../api/generated/entities";
import { ReadRow } from "./values";
import { ColorCard } from "./ColorCard";
import { OrbitDiagram } from "./OrbitDiagram";
import { SystemView } from "./SystemView";
import { atmosphereOf } from "../lib/colors";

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
