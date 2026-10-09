import { useEffect, useState } from "react";
import { Dialog } from "./Dialog";
import { CreateEntityForm } from "./CreateEntityForm";
import { createOrbit, ApiError } from "../api/client";
import { useDraft } from "../state/store";
import { slugId, nextOrbitRadius } from "../lib/entities";
import type { Entity, EntityValue } from "../api/types";

export function CreateChildBodyDialog({
  open,
  onClose,
  bodyType,
  parentId,
  parentField,
  entities,
  defaultRadius,
}: {
  open: boolean;
  onClose: () => void;
  bodyType: "Planet" | "Moon";
  parentId: string;
  parentField: string;
  entities: Entity[];
  defaultRadius: number;
}) {
  const draft = useDraft((s) => s.draft);
  const replace = useDraft((s) => s.replace);
  const addEntity = useDraft((s) => s.addEntity);
  const [orbitId, setOrbitId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || orbitId || !draft) return;
    const newOrbitId = slugId("orbit", entities);
    createOrbit(draft, {
      parentId,
      orbitId: newOrbitId,
      semiMajorAxis: nextOrbitRadius(parentId, entities, defaultRadius),
      strategy: "add",
    })
      .then((result) => {
        replace(result);
        setOrbitId(newOrbitId);
      })
      .catch((err) => setError((err as ApiError)?.message ?? String(err)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  function close() {
    setOrbitId(null);
    setError(null);
    onClose();
  }

  const presetFields: Record<string, EntityValue> = orbitId
    ? { [parentField]: parentId, parent_orbit: orbitId }
    : {};

  return (
    <Dialog open={open} onClose={close} title={`New ${bodyType}`}>
      {error ? <div className="banner">{error}</div> : null}
      {!orbitId && !error ? <p className="dialog-hint">creating its orbit…</p> : null}
      {orbitId ? (
        <CreateEntityForm
          type={bodyType}
          presetFields={presetFields}
          existingId={slugId(bodyType, entities)}
          onCreate={(entity) => {
            addEntity(entity);
            close();
          }}
          onCancel={close}
        />
      ) : null}
    </Dialog>
  );
}
