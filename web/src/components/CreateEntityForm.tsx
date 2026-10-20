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
