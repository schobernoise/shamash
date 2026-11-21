import { DestroyRef, Directive, ElementRef, inject, input } from "@angular/core";

const DELAY_MS = 300;
const GAP = 6;
const MARGIN = 8;

@Directive({
  selector: "[shTip]",
  host: { "(mouseenter)": "show()", "(mouseleave)": "hide()", "(focusin)": "show()", "(focusout)": "hide()", "(pointerdown)": "hide()" },
})
export class Tip {
  readonly shTip = input<string | null | undefined>("");
  private readonly host: HTMLElement = inject(ElementRef).nativeElement;
  private bubble: HTMLElement | null = null;
  private timer = 0;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.hide());
  }

  protected show(): void {
    const text = this.shTip();
    if (!text) return;
    clearTimeout(this.timer);
    this.timer = window.setTimeout(() => this.open(text), DELAY_MS);
  }

  protected hide(): void {
    clearTimeout(this.timer);
    this.bubble?.remove();
    this.bubble = null;
  }

  private open(text: string): void {
    this.hide();
    const bubble = document.createElement("div");
    bubble.className = "sh-tip";
    bubble.setAttribute("role", "tooltip");
    bubble.textContent = text;
    document.body.append(bubble);
    const host = this.host.getBoundingClientRect();
    const below = host.bottom + GAP + bubble.offsetHeight < window.innerHeight;
    bubble.style.left = `${Math.max(MARGIN, Math.min(host.left, window.innerWidth - bubble.offsetWidth - MARGIN))}px`;
    bubble.style.top = `${below ? host.bottom + GAP : host.top - GAP - bubble.offsetHeight}px`;
    this.bubble = bubble;
  }
}
