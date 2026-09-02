/**
 * The whole system, moving, on one scale.
 *
 * Distances between orbits are to scale and the habitable zone is drawn on
 * that same scale, so "is this planet in the zone" is a thing you look at
 * rather than a pair of numbers you compare. Three things deliberately are
 * *not* to scale, because at true scale they would be invisible:
 *
 *   * body sizes -- the Sun is 1/107th of an AU across;
 *   * moon orbits -- the Moon sits at 0.0026 AU, a quarter of a pixel here;
 *   * time, which is compressed so the outermost orbit takes ~20 s.
 *
 * The *ratios* of the orbital periods are real, taken from
 * `orbital_period`, so a moon laps its planet the right number of times. The
 * position within an orbit is still a constant-rate sweep, for the reason
 * `OrbitDiagram` documents: true anomaly needs an epoch model the world does
 * not have.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import type { Entity } from "../api/types";
import { bodyColor, habitableZone } from "../lib/colors";
import { formatValue, labelOf, unitOf } from "../lib/format";
import { scalar } from "./OrbitDiagram";

const W = 1000;
const H = 620;
const CX = W / 2;
const CY = H / 2;
const MARGIN = 46;
/** Wall-clock seconds for the outermost orbit. Everything else follows from
 *  the real period ratios. */
const OUTER_REVOLUTION_S = 20;
/** Moon orbits are drawn at a fixed radius; their real distance is in the
 *  tooltip. At true scale every moon would sit inside its planet's dot. */
const MOON_RADIUS_PX = 26;

/** What a tooltip shows, per type. Curated: the whole value set is one tab
 *  away in the matrix, and a hover is for orientation, not for study. */
const TOOLTIP_KEYS: Record<string, string[]> = {
  Star: ["star_class", "temperature", "radius", "mass", "luminosity", "habitable_zone"],
  Planet: [
    "radius",
    "mass",
    "surface_gravity",
    "surface_temperature",
    "habitability",
    "habitability_limiting_factor",
  ],
  Moon: ["radius", "mass", "escape_velocity", "stable", "habitability"],
};

interface Placed {
  entity: Entity;
  orbit: Entity | undefined;
  /** Pixel semi-major axis and eccentricity, already scaled. */
  rx: number;
  ry: number;
  cx: number;
  /** Seconds of wall clock per revolution. */
  cycle: number;
  color: string;
  size: number;
  parentId: string | null;
}

export function SystemView({ entities }: { entities: Entity[] }) {
  const byId = useMemo(() => new Map(entities.map((e) => [e.id, e])), [entities]);
  const [hover, setHover] = useState<{ entity: Entity; x: number; y: number } | null>(
    null,
  );
  const [speed, setSpeed] = useState(1);
  const speedRef = useRef(speed);
  speedRef.current = speed;

  const star = entities.find((e) => e.type === "Star");
  const zone = habitableZone(star);

  const { planets, moons, scale } = useMemo(() => {
    const orbitOf = (body: Entity) =>
      typeof body.parent_orbit === "string" ? byId.get(body.parent_orbit) : undefined;

    const planetList = entities.filter((e) => e.type === "Planet");
    const moonList = entities.filter((e) => e.type === "Moon");

    // Scale from the widest thing that has to fit: the furthest aphelion, or
    // the outer edge of the habitable zone when that reaches further out.
    let widest = zone ? zone[1] : 0;
    for (const planet of planetList) {
      const orbit = orbitOf(planet);
      const apo = scalar(orbit, "aphelion_distance") ?? scalar(orbit, "semi_major_axis");
      if (apo && apo > widest) widest = apo;
    }
    const px = (Math.min(W, H) / 2 - MARGIN) / (widest || 1);

    const periods = planetList
      .map((p) => scalar(orbitOf(p), "orbital_period") ?? 0)
      .filter((v) => v > 0);
    const slowest = periods.length ? Math.max(...periods) : 1;
    const secondsPerPeriod = OUTER_REVOLUTION_S / slowest;

    const place = (body: Entity, isMoon: boolean): Placed => {
      const orbit = orbitOf(body);
      const a = scalar(orbit, "semi_major_axis") ?? 0;
      const e = scalar(orbit, "eccentricity") ?? 0;
      const period = scalar(orbit, "orbital_period") ?? 0;
      const rx = isMoon ? MOON_RADIUS_PX : a * px;
      const flattening = Math.sqrt(Math.max(1e-6, 1 - e * e));
      return {
        entity: body,
        orbit,
        rx,
        ry: rx * flattening,
        cx: rx * e,
        cycle: Math.max(0.4, period * secondsPerPeriod),
        color: bodyColor(body, entities),
        size: isMoon ? 3 : 6,
        parentId: isMoon
          ? typeof body.parent_planet === "string"
            ? body.parent_planet
            : null
          : null,
      };
    };

    return {
      planets: planetList.map((p) => place(p, false)),
      moons: moonList.map((m) => place(m, true)),
      scale: px,
    };
  }, [entities, byId, zone]);

  const nodes = useRef(new Map<string, SVGGElement | null>());

  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0;
    let last = performance.now();
    let clock = 0;

    const positions = new Map<string, [number, number]>();

    const frame = (now: number) => {
      // An accumulated clock rather than elapsed-since-start, so changing the
      // speed multiplier does not make everything jump.
      const delta = (now - last) / 1000;
      last = now;
      clock += reduced ? 0 : delta * speedRef.current;

      for (const body of planets) {
        const phase = (clock / body.cycle) * Math.PI * 2;
        const x = CX + body.cx + body.rx * Math.cos(phase);
        const y = CY + body.ry * Math.sin(phase);
        positions.set(body.entity.id, [x, y]);
        nodes.current.get(body.entity.id)?.setAttribute(
          "transform",
          `translate(${x} ${y})`,
        );
      }
      for (const body of moons) {
        const anchor = body.parentId ? positions.get(body.parentId) : undefined;
        const [ax, ay] = anchor ?? [CX, CY];
        const phase = (clock / body.cycle) * Math.PI * 2;
        nodes.current.get(body.entity.id)?.setAttribute(
          "transform",
          `translate(${ax + body.rx * Math.cos(phase)} ${ay + body.ry * Math.sin(phase)})`,
        );
        nodes.current.get(`${body.entity.id}:path`)?.setAttribute(
          "transform",
          `translate(${ax} ${ay})`,
        );
      }
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, [planets, moons]);

  const starColor = star ? bodyColor(star, entities) : "var(--warn)";

  return (
    <div
      className="systemview"
      onMouseMove={(event) =>
        setHover((h) => (h ? { ...h, x: event.clientX, y: event.clientY } : h))
      }
      onMouseLeave={() => setHover(null)}
    >
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet">
        {zone ? (
          <>
            <circle
              cx={CX}
              cy={CY}
              r={((zone[0] + zone[1]) / 2) * scale}
              fill="none"
              stroke="var(--good)"
              strokeOpacity="0.15"
              strokeWidth={(zone[1] - zone[0]) * scale}
            />
            <circle cx={CX} cy={CY} r={zone[0] * scale} fill="none" stroke="var(--good)" strokeOpacity="0.45" strokeWidth="1" />
            <circle cx={CX} cy={CY} r={zone[1] * scale} fill="none" stroke="var(--good)" strokeOpacity="0.45" strokeWidth="1" />
            <text
              x={CX}
              y={CY - zone[1] * scale - 6}
              fontSize="11"
              textAnchor="middle"
              fill="var(--good)"
              opacity="0.8"
            >
              habitable zone
            </text>
          </>
        ) : null}

        {planets.map((body) => (
          <ellipse
            key={`${body.entity.id}:orbit`}
            cx={CX + body.cx}
            cy={CY}
            rx={body.rx}
            ry={body.ry}
            fill="none"
            stroke="var(--line-strong)"
            strokeWidth="1"
          />
        ))}

        {moons.map((body) => (
          <g
            key={`${body.entity.id}:path`}
            ref={(node) => {
              nodes.current.set(`${body.entity.id}:path`, node);
            }}
          >
            <ellipse
              cx={body.cx}
              cy={0}
              rx={body.rx}
              ry={body.ry}
              fill="none"
              stroke="var(--line)"
              strokeDasharray="2 3"
            />
          </g>
        ))}

        {star ? (
          <g
            onMouseEnter={(event) =>
              setHover({ entity: star, x: event.clientX, y: event.clientY })
            }
          >
            <circle cx={CX} cy={CY} r="26" fill={starColor} opacity="0.18" />
            <circle cx={CX} cy={CY} r="13" fill={starColor} />
            <text x={CX} y={CY + 30} fontSize="11" textAnchor="middle" fill="var(--fg-dim)">
              {star.id}
            </text>
          </g>
        ) : null}

        {[...planets, ...moons].map((body) => (
          <g
            key={body.entity.id}
            ref={(node) => {
              nodes.current.set(body.entity.id, node);
            }}
            onMouseEnter={(event) =>
              setHover({ entity: body.entity, x: event.clientX, y: event.clientY })
            }
            style={{ cursor: "pointer" }}
          >
            {/* A generous transparent disc, so a 3px moon is still hoverable. */}
            <circle r={Math.max(10, body.size * 2)} fill="transparent" />
            <circle
              r={body.size}
              fill={body.color}
              stroke="var(--bg)"
              strokeWidth="1"
            />
            {/* A moon's label goes underneath. Its orbit is drawn at a fixed
                26px, so a label set beside it lands on top of the planet's
                own -- which is exactly what happened. */}
            <text
              x={body.size + 4}
              y={body.size < 5 ? 13 : 3}
              fontSize="10"
              fill="var(--fg-faint)"
            >
              {body.entity.id}
            </text>
          </g>
        ))}
      </svg>

      <div className="systemview-controls">
        {[0, 0.25, 1, 4].map((value) => (
          <button
            key={value}
            className={`btn ${speed === value ? "on" : ""}`}
            onClick={() => setSpeed(value)}
          >
            {value === 0 ? "pause" : `${value}×`}
          </button>
        ))}
        <span className="note">
          orbits and the habitable zone to scale · body sizes, moon orbits and time
          are not · sweep schematic
        </span>
      </div>

      {hover ? <Tooltip entity={hover.entity} x={hover.x} y={hover.y} /> : null}
    </div>
  );
}

function Tooltip({ entity, x, y }: { entity: Entity; x: number; y: number }) {
  const keys = TOOLTIP_KEYS[entity.type] ?? [];
  const unavailable = entity._unavailable ?? {};
  // Flip to the other side near the right or bottom edge, so the tooltip is
  // never clipped by the window.
  const flipX = x > window.innerWidth - 260;
  const flipY = y > window.innerHeight - 200;
  return (
    <div
      className="tooltip"
      style={{
        left: flipX ? undefined : x + 14,
        right: flipX ? window.innerWidth - x + 14 : undefined,
        top: flipY ? undefined : y + 14,
        bottom: flipY ? window.innerHeight - y + 14 : undefined,
      }}
    >
      <header>
        <span className="type">{entity.type}</span>
        <span className="id">{entity.id}</span>
      </header>
      {typeof entity.name === "string" && entity.name ? (
        <div className="name">{entity.name}</div>
      ) : null}
      <div className="rows">
        {keys.map((key) => (
          <div className="row" key={key}>
            <span className="k">{labelOf(key)}</span>
            <span className="v">
              {unavailable[key] ? "unavailable" : formatValue(entity[key])}
            </span>
            <span className="u">{unavailable[key] ? "" : unitOf(entity[key])}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
