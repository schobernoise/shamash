import { Component, computed, inject, signal } from "@angular/core";
import { Select } from "../../shell/select";
import { ClimateTarget, FOLLOWERS, type Aiming } from "../lenses/climate-target";
import { NumberPill } from "../number-pill";

const ABSOLUTE_ZERO = -273.15;
const TYPING_MS = 600;

@Component({
  selector: "sh-mean-target",
  imports: [NumberPill, Select],
  host: { "(focusin)": "start()", "(focusout)": "typed.set(null)" },
  template: `
    <span>mean</span>
    <sh-number-pill [value]="shown()" unit="°C" label="mean" [above]="ABSOLUTE_ZERO" (changed)="type($event)" />
    <sh-select [options]="FOLLOWERS" [value]="target.follower()" label="Target" (changed)="target.follow($event)" />
  `,
  styles: `:host { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 12px; } sh-select { margin-left: auto; }`,
})
export class MeanTarget {
  protected readonly target = inject(ClimateTarget);
  protected readonly ABSOLUTE_ZERO = ABSOLUTE_ZERO;
  protected readonly FOLLOWERS = FOLLOWERS;
  protected readonly typed = signal<number | null>(null);
  protected readonly shown = computed(() => {
    const mean = this.target.mean();
    return this.typed() ?? (mean === null ? null : Number(mean.toFixed(1)));
  });
  private aiming: Aiming = { change: null };
  private timer = 0;

  protected start(): void {
    this.aiming = { change: null };
  }

  protected type(mean: number): void {
    this.typed.set(mean);
    clearTimeout(this.timer);
    const [aiming, planet] = [this.aiming, this.target.planet()];
    this.timer = window.setTimeout(() => {
      this.target.aim(aiming, mean, false, planet);
      if (!(document.activeElement instanceof HTMLInputElement)) this.typed.set(null);
    }, TYPING_MS);
  }
}
