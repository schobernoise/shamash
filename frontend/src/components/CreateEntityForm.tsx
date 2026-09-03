/**
 * A generic "fill in the required fields" form for creating one new
 * entity of `type`.
 *
 * Driven by the same generated schema `EntityPanel`/`EditRow` already use,
 * so it needs no per-type form code: `requiredFields(type)` says what has
 * to be collected, `fieldsOf(type)` supplies each field's unit for
 * display, and `defaultsFor(type)` pre-fills realistic starting numbers
 * rather than zeros. Fields whose value isn't a plain number/string/
 * Quantity (just `atm_composition` today) are left at their default and
 * skipped in the form -- they're editable the normal way once the entity
 * exists, via `EditRow`'s map editor.
 */
import { useState } from "react";
import type { ReactNode } from "react";
import { fieldsOf, requiredFields } from "../api/generated/entities";
import type { Entity, EntityValue } from "../api/types";
import { isQuantity } from "../api/types";
import { labelOf } from "../lib/format";
import { defaultsFor } from "../lib/defaults";
import { NumInput, TextInput } from "./values";

function startingValue(type: string, name: string): EntityValue {
  const preset = defaultsFor(type)[name];
  if (preset !== undefined) return preset;
  const spec = fieldsOf(type).find((f) => f.name === name);
  return spec?.dimension ? { value: 0, unit: spec.export_unit ?? "" } : "";
}

export function CreateEntityForm({
  type,
  presetFields,
  existingId,
  onCreate,
  onCancel,
}: {
  type: string;
  /** Parent ids (and anything else fixed by the caller) -- not shown as
   *  editable fields even if they happen to be required. */
  presetFields: Record<string, EntityValue>;
  existingId: string;
  onCreate: (entity: Entity) => void;
  onCancel: () => void;
}) {
  const editable = requiredFields(type).filter((name) => !(name in presetFields));
  const [id, setId] = useState(existingId);
  const [values, setValues] = useState<Record<string, EntityValue>>(() => {
    const initial: Record<string, EntityValue> = {};
    for (const name of editable) initial[name] = startingValue(type, name);
    return initial;
  });

  function set(name: string, value: EntityValue) {
    setValues((v) => ({ ...v, [name]: value }));
  }

  function submit() {
    onCreate({ type, id, ...presetFields, ...values } as Entity);
  }

  return (
    <div className="rows">
      <div className="row req">
        <span className="k">id</span>
        <span className="v">
          <TextInput value={id} onCommit={setId} />
        </span>
        <span className="u" />
      </div>
      {editable.map((name) => {
        const value = values[name];
        const spec = fieldsOf(type).find((f) => f.name === name);
        let control: ReactNode;
        if (isQuantity(value) && typeof value.value === "number") {
          control = (
            <NumInput
              value={value.value}
              onCommit={(n) => set(name, { ...value, value: n })}
            />
          );
        } else if (typeof value === "number") {
          control = <NumInput value={value} onCommit={(n) => set(name, n)} />;
        } else if (typeof value === "string") {
          control = <TextInput value={value} onCommit={(s) => set(name, s)} />;
        } else {
          // A plain record (atm_composition): kept at its default, edited
          // after creation like any other field.
          return null;
        }
        return (
          <div className="row req" key={name}>
            <span className="k">{labelOf(name)}</span>
            <span className="v">{control}</span>
            <span className="u">{spec?.export_unit ?? ""}</span>
          </div>
        );
      })}
      <div className="dialog-actions">
        <button className="btn" onClick={submit} disabled={!id.trim()}>
          create
        </button>
        <button className="btn" onClick={onCancel}>
          cancel
        </button>
      </div>
    </div>
  );
}
