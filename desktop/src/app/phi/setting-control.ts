import { Component, computed, inject, input, output, signal } from "@angular/core";
import { DomSanitizer, type SafeHtml } from "@angular/platform-browser";
import { FINE, arcPath, clamp, normalized, pt, share, valueAt } from "../sigma/drawing";
import { Select } from "../shell/select";
import { Tip } from "../shell/tooltip";
import type { SpanSpec } from "@src/api/generated/entities";
import type { SettingSpec } from "../map/api";
import { formatNumber, parseNumber, showPlain } from "@src/lib/format";

export type Control = "stepper" | "knob" | "dropdown" | "switch" | "dice";

const KNOB = { c: 22, track: 19, body: 14, pointer: 9, from: -135, to: 135 };
const RELIEF = '<path d="M1.5 14.5l5-8.5 3 5 2-3 5 6.5z" />';
const ANCHOR = '<circle cx="9" cy="3.5" r="1.5" /><path d="M9 5v10.5M5.5 8h7M3 11c0 3 3 4.5 6 4.5s6-1.5 6-4.5" />';
const SWITCH_ICONS: Record<string, string> = {
  "continents:0": '<circle cx="9" cy="9" r="6.5" /><path d="M9 5v4l3 2" />',
  "continents:1": '<path d="M4 1.5h6.5l3.5 3.5v11.5H4z" /><path d="M6.5 13.5l1-4 3-1 1.5 3.5z" />',
  "fresh:0": RELIEF,
  "fresh:1": '<path d="M1.5 14.5l5-8.5 3 5 2-3 5 6.5z" stroke-dasharray="2 1.6" /><path d="M14 1.5v4M12 3.5h4" />',
  "clip:1": '<rect x="1.5" y="4" width="15" height="10" /><rect x="5" y="6.5" width="5" height="4" class="fill" />',
  "clip:0": '<rect x="1.5" y="4" width="15" height="10" /><path d="M1.5 9l5-5M4.5 14l10-10M11 14l5.5-5.5" />',
  "sea_lanes:1": ANCHOR,
  "sea_lanes:0": `${ANCHOR}<path d="M2.5 2.5l13 13" />`,
};
const SEED_MAX = 999_999;
const angleAt = (t: number) => KNOB.from + (KNOB.to - KNOB.from) * t;

@Component({
  selector: "sh-setting-control",
  imports: [Tip, Select],
  template: `
    @switch (control()) {
      @case ("knob") {
        <svg class="knob" viewBox="0 0 44 44" width="44" height="44" role="slider" tabindex="0" [attr.aria-label]="name()" [attr.aria-valuenow]="shown()"
             (pointerdown)="grab($event)" (pointermove)="turn($event)" (pointerup)="release()" (pointercancel)="release()" (keydown)="key($event)">
          <path class="track" [attr.d]="knob().track" />
          <path class="value" [attr.d]="knob().value" />
          <circle class="body" [attr.cx]="KNOB.c" [attr.cy]="KNOB.c" [attr.r]="KNOB.body" />
          <line class="pointer" [attr.x1]="KNOB.c" [attr.y1]="KNOB.c" [attr.x2]="knob().pointer[0]" [attr.y2]="knob().pointer[1]" />
        </svg>
        <input class="sh-pill number" type="text" inputmode="decimal" [value]="focused() ? shown() : formatNumber(shown(), 7)" (focus)="focus($any($event.target))" (blur)="focused.set(false)" (change)="typed($event.target)" />
      }
      @case ("stepper") {
        <output class="sh-pill"><button class="step" aria-label="decrease" (click)="step(-1)">‹</button><input class="number" type="text" inputmode="decimal" [value]="focused() ? value() : formatNumber(value(), 7)" (focus)="focus($any($event.target))" (blur)="focused.set(false)" (change)="typed($event.target)" /><button class="step" aria-label="increase" (click)="step(1)">›</button></output>
      }
      @case ("dice") {
        <button class="sh-cell dice" aria-label="random seed" shTip="random seed" (click)="roll()">
          <svg viewBox="0 0 18 18" aria-hidden="true"><rect x="2.5" y="2.5" width="13" height="13" rx="2.5" /><circle cx="6" cy="6" r="1.1" /><circle cx="12" cy="12" r="1.1" /><circle cx="9" cy="9" r="1.1" /><circle cx="12" cy="6" r="1.1" /><circle cx="6" cy="12" r="1.1" /></svg>
        </button>
        <input class="sh-pill number" type="number" step="1" [value]="value()" (change)="typed($event.target)" />
      }
      @case ("dropdown") {
        <sh-select [options]="choices()" [value]="String(value())" [label]="name()" (changed)="changed.emit(Number($event))" />
      }
      @case ("switch") {
        <div class="sh-grid choice" role="group" [attr.aria-label]="name()">
          @for (option of options(); track option[0]) {
            @if (switchIcon(option[0]); as icon) {
              <button class="sh-cell icon" [attr.aria-pressed]="option[0] === value()" [attr.aria-label]="option[1]" [shTip]="option[1]" [innerHTML]="icon" (click)="changed.emit(option[0])"></button>
            } @else {
              <button class="sh-cell" [attr.aria-pressed]="option[0] === value()" (click)="changed.emit(option[0])">{{ option[1] }}</button>
            }
          }
        </div>
      }
    }
  `,
  styles: `
    :host { display: flex; align-items: center; justify-content: flex-end; gap: 8px; min-width: 0; }
    .knob { flex: none; touch-action: none; cursor: grab; }
    .knob:focus-visible { outline: 1.5px solid var(--accent); outline-offset: 2px; border-radius: 50%; }
    .track { fill: none; stroke: var(--hair-strong); stroke-width: 2; stroke-linecap: round; }
    .value { fill: none; stroke: var(--accent); stroke-width: 2; stroke-linecap: round; }
    .body { fill: var(--surface-raised); filter: drop-shadow(0 1px 1.5px rgba(0, 0, 0, 0.25)); }
    .pointer { stroke: var(--ink); stroke-width: 1.6; stroke-linecap: round; }
    .number { border: none; font: inherit; font-size: 13px; field-sizing: content; min-width: 9ch; text-align: right; appearance: textfield; }
    output .number { all: unset; field-sizing: content; min-width: 2ch; text-align: right; font-variant-numeric: tabular-nums; }
    .number::-webkit-inner-spin-button, .number::-webkit-outer-spin-button { -webkit-appearance: none; margin: 0; }
    .step { all: unset; cursor: pointer; padding: 0 3px; font-size: 12px; opacity: 0.5; }
    .step:hover { opacity: 1; }
    .dice { border: var(--hairline) solid var(--hair-strong); box-shadow: var(--shadow-raise); min-width: 30px; height: 28px; }
    .dice svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.2; }
    .dice circle { fill: currentColor; stroke: none; }
    .choice .sh-cell { height: auto; min-height: 28px; padding: 4px 7px; font-size: 10.5px; line-height: 1.25; text-align: center; white-space: normal; max-width: 10ch; }
    .choice .sh-cell.icon { width: 40px; max-width: none; padding: 0; }
    .choice .sh-cell.icon ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
    .choice .sh-cell.icon ::ng-deep .fill { fill: currentColor; stroke: none; }
    .choice .sh-cell[aria-pressed="true"] { box-shadow: var(--shadow-press), inset 0 0 0 1.5px var(--accent); color: var(--accent-ink); }
  `,
})
export class SettingControl {
  readonly name = input.required<string>();
  readonly value = input.required<number>();
  readonly spec = input<SettingSpec | null>(null);
  readonly control = input<Control>("stepper");
  readonly areas = input<[number, string][]>([]);
  readonly changed = output<number>();
  protected readonly KNOB = KNOB;
  private readonly sanitizer = inject(DomSanitizer);
  private readonly icons = Object.fromEntries(
    Object.entries(SWITCH_ICONS).map(([key, body]) => [key, this.sanitizer.bypassSecurityTrustHtml(`<svg viewBox="0 0 18 18" aria-hidden="true">${body}</svg>`)]),
  );
  private readonly turning = signal<number | null>(null);
  protected readonly focused = signal(false);
  protected readonly formatNumber = formatNumber;
  private held: { angle: number; share: number } | null = null;

  protected switchIcon(value: number): SafeHtml | null {
    return this.icons[`${this.name()}:${value}`] ?? null;
  }

  protected readonly shown = computed(() => this.turning() ?? this.value());
  private readonly range = computed((): SpanSpec | null => {
    const span = this.spec()?.span;
    return span ? { ...span, scale: span.scale === "log" ? "log" : "linear" } : null;
  });
  protected readonly String = String;
  protected readonly Number = Number;
  protected readonly choices = computed(() => this.options().map(([value, label]): [string, string] => [String(value), label]));
  protected readonly options = computed((): [number, string][] => {
    if (this.spec()?.choices) return this.spec()!.choices!;
    return [[0, "whole planet"], ...this.areas()];
  });
  protected readonly knob = computed(() => {
    const range = this.range();
    const t = range ? share(this.shown(), range) : 0;
    return {
      track: arcPath(KNOB.c, KNOB.c, KNOB.track, KNOB.from - 90, KNOB.to - 90),
      value: arcPath(KNOB.c, KNOB.c, KNOB.track, KNOB.from - 90, angleAt(t) - 90),
      pointer: pt(KNOB.c, KNOB.c, KNOB.pointer, angleAt(t) - 90),
    };
  });

  protected grab(event: PointerEvent): void {
    const range = this.range();
    if (!range) return;
    (event.currentTarget as SVGElement).setPointerCapture(event.pointerId);
    this.held = { angle: this.pointerAngle(event), share: share(this.value(), range) };
  }

  private pointerAngle(event: PointerEvent): number {
    const box = (event.currentTarget as SVGElement).getBoundingClientRect();
    return (Math.atan2(event.clientX - (box.left + box.width / 2), box.top + box.height / 2 - event.clientY) * 180) / Math.PI;
  }

  protected turn(event: PointerEvent): void {
    const range = this.range();
    if (!this.held || !range) return;
    const angle = this.pointerAngle(event);
    const turned = (normalized(angle - this.held.angle) * (event.shiftKey ? FINE : 1)) / (KNOB.to - KNOB.from);
    this.held = { angle, share: clamp(this.held.share + turned, 0, 1) };
    this.turning.set(Number(valueAt(this.held.share, range).toPrecision(3)));
  }

  protected release(): void {
    if (!this.held) return;
    this.held = null;
    const value = this.turning();
    this.turning.set(null);
    if (value !== null && value !== this.value()) this.changed.emit(value);
  }

  protected key(event: KeyboardEvent): void {
    const range = this.range();
    const direction = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1 }[event.key];
    if (!range || !direction) return;
    event.preventDefault();
    this.changed.emit(Number(valueAt(clamp(share(this.value(), range) + direction * 0.02, 0, 1), range).toPrecision(3)));
  }

  protected focus(field: HTMLInputElement): void {
    this.focused.set(true);
    showPlain(field, String(this.shown()));
  }

  protected step(direction: number): void {
    const presets = this.spec()?.presets;
    if (presets) {
      const next = direction > 0 ? presets.find((p) => p > this.value()) : presets.filter((p) => p < this.value()).at(-1);
      if (next !== undefined) this.changed.emit(next);
      return;
    }
    const span = this.spec()?.span;
    const decimals = Math.max((String(this.value()).split(".")[1] ?? "").length, span && span.high - span.low <= 1 ? 1 : 0);
    const next = Number((this.value() + direction * 10 ** -decimals).toFixed(decimals));
    this.changed.emit(span ? clamp(next, span.low, span.high) : next);
  }

  protected roll(): void {
    this.changed.emit(Math.floor(Math.random() * (SEED_MAX + 1)));
  }

  protected typed(target: EventTarget | null): void {
    const value = parseNumber((target as HTMLInputElement).value);
    if (!Number.isNaN(value)) this.changed.emit(value);
  }

}
