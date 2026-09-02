/**
 * An orbit, drawn small and moving.
 *
 * The ellipse is real: semi-major axis and eccentricity come straight from the
 * computed orbit, the parent sits at the focus (not the centre), and the
 * periapsis/apoapsis markers are the API's own `perihelion_distance` /
 * `aphelion_distance`.
 *
 * The *sweep* is schematic, and deliberately so. Placing the body correctly in
 * time means true anomaly, and `Orbit.true_anomaly` raises
 * `NotImplementedError` on purpose -- there is no current-time/epoch concept
 * in the model yet, and inventing a Kepler solver here would both inline
 * physics that belongs in `naturedynamics` and quietly answer a modelling
 * question the roadmap has not asked yet. So the body sweeps at a constant
 * rate, and only the *relative* rate between orbits is real, taken from
 * `orbital_period`. The legend says as much.
 */
import { useEffect, useRef } from "react";
import type { Entity } from "../api/types";
import { isQuantity } from "../api/types";
import { formatNumber } from "../lib/format";

const W = 340;
const H = 150;
/** Half-extents the drawing must stay inside, leaving room for the apsis
 *  labels. */
const MAX_X = 160;
const MAX_Y = 60;
const CX = W / 2;
const CY = H / 2;

function scalar(entity: Entity | undefined, key: string): number | null {
  const value = entity?.[key];
  if (isQuantity(value) && typeof value.value === "number") return value.value;
  if (typeof value === "number") return value;
  return null;
}

function unit(entity: Entity | undefined, key: string): string {
  const value = entity?.[key];
  return isQuantity(value) ? value.unit : "";
}

/** Seconds of wall clock for one revolution. Linear in the real period and
 *  clamped, so Earth (365 d) and its moon (27 d) keep their ratio without the
 *  slow one becoming a still image. */
function cycleSeconds(periodSeconds: number | null): number {
  if (!periodSeconds || !Number.isFinite(periodSeconds)) return 8;
  const days = periodSeconds / 86_400;
  return Math.min(24, Math.max(2, days / 60));
}

export function OrbitDiagram({
  orbit,
  bodyLabel,
  parentLabel,
}: {
  orbit: Entity | undefined;
  bodyLabel: string;
  parentLabel: string;
}) {
  const dot = useRef<SVGCircleElement>(null);
  const trail = useRef<SVGCircleElement>(null);

  const a = scalar(orbit, "semi_major_axis");
  const e = scalar(orbit, "eccentricity") ?? 0;
  const inclination = scalar(orbit, "inclination");
  const period = scalar(orbit, "orbital_period");
  const periapsis = scalar(orbit, "perihelion_distance");
  const apoapsis = scalar(orbit, "aphelion_distance");
  const distanceUnit = unit(orbit, "semi_major_axis");

  // Pixel geometry. `a` only sets the scale -- the drawing is the *shape* of
  // the orbit, and eccentricity is what actually varies between worlds.
  //
  // Both constraints have to hold at once, which a fixed radius does not
  // manage: the ellipse is as tall as `rx * sqrt(1 - e^2)`, which for a
  // near-circular orbit (Earth is e = 0.0167) is essentially `rx` and
  // overflows a box wider than it is tall; and it is offset by `rx * e`
  // because the parent sits at the focus, so a very eccentric orbit runs off
  // the far side. Scale to whichever bound binds, and keep the aspect ratio
  // honest rather than squashing one axis to fit.
  const flattening = Math.sqrt(Math.max(1e-6, 1 - e * e));
  const rx = Math.min(MAX_X / (1 + e), MAX_Y / flattening);
  const ry = rx * flattening;
  const c = rx * e; // focus offset
  const ellipseCx = CX + c; // parent sits at the focus, i.e. at CX

  const cycle = cycleSeconds(period);

  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      // Park both markers at periapsis. The trail has no default position of
      // its own, so leaving it unset drops a stray dot at the SVG origin.
      for (const node of [dot.current, trail.current]) {
        node?.setAttribute("cx", String(ellipseCx - rx));
        node?.setAttribute("cy", String(CY));
      }
      return;
    }
    let raf = 0;
    const start = performance.now();
    const step = (now: number) => {
      const phase = (((now - start) / 1000 / cycle) % 1) * Math.PI * 2;
      const x = ellipseCx + rx * Math.cos(phase);
      const y = CY + ry * Math.sin(phase);
      // Mutating the node directly rather than through state: at 60 fps across
      // several diagrams, re-rendering React for a dot position would be the
      // most expensive thing this app does, and it would compete with the
      // recompute that actually matters.
      dot.current?.setAttribute("cx", String(x));
      dot.current?.setAttribute("cy", String(y));
      const lag = phase - 0.22;
      trail.current?.setAttribute("cx", String(ellipseCx + rx * Math.cos(lag)));
      trail.current?.setAttribute("cy", String(CY + ry * Math.sin(lag)));
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [cycle, ellipseCx, rx, ry]);

  if (!orbit) return null;

  return (
    <div className="orbit-card">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${bodyLabel} orbit`}>
        {/* orbit path */}
        <ellipse
          cx={ellipseCx}
          cy={CY}
          rx={rx}
          ry={ry}
          fill="none"
          stroke="var(--line-strong)"
          strokeWidth="1"
        />
        {/* apsidal line */}
        <line
          x1={ellipseCx - rx}
          y1={CY}
          x2={ellipseCx + rx}
          y2={CY}
          stroke="var(--line)"
          strokeDasharray="2 3"
        />
        {/* the parent, at the focus */}
        <circle cx={CX} cy={CY} r="6" fill="var(--warn)" />
        <circle cx={CX} cy={CY} r="11" fill="var(--warn)" opacity="0.16" />
        <text x={CX + 12} y={CY + 4} fontSize="9" fill="var(--fg-faint)">
          {parentLabel}
        </text>
        {/* apsides */}
        <circle cx={ellipseCx - rx} cy={CY} r="2" fill="var(--accent)" />
        <circle cx={ellipseCx + rx} cy={CY} r="2" fill="var(--fg-faint)" />
        <text x={ellipseCx - rx} y={CY - 7} fontSize="8" fill="var(--fg-faint)" textAnchor="middle">
          peri
        </text>
        <text x={ellipseCx + rx} y={CY - 7} fontSize="8" fill="var(--fg-faint)" textAnchor="middle">
          apo
        </text>
        {/* the body */}
        <circle ref={trail} r="2.5" fill="var(--accent)" opacity="0.3" />
        <circle ref={dot} r="4" fill="var(--accent)" />
      </svg>
      <div className="orbit-legend">
        <span>{bodyLabel}</span>
        <span>
          a {a === null ? "—" : formatNumber(a)} {distanceUnit}
        </span>
        <span>e {formatNumber(e)}</span>
        {inclination === null ? null : <span>i {formatNumber(inclination)}°</span>}
        {periapsis === null || apoapsis === null ? null : (
          <span>
            {formatNumber(periapsis)} … {formatNumber(apoapsis)} {distanceUnit}
          </span>
        )}
        <span title="Constant-rate sweep: true anomaly needs an epoch model the world does not have yet.">
          sweep schematic · {cycle.toFixed(1)}s/rev
        </span>
      </div>
    </div>
  );
}
