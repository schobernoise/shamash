/**
 * The Settings page: a form over `Settings.Config`, generated from
 * `GET /v1/schema/config` rather than hand-written -- a new setting means
 * a new dataclass field on the backend, nothing here changes. Entirely
 * independent of `useWorld`/`useDraft`: this isn't world data, so it has
 * its own queries rather than riding the draft/snapshot pipeline.
 */
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ApiError,
  fetchConfigSchema,
  fetchSettings,
  saveSettings,
} from "../api/client";
import { labelOf } from "../lib/format";
import { NumInput } from "../components/values";
import { FieldLabel } from "../components/FieldLabel";
import { configDocsUrl } from "../lib/docs";
import { usePreferences } from "../state/preferences";
import { unitOptions } from "../lib/units";

/** Every dimension worth offering a display-unit choice for -- i.e. every
 *  one `lib/units.ts` knows more than one unit for. Order roughly matches
 *  how often each shows up in a world (mass/length/time first). */
const UNIT_DIMENSIONS = [
  "mass",
  "length",
  "time",
  "temperature",
  "pressure",
  "density",
  "velocity",
  "acceleration",
  "power",
  "angle",
  "magnetic field",
];

/** Purely a client-side display preference -- see `state/preferences.ts`.
 *  Deliberately not part of the `Settings.Config` panel below: that one is
 *  server-backed simulation data, this is UI-only and never leaves the
 *  browser. */
function DisplayUnitsPanel() {
  const preferredUnits = usePreferences((s) => s.preferredUnits);
  const setPreferredUnit = usePreferences((s) => s.setPreferredUnit);
  const clearPreferredUnit = usePreferences((s) => s.clearPreferredUnit);
  const rememberUnitChoices = usePreferences((s) => s.rememberUnitChoices);
  const toggleRememberUnitChoices = usePreferences((s) => s.toggleRememberUnitChoices);

  return (
    <section className="panel" style={{ maxWidth: 480 }}>
      <header>
        <span className="type">Display units</span>
        <span className="id">this browser only -- never sent to the server</span>
      </header>
      <div className="rows">
        {UNIT_DIMENSIONS.map((dimension) => {
          const options = unitOptions(dimension);
          const value = preferredUnits[dimension] ?? "";
          return (
            <div className="row" key={dimension} title={`Preferred unit for ${dimension}`}>
              <FieldLabel label={labelOf(dimension)} description={null} docsHref={null} />
              <span className="v">
                <select
                  className="uselect"
                  style={{ textAlign: "right" }}
                  value={value}
                  onChange={(event) =>
                    event.target.value
                      ? setPreferredUnit(dimension, event.target.value)
                      : clearPreferredUnit(dimension)
                  }
                >
                  <option value="">server default</option>
                  {options.map((opt) => (
                    <option key={opt.symbol} value={opt.symbol}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </span>
              <span className="u" />
            </div>
          );
        })}
      </div>
      <div className="dialog-actions">
        <label
          className="check"
          title="Keep per-value unit picks (the small dropdown next to a value's unit) across reloads. Off by default -- those picks are meant to be a quick, throwaway look."
        >
          <input
            type="checkbox"
            checked={rememberUnitChoices}
            onChange={toggleRememberUnitChoices}
          />
          remember per-value unit picks
        </label>
      </div>
    </section>
  );
}

export function SettingsPage() {
  const schemaQuery = useQuery({ queryKey: ["config-schema"], queryFn: fetchConfigSchema });
  const settingsQuery = useQuery({ queryKey: ["settings"], queryFn: fetchSettings });
  const queryClient = useQueryClient();

  const [values, setValues] = useState<Record<string, number> | null>(null);
  const [message, setMessage] = useState<{ text: string; bad: boolean } | null>(null);

  // Seed the editable form once the current settings arrive -- a later
  // refetch (after a save) must not clobber what's mid-edit, so this only
  // fires while there's nothing local yet.
  useEffect(() => {
    if (settingsQuery.data && values === null) setValues(settingsQuery.data);
  }, [settingsQuery.data, values]);

  const mutation = useMutation({
    mutationFn: saveSettings,
    onSuccess: (config) => {
      setValues(config);
      queryClient.setQueryData(["settings"], config);
      setMessage({ text: "saved", bad: false });
      window.setTimeout(() => setMessage(null), 4000);
    },
    onError: (error) => {
      const api = error as ApiError;
      setMessage({ text: api?.message ?? String(error), bad: true });
    },
  });

  if (schemaQuery.isLoading || settingsQuery.isLoading || !values) {
    return (
      <>
        <DisplayUnitsPanel />
        <div style={{ color: "var(--fg-dim)", marginTop: 10 }}>loading settings…</div>
      </>
    );
  }
  if (schemaQuery.error || settingsQuery.error) {
    const error = (schemaQuery.error ?? settingsQuery.error) as ApiError;
    return (
      <>
        <DisplayUnitsPanel />
        <div className="banner" style={{ marginTop: 10 }}>
          <span className="code">{error.code}</span>
          {error.message}
        </div>
      </>
    );
  }

  const fields = schemaQuery.data ?? [];

  return (
    <>
      <DisplayUnitsPanel />
      <section className="panel" style={{ maxWidth: 480, marginTop: 10 }}>
        <header>
          <span className="type">Settings</span>
          <span className="id">simulation defaults</span>
        </header>
        <div className="rows">
          {fields.map((spec) => (
            <div className="row" key={spec.name}>
              <FieldLabel
                label={labelOf(spec.name)}
                description={spec.description}
                docsHref={spec.description ? configDocsUrl(spec.name) : null}
              />
              <span className="v">
                <NumInput
                  value={values[spec.name] ?? spec.default}
                  onCommit={(n) =>
                    setValues((v) => ({
                      ...(v ?? {}),
                      [spec.name]: spec.type === "int" ? Math.round(n) : n,
                    }))
                  }
                />
              </span>
              <span className="u">{spec.type}</span>
            </div>
          ))}
        </div>
        <div className="dialog-actions">
          <button
            className="btn"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate(values)}
          >
            {mutation.isPending ? "saving…" : "save"}
          </button>
          {message ? (
            <span
              style={{
                color: message.bad ? "var(--bad)" : "var(--fg-dim)",
                fontSize: "var(--size-sm)",
              }}
            >
              {message.text}
            </span>
          ) : null}
        </div>
      </section>
    </>
  );
}
