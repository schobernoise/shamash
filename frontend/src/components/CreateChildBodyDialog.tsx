/**
 * The composite "+ Planet" (on a Star) / "+ Moon" (on a Planet) flow.
 *
 * A Planet/Moon can't exist without an orbit (`parent_orbit` is required),
 * so this creates one first -- always with `strategy: "add"`, since
 * "append one more slot for the body I'm about to create" is unambiguous
 * and doesn't need the standalone `CreateOrbitDialog`'s collision prompt
 * -- then hands off to `CreateEntityForm` for the body's own fields, with
 * the new orbit's id and the parent id preset.
 */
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
  /** "parent_star" for a Planet, "parent_planet" for a Moon. */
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
    // Runs once per time the dialog opens -- `orbitId` guards re-entry, not
    // a dependency to react to.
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
