/**
 * What the app is doing, and how fast.
 *
 * The round-trip figure is not decoration: the entire architecture -- no
 * client-side physics, full recompute per edit -- is a bet that this number
 * stays small. If it stops being small, this is where that shows up first.
 */
import { useWorld } from "../state/WorldContext";
import { useDraft } from "../state/store";
import { usePreferences, type Theme } from "../state/preferences";
import { buildRows } from "./MatrixTable";

const THEME_CYCLE: Theme[] = ["system", "light", "dark"];
const THEME_ICON: Record<Theme, string> = { system: "◐", light: "☀", dark: "☾" };

export function StatusBar() {
  const { entities, computing, pending, error, roundTripMs } = useWorld();
  const diagnostics = useDraft((s) => s.diagnostics);
  const setDiagnostics = useDraft((s) => s.setDiagnostics);
  const showDescriptions = usePreferences((s) => s.showDescriptions);
  const toggleDescriptions = usePreferences((s) => s.toggleDescriptions);
  const theme = usePreferences((s) => s.theme);
  const setTheme = usePreferences((s) => s.setTheme);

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
      <button
        className="themebtn"
        title={`Theme: ${theme} (click to change)`}
        onClick={() => {
          const next = THEME_CYCLE[(THEME_CYCLE.indexOf(theme) + 1) % THEME_CYCLE.length];
          setTheme(next);
        }}
      >
        {THEME_ICON[theme]} {theme}
      </button>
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
