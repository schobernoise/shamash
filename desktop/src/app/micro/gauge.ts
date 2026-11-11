import { Component, computed, input } from "@angular/core";
import type { SpanSpec } from "@web/api/generated/entities";

export type GaugeTone = "" | "warn" | "bad";

export function shareOf(value: number, span: SpanSpec): number {
  if (span.scale === "log") {
    if (value <= 0) return -Infinity;
    return Math.log(value / span.low) / Math.log(span.high / span.low);
  }
  return (value - span.low) / (span.high - span.low);
}

export function toneOf(values: number[], span: SpanSpec | null): GaugeTone {
  if (!span || values.every((v) => v >= span.low && v <= span.high)) return "";
  return span.plausible ? "warn" : "bad";
}

@Component({
  selector: "sh-gauge",
  template: `
    <svg viewBox="0 0 100 8" preserveAspectRatio="none" [attr.aria-label]="label()">
      <line class="track" x1="0" y1="6" x2="100" y2="6" />
      @if (band(); as b) {
        <rect class="band" [attr.x]="b.x" y="3" [attr.width]="b.width" height="3" />
      }
      @for (x of marks(); track $index) {
        <line class="mark" [attr.x1]="x" y1="0" [attr.x2]="x" y2="8" />
      }
    </svg>
  `,
  styles: `
    :host {
      display: block;
      height: 6px;
      margin-top: 1px;
    }
    svg {
      display: block;
      width: 100%;
      height: 100%;
      overflow: visible;
    }
    .track {
      stroke: var(--hair);
      stroke-width: 1;
      vector-effect: non-scaling-stroke;
    }
    .band {
      fill: var(--hair-strong);
    }
    .mark {
      stroke: var(--accent);
      stroke-width: 2;
      vector-effect: non-scaling-stroke;
    }
    :host(.warn) .mark {
      stroke: var(--warn);
    }
    :host(.bad) .mark {
      stroke: var(--bad);
    }
  `,
  host: { "[class]": "tone()" },
})
export class Gauge {
  readonly span = input.required<SpanSpec>();
  readonly values = input.required<number[]>();
  readonly between = input<{ low: number; high: number } | null>(null);

  protected readonly tone = computed(() => toneOf(this.values(), this.span()));
  protected readonly marks = computed(() =>
    this.values().map((v) => 100 * Math.min(1, Math.max(0, shareOf(v, this.span())))),
  );
  protected readonly band = computed(() => {
    const between = this.between();
    if (!between) return null;
    const [low, high] = [between.low, between.high].map((v) =>
      100 * Math.min(1, Math.max(0, shareOf(v, this.span()))),
    );
    return { x: low, width: high - low };
  });
  protected readonly label = computed(() => {
    const span = this.span();
    return `${span.plausible ? "plausible" : "domain"} ${span.low} to ${span.high}`;
  });
}
