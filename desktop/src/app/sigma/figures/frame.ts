import { Component, DestroyRef, Directive, ElementRef, type Signal, afterEveryRender, inject, linkedSignal, output, signal } from "@angular/core";
import type { Entity } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { fieldsOf } from "@src/api/generated/entities";
import type { Lock, WorldState } from "../../state/world";
import { clamp, FINE, live, numberOf, spanOf } from "../drawing";

export interface Drag {
  handle: string;
  at: [number, number];
}

@Directive({
  selector: "svg[shFigure]",
  exportAs: "figure",
  host: { "(pointermove)": "move($event)", "(pointerup)": "release()", "(pointercancel)": "release()", "(lostpointercapture)": "release()" },
})
export class FigureDrag {
  readonly dragged = output<Drag>();
  readonly released = output<string>();
  readonly active = signal<string | null>(null);
  private readonly svg = inject<ElementRef<SVGSVGElement>>(ElementRef);
  private at: [number, number] = [0, 0];
  private pointer: [number, number] = [0, 0];

  constructor() {
    this.svg.nativeElement.addEventListener("touchstart", (event) => (event.target as Element).closest(".handle, .grab") && event.preventDefault(), { passive: false });
  }

  grab(event: PointerEvent, handle: string, at: number[]): void {
    this.active.set(handle);
    this.at = [at[0], at[1]];
    this.pointer = [event.clientX, event.clientY];
    this.svg.nativeElement.setPointerCapture(event.pointerId);
    event.preventDefault();
  }

  pointerAt(event: PointerEvent): [number, number] {
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(this.svg.nativeElement.getScreenCTM()!.inverse());
    return [p.x, p.y];
  }

  protected move(event: PointerEvent): void {
    const handle = this.active();
    if (!handle) return;
    const scale = (event.shiftKey ? FINE : 1) / this.svg.nativeElement.getScreenCTM()!.a;
    this.at = [this.at[0] + (event.clientX - this.pointer[0]) * scale, this.at[1] + (event.clientY - this.pointer[1]) * scale];
    this.pointer = [event.clientX, event.clientY];
    this.dragged.emit({ handle, at: this.at });
  }

  protected release(): void {
    const handle = this.active();
    this.active.set(null);
    if (handle) this.released.emit(handle);
  }
}

export function held<T>(figure: Signal<FigureDrag | undefined>, source: () => T): Signal<T> {
  return linkedSignal<T, T>({ source, computation: (next, previous) => (previous && figure()?.active() ? previous.value : next) });
}

const FIT_MARGIN = 12;

@Directive({ selector: "svg[shFit]" })
export class FigureFit {
  private readonly svg = inject<ElementRef<SVGSVGElement>>(ElementRef).nativeElement;
  private readonly drag = inject(FigureDrag, { self: true, optional: true });
  private base: { x: number; y: number; right: number; bottom: number } | null = null;

  constructor() {
    afterEveryRender(() => this.fit());
    const resize = new ResizeObserver(() => this.keepLabelSize());
    resize.observe(this.svg);
    inject(DestroyRef).onDestroy(() => resize.disconnect());
  }

  private keepLabelSize(): void {
    if (!this.base || !this.svg.clientWidth || !this.svg.clientHeight) return;
    const shown = Math.min(this.svg.clientWidth / (this.base.right - this.base.x), this.svg.clientHeight / (this.base.bottom - this.base.y));
    const k = (1 / shown).toFixed(3);
    if (this.svg.style.getPropertyValue("--k") === k) return;
    this.svg.style.setProperty("--k", k);
    this.fit();
  }

  private fit(): void {
    if (this.drag?.active()) return;
    const { x: bx, y: by, width: bw, height: bh } = this.svg.viewBox.baseVal;
    if (!this.base) {
      this.base = { x: bx, y: by, right: bx + bw, bottom: by + bh };
      this.keepLabelSize();
    }
    const content = this.contentBox();
    if (!content) return;
    const contentRight = content.x + content.width;
    const contentBottom = content.y + content.height;
    const x = content.x < this.base.x ? content.x - FIT_MARGIN : this.base.x;
    const y = content.y < this.base.y ? content.y - FIT_MARGIN : this.base.y;
    const right = contentRight > this.base.right ? contentRight + FIT_MARGIN : this.base.right;
    const bottom = contentBottom > this.base.bottom ? contentBottom + FIT_MARGIN : this.base.bottom;
    const viewBox = `${x} ${y} ${right - x} ${bottom - y}`;
    if (this.svg.getAttribute("viewBox") !== viewBox) this.svg.setAttribute("viewBox", viewBox);
  }

  private contentBox(): { x: number; y: number; width: number; height: number } | null {
    const boxes = [...this.svg.children]
      .filter((child): child is SVGGraphicsElement => child instanceof SVGGraphicsElement && !child.classList.contains("bleed"))
      .map(transformedBox)
      .filter((box) => box.width || box.height);
    if (!boxes.length) return null;
    const x = Math.min(...boxes.map((b) => b.x));
    const y = Math.min(...boxes.map((b) => b.y));
    return { x, y, width: Math.max(...boxes.map((b) => b.x + b.width)) - x, height: Math.max(...boxes.map((b) => b.y + b.height)) - y };
  }
}

function transformedBox(element: SVGGraphicsElement): DOMRect {
  const box = element.getBBox();
  const matrix = element.transform.baseVal.consolidate()?.matrix;
  if (!matrix) return box;
  const corners = [[box.x, box.y], [box.x + box.width, box.y], [box.x, box.y + box.height], [box.x + box.width, box.y + box.height]]
    .map(([x, y]) => new DOMPoint(x, y).matrixTransform(matrix));
  const xs = corners.map((p) => p.x);
  const ys = corners.map((p) => p.y);
  return new DOMRect(Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
}

@Component({
  selector: "defs[shFigureDefs]",
  template: `
    <svg:pattern id="stip" width="5" height="5" patternUnits="userSpaceOnUse"><svg:circle cx="1.5" cy="1.5" r="0.75" class="inkfill" /></svg:pattern>
    <svg:pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><svg:path d="M0 0V6" class="ln" /></svg:pattern>
    <svg:filter id="grain" x="0" y="0" width="1" height="1"><svg:feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" stitchTiles="stitch" /><svg:feColorMatrix type="saturate" values="0" /><svg:feComponentTransfer><svg:feFuncA type="linear" slope="0" intercept="0.18" /></svg:feComponentTransfer><svg:feComposite in2="SourceGraphic" operator="in" result="grain" /><svg:feBlend in="SourceGraphic" in2="grain" mode="multiply" /></svg:filter>
    <svg:pattern id="xhatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><svg:path d="M0 0V7M0 0H7" class="dim" /></svg:pattern>
  `,
})
export class FigureDefs {}

export const FIGURE_HOST = ":host { display: grid; place-items: center; width: 100%; height: 100%; min-height: 0; }";

const PARTNERS: Record<Lock["field"], Record<string, [partner: string, power: number]>> = {
  radius: { mass: ["density", 1], density: ["mass", 1] },
  surface_gravity: { mass: ["density", -1 / 2], density: ["mass", -2] },
};

function withPartner(world: WorldState, entity: Entity, values: Record<string, number>, stops: boolean): Record<string, number> | null {
  const lock = world.lock();
  const names = Object.keys(values).filter((name) => name === "mass" || name === "density");
  if (lock?.entityId !== entity.id || names.length !== 1) return values;
  const [name] = names;
  const [partner, power] = PARTNERS[lock.field][name];
  const now = live(world, entity);
  const [before, partnerBefore] = [numberOf(now, name), numberOf(now, partner)];
  if (!before || !partnerBefore) return values;
  if (!(values[name] > 0)) return null;
  const wanted = partnerBefore * (values[name] / before) ** power;
  const span = spanOf(entity, partner);
  const kept = stops && span ? clamp(wanted, Math.min(span.low, partnerBefore), Math.max(span.high, partnerBefore)) : wanted;
  const own = kept === wanted ? values[name] : before * (kept / partnerBefore) ** (1 / power);
  return { ...values, [name]: Number(own.toPrecision(10)), [partner]: Number(kept.toPrecision(10)) };
}

export function editNumbers(world: WorldState, entity: Entity, values: Record<string, number>, stops = false): void {
  const all = withPartner(world, entity, values, stops);
  if (!all) return;
  const withUnits = Object.entries(all).map(([name, value]) => {
    const current = entity[name];
    const unit = isQuantity(current) ? current.unit : fieldsOf(entity.type).find((field) => field.name === name)?.export_unit;
    return [name, unit ? { value, unit } : value];
  });
  world.edit(entity.id, Object.fromEntries(withUnits));
}

export function dragNumbers(world: WorldState, entity: Entity, values: Record<string, number>): void {
  editNumbers(world, entity, Object.fromEntries(Object.entries(values).map(([name, value]) => [name, Number(value.toPrecision(4))])), true);
}
