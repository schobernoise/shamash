import { Info } from "../shell/info";
import { Cards } from "../sigma/cards";
import { Editable } from "../sigma/editable";
import { Component, computed, inject, signal } from "@angular/core";
import { ApiError } from "@src/api/client";
import type { Entity } from "@src/api/types";
import { formatValue, unitOf } from "@src/lib/format";
import { inputRows, numbersOf, outputRows } from "../sigma/rows";
import { WorldState } from "../state/world";

const W = 1000;
const H = 620;
const CX = W / 2;
const CY = H / 2;
const GRID_KPC = 300;
const EXTENT_MARGIN = 1.15;
const PLANE_PX = 240;
const Z_PX = 120;
const LABEL_WIDTH_PX = 130;
const LABEL_HEIGHT_PX = 16;
const LABEL_SHIFTS = [0, 1, -1, 2, -2, 3, -3];
const NEW_GALAXY_OFFSET_KPC = 500;

const INPUTS = ["mass", "x", "y", "z"];
const OUTPUTS = ["distance_from_home", "solar_systems"];

interface Placed {
  entity: Entity;
  x: number;
  y: number;
  lift: number;
  r: number;
  home: boolean;
  labelY: number;
}

function kpc(entity: Entity, key: string): number {
  return numbersOf(entity[key])[0] ?? 0;
}

function plane(x: number, y: number, extent: number): [number, number] {
  const u = x / extent;
  const v = y / extent;
  return [CX + (u - v) * PLANE_PX * 0.86, CY + (u + v) * PLANE_PX * 0.36];
}

function discRadius(entity: Entity): number {
  const mass = numbersOf(entity["mass"])[0] ?? 1;
  return Math.max(3, 4 + 5 * Math.log10(mass / 1e7));
}

function isHome(entity: Entity): boolean {
  const systems = entity["solar_systems"];
  return Array.isArray(systems) && systems.length > 0;
}

@Component({
  selector: "sh-neighbourhood",
  imports: [Cards, Editable, Info],
  templateUrl: "./neighbourhood.html",
  styleUrls: ["./solar-system.css", "./neighbourhood.css"],
})
export class NeighbourhoodLens {
  protected text(entity: Entity, field: string): string {
    const value = (this.world.draftEntity(entity.id) ?? entity)[field];
    return typeof value === "string" ? value : "";
  }

  protected readonly world = inject(WorldState);
  protected readonly W = W;
  protected readonly H = H;
  protected readonly blocked = signal<string | null>(null);

  protected readonly galaxies = computed(() => this.world.entities().filter((e) => e.type === "Galaxy"));
  protected readonly home = computed(() =>
    this.galaxies().find((e) => e.id === this.world.activeStar()?.["parent_galaxy"]) ?? this.galaxies().find(isHome),
  );
  protected readonly selected = computed((): Entity | undefined => {
    const chosen = this.world.selected();
    return chosen?.type === "Galaxy" ? chosen : (this.home() ?? this.galaxies()[0]);
  });

  protected readonly extent = computed(() => {
    const reach = Math.max(0, ...this.galaxies().flatMap((g) => ["x", "y", "z"].map((key) => Math.abs(kpc(g, key)))));
    return Math.max(GRID_KPC, Math.ceil((reach * EXTENT_MARGIN) / GRID_KPC) * GRID_KPC);
  });
  protected readonly grid = computed(() => {
    const extent = this.extent();
    const lines: { from: [number, number]; to: [number, number] }[] = [];
    for (let k = -extent; k <= extent; k += GRID_KPC) {
      lines.push({ from: plane(k, -extent, extent), to: plane(k, extent, extent) });
      lines.push({ from: plane(-extent, k, extent), to: plane(extent, k, extent) });
    }
    return lines;
  });
  protected readonly corner = computed(() => plane(this.extent(), this.extent(), this.extent()));

  protected readonly placed = computed(() => {
    const byWeight = [...this.galaxies()].sort((a, b) => discRadius(b) - discRadius(a));
    const labelled: [number, number][] = [];
    const placed = byWeight.map((entity): Placed => {
      const [x, y] = plane(kpc(entity, "x"), kpc(entity, "y"), this.extent());
      const lift = (kpc(entity, "z") / this.extent()) * Z_PX;
      const r = discRadius(entity);
      const [lx, ly] = [x + r + 6, y - lift + 5];
      const free = (dy: number) => labelled.every(([ox, oy]) => Math.abs(ox - lx) > LABEL_WIDTH_PX || Math.abs(oy - (ly + dy)) >= LABEL_HEIGHT_PX);
      const shift = (LABEL_SHIFTS.find((s) => free(s * LABEL_HEIGHT_PX)) ?? 0) * LABEL_HEIGHT_PX;
      labelled.push([lx, ly + shift]);
      return { entity, x, y, lift, r, home: isHome(entity), labelY: ly + shift };
    });
    return placed.sort((a, b) => a.y - b.y);
  });

  protected readonly inputs = computed(() => {
    const galaxy = this.selected();
    return galaxy ? inputRows(galaxy, this.world.draftEntity(galaxy.id), this.world.errorKeys()).filter((row) => INPUTS.includes(row.name)) : [];
  });
  protected readonly outputs = computed(() => {
    const galaxy = this.selected();
    return galaxy ? outputRows(galaxy).filter((row) => OUTPUTS.includes(row.name)) : [];
  });

  protected nameOf(entity: Entity): string {
    return String(entity["name"] || entity.id);
  }

  protected distanceOf(entity: Entity): string {
    if (isHome(entity)) return "home";
    const value = entity["distance_from_home"];
    return value === undefined ? "" : `${formatValue(value)} ${unitOf(value)}`;
  }

  protected select(entity: Entity, event?: Event): void {
    event?.stopPropagation();
    this.blocked.set(null);
    this.world.selectedId.set(entity.id);
  }

  protected deselect(): void {
    this.blocked.set(null);
    this.world.selectedId.set(null);
  }

  protected run(action: Promise<void>): void {
    action.catch((error: Error) => this.world.failure.set(error));
  }

  protected async addGalaxy(): Promise<void> {
    const home = this.home();
    const x = (home ? kpc(home, "x") : 0) + NEW_GALAXY_OFFSET_KPC;
    const values = { mass: "1e9:MSol", x: `${x}:kpc`, y: `${home ? kpc(home, "y") : 0}:kpc`, z: `${home ? kpc(home, "z") : 0}:kpc` };
    await this.world.create({ type: "Galaxy", values });
  }

  protected async remove(galaxy: Entity): Promise<void> {
    try {
      await this.world.remove(galaxy.id);
      this.blocked.set(null);
    } catch (error) {
      if (error instanceof ApiError && error.code === "ENTITY_HAS_DEPENDENTS") this.blocked.set(error.message);
      else throw error;
    }
  }
}
