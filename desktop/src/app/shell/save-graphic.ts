import { Component, ElementRef, computed, inject, input, signal } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { canvasBlob, downloadBlob, pageColour, saveSvg, type GraphicFormat } from "@src/lib/graphic";
import { WorldState } from "../state/world";
import { LogState } from "../state/log";
import { Tip } from "./tooltip";

const ICON = '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M9 2.5V11M5.5 7.5L9 11l3.5-3.5M3 12.5v3h12v-3" /></svg>';

@Component({
  selector: "sh-save-graphic",
  imports: [Tip],
  template: `
    <button class="save" aria-label="Save the graphic" shTip="Save the graphic" [attr.aria-expanded]="open()" [innerHTML]="icon" (click)="open.set(!open())"></button>
    @if (open()) {
      <div class="sh-menu formats" role="menu" aria-label="Save as">
        @for (format of formats(); track format) {
          <button role="menuitem" [disabled]="busy()" (click)="save(format)">{{ format.toUpperCase() }}</button>
        }
      </div>
    }
  `,
  styles: `
    :host { position: absolute; top: 8px; right: 8px; z-index: 6; }
    .save { all: unset; display: grid; place-items: center; width: 34px; height: 22px; border-radius: var(--radius-pill); background: var(--ink); color: var(--on-ink); box-shadow: var(--shadow-raise); cursor: pointer; }
    .save:focus-visible { outline: 1.5px solid var(--accent); outline-offset: 2px; }
    .save ::ng-deep svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
    .formats { position: absolute; top: calc(100% + 6px); right: 0; min-width: 90px; }
  `,
  host: { "(document:pointerdown)": "outside($event)" },
})
export class SaveGraphic {
  readonly name = input("graphic");
  readonly canvas = input<(() => HTMLCanvasElement | null) | null>(null);
  private readonly host: HTMLElement = inject(ElementRef).nativeElement;
  private readonly world = inject(WorldState);
  private readonly notes = inject(LogState);
  protected readonly icon = inject(DomSanitizer).bypassSecurityTrustHtml(ICON);
  protected readonly open = signal(false);
  protected readonly busy = signal(false);
  protected readonly formats = computed((): GraphicFormat[] => (this.canvas() ? ["png", "jpg"] : ["png", "svg", "jpg"]));

  protected outside(event: PointerEvent): void {
    if (!this.host.contains(event.target as Node)) this.open.set(false);
  }

  protected async save(format: GraphicFormat): Promise<void> {
    const file = `${this.world.draft()?.world.name || "world"}-${this.name()}`.replace(/[^\w.-]+/g, "_");
    this.busy.set(true);
    try {
      const canvas = this.canvas();
      if (canvas) {
        const drawn = canvas();
        if (!drawn) throw new Error("nothing is drawn yet");
        downloadBlob(`${file}.${format}`, await canvasBlob(format === "jpg" ? onPage(drawn) : drawn, format as "png" | "jpg"));
      } else {
        const svg = this.drawing();
        if (!svg) throw new Error("no drawing to save");
        await saveSvg(svg, file, format);
      }
      this.notes.inform(`saved ${file}.${format}`);
      this.open.set(false);
    } catch (error) {
      this.notes.fail(`the graphic was not saved: ${(error as Error).message}`);
    } finally {
      this.busy.set(false);
    }
  }

  private drawing(): SVGSVGElement | null {
    const scope = this.host.parentElement;
    const svgs = Array.from(scope?.querySelectorAll("svg") ?? []).filter((svg) => !svg.closest("sh-save-graphic") && !svg.parentElement?.closest("svg"));
    return svgs.sort((a, b) => area(b) - area(a))[0] ?? null;
  }
}

function area(svg: SVGSVGElement): number {
  const box = svg.getBoundingClientRect();
  return box.width * box.height;
}

function onPage(canvas: HTMLCanvasElement): HTMLCanvasElement {
  const filled = document.createElement("canvas");
  [filled.width, filled.height] = [canvas.width, canvas.height];
  const context = filled.getContext("2d")!;
  context.fillStyle = pageColour();
  context.fillRect(0, 0, filled.width, filled.height);
  context.drawImage(canvas, 0, 0);
  return filled;
}
