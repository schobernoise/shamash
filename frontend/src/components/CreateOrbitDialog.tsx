/**
 * The standalone "+ Orbit" flow: create one orbit around `parentId`, with
 * the collision handling `changes.md` and the README's collision spec
 * both ask for.
 *
 * Composite flows ("+ Planet" on a Star, "+ Moon" on a Planet) don't use
 * this -- they call `createOrbit` directly with `strategy: "add"`, since
 * "append one more slot" is unambiguous there. This dialog is for the case
 * where the user is managing orbits on purpose and a real choice exists:
 * one existing orbit offers "use as first" (add) vs "wipe and recreate"
 * (reuse_first); more than one offers "add" vs "regenerate" (respace all,
 * reusing ids).
 */
import { useState } from "react";
import { Dialog } from "./Dialog";
import { NumInput } from "./values";
import { createOrbit, ApiError } from "../api/client";
import { useDraft } from "../state/store";
import { slugId, nextOrbitRadius } from "../lib/entities";
import type { Entity } from "../api/types";

export function CreateOrbitDialog({
  open,
  onClose,
  parentId,
  parentLabel,
  entities,
  defaultRadius,
}: {
  open: boolean;
  onClose: () => void;
  parentId: string;
  parentLabel: string;
  entities: Entity[];
  /** Metres, used only when this parent has no orbits yet. */
  defaultRadius: number;
}) {
  const draft = useDraft((s) => s.draft);
  const replace = useDraft((s) => s.replace);
  const [orbitId, setOrbitId] = useState(() => slugId("orbit", entities));
  const [semiMajorAxis, setSemiMajorAxis] = useState(() =>
    nextOrbitRadius(parentId, entities, defaultRadius),
  );
  const [collision, setCollision] = useState<string[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(strategy?: "add" | "reuse_first" | "regenerate") {
    if (!draft) return;
    setBusy(true);
    setError(null);
    try {
      const result = await createOrbit(draft, {
        parentId,
        orbitId,
        semiMajorAxis,
        strategy,
      });
      replace(result);
      setCollision(null);
      close();
    } catch (err) {
      const api = err as ApiError;
      if (api?.code === "ORBIT_COLLISION") {
        setCollision((api.details.existing_orbit_ids as string[]) ?? []);
      } else {
        setError(api?.message ?? String(err));
      }
    } finally {
      setBusy(false);
    }
  }

  function close() {
    setCollision(null);
    setError(null);
    onClose();
  }

  return (
    <Dialog open={open} onClose={close} title={`New orbit around ${parentLabel}`}>
      {collision ? (
        <div className="rows">
          <div className="banner">
            {parentLabel} already has {collision.length} orbit
            {collision.length === 1 ? "" : "s"}: {collision.join(", ")}.
          </div>
          {collision.length === 1 ? (
            <>
              <button className="btn" disabled={busy} onClick={() => submit("add")}>
                use this as first orbit, add the new one
              </button>
              <button className="btn" disabled={busy} onClick={() => submit("reuse_first")}>
                wipe it and recreate as the first orbit
              </button>
            </>
          ) : (
            <>
              <button className="btn" disabled={busy} onClick={() => submit("add")}>
                add as another orbit
              </button>
              <button className="btn" disabled={busy} onClick={() => submit("regenerate")}>
                regenerate existing orbits, reusing ids
              </button>
            </>
          )}
        </div>
      ) : (
        <div className="rows">
          <div className="row req">
            <span className="k">id</span>
            <span className="v">
              <input
                className="txt"
                value={orbitId}
                onChange={(event) => setOrbitId(event.target.value)}
              />
            </span>
            <span className="u" />
          </div>
          <div className="row req">
            <span className="k">semi major axis</span>
            <span className="v">
              <NumInput value={semiMajorAxis} onCommit={setSemiMajorAxis} />
            </span>
            <span className="u">m</span>
          </div>
          {error ? <div className="banner">{error}</div> : null}
          <div className="dialog-actions">
            <button className="btn" disabled={busy || !orbitId.trim()} onClick={() => submit()}>
              {busy ? "creating…" : "create"}
            </button>
            <button className="btn" onClick={close}>
              cancel
            </button>
          </div>
        </div>
      )}
    </Dialog>
  );
}
