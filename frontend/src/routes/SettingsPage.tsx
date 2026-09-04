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
    return <div style={{ color: "var(--fg-dim)" }}>loading settings…</div>;
  }
  if (schemaQuery.error || settingsQuery.error) {
    const error = (schemaQuery.error ?? settingsQuery.error) as ApiError;
    return (
      <div className="banner">
        <span className="code">{error.code}</span>
        {error.message}
      </div>
    );
  }

  const fields = schemaQuery.data ?? [];

  return (
    <>
      <section className="panel" style={{ maxWidth: 480 }}>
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
