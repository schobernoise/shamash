import { Component, computed, input, linkedSignal, output, signal } from "@angular/core";
import { formatNumber, parseNumber, showPlain } from "@src/lib/format";

@Component({
  selector: "sh-number-pill",
  template: `<output class="sh-pill" [class.locked]="locked()">@if (!locked()) {<button class="step" aria-label="decrease" [disabled]="number() === null" (click)="step(-1)">‹</button>}<input class="number" type="text" inputmode="decimal" placeholder="unset" [attr.id]="id() || null" [attr.aria-label]="label() || null" [readOnly]="locked()" [value]="focused() ? text() : number() === null ? '' : formatNumber(number()!, 7)" (focus)="focus($any($event.target))" (blur)="focused.set(false)" (input)="typed($event.target)" />@if (!locked()) {<button class="step" aria-label="increase" [disabled]="number() === null" (click)="step(1)">›</button>}@if (unit()) {<small>{{ unit() }}</small>}</output>`,
  styles: `
    output { white-space: nowrap; }
    output.sh-pill { color: var(--on-field); font-size: 13px; }
    output.locked { background: var(--field-fixed); }
    .number { all: unset; field-sizing: content; min-width: 2ch; max-width: 16ch; text-align: right; font-variant-numeric: tabular-nums; appearance: textfield; }
    .step { all: unset; cursor: pointer; padding: 0 3px; font-size: 12px; opacity: 0.5; }
    .step:hover { opacity: 1; }
    .step:disabled { visibility: hidden; }
    .number:focus-visible { outline: 1.5px solid var(--accent); outline-offset: 2px; border-radius: 2px; }
  `,
})
export class NumberPill {
  readonly value = input.required<number | null>();
  readonly unit = input("");
  readonly label = input("");
  readonly id = input("");
  readonly locked = input(false);
  readonly above = input(-Infinity);
  readonly fromZero = input(1);
  readonly changed = output<number>();
  protected readonly focused = signal(false);
  protected readonly formatNumber = formatNumber;
  protected readonly number = computed(() => {
    const value = this.value();
    return value === null ? null : Number(value.toPrecision(7));
  });
  protected readonly text = linkedSignal<number | null, string>({
    source: this.number,
    computation: (n, typed) => (typed && n !== null && Number(parseNumber(typed.value).toPrecision(7)) === n ? typed.value : String(n ?? "")),
  });

  protected focus(field: HTMLInputElement): void {
    this.text.set(String(this.number() ?? ""));
    showPlain(field, this.text());
    this.focused.set(true);
  }

  protected typed(target: EventTarget | null): void {
    this.text.set((target as HTMLInputElement).value);
    const n = parseNumber(this.text());
    if (n > this.above()) this.changed.emit(n);
  }

  protected step(direction: number): void {
    const n = this.number()!;
    const [mantissa, exponent] = n.toExponential().split("e");
    const unit = n === 0 ? this.fromZero() : 10 ** (Number(exponent) - (mantissa.split(".")[1] ?? "").length);
    const next = n + direction * unit;
    this.changed.emit(Number((next > this.above() ? next : n + (direction * unit) / 10).toPrecision(12)));
  }
}
