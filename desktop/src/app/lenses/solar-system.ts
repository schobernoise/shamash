import { SaveGraphic } from "../shell/save-graphic";
import { Info } from "../shell/info";
import { Cards } from "../sigma/cards";
import { Editable } from "../sigma/editable";
import { Component, DestroyRef, computed, inject, signal } from "@angular/core";
import type { Entity } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { bodyColor, habitableZone } from "@src/lib/colors";
import { formatNumber, formatValue, labelOf, unitOf } from "@src/lib/format";
import { starOf } from "../sigma/model";
import { randomCometOrbit } from "../sigma/figures/belt";
import { inputRows, outputRows } from "../sigma/rows";
import { WorldState } from "../state/world";
import { fraction, seconds } from "../sigma/time";
import { TimeState, toSeconds } from "../state/time";

const W = 1000;
const H = 620;
const CX = W / 2;
const CY = H / 2;
const MARGIN = 70;
const OUTER_REVOLUTION_S = 20;
const MOON_RADIUS_PX = 26;
const LEADER_PX = 22;
const SPEEDS = [0, 0.25, 1, 4];

const STAR_INPUTS = ["mass", "current_age"];
const STAR_OUTPUTS = ["luminosity", "habitable_zone", "frost_line", "asteroid_belt", "kuiper_belt", "star_class"];
const ORBIT_INPUTS = ["semi_major_axis", "eccentricity", "inclination", "longitude_of_periapsis", "raan"];
const ORBIT_OUTPUTS = ["orbital_period", "perihelion_distance", "aphelion_distance", "v_periapsis", "v_apoapsis"];

interface Body {
  entity: Entity;
  rx: number;
  ry: number;
  cx: number;
  cycle: number;
  color: string;
  size: number;
  parentId: string | null;
}

interface Tick {
  x: number;
  major: boolean;
  label: string;
}

function scalar(entity: Entity | undefined, key: string): number | null {
  const value = entity?.[key];
  if (isQuantity(value) && typeof value.value === "number") return value.value;
  return typeof value === "number" ? value : null;
}

function pair(entity: Entity | undefined, key: string): [number, number] | null {
  const value = entity?.[key];
  const raw = isQuantity(value) ? value.value : null;
  return Array.isArray(raw) && typeof raw[0] === "number" && typeof raw[1] === "number" ? [raw[0], raw[1]] : null;
}

// The scale's labels are .micro-text (11 px, monospace, 0.14 em tracking) in
// viewBox units: about 8.5 a character, and a gap so neighbours never touch.
const LABEL_CHAR = 8.5;
const LABEL_GAP = 12;

// Major ticks every power of ten, minor every tenth of it. The labels carry
// only the number, the unit follows the last one, and they thin to every 2nd,
// 5th or 10th major tick until they no longer overlap (round 0.3).
function ticksFor(widest: number, px: number, unit: string): Tick[] {
  const major = 10 ** Math.floor(Math.log10(widest));
  const minor = major / 10;
  const count = Math.floor(widest / minor);
  const majors = Math.floor(count / 10);
  const longest = Math.max(...Array.from({ length: majors + 1 }, (_, k) => formatNumber(k * major).length));
  const every = [1, 2, 5, 10].find((k) => k * major * px >= longest * LABEL_CHAR + LABEL_GAP) ?? 10;
  const last = Math.floor(majors / every) * every;
  return Array.from({ length: count + 1 }, (_, i) => {
    const k = i / 10;
    const labelled = i % 10 === 0 && k % every === 0;
    return {
      x: CX + i * minor * px,
      major: i % 10 === 0,
      label: labelled ? formatNumber(k * major) + (k === last ? ` ${unit}` : "") : "",
    };
  });
}

@Component({
  selector: "sh-solar-system",
  imports: [SaveGraphic, Cards, Editable, Info],
  templateUrl: "./solar-system.html",
  styleUrl: "./solar-system.css",
})
export class SolarSystemLens {
  protected text(entity: Entity, field: string): string {
    const value = (this.world.draftEntity(entity.id) ?? entity)[field];
    return typeof value === "string" ? value : "";
  }

  protected readonly world = inject(WorldState);
  private readonly time = inject(TimeState);
  protected readonly W = W;
  protected readonly H = H;
  protected readonly CX = CX;
  protected readonly CY = CY;
  protected readonly LEADER_PX = LEADER_PX;
  protected readonly SPEEDS = SPEEDS;
  protected readonly speed = signal(1);
  private readonly clock = signal(0);

  protected readonly star = this.world.activeStar;
  protected readonly zone = computed(() => habitableZone(this.star()));
  protected readonly frostLine = computed(() => scalar(this.star(), "frost_line"));
  protected readonly belts = computed(() =>
    (["asteroid_belt", "kuiper_belt"] as const).flatMap((key) => {
      const span = pair(this.star(), key);
      return span ? [{ key, label: labelOf(key), span }] : [];
    }),
  );
  protected readonly starClass = computed(() => formatValue(this.star()?.["star_class"]));

  private readonly layout = computed(() => {
    const entities = this.world.entities();
    const byId = this.world.byId();
    const orbitOf = (body: Entity) =>
      typeof body.parent_orbit === "string" ? byId.get(body.parent_orbit) : undefined;
    const planets = entities.filter((e) => e.type === "Planet" && e["parent_star"] === this.star()?.id);
    const moons = entities.filter((e) => e.type === "Moon" && planets.some((p) => p.id === e["parent_planet"]));

    let widest = Math.max(this.zone()?.[1] ?? 0, this.frostLine() ?? 0, ...this.belts().map((b) => b.span[1]));
    for (const planet of planets) {
      const orbit = orbitOf(planet);
      widest = Math.max(widest, scalar(orbit, "aphelion_distance") ?? scalar(orbit, "semi_major_axis") ?? 0);
    }
    widest ||= 1;
    const px = (Math.min(W, H) / 2 - MARGIN) / widest;

    const periods = planets.map((p) => scalar(orbitOf(p), "orbital_period") ?? 0).filter((v) => v > 0);
    const secondsPerPeriod = OUTER_REVOLUTION_S / (periods.length ? Math.max(...periods) : 1);

    const place = (body: Entity, isMoon: boolean): Body => {
      const orbit = orbitOf(body);
      const e = scalar(orbit, "eccentricity") ?? 0;
      const rx = isMoon ? MOON_RADIUS_PX : (scalar(orbit, "semi_major_axis") ?? 0) * px;
      return {
        entity: body,
        rx,
        ry: rx * Math.sqrt(Math.max(1e-6, 1 - e * e)),
        cx: rx * e,
        cycle: Math.max(0.4, (scalar(orbit, "orbital_period") ?? 0) * secondsPerPeriod),
        color: bodyColor(body, entities),
        size: isMoon ? 3 : 6,
        parentId: isMoon && typeof body.parent_planet === "string" ? body.parent_planet : null,
      };
    };

    const innermost = planets[0] && orbitOf(planets[0]);
    const unit = unitOf(innermost?.semi_major_axis);
    return {
      planets: planets.map((p) => place(p, false)),
      moons: moons.map((m) => place(m, true)),
      px,
      ticks: ticksFor(widest, px, unit),
    };
  });

  protected readonly planets = computed(() => this.layout().planets);
  protected readonly moons = computed(() => this.layout().moons);
  protected readonly bodies = computed(() => [...this.planets(), ...this.moons()]);
  protected readonly px = computed(() => this.layout().px);
  protected readonly ticks = computed(() => this.layout().ticks);

  protected readonly positions = computed(() => {
    const clock = this.clock();
    const at = new Map<string, [number, number]>();
    for (const body of this.planets()) {
      const phase = (clock / body.cycle) * Math.PI * 2;
      at.set(body.entity.id, [CX + body.cx + body.rx * Math.cos(phase), CY + body.ry * Math.sin(phase)]);
    }
    for (const body of this.moons()) {
      const [ax, ay] = at.get(body.parentId ?? "") ?? [CX, CY];
      const phase = (clock / body.cycle) * Math.PI * 2;
      at.set(`${body.entity.id}:anchor`, [ax, ay]);
      at.set(body.entity.id, [ax + body.rx * Math.cos(phase), ay + body.ry * Math.sin(phase)]);
    }
    return at;
  });

  protected readonly starInputs = computed(() => {
    const star = this.star();
    return star ? inputRows(star, this.world.draftEntity(star.id), this.world.errorKeys()).filter((row) => STAR_INPUTS.includes(row.name)) : [];
  });
  protected readonly starOutputs = computed(() => {
    const star = this.star();
    return star ? outputRows(star).filter((row) => STAR_OUTPUTS.includes(row.name)) : [];
  });
  protected readonly smallBodies = computed(() => {
    const px = this.px();
    const entities = this.world.entities();
    const starId = this.star()?.id;
    const moment = starId ? toSeconds(this.time.momentOf(String(starId))) : 0;
    const belts = new Set(entities.filter((e) => e.type === "AsteroidBelt" && e["parent_star"] === starId).map((e) => e.id));
    const rocks = entities
      .filter((e) => e.type === "Asteroid" && belts.has(String(e["parent_asteroid_belt"])))
      .map((rock) => {
        const r = (scalar(rock, "semi_major_axis") ?? 0) * px;
        const period = seconds(rock["orbital_period"]);
        const angle = period ? 2 * Math.PI * fraction(moment, period) : 0;
        return { id: rock.id, name: String(rock["name"] || rock.id), x: r * Math.cos(angle), y: r * Math.sin(angle) };
      });
    const comets = entities
      .filter((e) => e.type === "Comet" && e["parent_star"] === starId)
      .map((comet) => {
        const a = (scalar(comet, "semi_major_axis") ?? 0) * px;
        const e = scalar(comet, "eccentricity") ?? 0;
        const years = scalar(comet, "orbital_period");
        return { id: comet.id, name: String(comet["name"] || comet.id), cx: -a * e, rx: a, ry: a * Math.sqrt(Math.max(0, 1 - e * e)), turn: scalar(comet, "argument_of_perihelion") ?? 0, period: years === null ? "" : `${formatNumber(years, 3)} years` };
      });
    return { rocks, comets };
  });
  protected readonly comet = computed(() => {
    const body = this.world.selected();
    if (body?.type !== "Comet" || body["parent_star"] !== this.star()?.id) return null;
    return {
      id: body.id,
      inputs: inputRows(body, this.world.draftEntity(body.id), this.world.errorKeys()).filter((row) => !["name", "description", "parent_star"].includes(row.name)),
      outputs: outputRows(body),
    };
  });

  protected addComet(): void {
    const star = this.star();
    if (star) this.world.create({ type: "Comet", parent: star.id, values: randomCometOrbit() }).catch((error: Error) => this.world.failure.set(error));
  }

  protected readonly orbit = computed(() => {
    const body = this.world.selected();
    const orbit = body && body.type !== "Star" ? this.world.byId().get(String(body["parent_orbit"])) : undefined;
    if (!body || !orbit || starOf(this.world.entities(), body) !== this.star()) return null;
    return {
      body,
      orbit,
      inputs: inputRows(orbit, this.world.draftEntity(orbit.id), this.world.errorKeys()).filter((row) => ORBIT_INPUTS.includes(row.name)),
      outputs: outputRows(orbit).filter((row) => ORBIT_OUTPUTS.includes(row.name)),
    };
  });

  constructor() {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let last = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      if (!reduced) this.clock.update((clock) => clock + ((now - last) / 1000) * this.speed());
      last = now;
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    inject(DestroyRef).onDestroy(() => cancelAnimationFrame(frame));
  }

  protected place(id: string): string {
    const [x, y] = this.positions().get(id) ?? [CX, CY];
    return `translate(${x} ${y})`;
  }

  protected distanceOf(body: Body): string {
    const orbit = this.world.byId().get(String(body.entity.parent_orbit));
    const value = orbit?.semi_major_axis;
    return value === undefined ? "" : `${formatValue(value)} ${unitOf(value)}`;
  }

  protected readonly fmt = (value: number) => formatNumber(value, 3);
  protected readonly frostUnit = computed(() => unitOf(this.star()?.["frost_line"]));

  protected zoneLabel(zone: [number, number]): string {
    return `${formatNumber(zone[0])}–${formatNumber(zone[1])} ${unitOf(this.star()?.habitable_zone)}`;
  }
}
