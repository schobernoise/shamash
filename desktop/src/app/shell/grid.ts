import { DestroyRef, Directive, ElementRef, inject } from "@angular/core";

@Directive({ selector: "[shGrid]", host: { class: "sh-slide" } })
export class Grid {
  private readonly host: HTMLElement = inject(ElementRef).nativeElement;
  private placed = false;

  constructor() {
    const mutations = new MutationObserver(() => this.place());
    mutations.observe(this.host, { subtree: true, childList: true, attributes: true, attributeFilter: ["aria-pressed"] });
    const resizes = new ResizeObserver(() => this.place());
    resizes.observe(this.host);
    inject(DestroyRef).onDestroy(() => {
      mutations.disconnect();
      resizes.disconnect();
    });
  }

  private place(): void {
    const cell = this.host.querySelector<HTMLElement>(':scope > [aria-pressed="true"]');
    const style = this.host.style;
    style.setProperty("--sel-on", cell ? "1" : "0");
    if (!cell) return;
    if (!this.placed) this.host.classList.add("settling");
    style.setProperty("--sel-x", `${cell.offsetLeft}px`);
    style.setProperty("--sel-y", `${cell.offsetTop}px`);
    style.setProperty("--sel-w", `${cell.offsetWidth}px`);
    style.setProperty("--sel-h", `${cell.offsetHeight}px`);
    style.setProperty("--sel-radius", this.radiusOf(cell));
    if (!this.placed) this.applyWithoutTransition();
    this.placed = true;
  }

  private radiusOf(cell: HTMLElement): string {
    const r = "var(--radius-cell)";
    const first = cell === this.host.firstElementChild;
    const last = cell === this.host.lastElementChild;
    if (first && last) return r;
    const vertical = this.host.classList.contains("vertical");
    if (first) return vertical ? `${r} ${r} 0 0` : `${r} 0 0 ${r}`;
    if (last) return vertical ? `0 0 ${r} ${r}` : `0 ${r} ${r} 0`;
    return "0";
  }

  private applyWithoutTransition(): void {
    void getComputedStyle(this.host, "::after").transform;
    this.host.classList.remove("settling");
  }
}
