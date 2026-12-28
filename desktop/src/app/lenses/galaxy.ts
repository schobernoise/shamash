import { SaveGraphic } from "../shell/save-graphic";
import { Crosshair } from "../sigma/handles";
import { Info } from "../shell/info";
import { Cards } from "../sigma/cards";
import { Editable } from "../sigma/editable";
import { Component, computed, inject, viewChild } from "@angular/core";
import type { Entity } from "@src/api/types";
import { formatValue, unitOf } from "@src/lib/format";
import { FigureDrag, dragNumbers, held, type Drag } from "../sigma/figures/frame";
import { live } from "../sigma/drawing";
import { inputRows, numbersOf, outputRows } from "../sigma/rows";
import { WorldState } from "../state/world";

const W = 1000;
const H = 620;
const CX = W / 2;
const CY = H / 2;
const DISC_PX = 280;
const POINTS = 1600;
const UNSET_SCALE_KPC = 4;
const DISC_SCALE_LENGTHS = 5;
const RING_KPC = 5;
const MAX_RADIUS_KPC = 50;
const ARMS = [1, 2, 3, 4, 5, 6];
const PITCH_DEG: Record<string, number> = { a: 8, ab: 10, b: 13, bc: 16, c: 20, cd: 24, d: 28 };
const BAR_SHARE = 0.14;
const ARM_SHARE = 0.6;
const ARM_WIDTH_KPC = 0.35;
const BAR_ANGLE = (25 * Math.PI) / 180;
const BULGE_SHARE: Record<string, number> = { a: 0.35, ab: 0.3, b: 0.25, bc: 0.2, c: 0.12, cd: 0.08, d: 0.05 };

const GALAXY_INPUTS = ["morphology", "scale_length", "mass"];
const STAR_INPUTS = ["galactic_radius", "galactic_azimuth", "galactic_height"];
const OUTPUTS = ["galactic_year", "local_stellar_surface_density", "galactic_centre_distance"];

interface Dot {
  x: number;
  y: number;
  r: number;
  o: number;
}

function first(entity: Entity | undefined, key: string): number | null {
  return numbersOf(entity?.[key])[0] ?? null;
}

function seeded(text: string): () => number {
  let s = [...text].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619), 2166136261) >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function gauss(random: () => number): number {
  return Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(2 * Math.PI * random());
}

function sample(id: string, morphology: string, arms: number, scale: number): [number, number][] {
  const random = seeded(`${id}:${morphology}:${arms}`);
  const exponentialRadius = () => -scale * Math.log((1 - random()) * (1 - random()));
  const points: [number, number][] = [];
  if (morphology === "E") {
    for (let i = 0; i < POINTS; i++) points.push([gauss(random) * scale, gauss(random) * scale * 0.7]);
    return points;
  }
  if (morphology === "Irr") {
    const clumps = Array.from({ length: 7 }, () => [gauss(random) * scale, gauss(random) * scale]);
    for (let i = 0; i < POINTS; i++) {
      const [cx, cy] = clumps[Math.floor(random() * clumps.length)];
      points.push([cx + gauss(random) * scale * 0.45, cy + gauss(random) * scale * 0.45]);
    }
    return points;
  }
  const stage = morphology.replace(/^SB?/, "");
  const barred = morphology.startsWith("SB");
  const barLength = barred ? 1.2 * scale : 0;
  const bulge = BULGE_SHARE[stage] ?? 0.3;
  const pitch = ((PITCH_DEG[stage] ?? 13) * Math.PI) / 180;
  const start = Math.max(barLength, 0.4 * scale);
  for (let i = 0; i < POINTS; i++) {
    const roll = random();
    if (roll < bulge) {
      points.push([gauss(random) * scale * 0.3, gauss(random) * scale * 0.3]);
    } else if (barred && roll < bulge + BAR_SHARE) {
      const along = (random() * 2 - 1) * barLength;
      const across = gauss(random) * scale * 0.15;
      points.push([along * Math.cos(BAR_ANGLE) - across * Math.sin(BAR_ANGLE), along * Math.sin(BAR_ANGLE) + across * Math.cos(BAR_ANGLE)]);
    } else if (morphology !== "S0" && roll < bulge + BAR_SHARE + ARM_SHARE) {
      const r = start + exponentialRadius();
      const arm = Math.floor(random() * arms);
      const angle = BAR_ANGLE + (2 * Math.PI * arm) / arms + Math.log(r / start) / Math.tan(pitch) + (gauss(random) * ARM_WIDTH_KPC) / r;
      points.push([r * Math.cos(angle), r * Math.sin(angle)]);
    } else {
      const r = exponentialRadius();
      const angle = random() * 2 * Math.PI;
      points.push([r * Math.cos(angle), r * Math.sin(angle)]);
    }
  }
  return points;
}

@Component({
  selector: "sh-galaxy",
  imports: [SaveGraphic, Cards, Editable, Info, FigureDrag, Crosshair],
  templateUrl: "./galaxy.html",
  styleUrls: ["./solar-system.css", "./neighbourhood.css", "./galaxy.css"],
})
export class GalaxyLens {
  protected text(entity: Entity, field: string): string {
    const value = (this.world.draftEntity(entity.id) ?? entity)[field];
    return typeof value === "string" ? value : "";
  }

  protected readonly help = computed(() =>
    (this.marker() ? "Drag the solar system to move it in its galaxy." : `Type a galactic radius and azimuth to place ${this.star()?.id ?? "the solar system"} in its galaxy.`) +
    " Click another solar system to make it the active one. A solar system's galaxy can't be changed yet, and entering another galaxy isn't designed yet.",
  );

  protected readonly world = inject(WorldState);
  protected readonly W = W;
  protected readonly H = H;
  protected readonly CX = CX;
  protected readonly CY = CY;
  protected readonly ARMS = ARMS;

  protected readonly galaxy = computed(
    () =>
      this.world.byId().get(String(this.world.activeStar()?.["parent_galaxy"])) ??
      this.world.entities().find((e) => e.type === "Galaxy" && this.systemsOf(e).length > 0),
  );
  protected readonly star = computed(() => {
    const active = this.world.activeStar();
    const systems = this.systemsOf(this.galaxy());
    return active && systems.includes(active.id) ? active : this.world.byId().get(systems[0] ?? "");
  });

  protected readonly scaleLength = computed(() => first(this.galaxy(), "scale_length"));
  protected readonly drawnScale = computed(() => this.scaleLength() ?? UNSET_SCALE_KPC);
  private readonly liveStar = computed(() => {
    const star = this.star();
    return star && live(this.world, star);
  });
  protected readonly radius = computed(() => first(this.liveStar(), "galactic_radius"));
  protected readonly azimuth = computed(() => first(this.liveStar(), "galactic_azimuth"));
  private readonly fig = viewChild(FigureDrag);
  protected readonly extent = held(this.fig, () => {
    const reach = Math.max(DISC_SCALE_LENGTHS * this.drawnScale(), 1.1 * (this.radius() ?? 0));
    return Math.ceil(reach / RING_KPC) * RING_KPC;
  });
  protected readonly px = computed(() => DISC_PX / this.extent());
  protected readonly arms = computed(() => Math.round(first(this.galaxy(), "spiral_arms") ?? 2));
  protected readonly morphology = computed(() => String(this.galaxy()?.["morphology"] ?? "Sbc"));
  protected readonly spiral = computed(() => /^SB?[abcd]/.test(this.morphology()));

  protected readonly dots = computed((): Dot[] => {
    const galaxy = this.galaxy();
    if (!galaxy) return [];
    const random = seeded(galaxy.id);
    const px = this.px();
    return sample(galaxy.id, this.morphology(), this.arms(), this.drawnScale())
      .map(([x, y]) => ({ x: CX + x * px, y: CY - y * px, r: random() < 0.06 ? 1.6 : 0.8, o: 0.3 + random() * 0.6 }))
      .filter((d) => Math.hypot(d.x - CX, d.y - CY) <= DISC_PX * 1.05);
  });

  protected readonly rings = computed(() => {
    const rings: { r: number; label: string }[] = [];
    for (let kpc = RING_KPC; kpc <= this.extent(); kpc += RING_KPC) rings.push({ r: kpc * this.px(), label: `${kpc} kpc` });
    return rings;
  });

  protected readonly marker = computed(() => {
    const radius = this.radius();
    const azimuth = this.azimuth();
    if (radius === null || azimuth === null) return null;
    const angle = (azimuth * Math.PI) / 180;
    const r = radius * this.px();
    return { r, x: CX + r * Math.cos(angle), y: CY - r * Math.sin(angle) };
  });

  protected readonly others = computed(() =>
    this.systemsOf(this.galaxy()).flatMap((id) => {
      const star = this.world.byId().get(id);
      const radius = first(star, "galactic_radius");
      const azimuth = first(star, "galactic_azimuth");
      if (!star || star === this.star() || radius === null || azimuth === null) return [];
      const angle = (azimuth * Math.PI) / 180;
      const r = radius * this.px();
      return [{ id, name: this.nameOf(star), x: CX + r * Math.cos(angle), y: CY - r * Math.sin(angle) }];
    }),
  );

  protected readonly galaxyInputs = computed(() => this.rowsOf(this.galaxy(), GALAXY_INPUTS));
  protected readonly starInputs = computed(() => this.rowsOf(this.star(), STAR_INPUTS));
  protected readonly outputs = computed(() => {
    const star = this.star();
    return star ? outputRows(star).filter((row) => OUTPUTS.includes(row.name)) : [];
  });
  protected readonly year = computed(() => {
    const value = this.star()?.["galactic_year"];
    return value === undefined ? "" : `${formatValue(value)} ${unitOf(value)}`;
  });

  private rowsOf(entity: Entity | undefined, names: string[]) {
    return entity ? inputRows(entity, this.world.draftEntity(entity.id), this.world.errorKeys()).filter((row) => names.includes(row.name)) : [];
  }

  private systemsOf(galaxy: Entity | undefined): string[] {
    const systems = galaxy?.["solar_systems"];
    return Array.isArray(systems) ? systems.map(String) : [];
  }

  protected activate(id: string): void {
    this.world.systemId.set(id);
  }

  protected nameOf(entity: Entity | undefined): string {
    return entity ? String(entity["name"] || entity.id) : "";
  }

  protected setArms(arms: number): void {
    const galaxy = this.galaxy();
    if (galaxy) this.world.edit(galaxy.id, { spiral_arms: arms });
  }

  protected drag({ at: [x, y] }: Drag): void {
    const star = this.star();
    if (!star) return;
    const radius = Math.min(MAX_RADIUS_KPC, Math.hypot(x - CX, y - CY) / this.px());
    const azimuth = (((Math.atan2(CY - y, x - CX) * 180) / Math.PI) % 360 + 360) % 360;
    dragNumbers(this.world, star, { galactic_radius: radius, galactic_azimuth: azimuth });
  }

  protected run(action: Promise<void>): void {
    action.catch((error: Error) => this.world.failure.set(error));
  }
}
