import { useEffect, useRef } from "react";
import { EditorView, basicSetup } from "codemirror";
import { EditorState, Compartment } from "@codemirror/state";
import { yaml } from "@codemirror/lang-yaml";
import { HighlightStyle, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";

const tokenTheme = EditorView.theme({
  "&": { backgroundColor: "var(--bg-inset)", color: "var(--fg)" },
  ".cm-content": { caretColor: "var(--accent)" },
  ".cm-cursor, .cm-dropCursor": { borderLeftColor: "var(--accent)" },
  "&.cm-focused .cm-selectionBackground, .cm-selectionBackground, .cm-content ::selection": {
    backgroundColor: "var(--accent-dim)",
  },
  ".cm-gutters": {
    backgroundColor: "var(--bg-panel)",
    color: "var(--fg-faint)",
    border: "none",
    borderRight: "1px solid var(--line)",
  },
  ".cm-activeLine, .cm-activeLineGutter": { backgroundColor: "var(--bg-hover)" },
  ".cm-matchingBracket": { outline: "1px solid var(--accent)" },
});

const tokenHighlight = HighlightStyle.define([
  { tag: tags.propertyName, color: "var(--fg-dim)" },
  { tag: [tags.string, tags.number, tags.bool, tags.null, tags.keyword], color: "var(--fg)" },
  { tag: tags.comment, color: "var(--fg-faint)", fontStyle: "italic" },
  { tag: [tags.punctuation, tags.separator, tags.meta, tags.typeName], color: "var(--fg-faint)" },
]);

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
          tokenTheme,
          syntaxHighlighting(tokenHighlight),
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
