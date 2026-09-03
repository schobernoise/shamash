/**
 * The per-type tabs. Every one of them is the same component with a different
 * type name, which is the payoff for driving panels from the generated schema
 * rather than writing a form per model.
 */
import { useDraft } from "../state/store";
import { useWorld } from "../state/WorldContext";
import { EntityPanel } from "../components/EntityPanel";
import { OrbitDiagram } from "../components/OrbitDiagram";
import { ErrorBanner } from "../components/ErrorBanner";

export function TypeTab({ types, wide }: { types: string[]; wide?: boolean }) {
  const { byType, errorKeys, entities: allEntities } = useWorld();
  const draft = useDraft((s) => s.draft);
  const draftById = new Map(
    (draft?.world.entities ?? []).map((entity) => [entity.id, entity]),
  );

  const entities = types.flatMap((type) => byType.get(type) ?? []);
  const missing = types.filter((type) => !(byType.get(type)?.length ?? 0));

  return (
    <>
      <ErrorBanner />
      <div className={wide ? "grid wide" : "grid"}>
        {entities.map((entity) => (
          <EntityPanel
            key={entity.id}
            entity={entity}
            draftEntity={draftById.get(entity.id)}
            errorKeys={errorKeys}
            entities={allEntities}
          />
        ))}
        {missing.map((type) => (
          <section className="panel" key={type}>
            <header>
              <span className="type">{type}</span>
              <span className="id">none in this world</span>
            </header>
          </section>
        ))}
      </div>
    </>
  );
}

export function OrbitsTab() {
  const { byType, byId, errorKeys, entities } = useWorld();
  const draft = useDraft((s) => s.draft);
  const draftById = new Map(
    (draft?.world.entities ?? []).map((entity) => [entity.id, entity]),
  );
  const orbits = byType.get("Orbit") ?? [];

  // Whichever body points at this orbit. Entities reference each other by id
  // and never hold a back-reference, so the occupant is found by matching
  // `parent_orbit` -- the same shape as `god.summons_companion`.
  const occupantOf = (orbitId: string) =>
    [...byId.values()].find((entity) => entity.parent_orbit === orbitId);

  return (
    <>
      <ErrorBanner />
      <div className="grid wide">
        {orbits.map((orbit) => {
          const parentId =
            typeof orbit.parent_celestial_object === "string"
              ? orbit.parent_celestial_object
              : "";
          const occupant = occupantOf(orbit.id);
          return (
            <section className="panel" key={orbit.id}>
              <header>
                <span className="type">Orbit</span>
                <span className="id">{orbit.id}</span>
                <span className="spacer" />
                <span className="id">
                  {occupant?.id ?? "—"} ↻ {parentId || "—"}
                </span>
              </header>
              <OrbitDiagram
                orbit={orbit}
                parent={byId.get(parentId)}
                body={occupant}
                entities={entities}
              />
              <EntityPanel
                bare
                entity={orbit}
                draftEntity={draftById.get(orbit.id)}
                errorKeys={errorKeys}
                entities={entities}
              />
            </section>
          );
        })}
      </div>
    </>
  );
}
