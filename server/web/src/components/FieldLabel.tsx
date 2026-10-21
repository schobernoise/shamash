import { useRef, useState } from "react";
import { usePreferences } from "../state/preferences";

const MAX_W = 320;
const EST_H = 120;

export function FieldLabel({
  label,
  description,
  docsHref,
}: {
  label: string;
  description?: string | null;
  docsHref?: string | null;
}) {
  const showDescriptions = usePreferences((s) => s.showDescriptions);
  const ref = useRef<HTMLSpanElement>(null);
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);

  if (!showDescriptions || !description) {
    return <span className="k">{label}</span>;
  }

  return (
    <span
      ref={ref}
      className="k has-doc"
      onMouseEnter={() => {
        const rect = ref.current?.getBoundingClientRect();
        if (!rect) return;
        const top = rect.bottom;
        const flipped = top + EST_H > window.innerHeight ? rect.top - EST_H : top;
        setPos({
          top: Math.max(4, flipped),
          left: Math.max(4, Math.min(rect.left, window.innerWidth - MAX_W - 8)),
        });
      }}
      onMouseLeave={() => setPos(null)}
    >
      {label}
      {pos ? (
        <span className="field-popover" style={{ top: pos.top, left: pos.left }}>
          {description}
          {docsHref ? (
            <a href={docsHref} target="_blank" rel="noreferrer">
              docs →
            </a>
          ) : null}
        </span>
      ) : null}
    </span>
  );
}
