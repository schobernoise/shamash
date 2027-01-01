import { Info } from "../shell/info";
import { Tip } from "../shell/tooltip";
import { Component, computed, inject, input } from "@angular/core";
import { WorldState, type Lock } from "../state/world";
import { Gauge, toneOf } from "../micro/gauge";
import type { Row } from "./rows";
import { DegreeDial } from "./widgets/degree-dial";
import { FactorBars } from "./widgets/factor-bars";
import { SunGlyph } from "./widgets/sun-glyph";

const COLOUR_FIELDS = ["star_color", "sky_color", "plant_color"];
const LOCKABLE: Record<string, Lock["field"][]> = { Planet: ["radius", "surface_gravity"], Moon: ["radius"] };
const DARK_TEXT = "#1c1d1f";
const LIGHT_TEXT = "#f5f4f1";

@Component({
  selector: "sh-readout",
  imports: [Tip, Info, DegreeDial, FactorBars, Gauge, SunGlyph],
  template: `
    @let r = row();
    <div class="sh-readout" [class.lead]="lead()" [class.warn]="tone() !== ''">
      <span class="sh-micro">{{ r.label }}@if (r.description) {<sh-info [text]="r.description" [docs]="r.docs" />}@if (lockable(); as field) {<button class="lock" [attr.aria-pressed]="locked()" [attr.aria-label]="'Lock ' + r.label" [shTip]="'Lock ' + r.label" (click)="toggleLock(field)"><svg viewBox="0 0 12 14" aria-hidden="true"><path d="M2 6.5h8v6H2z" /><path [attr.d]="locked() ? 'M4 6.5V4a2 2 0 0 1 4 0v2.5' : 'M4 6.5V4a2 2 0 0 1 4 0'" /></svg></button>}</span>
      @if (r.name === "convection_degree" && !r.invalid) {
        <sh-degree-dial [value]="r.numbers[0] ?? null" />
      } @else if (r.name === "habitability_factors" && !r.invalid) {
        <sh-factor-bars [scores]="r.value" />
      } @else {
        <span class="line">
          <span class="value" [class.sh-pill]="!lead() && !r.invalid" [class.unavailable]="r.invalid" [class.swatch]="!!swatch()" [style.background]="swatch()?.background" [style.color]="swatch()?.text">{{ r.shown }}@if (r.unit) {<small>{{ r.unit }}</small>}</span>
          @if (r.name === "main_star_apparent_brightness" && r.numbers.length) { <sh-sun-glyph [values]="r.numbers" /> }
        </span>
      }
      @if (r.span && r.numbers.length) {
        <sh-gauge [class]="tone()" [span]="r.span" [values]="r.numbers" [between]="r.band" />
      }
    </div>
  `,
  styles: `.unavailable { color: var(--ink-faint); font-size: 13px; } .value.sh-pill { font-size: 13px; } .value.swatch { box-shadow: inset 0 0 0 1px var(--hair); } .line { display: flex; align-items: center; gap: 10px; } .lock { all: unset; cursor: pointer; margin-left: 8px; color: var(--ink-dim); vertical-align: -2px; } .lock svg { display: block; width: 12px; height: 14px; fill: none; stroke: currentColor; } .lock:hover { color: var(--ink); } .lock[aria-pressed="true"] { color: var(--accent-ink); } .lock[aria-pressed="true"] path:first-child { fill: currentColor; } .lock:focus-visible { outline: 1.5px solid var(--accent); }`,
})
export class Readout {
  private readonly world = inject(WorldState);
  readonly row = input.required<Row>();
  readonly lead = input(false);
  protected readonly lockable = computed(() => LOCKABLE[this.world.byId().get(this.row().entityId)?.type ?? ""]?.find((field) => field === this.row().name) ?? null);
  protected readonly locked = computed(() => this.world.lock()?.entityId === this.row().entityId && this.world.lock()?.field === this.row().name);
  protected readonly tone = computed(() => toneOf(this.row().numbers, this.row().span));
  protected readonly swatch = computed(() => {
    const hex = COLOUR_FIELDS.includes(this.row().name) ? this.row().shown.match(/#[0-9a-f]{6}/i)?.[0] : undefined;
    if (!hex) return null;
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    return { background: hex, text: 0.299 * r + 0.587 * g + 0.114 * b > 140 ? DARK_TEXT : LIGHT_TEXT };
  });

  protected toggleLock(field: Lock["field"]): void {
    this.world.lock.set(this.locked() ? null : { entityId: this.row().entityId, field });
  }
}
