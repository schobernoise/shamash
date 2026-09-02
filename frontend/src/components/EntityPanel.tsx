/**
 * One entity, as a panel: what you can set, then what that produced.
 *
 * The split is the schema's, not a layout choice -- `fields` are what a
 * request may carry and `computed` are what comes back and cannot be set, and
 * showing them in one undifferentiated list would invite editing a number that
 * the loader silently ignores.
 */
import { fieldsOf, computedOf } from "../api/generated/entities";
import type { Entity } from "../api/types";
import { EditRow, ReadRow, ScoreRow } from "./values";
import { useDraft } from "../state/store";

/** Scores that read better as a bar than as a bare float. */
const SCORES = new Set(["habitability", "photon_availability"]);

interface Props {
  /** The computed entity, from the snapshot. */
  entity: Entity | undefined;
  /** The draft entity, from the store. Absent while the first compute is in
   *  flight, in which case the panel is read-only for a moment. */
  draftEntity: Entity | undefined;
  /** `entityId.field` keys the API complained about. */
  errorKeys: ReadonlySet<string>;
  /** Hide the `computed` half, for a panel used purely as an input form. */
  inputsOnly?: boolean;
  title?: string;
  /** Render the rows without the surrounding panel chrome, for a caller that
   *  supplies its own -- the orbit tab pairs a diagram with these rows inside
   *  one panel. */
  bare?: boolean;
}

export function EntityPanel({
  entity,
  draftEntity,
  errorKeys,
  inputsOnly,
  title,
  bare,
}: Props) {
  const setField = useDraft((s) => s.setField);
  const setQuantity = useDraft((s) => s.setQuantity);
  const setListItem = useDraft((s) => s.setListItem);
  const setMapEntry = useDraft((s) => s.setMapEntry);

  const type = draftEntity?.type ?? entity?.type;
  const id = draftEntity?.id ?? entity?.id;
  if (!type || !id) return null;

  const fields = fieldsOf(type);
  const computed = computedOf(type);
  const unavailable = entity?._unavailable ?? {};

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

      <div className="section-label">input</div>
      <div className="rows">
        {fields.map((spec) => {
          const value = draftEntity?.[spec.name] ?? entity?.[spec.name] ?? null;
          const key = `${id}.${spec.name}`;
          return (
            <EditRow
              key={spec.name}
              name={spec.name}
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
                <ScoreRow key={spec.name} name={spec.name} value={entity?.[spec.name]} />
              ) : (
                <ReadRow
                  key={spec.name}
                  name={spec.name}
                  value={entity?.[spec.name]}
                  computed
                  unavailable={unavailable[spec.name]}
                />
              ),
            )}
          </div>
        </>
      )}
    </>
  );

  return bare ? body : <section className="panel">{body}</section>;
}
