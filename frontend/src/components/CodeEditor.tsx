/**
 * A thin CodeMirror 6 host.
 *
 * Hand-written rather than pulled from a wrapper package: mounting a view,
 * pushing a document in and reading changes out is about forty lines, and a
 * wrapper would add a dependency whose only job is to own the same forty.
 */
import { useEffect, useRef } from "react";
import { EditorView, basicSetup } from "codemirror";
import { EditorState, Compartment } from "@codemirror/state";
import { yaml } from "@codemirror/lang-yaml";
import { oneDark } from "@codemirror/theme-one-dark";

export function CodeEditor({
  value,
  onChange,
  readOnly = false,
  height = "70vh",
}: {
  value: string;
  onChange?: (next: string) => void;
  readOnly?: boolean;
  height?: string;
}) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const changeRef = useRef(onChange);
  changeRef.current = onChange;
  // Set while a document is pushed in from outside. CodeMirror's update
  // listener cannot tell a programmatic dispatch from a keystroke, so without
  // this the initial seed reports itself as a user edit and the editor claims
  // to be dirty before anyone has touched it.
  const programmatic = useRef(false);

  useEffect(() => {
    if (!host.current) return;
    const editable = new Compartment();
    const instance = new EditorView({
      parent: host.current,
      state: EditorState.create({
        doc: value,
        extensions: [
          basicSetup,
          yaml(),
          ...(window.matchMedia("(prefers-color-scheme: dark)").matches
            ? [oneDark]
            : []),
          editable.of(EditorState.readOnly.of(readOnly)),
          EditorView.updateListener.of((update) => {
            if (update.docChanged && !programmatic.current && changeRef.current) {
              changeRef.current(update.state.doc.toString());
            }
          }),
          EditorView.theme({ "&": { height } }),
        ],
      }),
    });
    view.current = instance;
    return () => {
      instance.destroy();
      view.current = null;
    };
    // Mount once: the document is pushed in by the effect below, so that
    // typing does not tear down and rebuild the view on every keystroke.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Push an externally-changed document in, but never while the user is
  // typing into this editor -- that would fight the cursor.
  useEffect(() => {
    const instance = view.current;
    if (!instance) return;
    if (instance.hasFocus) return;
    const current = instance.state.doc.toString();
    if (current === value) return;
    programmatic.current = true;
    instance.dispatch({
      changes: { from: 0, to: current.length, insert: value },
    });
    programmatic.current = false;
  }, [value]);

  return <div className="cm-host" ref={host} />;
}
