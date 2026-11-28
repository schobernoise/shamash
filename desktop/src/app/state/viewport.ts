import { Injectable, computed, signal } from "@angular/core";

export type Size = "mobile" | "tablet" | "desktop";

const MOBILE = matchMedia("(max-width: 599px)");
const TABLET = matchMedia("(max-width: 1023px)");

const sizeNow = (): Size => (MOBILE.matches ? "mobile" : TABLET.matches ? "tablet" : "desktop");

@Injectable({ providedIn: "root" })
export class ViewportState {
  readonly size = signal(sizeNow());
  readonly compact = computed(() => this.size() !== "desktop");

  constructor() {
    for (const query of [MOBILE, TABLET]) query.addEventListener("change", () => this.size.set(sizeNow()));
  }
}
