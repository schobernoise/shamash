import { Pin } from "../handles";
import { Component, computed, inject, input } from "@angular/core";
import type { Entity } from "@src/api/types";
import { formatNumber } from "@src/lib/format";
import { WorldState } from "../../state/world";
import { arcPath, clamp, live, numberOf, pt, share, spanOf, valueAt } from "../drawing";
import { FIGURE_HOST, FigureDefs, FigureFit, FigureDrag, editNumber, type Drag } from "./frame";

const CX = 320;
const BASE = 470;
const R = 260;
const EARTH_RADIUS_KM = 6371;
const LABEL_GAP = 18;
const LABEL_EDGE_PERCENT = 15;
const WEDGE_HALF_DEG = 7;
const WEDGES: [string, string, number][] = [
  ["mantle_viscosity", "mantle viscosity", 220],
  ["radiogenic_abundance", "radiogenic abundance", 270],
  ["yield_stress", "yield stress", 320],
];

const fmt = (value: number | null, digits = 3) => (value === null ? "—" : formatNumber(value, digits));

@Component({
  selector: "sh-tectonics-figure",
  imports: [FigureDefs, FigureFit, FigureDrag, Pin],
  styles: FIGURE_HOST,
  template: `
    @let f = figure();
    <svg class="fig" viewBox="0 0 640 640" shFit role="img" aria-label="Tectonics drawing" shFigure #fig="figure" (dragged)="drag($event)">
      <defs shFigureDefs></defs>
      <g class="day">
        <path [attr.d]="f.mantle" class="paper" />
        <path [attr.d]="f.mantle" fill="url(#xhatch)" opacity="0.4" />
        <path [attr.d]="f.rim" class="ln15" />
        @if (f.core) { <path [attr.d]="f.core" fill="var(--m-foundation)" class="ln" /> }
        @for (cell of f.cells; track $index) {
          <ellipse [attr.cx]="cell.cx" [attr.cy]="cell.cy" [attr.rx]="cell.rx" [attr.ry]="cell.ry" [attr.transform]="cell.rotate" class="ln" [attr.stroke-dasharray]="cell.dash" />
          <path class="accfill" [attr.d]="cell.arrow" [attr.transform]="cell.arrowRotate" />
        }
      </g>
      <path [attr.d]="f.continents" stroke="var(--m-tectonics)" stroke-width="9" fill="none" stroke-linecap="butt" />
      <g shPin [x]="f.handle[0]" [y]="f.handle[1]" [normal]="f.handleAngle" (pointerdown)="fig.grab($event, 'continents')" />
      @for (w of f.wedges; track w.field) {
        <path [attr.d]="w.d" class="wedge" />
        <text class="wedge-label" [attr.transform]="w.label" [attr.text-anchor]="w.anchor">{{ w.name }}</text>
        <g shPin [x]="w.tip[0]" [y]="w.tip[1]" [normal]="w.angle + 90" (pointerdown)="fig.grab($event, w.field)" />
      }
      <path id="continents-label-path" [attr.d]="f.labelPath" fill="none" />
      <text class="note halo" text-anchor="middle"><textPath href="#continents-label-path" [attr.startOffset]="f.labelOffset + '%'"><tspan class="name">continents</tspan> {{ fmt(f.fraction * 100, 3) }} % of the surface</textPath></text>
      <text class="note" text-anchor="middle"><textPath href="#continents-label-path" [attr.startOffset]="f.labelOffset + '%'"><tspan class="name">continents</tspan> {{ fmt(f.fraction * 100, 3) }} % of the surface</textPath></text>
      <path class="ln" [attr.d]="'M' + (CX - R - 20) + ' ' + BASE + 'H' + (CX + R + 20)" />
      <path class="dim" [attr.d]="f.cellLeader" />
      <text class="note" x="24" [attr.y]="BASE - R - 34">{{ f.degree }} convection cells</text>
      <text class="big" [attr.x]="CX" [attr.y]="BASE + 40" text-anchor="middle">{{ f.regime }}</text>
      <text [attr.x]="CX" [attr.y]="BASE + 60" text-anchor="middle">plates {{ fmt(f.speed) }} mm/yr · heat flux {{ fmt(f.flux) }} mW/m² · radiogenic {{ fmt(f.radiogenic) }} pW/kg</text>
      @if (f.mantleDepth !== null) { <text class="from" [attr.x]="CX" [attr.y]="BASE + 84" text-anchor="middle">mantle {{ fmt(f.mantleDepth) }} km</text> }
    </svg>
  `,
})
export class TectonicsFigure {
  private readonly world = inject(WorldState);
  readonly entity = input.required<Entity>();
  protected readonly CX = CX;
  protected readonly BASE = BASE;
  protected readonly R = R;
  protected readonly fmt = fmt;

  protected readonly figure = computed(() => {
    const e = live(this.world, this.entity());
    const body = this.world.byId().get(String(e["parent_moon_or_planet"]));
    const coreKm = body ? numberOf(body, "core_radius") : null;
    const radius = body ? numberOf(body, "radius") : null;
    const coreR = coreKm && radius ? R * clamp(coreKm / (radius * EARTH_RADIUS_KM), 0, 0.95) : 0;
    const degree = Math.round(clamp(numberOf(e, "convection_degree") ?? 4, 1, 16));
    const fraction = clamp(numberOf(e, "continental_fraction") ?? 0, 0, 1);
    const ring = (coreR + R) / 2;
    const width = (R - coreR) / 2;
    const cells = Array.from({ length: degree }, (_, i) => {
      const [a0, a1] = [180 + (i * 180) / degree, 180 + ((i + 1) * 180) / degree];
      const am = (a0 + a1) / 2;
      const [x, y] = pt(CX, BASE, ring, am);
      const tip = pt(CX, BASE, ring + width * 0.55, am);
      return {
        cx: x,
        cy: y,
        rx: width * 0.55,
        ry: ((Math.PI * ring) / degree / 2) * 0.8,
        rotate: `rotate(${am + 90} ${x} ${y})`,
        dash: i % 2 ? "0" : "5 3",
        arrow: `M${tip.join(" ")}l${i % 2 ? -6 : 6} -3v6z`,
        arrowRotate: `rotate(${am + 90} ${tip.join(" ")})`,
      };
    });
    const end = 180 + fraction * 180;
    const wedgeR = Math.max(coreR, R * 0.4) * 0.92;
    const wedges = WEDGES.map(([field, name, angle]) => {
      const span = spanOf(e, field);
      const value = numberOf(e, field);
      const length = wedgeR * (span && value !== null ? clamp(share(value, span), 0.06, 1) : 0.06);
      const [l0, l1] = [pt(CX, BASE, length, angle - WEDGE_HALF_DEG), pt(CX, BASE, length, angle + WEDGE_HALF_DEG)];
      const right = angle > 270;
      return {
        field,
        name,
        d: `M${CX} ${BASE}L${l0.join(" ")}A${length} ${length} 0 0 1 ${l1.join(" ")}Z`,
        tip: pt(CX, BASE, length, angle),
        angle,
        label: `translate(${pt(CX, BASE, 14, angle).join(" ")}) rotate(${right ? angle : angle + 180})`,
        anchor: right ? "start" : "end",
      };
    });
    const flux = numberOf(e, "surface_heat_flux");
    const radiogenic = numberOf(e, "radiogenic_heating");
    return {
      degree,
      fraction,
      cells,
      regime: typeof e["tectonic_regime"] === "string" ? e["tectonic_regime"] : "",
      speed: numberOf(e, "plate_speed"),
      flux: flux === null ? null : flux * 1000,
      radiogenic: radiogenic === null ? null : radiogenic * 1e12,
      mantleDepth: numberOf(e, "mantle_depth"),
      mantle: `M${CX - R} ${BASE}A${R} ${R} 0 0 1 ${CX + R} ${BASE}Z`,
      rim: `M${CX - R} ${BASE}A${R} ${R} 0 0 1 ${CX + R} ${BASE}`,
      core: coreR > 1 ? `M${CX - coreR} ${BASE}A${coreR} ${coreR} 0 0 1 ${CX + coreR} ${BASE}Z` : null,
      wedges,
      wedgeR,
      labelPath: arcPath(CX, BASE, R + LABEL_GAP, 180, 360),
      labelOffset: clamp(((end - 180) / 180) * 100, LABEL_EDGE_PERCENT, 100 - LABEL_EDGE_PERCENT),
      continents: fraction > 0 ? arcPath(CX, BASE, R + 5, 180, end) : "",
      handle: pt(CX, BASE, R + 5, end),
      handleAngle: end,
      cellLeader: `M${pt(CX, BASE, ring, 200).join(" ")}L60 ${BASE - R - 28}`,
    };
  });

  protected drag({ handle, at: [x, y] }: Drag): void {
    const wedge = WEDGES.find(([field]) => field === handle);
    if (wedge) {
      const span = spanOf(this.entity(), handle);
      const wedgeR = this.figure().wedgeR;
      if (span) editNumber(this.world, this.entity(), handle, Number(valueAt(clamp(Math.hypot(x - CX, y - BASE) / wedgeR, 0, 1), span).toPrecision(4)));
      return;
    }
    const angle = (Math.atan2(y - BASE, x - CX) * 180) / Math.PI;
    const turned = angle < 0 ? angle + 360 : angle;
    editNumber(this.world, this.entity(), "continental_fraction", Number(clamp((turned - 180) / 180, 0, 1).toFixed(3)));
  }
}
