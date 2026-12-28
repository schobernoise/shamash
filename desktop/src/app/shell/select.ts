import { Component, ElementRef, computed, inject, input, output, signal } from "@angular/core";

const LIST_GAP = 6;
const MARGIN = 8;

@Component({
  selector: "sh-select",
  template: `
    <button type="button" class="sh-select" aria-haspopup="listbox" [attr.aria-expanded]="!!place()" [attr.aria-label]="label() || null" [disabled]="disabled()"
            (click)="place() ? close() : show()" (keydown)="key($event)"><span>{{ chosen() }}</span></button>
    @if (place(); as p) {
      <div class="sh-select-list" role="listbox" [attr.aria-label]="label() || null" [style.left.px]="p.left" [style.right.px]="p.right" [style.top.px]="p.top" [style.min-width.px]="p.width" [style.max-width.px]="p.room">
        @for (option of options(); track option[0]; let i = $index) {
          <div role="option" [attr.aria-selected]="option[0] === value()" [class.lit]="i === lit()" (mouseenter)="lit.set(i)" (click)="pick(option[0])">{{ option[1] }}</div>
        }
      </div>
    }
  `,
  styles: `:host { display: inline-block; }`,
  host: { "(document:pointerdown)": "outside($event)", "(document:wheel)": "close()", "(window:resize)": "close()" },
})
export class Select {
  readonly options = input.required<[string, string][]>();
  readonly value = input<string | null>(null);
  readonly label = input("");
  readonly disabled = input(false);
  readonly changed = output<string>();
  private readonly host: HTMLElement = inject(ElementRef).nativeElement;
  protected readonly place = signal<{ left: number | null; right: number | null; top: number; width: number; room: number } | null>(null);
  protected readonly lit = signal(0);
  protected readonly chosen = computed(() => this.options().find(([value]) => value === this.value())?.[1] ?? "—");

  protected show(): void {
    const box = this.host.getBoundingClientRect();
    this.lit.set(Math.max(0, this.options().findIndex(([value]) => value === this.value())));
    const fromRight = box.left + box.width / 2 > innerWidth / 2;
    this.place.set({
      left: fromRight ? null : box.left,
      right: fromRight ? innerWidth - box.right : null,
      top: box.bottom + LIST_GAP,
      width: box.width,
      room: (fromRight ? box.right : innerWidth - box.left) - MARGIN,
    });
  }

  protected close(): void {
    this.place.set(null);
  }

  protected pick(value: string): void {
    this.close();
    if (value !== this.value()) this.changed.emit(value);
  }

  protected outside(event: PointerEvent): void {
    if (!this.host.contains(event.target as Node)) this.close();
  }

  protected key(event: KeyboardEvent): void {
    const count = this.options().length;
    if (event.key === "Escape" && this.place()) {
      event.stopPropagation();
      this.close();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!this.place()) return this.show();
      this.lit.update((i) => (i + (event.key === "ArrowDown" ? 1 : count - 1)) % count);
    } else if ((event.key === "Enter" || event.key === " ") && this.place()) {
      event.preventDefault();
      this.pick(this.options()[this.lit()][0]);
    } else if (event.key === "Tab") {
      this.close();
    }
  }
}
