import { Injectable, computed, effect, inject, signal, untracked } from "@angular/core";
import type { EntityValue } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { request } from "../../map/api";
import { LogState } from "../../state/log";
import { followsMean, rememberFollowsMean } from "../../state/preferences";
import { WorldState } from "../../state/world";
import { lensData, type Climate } from "./lens-data";

export const FOLLOWERS: [string, string][] = [["semi_major_axis", "semi-major axis"], ["albedo_bond", "albedo"], ["mass", "star mass"]];
const RUNS = { moving: 6, last: 12 };

export interface Aiming {
  change: number | null;
}

interface Aim {
  aiming: Aiming;
  planet: string;
  mean: number;
  runs: number;
}

interface Solved {
  entity_id: string;
  field: string;
  value: EntityValue;
  global_mean: number;
}

const rounded = (value: number) => Number(value.toPrecision(6));

@Injectable({ providedIn: "root" })
export class ClimateTarget {
  private readonly world = inject(WorldState);
  private readonly log = inject(LogState);
  readonly planet = signal<string | null>(null);
  readonly climate = lensData<Climate>("climate", this.planet);
  readonly follower = signal(FOLLOWERS.find(([field]) => field === followsMean())?.[0] ?? FOLLOWERS[0][0]);
  private readonly aimed = signal<{ planet: string; mean: number } | null>(null);
  readonly mean = computed(() => {
    const aimed = this.aimed();
    return aimed?.planet === this.planet() ? aimed!.mean : (this.climate()?.global_mean ?? null);
  });
  private next: Aim | null = null;
  private solving = false;
  moving = false;

  constructor() {
    effect(() => {
      this.climate();
      untracked(() => !this.moving && !this.solving && this.aimed.set(null));
    });
  }

  follow(field: string): void {
    this.follower.set(field);
    rememberFollowsMean(field);
  }

  aim(aiming: Aiming, mean: number, moving = false, planet = this.planet()): void {
    if (!planet) return;
    this.moving = moving;
    this.aimed.set({ planet, mean });
    this.next = { aiming, planet, mean, runs: moving ? RUNS.moving : RUNS.last };
    if (!this.solving) void this.solveAll();
  }

  private async solveAll(): Promise<void> {
    this.solving = true;
    let reached: { planet: string; mean: number } | null = null;
    while (this.next) {
      const aim = this.next;
      this.next = null;
      try {
        const mean = await this.solve(aim);
        reached = mean === null ? null : { planet: aim.planet, mean };
      } catch (error) {
        reached = null;
        this.log.fail((error as Error).message);
      }
    }
    this.solving = false;
    if (!this.moving) this.aimed.set(reached);
  }

  private async solve(aim: Aim): Promise<number | null> {
    const { aiming, planet, mean, runs } = aim;
    const draft = this.world.draft();
    const { body } = await request<Solved>(`/v1/world:solve?entity_id=${encodeURIComponent(planet)}&free=${this.follower()}&mean=${mean}&runs=${runs}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(draft),
    });
    if (this.world.draft() !== draft) {
      if (!this.world.undone().length && this.world.history().length) this.next ??= aim;
      else if (this.next?.aiming === aiming) this.next = null;
      return null;
    }
    const before = this.world.draftEntity(body.entity_id)?.[body.field];
    const value = isQuantity(body.value) ? { ...body.value, value: rounded(body.value.value as number) } : rounded(body.value as number);
    if (numberIn(before) === numberIn(value)) return body.global_mean;
    aiming.change = this.world.edit(body.entity_id, { [body.field]: value }, aiming.change);
    return body.global_mean;
  }
}

function numberIn(value: EntityValue | undefined): unknown {
  return isQuantity(value) ? value.value : value;
}
