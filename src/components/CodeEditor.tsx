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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
