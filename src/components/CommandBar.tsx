/**
 * World-level commands, in their own row under the tabs.
 *
 * All three go through the API rather than doing anything clever locally.
 * Loading in particular posts the file as `application/yaml` and takes the
 * parsed envelope back: YAML is a superset of JSON so one path handles both
 * file types, and more importantly the loader's opinions -- unit symbols,
 * required fields, the YAML 1.1 exponent trap -- stay in exactly one place.
 * A YAML parser on the client would be a second implementation of them.
 */
import { useRef, useState } from "react";
import { ApiError, computeWorldAsYaml, fetchDefaultWorld, yamlToEnvelope } from "../api/client";
import { useDraft } from "../state/store";
import { useWorld } from "../state/WorldContext";
import { DatasheetPrintView } from "./DatasheetPrintView";
import { exportDatasheetPdf } from "../lib/pdfExport";

type Busy = "load" | "save" | "default" | "pdf" | null;

export function CommandBar() {
  const draft = useDraft((s) => s.draft);
  const replace = useDraft((s) => s.replace);
  const seed = useDraft((s) => s.seed);
  const { entities, snapshot } = useWorld();
  const picker = useRef<HTMLInputElement>(null);
  const printRef = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState<Busy>(null);
  const [message, setMessage] = useState<{ text: string; bad: boolean } | null>(null);

  const report = (text: string, bad = false) => {
    setMessage({ text, bad });
    window.setTimeout(() => setMessage(null), 6000);
  };

  async function run(what: Busy, action: () => Promise<string>) {
    setBusy(what);
    try {
      report(await action());
    } catch (error) {
      const api = error as ApiError;
      report(api?.message ?? String(error), true);
    } finally {
      setBusy(null);
    }
  }

  async function onFile(file: File) {
    await run("load", async () => {
      replace(await yamlToEnvelope(await file.text()));
      return `loaded ${file.name}`;
    });
  }

  async function save() {
    if (!draft) return;
    await run("save", async () => {
      // The computed YAML: a real world file, which reloads with `-w` or by
      // dropping it back in here.
      //
      // Not quite byte-identical to `shamash -p`, and it cannot be. The
      // draft is posted as JSON, and JavaScript has exactly one number type,
      // so a whole-number float loses its trailing `.0` on the way out --
      // `1260000000.0` becomes `1260000000`. On the seed world that is 2
      // lines out of 378, both numerically identical and both reloading to
      // the same value. Closing the gap would need a YAML serializer on the
      // client, which is the second implementation of the loader's opinions
      // this file exists to avoid.
      const text = await computeWorldAsYaml(draft, false);
      const name = `${(draft.world.name || "world").replace(/\s+/g, "_").toLowerCase()}.yml`;
      const url = URL.createObjectURL(new Blob([text], { type: "application/yaml" }));
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = name;
      anchor.click();
      URL.revokeObjectURL(url);
      return `saved ${name} (${text.length} bytes)`;
    });
  }

  async function loadDefault() {
    await run("default", async () => {
      seed(await fetchDefaultWorld(true));
      return "loaded the packaged seed world";
    });
  }

  async function exportPdf() {
    await run("pdf", async () => {
      const node = printRef.current;
      if (!node || entities.length === 0) throw new Error("no computed world to export");
      const worldName = snapshot?.world.name || draft?.world.name || "world";
      const name = `${worldName.replace(/\s+/g, "_").toLowerCase()}.pdf`;
      await exportDatasheetPdf(node, name);
      return `exported ${name}`;
    });
  }

  return (
    <div className="commandbar">
      <input
        ref={picker}
        type="file"
        accept=".yml,.yaml,.json,application/yaml,application/json"
        hidden
        onChange={(event) => {
          const file = event.target.files?.[0];
          // Cleared so picking the same file twice still fires a change.
          event.target.value = "";
          if (file) void onFile(file);
        }}
      />
      <button className="btn" disabled={busy !== null} onClick={() => picker.current?.click()}>
        {busy === "load" ? "loading…" : "load world"}
      </button>
      <button className="btn" disabled={busy !== null || !draft} onClick={save}>
        {busy === "save" ? "saving…" : "save world"}
      </button>
      <button className="btn" disabled={busy !== null} onClick={loadDefault}>
        {busy === "default" ? "loading…" : "load default"}
      </button>
      <button
        className="btn"
        disabled={busy !== null || entities.length === 0}
        onClick={exportPdf}
      >
        {busy === "pdf" ? "exporting…" : "export pdf"}
      </button>
      <span className="spacer" />
      {message ? (
        <span className={message.bad ? "msg bad" : "msg"}>{message.text}</span>
      ) : (
        <span className="msg hint">
          a saved world is a real world file — reloads here, or with{" "}
          <code>shamash -w</code>
        </span>
      )}

      {/* Off-screen, not unmounted: `exportDatasheetPdf` needs real, painted
          geometry, and staying mounted means the diagrams' own animation
          loops have already run by the time an export is requested. */}
      <div className="pdf-offscreen" ref={printRef} aria-hidden="true">
        <DatasheetPrintView
          worldName={snapshot?.world.name ?? draft?.world.name ?? "world"}
          entities={entities}
        />
      </div>
    </div>
  );
}
