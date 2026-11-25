import { Component, computed, input } from "@angular/core";

const PIN_STEM = [-8, 12] as const;
const PIN_HEAD = 3;
const CROSS_ARM = 9;
const HIT_RADIUS = 11;

@Component({
  selector: "g[shPin]",
  host: { class: "handle pin", "[attr.transform]": "transform()" },
  template: `
    <svg:circle class="hit" [attr.r]="HIT" />
    <svg:path class="stem" [attr.d]="STEM" />
    <svg:circle class="head" [attr.cx]="HEAD_AT" cy="0" [attr.r]="HEAD" />
  `,
})
export class Pin {
  readonly x = input.required<number>();
  readonly y = input.required<number>();
  readonly normal = input.required<number>();
  protected readonly HIT = HIT_RADIUS;
  protected readonly HEAD = PIN_HEAD;
  protected readonly HEAD_AT = PIN_STEM[1] + PIN_HEAD;
  protected readonly STEM = `M${PIN_STEM[0]} 0H${PIN_STEM[1]}`;
  protected readonly transform = computed(() => `translate(${this.x()} ${this.y()}) rotate(${this.normal()})`);
}

@Component({
  selector: "g[shCrosshair]",
  host: { class: "handle crosshair", "[attr.transform]": "transform()" },
  template: `
    <svg:circle class="hit" [attr.r]="HIT" />
    <svg:path class="stem" [attr.d]="ARMS" />
    <svg:circle class="ring" r="4" />
  `,
})
export class Crosshair {
  readonly x = input.required<number>();
  readonly y = input.required<number>();
  protected readonly HIT = HIT_RADIUS;
  protected readonly ARMS = `M${-CROSS_ARM} 0H-5M5 0H${CROSS_ARM}M0 ${-CROSS_ARM}V-5M0 5V${CROSS_ARM}`;
  protected readonly transform = computed(() => `translate(${this.x()} ${this.y()})`);
}
