/**
 * A property's label, hoverable into a short-description popover when one
 * exists and the toggle (`StatusBar.tsx`) is on.
 *
 * Deliberately dumb: it takes the description text and docs link as
 * props rather than looking them up itself, so it works the same way
 * whether the caller's schema source is `fieldSpec`/`computedSpec`
 * (entities) or the config schema (Settings) -- two different lookups,
 * one presentation.
 */
import { useRef, useState } from "react";
import { usePreferences } from "../state/preferences";

/** Mirrors `.field-popover`'s max-width in global.css. */
const MAX_W = 320;
/** A conservative height estimate, for deciding whether to flip above. */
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
        // position: fixed, from the label's own rect -- `.row`'s
        // `overflow: hidden` (for the ellipsis on a long label) would
        // otherwise clip an absolutely-positioned popover, the same
        // reason `.tooltip` elsewhere in the app is fixed-positioned
        // rather than nested in the hovered element.
        const rect = ref.current?.getBoundingClientRect();
        if (!rect) return;
        // Flush against the label, with no gap: the popover is a DOM
        // child, so hovering *it* keeps this element hovered -- but only
        // if the pointer never crosses dead space on the way. A gap here
        // makes the "docs →" link unreachable, since any mousemove
        // sampled inside it fires onMouseLeave and unmounts the popover.
        const top = rect.bottom;
        // Flip above / clamp left, like the SystemView tooltip does, so a
        // right-hand column or a row near the bottom doesn't push it
        // off-screen. MAX_W/EST_H mirror the CSS; exact height isn't
        // known until it renders, and being a little conservative beats
        // measuring in a second pass.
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
