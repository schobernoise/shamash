/**
 * The world as text, both directions.
 *
 * Left is editable source; Apply posts it as `application/yaml` -- exactly the
 * way `--data-binary @default.yml` does -- and replaces the draft, so every
 * other tab updates from it. Right is the computed result rendered as YAML,
 * which is byte-identical to what `shamash -p` writes; that identity is the
 * API's stated contract, and this pane is where it is visible.
 */
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { keepPreviousData } from "@tanstack/react-query";
import { computeWorldAsYaml, yamlToEnvelope, ApiError } from "../api/client";
import { useDraft } from "../state/store";
import { CodeEditor } from "../components/CodeEditor";

export function YamlTab() {
  const draft = useDraft((s) => s.draft);
  const replace = useDraft((s) => s.replace);
  const [source, setSource] = useState("");
  const [dirty, setDirty] = useState(false);
  const [applyError, setApplyError] = useState<ApiError | null>(null);
  const [applying, setApplying] = useState(false);

  const rendered = useQuery({
    queryKey: ["yaml", draft ? JSON.stringify(draft) : ""],
    queryFn: () => computeWorldAsYaml(draft!, false),
    enabled: draft !== null,
    placeholderData: keepPreviousData,
    retry: false,
    staleTime: Infinity,
    gcTime: 60_000,
  });

  // Seed the editable pane once, from the first successful render. After that
  // it is the user's document; overwriting it on every recompute would discard
  // whatever they were part-way through writing.
  useEffect(() => {
    if (!dirty && rendered.data && source === "") setSource(rendered.data);
  }, [rendered.data, dirty, source]);

  async function apply() {
    setApplying(true);
    setApplyError(null);
    try {
      replace(await yamlToEnvelope(source));
    } catch (error) {
      setApplyError(error as ApiError);
    } finally {
      setApplying(false);
    }
  }

  const output = rendered.data ?? "";

  return (
    <>
      <div className="toolbar">
        <button className="btn" onClick={apply} disabled={applying || !dirty}>
          {applying ? "applying…" : "apply to world"}
        </button>
        <button
          className="btn"
          onClick={() => {
            setSource(output);
            setDirty(false);
            setApplyError(null);
          }}
        >
          reset from computed
        </button>
        <button
          className="btn"
          onClick={() => navigator.clipboard?.writeText(output)}
          title="Byte-identical to `shamash -p`"
        >
          copy output
        </button>
        <span className="spacer" />
        <span style={{ color: "var(--fg-faint)" }}>
          {output.length} bytes out{dirty ? " · source edited" : ""}
        </span>
      </div>

      {applyError ? (
        <div className="banner">
          <span className="code">{applyError.code}</span>
          {applyError.message}
        </div>
      ) : null}

      <div className="split">
        <div>
          <div className="section-label">source · posted as application/yaml</div>
          <CodeEditor
            value={source}
            onChange={(next) => {
              setSource(next);
              setDirty(true);
            }}
          />
        </div>
        <div>
          <div className="section-label">computed · identical to `shamash -p`</div>
          <CodeEditor value={output} readOnly />
        </div>
      </div>
    </>
  );
}
