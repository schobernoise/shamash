/**
 * What the app is doing, and how fast.
 *
 * The round-trip figure is not decoration: the entire architecture -- no
 * client-side physics, full recompute per edit -- is a bet that this number
 * stays small. If it stops being small, this is where that shows up first.
 */
import { useWorld } from "../state/WorldContext";
import { useDraft } from "../state/store";
import { usePreferences } from "../state/preferences";
import { buildRows } from "./MatrixTable";

export function StatusBar() {
  const { entities, computing, pending, error, roundTripMs } = useWorld();
  const diagnostics = useDraft((s) => s.diagnostics);
  const setDiagnostics = useDraft((s) => s.setDiagnostics);
  const showDescriptions = usePreferences((s) => s.showDescriptions);
  const toggleDescriptions = usePreferences((s) => s.toggleDescriptions);

  const unavailable = entities.reduce(
    (total, entity) => total + Object.keys(entity._unavailable ?? {}).length,
    0,
  );

  const state = error ? "err" : computing || pending ? "busy" : "idle";
  const label = error
    ? `${error.status} ${error.code}`
    : pending
      ? "edit pending"
      : computing
        ? "computing"
        : "idle";

  return (
    <div className="statusbar">
      <span>
        <i className={`dot ${state}`} />
        {label}
      </span>
      <span>{entities.length} entities</span>
      <span>{buildRows(entities).length} values</span>
      {unavailable > 0 ? (
        <span title="Properties that raised. Without ?diagnostics=true these are silently omitted.">
          {unavailable} unavailable
        </span>
      ) : null}
      <span className="spacer" />
      <label className="check" title="Show a property's description on hover">
        <input
          type="checkbox"
          checked={showDescriptions}
          onChange={toggleDescriptions}
        />
        descriptions
      </label>
      <label className="check" title="Report properties that could not be computed">
        <input
          type="checkbox"
          checked={diagnostics}
          onChange={(event) => setDiagnostics(event.target.checked)}
        />
        diagnostics
      </label>
      <span>{roundTripMs === null ? "—" : `${roundTripMs.toFixed(0)} ms round trip`}</span>
    </div>
  );
}
