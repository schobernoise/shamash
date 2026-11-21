import { Component, Directive, ElementRef, inject, output } from "@angular/core";
import type { Entity } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import type { WorldState } from "../../state/world";

export interface Drag {
  handle: string;
  at: [number, number];
}

@Directive({
  selector: "svg[shFigure]",
  exportAs: "figure",
  host: { "(pointermove)": "move($event)", "(pointerup)": "release()", "(pointercancel)": "release()" },
})
export class FigureDrag {
  readonly dragged = output<Drag>();
  private readonly svg = inject<ElementRef<SVGSVGElement>>(ElementRef);
  private active: string | null = null;

  grab(event: PointerEvent, handle: string): void {
    this.active = handle;
    this.svg.nativeElement.setPointerCapture(event.pointerId);
    event.preventDefault();
  }

  at(event: PointerEvent): [number, number] {
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(this.svg.nativeElement.getScreenCTM()!.inverse());
    return [p.x, p.y];
  }

  protected move(event: PointerEvent): void {
    if (this.active) this.dragged.emit({ handle: this.active, at: this.at(event) });
  }

  protected release(): void {
    this.active = null;
  }
}

@Component({
  selector: "defs[shFigureDefs]",
  template: `
    <svg:pattern id="stip" width="5" height="5" patternUnits="userSpaceOnUse"><svg:circle cx="1.5" cy="1.5" r="0.75" class="inkfill" /></svg:pattern>
    <svg:pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><svg:path d="M0 0V6" class="ln" /></svg:pattern>
    <svg:pattern id="xhatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><svg:path d="M0 0V7M0 0H7" class="dim" /></svg:pattern>
  `,
})
export class FigureDefs {}

export const FIGURE_HOST = ":host { display: grid; place-items: center; width: 100%; height: 100%; min-height: 0; }";

export function editNumber(world: WorldState, entity: Entity, name: string, value: number): void {
  const current = entity[name];
  world.edit(entity.id, name, isQuantity(current) ? { value, unit: current.unit } : value);
}
