import { Component, computed, inject, input, output } from "@angular/core";
import type { Entity } from "@web/api/types";
import { isQuantity } from "@web/api/types";
import { formatNumber } from "@web/lib/format";
import { WorldState } from "../state/world";
import { nameOf } from "./model";
import { along, arcPath, arcTicks, clamp, lerp, lineTicks, numberOf, pt, sector, share, spanOf, valueAt } from "./drawing";

const SOLAR_LUMINOSITY_W = 3.828e26;
const MOON_IN_EARTH_RADII = 0.2727;
const STAR = { cx: 330, cy: 340, r: 150, mass: [70, 610, 200, 470] as const };
const BODY = { cx: 320, cy: 330, mass: [60, 620, 200, 500] as const };

const fmt = (value: number | null, digits = 3) => (value === null ? "—" : formatNumber(value, digits));

@Component({
  selector: "sh-foundation-figure",
  styles: `:host { display: grid; place-items: center; width: 100%; height: 100%; min-height: 0; }`,
  template: `
    <svg class="fig" viewBox="0 0 640 640" role="img" [attr.aria-label]="nameOf(entity()) + ' drawing'"
         (pointermove)="drag($event)" (pointerup)="active = null" (pointercancel)="active = null">
      <defs>
        <pattern id="stip" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="0.75" class="inkfill" /></pattern>
        <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V6" class="ln" /></pattern>
        <pattern id="xhatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><path d="M0 0V7M0 0H7" class="dim" /></pattern>
      </defs>
      @if (star(); as s) {
        @for (loop of s.loops; track $index) {
          <path [attr.d]="loop.d" fill="none" [attr.stroke]="s.colour" [attr.stroke-width]="loop.width" stroke-linecap="round" opacity="0.85" />
          <path class="ln" [attr.d]="loop.d" />
        }
        <circle [attr.cx]="S.cx" [attr.cy]="S.cy" [attr.r]="S.r" [attr.fill]="s.colour" />
        <circle [attr.cx]="S.cx" [attr.cy]="S.cy" [attr.r]="S.r" fill="url(#stip)" opacity="0.22" />
        <path [attr.d]="s.cut" class="paper" />
        <path [attr.d]="s.cut" fill="url(#xhatch)" class="ln" />
        <path [attr.d]="s.core" [attr.fill]="s.colour" class="ln" />
        <circle [attr.cx]="S.cx" [attr.cy]="S.cy" [attr.r]="S.r" class="ln15" />
        <circle [attr.cx]="S.cx" [attr.cy]="S.cy" [attr.r]="s.coreR" class="ln dash" />
        <path class="dim" [attr.d]="s.coreLeader" />
        <text class="note" [attr.x]="S.cx + 196" [attr.y]="S.cy + 215">core · fusion</text>
        <path class="ln" [attr.d]="s.lumArc" />
        @for (tick of s.lumTicks; track $index) { <path [class]="tick.long ? 'ln' : 'dim'" [attr.d]="tick.d" /> }
        <path class="acc" [attr.d]="s.lumValue" />
        <text class="note" [attr.transform]="s.lumLabel">luminosity · {{ fmt(s.luminosity) }} L☉</text>
        <path class="ln" [attr.d]="s.ageAxis" />
        <path stroke="var(--ok)" stroke-width="4" [attr.d]="s.stable" />
        <text [attr.x]="S.cx + 18" [attr.y]="s.stableLabelY">stable</text>
        <text class="note" [attr.x]="S.cx - 12" [attr.y]="s.ageTop + 6" text-anchor="end">age · 0 – {{ fmt(s.ageHigh, 2) }} Ga</text>
        <circle class="handle" [attr.cx]="S.cx" [attr.cy]="s.ageY" r="8" (pointerdown)="grab($event, 'age')" />
        <text class="big" [attr.x]="S.cx - 16" [attr.y]="s.ageY + 5" text-anchor="end">{{ fmt(s.age) }} Ga</text>
        <path class="ln" [attr.d]="massLine(S.mass)" />
        @for (tick of s.massTicks; track $index) { <path [class]="tick.long ? 'ln' : 'dim'" [attr.d]="tick.d" /> }
        <text class="note" [attr.transform]="'translate(' + (S.mass[0] - 6) + ' ' + (S.mass[1] - 26) + ') rotate(-47)'">mass</text>
        <circle class="handle" [attr.cx]="s.massAt[0]" [attr.cy]="s.massAt[1]" r="8" (pointerdown)="grab($event, 'mass')" />
        <text class="big" [attr.x]="s.massAt[0] + 16" [attr.y]="s.massAt[1] + 20">{{ fmt(s.mass) }} M☉</text>
        @if (s.wind !== null) {
          <path class="acc" [attr.d]="s.windArcs[0]" />
          <path class="acc" [attr.d]="s.windArcs[1]" />
          <text class="note" [attr.transform]="s.windLabel">wind · {{ fmt(s.wind) }} km/s</text>
        }
        <text class="note" x="26" y="60">{{ s.starClass }}</text>
      }
      @if (body(); as b) {
        <defs>
          <mask id="shade"><rect width="640" height="640" fill="white" /><circle [attr.cx]="B.cx - b.r * 0.32" [attr.cy]="B.cy - b.r * 0.3" [attr.r]="b.r * 1.08" fill="black" /></mask>
          <clipPath id="disc"><circle [attr.cx]="B.cx" [attr.cy]="B.cy" [attr.r]="b.r" /></clipPath>
        </defs>
        <circle [attr.cx]="B.cx" [attr.cy]="B.cy" [attr.r]="b.r" class="paper" />
        <g clip-path="url(#disc)">
          <rect width="640" height="640" fill="url(#stip)" mask="url(#shade)" opacity="0.75" />
          <path [attr.d]="b.cap" fill="url(#hatch)" [attr.opacity]="b.capOpacity" />
          <ellipse [attr.cx]="B.cx" [attr.cy]="B.cy" [attr.rx]="b.r" [attr.ry]="b.r * 0.2" class="dim" [attr.transform]="'rotate(' + b.tilt + ' ' + B.cx + ' ' + B.cy + ')'" />
        </g>
        <path [attr.d]="b.cut" class="ground" />
        <path [attr.d]="b.cut" fill="url(#xhatch)" class="ln" />
        @if (b.core) { <path [attr.d]="b.core" fill="var(--m-foundation)" class="ln" /> }
        <circle [attr.cx]="B.cx" [attr.cy]="B.cy" [attr.r]="b.r" class="ln15" />
        @if (b.cmf !== null) {
          <path class="dim" [attr.d]="b.coreLeader" />
          <text class="note" [attr.x]="B.cx + b.r + 46" [attr.y]="B.cy + b.r * 0.55 + 5">core · {{ fmt(b.cmf, 3) }} % of mass</text>
        }
        @if (b.albedo !== null) {
          <path class="dim" [attr.d]="b.albedoLeader" />
          <text class="note" [attr.x]="B.cx + b.r + 46" [attr.y]="B.cy - b.r * 0.25 + 5">albedo · {{ fmt(b.albedo, 2) }}</text>
        }
        @if (b.axis; as axis) {
          <path class="ln" [attr.d]="axis.line" />
          <path class="dim dash" [attr.d]="axis.normal" />
          <path class="acc" [attr.d]="axis.arc" />
          <circle class="handle" [attr.cx]="axis.top[0]" [attr.cy]="axis.top[1]" r="8" (pointerdown)="grab($event, 'tilt')" />
          <text class="big" [attr.x]="axis.top[0] + 14" [attr.y]="axis.top[1] - 6">{{ fmt(b.tilt) }}°</text>
          <text class="note" [attr.x]="B.cx + 12" [attr.y]="B.cy - b.r - 82">axial tilt</text>
        }
        @if (b.density; as d) {
          <path class="ln" [attr.d]="d.arc" />
          @for (tick of d.ticks; track $index) { <path [class]="tick.long ? 'ln' : 'dim'" [attr.d]="tick.d" /> }
          <circle class="handle" [attr.cx]="d.at[0]" [attr.cy]="d.at[1]" r="7" (pointerdown)="grab($event, 'density')" />
          <text class="note" [attr.transform]="d.label">density · {{ fmt(d.value, 4) }} kg/m³</text>
        }
        @if (b.mass; as m) {
          <path class="ln" [attr.d]="massLine(B.mass)" />
          @for (tick of m.ticks; track $index) { <path [class]="tick.long ? 'ln' : 'dim'" [attr.d]="tick.d" /> }
          <text class="note" [attr.transform]="'translate(' + (B.mass[0] - 8) + ' ' + (B.mass[1] - 30) + ') rotate(-41)'">mass</text>
          <circle class="handle" [attr.cx]="m.at[0]" [attr.cy]="m.at[1]" r="8" (pointerdown)="grab($event, 'mass')" />
          <text class="big" [attr.x]="m.at[0] + 16" [attr.y]="m.at[1] + 20">{{ fmt(m.value) }} {{ m.unit }}</text>
        }
        @for (other of b.others; track other.id) {
          <g class="clickable" (click)="go.emit(other.id)">
            <circle [attr.cx]="560" [attr.cy]="other.y" [attr.r]="other.r" class="paper" />
            <circle [attr.cx]="560" [attr.cy]="other.y" [attr.r]="other.r" class="ln" />
            <circle [attr.cx]="560" [attr.cy]="other.y" [attr.r]="other.r + 10" class="hit" />
            <text class="note" x="560" [attr.y]="other.y + other.r + 22" text-anchor="middle">{{ other.name }}</text>
          </g>
        }
      }
    </svg>
  `,
})
export class FoundationFigure {
  private readonly world = inject(WorldState);
  readonly entity = input.required<Entity>();
  readonly go = output<string>();
  protected active: string | null = null;
  protected readonly S = STAR;
  protected readonly B = BODY;
  protected readonly fmt = fmt;
  protected readonly nameOf = nameOf;

  protected readonly star = computed(() => {
    const e = this.entity();
    if (e.type !== "Star") return null;
    const { cx, cy, r } = STAR;
    const colour = Array.isArray(e["star_color"]) ? String(e["star_color"][1]) : "var(--star)";
    const mass = numberOf(e, "mass") ?? 1;
    const luminosity = (numberOf(e, "luminosity") ?? SOLAR_LUMINOSITY_W) / SOLAR_LUMINOSITY_W;
    const age = numberOf(e, "current_age") ?? 0;
    const lifetime = numberOf(e, "max_age");
    const wind = numberOf(e, "wind_velocity");
    const ageSpan = spanOf(e, "current_age");
    const ageHigh = Math.max(ageSpan?.high ?? 15, lifetime ?? 0, age);
    const ageTop = 40;
    const ageBot = cy - r - 16;
    const ageY = lerp(ageBot, ageTop, clamp(age / ageHigh, 0, 1));
    const stableY = lerp(ageBot, ageTop, clamp((lifetime ?? ageHigh) / ageHigh, 0, 1));
    const coreR = r * clamp(0.18 + 0.1 * Math.log10(mass + 1), 0.12, 0.45);
    const lumA = lerp(196, 286, clamp(Math.log(luminosity / 1e-3) / Math.log(1e8), 0, 1));
    const massSpan = spanOf(e, "mass");
    const t = massSpan ? share(mass, massSpan) : 0.5;
    const [mx0, my0, mx1, my1] = STAR.mass;
    const loops = ([[-38, 1], [128, 0.8], [200, 0.65]] as const).map(([a, s]) => {
      const [x0, y0] = pt(cx, cy, r, a - 7);
      const [x1, y1] = pt(cx, cy, r, a + 7);
      const [qx, qy] = pt(cx, cy, r + 95 * s, a - 18);
      const [qx2, qy2] = pt(cx, cy, r + 95 * s, a + 18);
      return { d: `M${x0} ${y0}C${qx} ${qy} ${qx2} ${qy2} ${x1} ${y1}`, width: 10 * s };
    });
    return {
      colour,
      loops,
      mass,
      luminosity,
      age,
      ageHigh,
      ageTop,
      ageY,
      wind: wind === null ? null : wind / 1000,
      starClass: typeof e["star_class"] === "string" ? e["star_class"] : "",
      coreR,
      cut: sector(cx, cy, r, 10, 100),
      core: sector(cx, cy, coreR, 10, 100),
      coreLeader: `M${pt(cx, cy, coreR * 0.7, 55).join(" ")}L${cx + 190} ${cy + 210}`,
      lumArc: arcPath(cx, cy, 262, 196, 286),
      lumTicks: arcTicks(cx, cy, 262, 196, 286, 32, 4),
      lumValue: arcPath(cx, cy, 262, 196, lumA),
      lumLabel: `translate(${pt(cx, cy, 284, 214).join(" ")}) rotate(-66)`,
      ageAxis: `M${cx} ${ageBot}L${cx} ${ageTop}M${cx - 5} ${ageBot}L${cx + 5} ${ageBot}M${cx - 5} ${ageTop}L${cx + 5} ${ageTop}`,
      stable: `M${cx + 8} ${ageBot}L${cx + 8} ${Math.max(stableY, ageTop)}`,
      stableLabelY: (ageBot + Math.max(stableY, ageTop)) / 2,
      massTicks: lineTicks(mx0, my0, mx1, my1, 20, 5),
      massAt: [lerp(mx0, mx1, t), lerp(my0, my1, t)],
      windArcs: [arcPath(cx, cy, r + 60, -50, -26), arcPath(cx, cy, r + 74, -50, -26)],
      windLabel: `translate(${pt(cx, cy, r + 90, -48).join(" ")}) rotate(52)`,
    };
  });

  protected readonly body = computed(() => {
    const e = this.entity();
    if (e.type !== "Planet" && e.type !== "Moon") return null;
    const { cx, cy } = BODY;
    const radius = (numberOf(e, "radius") ?? 1) * (e.type === "Moon" ? MOON_IN_EARTH_RADII : 1);
    const r = clamp(125 * radius ** 0.45, 50, 200);
    const cmf = numberOf(e, "core_mass_fraction");
    const coreR = cmf === null ? 0 : r * Math.sqrt(cmf / 100);
    const tilt = numberOf(e, "axial_tilt");
    const albedo = numberOf(e, "albedo_bond");
    const densitySpan = spanOf(e, "density");
    const density = numberOf(e, "density");
    const massSpan = spanOf(e, "mass");
    const mass = numberOf(e, "mass");
    const [mx0, my0, mx1, my1] = BODY.mass;
    const dA = density !== null && densitySpan ? lerp(150, 215, share(density, densitySpan)) : null;
    const mt = mass !== null && massSpan ? share(mass, massSpan) : null;
    const top = pt(cx, cy, r + 70, -90 + (tilt ?? 0));
    const entities = this.world.entities();
    const linked = e.type === "Planet"
      ? entities.filter((m) => m.type === "Moon" && m["parent_planet"] === e.id)
      : entities.filter((p) => p.id === e["parent_planet"]);
    return {
      r,
      cmf,
      albedo,
      tilt: tilt ?? 0,
      cap: `M${cx - r} ${cy - r * 0.55}q${r * 0.5} ${-r * 0.25} ${r * 0.9} ${r * 0.05}t${r * 0.6} ${-r * 0.2}v${-r}h${-2 * r}z`,
      capOpacity: clamp((albedo ?? 0.3) * 1.6, 0.1, 1),
      cut: sector(cx, cy, r, -10, 70),
      core: coreR > 1 ? sector(cx, cy, coreR, -10, 70) : null,
      coreLeader: `M${pt(cx, cy, coreR * 0.6, 30).join(" ")}L${cx + r + 40} ${cy + r * 0.55}`,
      albedoLeader: `M${cx + r * 0.55} ${cy - r * 0.45}L${cx + r + 40} ${cy - r * 0.25}`,
      axis: tilt === null ? null : {
        top,
        line: `M${pt(cx, cy, r + 40, 90 + tilt).join(" ")}L${top.join(" ")}`,
        normal: `M${cx} ${cy + r + 40}L${cx} ${cy - r - 76}`,
        arc: arcPath(cx, cy, r + 54, -90, -90 + tilt),
      },
      density: dA === null ? null : {
        value: density,
        arc: arcPath(cx, cy, r + 46, 150, 215),
        ticks: arcTicks(cx, cy, r + 46, 150, 215, 14, 2),
        at: pt(cx, cy, r + 46, dA),
        label: `translate(${pt(cx, cy, r + 70, 200).join(" ")}) rotate(-75)`,
      },
      mass: mt === null ? null : {
        value: mass,
        unit: isQuantity(e["mass"]) ? e["mass"].unit : "",
        ticks: lineTicks(mx0, my0, mx1, my1, 20, 5),
        at: [lerp(mx0, mx1, mt), lerp(my0, my1, mt)],
      },
      others: linked.map((other, i) => ({
        id: other.id,
        name: nameOf(other),
        y: 520 - i * 70,
        r: e.type === "Planet" ? 12 : 34,
      })),
    };
  });

  protected massLine([x0, y0, x1, y1]: readonly number[]): string {
    return `M${x0} ${y0}L${x1} ${y1}`;
  }

  protected grab(event: PointerEvent, handle: string): void {
    this.active = handle;
    (event.currentTarget as Element).closest("svg")?.setPointerCapture(event.pointerId);
    event.preventDefault();
  }

  protected drag(event: PointerEvent): void {
    if (!this.active) return;
    const svg = event.currentTarget as SVGSVGElement;
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM()!.inverse());
    const at: [number, number] = [p.x, p.y];
    const e = this.entity();
    if (this.active === "mass") {
      const span = spanOf(e, "mass");
      const line = e.type === "Star" ? STAR.mass : BODY.mass;
      if (span) this.set("mass", valueAt(along(line[0], line[1], line[2], line[3], at), span));
    }
    if (this.active === "age") {
      const s = this.star();
      if (s) this.set("current_age", clamp(((STAR.cy - STAR.r - 16 - p.y) / (STAR.cy - STAR.r - 16 - s.ageTop)) * s.ageHigh, 0, s.ageHigh));
    }
    if (this.active === "tilt") {
      this.set("axial_tilt", clamp(Math.atan2(p.x - BODY.cx, BODY.cy - p.y) / (Math.PI / 180), 0, 90));
    }
    if (this.active === "density") {
      const span = spanOf(e, "density");
      const angle = (Math.atan2(p.y - BODY.cy, p.x - BODY.cx) * 180) / Math.PI;
      if (span) this.set("density", valueAt(clamp(((angle < 0 ? angle + 360 : angle) - 150) / 65, 0, 1), span));
    }
  }

  private set(name: string, value: number): void {
    const e = this.entity();
    const current = e[name];
    this.world.edit(e.id, name, isQuantity(current) ? { value, unit: current.unit } : value);
  }
}
