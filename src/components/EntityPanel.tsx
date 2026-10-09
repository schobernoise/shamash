import { useState } from "react";
import { fieldsOf, computedOf } from "../api/generated/entities";
import type { Entity } from "../api/types";
import { EditRow, ReadRow, ScoreRow } from "./values";
import { ColorCard } from "./ColorCard";
import { CreateOrbitDialog } from "./CreateOrbitDialog";
import { CreateChildBodyDialog } from "./CreateChildBodyDialog";
import { CreateEntityForm } from "./CreateEntityForm";
import { Dialog } from "./Dialog";
import { useDraft } from "../state/store";
import { atmosphereOf } from "../lib/colors";
import { companionOf, slugId } from "../lib/entities";

const SCORES = new Set(["habitability", "photon_availability"]);

const STAR_ORBIT_DEFAULT_RADIUS = 1.496e11;
const PLANET_ORBIT_DEFAULT_RADIUS = 3.844e8;

const PLANET_COMPANIONS: { type: string; label: string }[] = [
  { type: "Atmosphere", label: "+ Atmosphere" },
  { type: "Magnetosphere", label: "+ Magnetosphere" },
  { type: "Biosphere", label: "+ Biosphere" },
];

interface Props {
  entity: Entity | undefined;
  draftEntity: Entity | undefined;
  errorKeys: ReadonlySet<string>;
  entities?: Entity[];
  inputsOnly?: boolean;
  title?: string;
  bare?: boolean;
}

export function EntityPanel({
  entity,
  draftEntity,
  errorKeys,
  entities,
  inputsOnly,
  title,
  bare,
}: Props) {
  const setField = useDraft((s) => s.setField);
  const setQuantity = useDraft((s) => s.setQuantity);
  const setListItem = useDraft((s) => s.setListItem);
  const setMapEntry = useDraft((s) => s.setMapEntry);
  const addEntity = useDraft((s) => s.addEntity);

  const [createOrbitOpen, setCreateOrbitOpen] = useState(false);
  const [createChildOpen, setCreateChildOpen] = useState<"Planet" | "Moon" | null>(null);
  const [createCompanion, setCreateCompanion] = useState<string | null>(null);

  const type = draftEntity?.type ?? entity?.type;
  const id = draftEntity?.id ?? entity?.id;
  if (!type || !id) return null;

  const fields = fieldsOf(type);
  const computed = computedOf(type);
  const unavailable = entity?._unavailable ?? {};
  const all = entities ?? [];
  const skyAtmosphere =
    type === "Planet" || type === "Moon" ? atmosphereOf(id, all) : undefined;

  const body = (
    <>
      {bare ? null : (
        <header>
          <span className="type">{title ?? type}</span>
          <span className="id">{id}</span>
          <span className="spacer" />
          {typeof entity?.name === "string" && entity.name ? (
            <span className="id">{entity.name}</span>
          ) : null}
        </header>
      )}

      {bare ? null : (
        <div className="create-bar">
          {type === "Star" ? (
            <>
              <button className="btn" onClick={() => setCreateOrbitOpen(true)}>
                + Orbit
              </button>
              <button className="btn" onClick={() => setCreateChildOpen("Planet")}>
                + Planet
              </button>
            </>
          ) : null}
          {type === "Planet" ? (
            <>
              <button className="btn" onClick={() => setCreateOrbitOpen(true)}>
                + Orbit
              </button>
              <button className="btn" onClick={() => setCreateChildOpen("Moon")}>
                + Moon
              </button>
              {PLANET_COMPANIONS.map(({ type: companionType, label }) => (
                <button
                  key={companionType}
                  className="btn"
                  disabled={Boolean(companionOf(id, all, companionType))}
                  onClick={() => setCreateCompanion(companionType)}
                >
                  {label}
                </button>
              ))}
            </>
          ) : null}
        </div>
      )}

      {skyAtmosphere ? (
        <ColorCard entity={skyAtmosphere} keyName="sky_color" title="Sky Color" />
      ) : null}

      <div className="section-label">input</div>
      <div className="rows">
        {fields.map((spec) => {
          const value = draftEntity?.[spec.name] ?? entity?.[spec.name] ?? null;
          const key = `${id}.${spec.name}`;
          return (
            <EditRow
              key={spec.name}
              name={spec.name}
              type={type}
              value={value}
              required={spec.required}
              dimension={spec.dimension}
              exportUnit={spec.export_unit}
              errored={errorKeys.has(key)}
              onNumber={(n) =>
                spec.dimension
                  ? setQuantity(id, spec.name, n)
                  : setField(id, spec.name, n)
              }
              onText={(s) => setField(id, spec.name, s)}
              onValue={(v) => setField(id, spec.name, v)}
              onListItem={(index, n) => setListItem(id, spec.name, index, n)}
              onMapEntry={(mapKey, n) => setMapEntry(id, spec.name, mapKey, n)}
            />
          );
        })}
      </div>

      {inputsOnly ? null : (
        <>
          <div className="section-label">computed</div>
          <div className="rows">
            {computed.map((spec) =>
              SCORES.has(spec.name) ? (
                <ScoreRow
                  key={spec.name}
                  name={spec.name}
                  value={entity?.[spec.name]}
                  type={type}
                />
              ) : (
                <ReadRow
                  key={spec.name}
                  name={spec.name}
                  type={type}
                  entityId={id}
                  value={entity?.[spec.name]}
                  computed
                  unavailable={unavailable[spec.name]}
                />
              ),
            )}
          </div>
        </>
      )}

      {bare ? null : (
        <>
          <CreateOrbitDialog
            open={createOrbitOpen}
            onClose={() => setCreateOrbitOpen(false)}
            parentId={id}
            parentLabel={id}
            entities={all}
            defaultRadius={
              type === "Star" ? STAR_ORBIT_DEFAULT_RADIUS : PLANET_ORBIT_DEFAULT_RADIUS
            }
          />
          {createChildOpen ? (
            <CreateChildBodyDialog
              open={Boolean(createChildOpen)}
              onClose={() => setCreateChildOpen(null)}
              bodyType={createChildOpen}
              parentId={id}
              parentField={createChildOpen === "Planet" ? "parent_star" : "parent_planet"}
              entities={all}
              defaultRadius={
                createChildOpen === "Planet"
                  ? STAR_ORBIT_DEFAULT_RADIUS
                  : PLANET_ORBIT_DEFAULT_RADIUS
              }
            />
          ) : null}
          {createCompanion ? (
            <Dialog
              open={Boolean(createCompanion)}
              onClose={() => setCreateCompanion(null)}
              title={`New ${createCompanion}`}
            >
              <CreateEntityForm
                type={createCompanion}
                presetFields={{ parent_moon_or_planet: id }}
                existingId={slugId(createCompanion, all)}
                onCreate={(newEntity) => {
                  addEntity(newEntity);
                  setCreateCompanion(null);
                }}
                onCancel={() => setCreateCompanion(null)}
              />
            </Dialog>
          ) : null}
        </>
      )}
    </>
  );

  return bare ? body : <section className="panel">{body}</section>;
}
