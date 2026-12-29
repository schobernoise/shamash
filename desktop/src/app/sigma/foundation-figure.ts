import { Pin } from "./handles";
import { Tip } from "../shell/tooltip";
import { WatchState, ageLocked, newestSnapshot } from "../state/watch";
import { Component, computed, inject, input, output, viewChild } from "@angular/core";
import type { Entity } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { atmosphereOf, skyOf } from "@src/lib/colors";
import { formatNumber } from "@src/lib/format";
import { WorldState } from "../state/world";
import { nameOf } from "./model";
import { FIGURE_HOST, FigureDefs, FigureFit, FigureDrag, dragNumbers, held, type Drag } from "./figures/frame";
import { along, ageAxisEnd, arcPath, arcTicks, clamp, earthRadii, flips, fromNorth, lerp, lineTicks, live, luminosityShare, numberOf, pt, sector, share, spanOf, upright, valueAt } from "./drawing";

const SOLAR_LUMINOSITY_W = 3.828e26;
const STAR = { cx: 330, cy: 340, r: 150 };
const STAR_MASS = { inner: 33.85, innerAngle: 135, outer: 224.83, outerAngle: 133.919 };
const STAR_LUMINOSITY_GAP = 112;
const STAR_AGE_LENGTH = 134;
const DRAWN_RADIUS_EXPONENT = 0.45;
const BODY_MASS_ANGLE = 132;
const BODY = { cx: 320, cy: 330 };
const BODY_MASS_GAP = 80;
const BODY_MASS_LENGTH = 150;
const LUMINOSITY_END_ANGLE = 263;
const LOOP_FOOT_DEG = 6;
const LOOP_BODY_DEG = 11;
const LOOP_HEIGHT = 122;
const WIND_RADIUS = 60;
const WIND_GAP = [5, 34] as const;
const WIND_ANGLE = -26;
const END_GAP = 16;
const CORE_ANGLE = 10;
const LIQUID_ANGLE = 50;
const LARGEST_CORE = 0.95;
const LIQUID_GREY = 0.22;
const SOLID_GREY = 0.45;

const GLOW_EDGE = 0.72;
const LUMINOSITY_LABEL_ANGLE = (196 + LUMINOSITY_END_ANGLE) / 2;
const RADIUS_ANGLE = 200;
const LUMINOSITY_LABEL_GAP = 134;
const fmt = (value: number | null, digits = 3) => (value === null ? "—" : formatNumber(value, digits));

@Component({
  selector: "sh-foundation-figure",
  imports: [FigureDefs, FigureFit, FigureDrag, Pin, Tip],
  styles: FIGURE_HOST,
  template: `
    <svg class="fig" viewBox="0 0 640 640" shFit role="img" [attr.aria-label]="nameOf(entity()) + ' drawing'" shFigure #fig="figure" (dragged)="drag($event)">
      <defs shFigureDefs></defs>
      @if (star(); as s) {
        <defs>
          <radialGradient id="glow">
            <stop [attr.offset]="GLOW_EDGE" [attr.stop-color]="s.colour" stop-opacity="0.4" />
            <stop offset="1" [attr.stop-color]="s.colour" stop-opacity="0" />
          </radialGradient>
        </defs>
        <circle [attr.cx]="S.cx" [attr.cy]="S.cy" [attr.r]="s.r / GLOW_EDGE" fill="url(#glow)" />
        @for (loop of s.loops; track $index) {
          <path [attr.d]="loop.d" fill="none" [attr.stroke]="s.colour" [attr.stroke-width]="loop.width" stroke-linecap="round" opacity="0.85" />
          <path class="ln" [attr.d]="loop.d" />
        }
        <g class="day">
          <circle [attr.cx]="S.cx" [attr.cy]="S.cy" [attr.r]="s.r" [attr.fill]="s.colour" />
          <circle [attr.cx]="S.cx" [attr.cy]="S.cy" [attr.r]="s.r" fill="url(#stip)" opacity="0.22" />
          <path [attr.d]="s.cut" class="paper" />
          <path [attr.d]="s.cut" fill="url(#xhatch)" class="ln" />
          <path [attr.d]="s.core" [attr.fill]="s.colour" class="ln" />
          <circle [attr.cx]="S.cx" [attr.cy]="S.cy" [attr.r]="s.r" class="ln15" />
          <circle [attr.cx]="S.cx" [attr.cy]="S.cy" [attr.r]="s.coreR" class="ln dash" />
          <path class="ln" [attr.d]="s.radiusLine" />
          <text class="note" text-anchor="middle" [attr.transform]="s.radiusLabel"><tspan class="name">radius</tspan> {{ fmt(s.radius) }} R☉</text>
        </g>
        <path class="ln" [attr.d]="s.lumArc" />
        @for (tick of s.lumTicks; track $index) { <path [class]="tick.long ? 'ln' : 'dim'" [attr.d]="tick.d" /> }
        <path class="acc" [attr.d]="s.lumValue" />
        <text class="note" text-anchor="middle" [attr.transform]="s.lumLabel"><tspan class="name">luminosity</tspan> {{ fmt(s.luminosity) }} L☉</text>
        <path class="ln" [attr.d]="s.ageAxis" />
        <path stroke="var(--ok)" stroke-width="4" [attr.d]="s.stable" />
        <text [attr.x]="S.cx + 18" [attr.y]="s.stableLabelY">stable</text>
        <text class="note" [attr.x]="S.cx" [attr.y]="s.ageTop - 12" text-anchor="middle"><tspan class="name">age</tspan></text>
        <g shPin [x]="S.cx" [y]="s.ageY" [normal]="180" [class.locked]="!!s.newest" [shTip]="s.newest ? ageLocked(s.newest) : ''" (pointerdown)="s.newest || fig.grab($event, 'age', [S.cx, s.ageY])" />
        <text class="big" [attr.x]="S.cx - 26" [attr.y]="s.ageY + 5" text-anchor="end">{{ fmt(s.age) }} Ga</text>
        <path class="ln" [attr.d]="massLine(s.massLine)" />
        @for (tick of s.massTicks; track $index) { <path [class]="tick.long ? 'ln' : 'dim'" [attr.d]="tick.d" /> }
        <text class="note" [attr.transform]="'translate(' + (s.massLine[0] - 6) + ' ' + (s.massLine[1] - 26) + ') rotate(-47)'"><tspan class="name">mass</tspan></text>
        <g shPin [x]="s.massAt[0]" [y]="s.massAt[1]" [normal]="starMassNormal(s.massLine)" (pointerdown)="fig.grab($event, 'mass', s.massAt)" />
        <text class="big" [attr.x]="s.massAt[0] + 16" [attr.y]="s.massAt[1] + 20">{{ fmt(s.mass) }} M☉</text>
        @if (s.wind !== null) {
          <path class="acc" [attr.d]="s.windArcs[0]" />
          <path class="acc" [attr.d]="s.windArcs[1]" />
          <text class="note" [attr.transform]="s.windLabel"><tspan class="name">wind</tspan> {{ fmt(s.wind) }} km/s</text>
          @if (s.windPin; as pin) { <g shPin [x]="pin[0]" [y]="pin[1]" [normal]="WIND_ANGLE" (pointerdown)="fig.grab($event, 'wind', pin)" /> }
        }
        @for (end of s.ends; track $index) { <text class="end" [attr.x]="end.x" [attr.y]="end.y" [attr.text-anchor]="end.anchor">{{ end.text }}</text> }
        <text class="note" x="26" y="60">{{ s.starClass }}</text>
      }
      @if (body(); as b) {
        <defs>
          <mask id="shade"><rect width="640" height="640" fill="white" /><circle [attr.cx]="B.cx - b.r * 0.32" [attr.cy]="B.cy - b.r * 0.3" [attr.r]="b.r * 1.08" fill="black" /></mask>
          <clipPath id="disc"><circle [attr.cx]="B.cx" [attr.cy]="B.cy" [attr.r]="b.r" /></clipPath>
        </defs>
        <g class="day">
          <circle [attr.cx]="B.cx" [attr.cy]="B.cy" [attr.r]="b.r" class="paper" />
          <g clip-path="url(#disc)">
            <rect width="640" height="640" fill="url(#stip)" mask="url(#shade)" opacity="0.75" />
            <path [attr.d]="b.cap" fill="url(#hatch)" [attr.opacity]="b.capOpacity" />
            <ellipse [attr.cx]="B.cx" [attr.cy]="B.cy" [attr.rx]="b.r" [attr.ry]="b.r * 0.2" class="dim" [attr.transform]="'rotate(' + b.tilt + ' ' + B.cx + ' ' + B.cy + ')'" />
          </g>
          <path [attr.d]="b.cut" class="ground" />
          <path [attr.d]="b.cut" fill="url(#xhatch)" class="ln" />
          @if (b.core) { <path [attr.d]="b.core" class="ln inkfill" [attr.fill-opacity]="LIQUID_GREY" /> }
          @if (b.solid) { <path [attr.d]="b.solid" class="ln inkfill" [attr.fill-opacity]="SOLID_GREY" /> }
          <circle [attr.cx]="B.cx" [attr.cy]="B.cy" [attr.r]="b.r" class="ln15" />
        </g>
        @if (b.cmf !== null) {
          <path class="dim" [attr.d]="b.coreLeader" />
          <text class="note" [attr.x]="B.cx + b.r + 46" [attr.y]="B.cy + b.r * 0.55 + 5"><tspan class="name">core</tspan> {{ fmt(b.cmf, 3) }} % of mass</text>
        }
        @if (b.liquidPin; as pin) { <g shPin [x]="pin[0]" [y]="pin[1]" [normal]="LIQUID_ANGLE" shTip="core liquid fraction" (pointerdown)="fig.grab($event, 'liquid', pin)" /> }
        @if (b.corePin; as pin) { <g shPin [x]="pin[0]" [y]="pin[1]" [normal]="CORE_ANGLE" shTip="core mass fraction" (pointerdown)="fig.grab($event, 'core', pin)" /> }
        @if (b.albedo !== null) {
          <path class="dim" [attr.d]="b.albedoLeader" />
          <text class="note" [attr.x]="B.cx + b.r + 46" [attr.y]="B.cy - b.r * 0.25 + 5"><tspan class="name">albedo</tspan> {{ fmt(b.albedo, 2) }}</text>
        }
        @if (b.axis; as axis) {
          <path class="ln" [attr.d]="axis.line" />
          <path class="dim dash" [attr.d]="axis.normal" />
          <path class="acc" [attr.d]="axis.arc" />
          <g shPin [x]="axis.top[0]" [y]="axis.top[1]" [normal]="b.tilt - 90" (pointerdown)="fig.grab($event, 'tilt', axis.top)" />
          <text class="note" [attr.x]="axis.top[0] + 14" [attr.y]="axis.top[1] - 6"><tspan class="name">axial tilt</tspan> {{ fmt(b.tilt) }}°</text>
        }
        @if (b.density; as d) {
          <path class="ln" [attr.d]="d.arc" />
          @for (tick of d.ticks; track $index) { <path [class]="tick.long ? 'ln' : 'dim'" [attr.d]="tick.d" /> }
          <g shPin [x]="d.at[0]" [y]="d.at[1]" [normal]="d.angle" (pointerdown)="fig.grab($event, 'density', d.at)" />
          <text class="note" text-anchor="middle" [attr.transform]="d.label"><tspan class="name">density</tspan> {{ fmt(d.value, 4) }} kg/m³</text>
        }
        @if (b.mass; as m) {
          <path class="ln" [attr.d]="massLine(m.line)" />
          @for (tick of m.ticks; track $index) { <path [class]="tick.long ? 'ln' : 'dim'" [attr.d]="tick.d" /> }
          <text class="note" [attr.transform]="'translate(' + (m.line[0] - 8) + ' ' + (m.line[1] - 30) + ') rotate(' + upright(BODY_MASS_ANGLE - 180) + ')'"><tspan class="name">mass</tspan></text>
          <g shPin [x]="m.at[0]" [y]="m.at[1]" [normal]="BODY_MASS_ANGLE + 90" (pointerdown)="fig.grab($event, 'mass', m.at)" />
          <text class="big" [attr.x]="m.at[0] + 16" [attr.y]="m.at[1] + 20">{{ fmt(m.value) }} {{ m.unit }}</text>
        }
        @for (end of b.ends; track $index) { <text class="end" [attr.x]="end.x" [attr.y]="end.y" [attr.text-anchor]="end.anchor">{{ end.text }}</text> }
        @for (other of b.others; track other.id) {
          <g class="clickable" (click)="go.emit(other.id)">
            <g class="day">
              <circle [attr.cx]="560" [attr.cy]="other.y" [attr.r]="other.r" class="paper" [style.fill]="other.sky" />
              <circle [attr.cx]="560" [attr.cy]="other.y" [attr.r]="other.r" class="ln" />
            </g>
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
  private readonly watch = inject(WatchState);
  protected readonly ageLocked = ageLocked;
  readonly entity = input.required<Entity>();
  readonly go = output<string>();
  protected readonly S = STAR;
  protected readonly B = BODY;
  protected readonly GLOW_EDGE = GLOW_EDGE;
  protected readonly BODY_MASS_ANGLE = BODY_MASS_ANGLE;
  protected readonly upright = upright;
  protected readonly fmt = fmt;
  protected readonly nameOf = nameOf;

  protected readonly WIND_ANGLE = WIND_ANGLE;
  protected readonly CORE_ANGLE = CORE_ANGLE;
  protected readonly LIQUID_ANGLE = LIQUID_ANGLE;
  protected readonly LIQUID_GREY = LIQUID_GREY;
  protected readonly SOLID_GREY = SOLID_GREY;
  private readonly drawn = computed(() => {
    const e = this.entity();
    if (e.type === "Star") return drawnRadius(STAR.r, numberOf(e, "radius") ?? 1);
    return Math.max(drawnRadius(125, earthRadii(e)), 50);
  });
  private readonly fig = viewChild(FigureDrag);
  private readonly around = held(this.fig, () => this.drawn());
  private readonly ageHigh = held(this.fig, () => ageAxisEnd(this.entity()));

  protected readonly star = computed(() => {
    const e = live(this.world, this.entity());
    if (e.type !== "Star") return null;
    const { cx, cy } = STAR;
    const r = this.drawn();
    const around = this.around();
    const colour = Array.isArray(e["star_color"]) ? String(e["star_color"][1]) : "var(--star)";
    const mass = numberOf(e, "mass") ?? 1;
    const luminosity = (numberOf(e, "luminosity") ?? SOLAR_LUMINOSITY_W) / SOLAR_LUMINOSITY_W;
    const age = numberOf(e, "current_age") ?? 0;
    const lifetime = numberOf(e, "max_age");
    const wind = numberOf(e, "wind_velocity");
    const windSpan = spanOf(e, "wind_velocity");
    const windGap = lerp(WIND_GAP[0], WIND_GAP[1], wind !== null && windSpan ? share(wind, windSpan) : 0.5);
    const ageHigh = this.ageHigh();
    const ageBot = cy - around - 16;
    const ageTop = ageBot - STAR_AGE_LENGTH;
    const ageY = lerp(ageBot, ageTop, clamp(age / ageHigh, 0, 1));
    const stableY = lerp(ageBot, ageTop, clamp((lifetime ?? ageHigh) / ageHigh, 0, 1));
    const coreR = r * clamp(0.18 + 0.1 * Math.log10(mass + 1), 0.12, 0.45);
    const lumA = lerp(196, LUMINOSITY_END_ANGLE, luminosityShare(luminosity));
    const massSpan = spanOf(e, "mass");
    const t = massSpan ? share(mass, massSpan) : 0.5;
    const massLine = starMassLine(around);
    const [mx0, my0, mx1, my1] = massLine;
    const loops = ([[-38, 1], [100, 0.8], [200, 0.65]] as const).map(([a, s]) => {
      const [x0, y0] = pt(cx, cy, r, a - LOOP_FOOT_DEG);
      const [x1, y1] = pt(cx, cy, r, a + LOOP_FOOT_DEG);
      const [qx, qy] = pt(cx, cy, r + LOOP_HEIGHT * s, a - LOOP_BODY_DEG);
      const [qx2, qy2] = pt(cx, cy, r + LOOP_HEIGHT * s, a + LOOP_BODY_DEG);
      return { d: `M${x0} ${y0}C${qx} ${qy} ${qx2} ${qy2} ${x1} ${y1}`, width: 10 * s };
    });
    return {
      r,
      around,
      massLine,
      colour,
      loops,
      mass,
      luminosity,
      age,
      newest: newestSnapshot(this.watch.fingerprint(), this.world.entities(), e.id),
      ageHigh,
      ageTop,
      ageY,
      wind: wind === null ? null : wind / 1000,
      starClass: typeof e["star_class"] === "string" ? e["star_class"] : "",
      coreR,
      cut: sector(cx, cy, r, 10, 100),
      core: sector(cx, cy, coreR, 10, 100),
      radius: numberOf(e, "radius"),
      radiusLine: `M${cx} ${cy}L${pt(cx, cy, r, RADIUS_ANGLE).join(" ")}`,
      radiusLabel: `translate(${pt(cx, cy, r / 2, RADIUS_ANGLE).join(" ")}) rotate(${upright(RADIUS_ANGLE - 180)}) translate(0 -6)`,
      lumArc: arcPath(cx, cy, r + STAR_LUMINOSITY_GAP, 196, LUMINOSITY_END_ANGLE),
      lumTicks: arcTicks(cx, cy, r + STAR_LUMINOSITY_GAP, 196, LUMINOSITY_END_ANGLE, 24, 4),
      lumValue: arcPath(cx, cy, r + STAR_LUMINOSITY_GAP, 196, lumA),
      lumLabel: `translate(${pt(cx, cy, r + LUMINOSITY_LABEL_GAP, LUMINOSITY_LABEL_ANGLE).join(" ")}) rotate(${upright(LUMINOSITY_LABEL_ANGLE + 90)})`,
      ageAxis: `M${cx} ${ageBot}L${cx} ${ageTop}M${cx - 5} ${ageBot}L${cx + 5} ${ageBot}M${cx - 5} ${ageTop}L${cx + 5} ${ageTop}`,
      stable: `M${cx + 8} ${ageBot}L${cx + 8} ${Math.max(stableY, ageTop)}`,
      stableLabelY: (ageBot + Math.max(stableY, ageTop)) / 2,
      massTicks: lineTicks(mx0, my0, mx1, my1, 20, 5),
      massAt: [lerp(mx0, mx1, t), lerp(my0, my1, t)],
      windArcs: [arcPath(cx, cy, r + WIND_RADIUS, -50, -26), arcPath(cx, cy, r + WIND_RADIUS + windGap, -50, -26)],
      windLabel: `translate(${pt(cx, cy, r + WIND_RADIUS + windGap + 24, -50).join(" ")}) rotate(52)`,
      windPin: windSpan ? pt(cx, cy, r + WIND_RADIUS + windGap, WIND_ANGLE) : null,
      ends: [
        ...arcEnds(cx, cy, r + STAR_LUMINOSITY_GAP, 196, LUMINOSITY_END_ANGLE, "10⁻⁴", "10⁷ L☉"),
        { x: cx + 12, y: ageBot + 4, text: "0", anchor: "start" },
        { x: cx + 12, y: ageTop + 4, text: `${fmt(ageHigh, 3)} Ga`, anchor: "start" },
        ...(massSpan ? lineEnds(massLine, fmt(massSpan.low, 2), `${fmt(massSpan.high, 2)} M☉`) : []),
      ],
    };
  });

  protected readonly body = computed(() => {
    const e = live(this.world, this.entity());
    if (e.type !== "Planet" && e.type !== "Moon") return null;
    const { cx, cy } = BODY;
    const r = this.drawn();
    const around = this.around();
    const cmf = numberOf(e, "core_mass_fraction");
    const liquid = numberOf(e, "core_liquid_fraction");
    const denser = coreToPlanetDensity(e);
    const modelled = cmf !== null && liquid !== null && denser !== null;
    const coreR = modelled ? r * Math.min(1, Math.cbrt(cmf / 100 / denser)) : 0;
    const solidR = modelled ? coreR * Math.cbrt(1 - liquid / 100) : 0;
    const tilt = numberOf(e, "axial_tilt");
    const albedo = numberOf(e, "albedo_bond");
    const densitySpan = spanOf(e, "density");
    const density = numberOf(e, "density");
    const massSpan = spanOf(e, "mass");
    const mass = numberOf(e, "mass");
    const line = bodyMassLine(around);
    const [mx0, my0, mx1, my1] = line;
    const dA = density !== null && densitySpan ? lerp(150, 215, share(density, densitySpan)) : null;
    const mt = mass !== null && massSpan ? share(mass, massSpan) : null;
    const top = pt(cx, cy, around + 70, -90 + (tilt ?? 0));
    const massUnit = isQuantity(e["mass"]) ? e["mass"].unit : "";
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
      coreR,
      core: coreR > 1 ? sector(cx, cy, coreR, -10, 70) : null,
      solid: solidR > 0 ? sector(cx, cy, solidR, -10, 70) : null,
      corePin: modelled ? pt(cx, cy, coreR, CORE_ANGLE) : null,
      liquidPin: coreR > 1 ? pt(cx, cy, solidR, LIQUID_ANGLE) : null,
      coreLeader: `M${pt(cx, cy, coreR * 0.6, 30).join(" ")}L${cx + r + 40} ${cy + r * 0.55}`,
      albedoLeader: `M${cx + r * 0.55} ${cy - r * 0.45}L${cx + r + 40} ${cy - r * 0.25}`,
      axis: tilt === null ? null : {
        top,
        line: `M${pt(cx, cy, around + 40, 90 + tilt).join(" ")}L${top.join(" ")}`,
        normal: `M${cx} ${cy + around + 40}L${cx} ${cy - around - 76}`,
        arc: arcPath(cx, cy, around + 54, -90, -90 + tilt),
      },
      density: dA === null ? null : {
        value: density,
        arc: arcPath(cx, cy, around + 46, 150, 215),
        ticks: arcTicks(cx, cy, around + 46, 150, 215, 14, 2),
        at: pt(cx, cy, around + 46, dA),
        angle: dA,
        label: `translate(${pt(cx, cy, around + (flips(dA + 90) ? 29 : 20), dA).join(" ")}) rotate(${upright(dA + 90)})`,
      },
      mass: mt === null ? null : {
        line,
        value: mass,
        unit: massUnit,
        ticks: lineTicks(mx0, my0, mx1, my1, 20, 5),
        at: [lerp(mx0, mx1, mt), lerp(my0, my1, mt)],
      },
      ends: [
        ...(dA !== null && densitySpan ? arcEnds(cx, cy, around + 46, 150, 215, fmt(densitySpan.low, 2), `${fmt(densitySpan.high, 2)} kg/m³`) : []),
        ...(mt !== null && massSpan ? lineEnds(line, fmt(massSpan.low, 2), `${fmt(massSpan.high, 2)} ${massUnit}`) : []),
      ],
      others: linked.map((other, i) => ({
        id: other.id,
        name: nameOf(other),
        sky: skyOf(atmosphereOf(other.id, entities)),
        y: 520 - i * 70,
        r: e.type === "Planet" ? 12 : 34,
      })),
    };
  });

  protected starMassNormal([x0, y0, x1, y1]: readonly number[]): number {
    return (Math.atan2(y1 - y0, x1 - x0) * 180) / Math.PI - 90;
  }

  protected massLine([x0, y0, x1, y1]: readonly number[]): string {
    return `M${x0} ${y0}L${x1} ${y1}`;
  }

  protected drag({ handle, at }: Drag): void {
    const e = this.entity();
    const [x, y] = at;
    if (handle === "mass") {
      const span = spanOf(e, "mass");
      const line = e.type === "Star" ? this.star()?.massLine : this.body()?.mass?.line;
      if (span && line) this.set("mass", valueAt(along(line[0], line[1], line[2], line[3], at), span));
    }
    if (handle === "age") {
      const s = this.star();
      if (s) this.set("current_age", clamp(((STAR.cy - s.around - 16 - y) / STAR_AGE_LENGTH) * s.ageHigh, 0, s.ageHigh));
    }
    if (handle === "wind") {
      const span = spanOf(e, "wind_velocity");
      const s = this.star();
      const gap = Math.hypot(x - STAR.cx, y - STAR.cy) - (s?.r ?? 0) - WIND_RADIUS;
      if (span && s) this.set("wind_velocity", valueAt(clamp((gap - WIND_GAP[0]) / (WIND_GAP[1] - WIND_GAP[0]), 0, 1), span));
    }
    if (handle === "core") {
      const denser = coreToPlanetDensity(live(this.world, e));
      const b = this.body();
      const largest = spanOf(e, "core_mass_fraction")?.high ?? 100;
      if (b && denser) this.set("core_mass_fraction", Math.min(largest, 100 * denser * Math.min(LARGEST_CORE, outward(b.r, CORE_ANGLE, at)) ** 3));
    }
    if (handle === "liquid") {
      const b = this.body();
      if (b) this.set("core_liquid_fraction", 100 * (1 - outward(b.coreR, LIQUID_ANGLE, at) ** 3));
    }
    if (handle === "tilt") this.set("axial_tilt", fromNorth(x - BODY.cx, BODY.cy - y));
    if (handle === "density") {
      const span = spanOf(e, "density");
      const angle = (Math.atan2(y - BODY.cy, x - BODY.cx) * 180) / Math.PI;
      if (span) this.set("density", valueAt(clamp(((angle < 0 ? angle + 360 : angle) - 150) / 65, 0, 1), span));
    }
  }

  private set(name: string, value: number): void {
    dragNumbers(this.world, this.entity(), { [name]: value });
  }
}

function coreToPlanetDensity(planet: Entity): number | null {
  const [core, whole] = [numberOf(planet, "core_density"), numberOf(planet, "density")];
  return core && whole ? core / whole : null;
}

function outward(r: number, angle: number, at: [number, number]): number {
  return along(BODY.cx, BODY.cy, ...pt(BODY.cx, BODY.cy, r, angle), at);
}

function bodyMassLine(r: number): readonly [number, number, number, number] {
  return [...pt(BODY.cx, BODY.cy, r + BODY_MASS_GAP + BODY_MASS_LENGTH, BODY_MASS_ANGLE), ...pt(BODY.cx, BODY.cy, r + BODY_MASS_GAP, BODY_MASS_ANGLE)];
}

function starMassLine(r: number): readonly [number, number, number, number] {
  return [...pt(STAR.cx, STAR.cy, r + STAR_MASS.outer, STAR_MASS.outerAngle), ...pt(STAR.cx, STAR.cy, r + STAR_MASS.inner, STAR_MASS.innerAngle)];
}

function drawnRadius(atOne: number, radius: number): number {
  return radius <= 1 ? atOne * radius ** DRAWN_RADIUS_EXPONENT : atOne * (1 + DRAWN_RADIUS_EXPONENT * Math.log(radius));
}

interface End {
  x: number;
  y: number;
  text: string;
  anchor: "start" | "middle" | "end";
}

function arcEnds(cx: number, cy: number, r: number, a0: number, a1: number, low: string, high: string): End[] {
  const at = (a: number, text: string): End => {
    const [x, y] = pt(cx, cy, r, a);
    return { x, y: y + 4, text, anchor: Math.abs(x - cx) < 20 ? "middle" : x < cx ? "end" : "start" };
  };
  const beyond = (END_GAP / r) * (180 / Math.PI) * Math.sign(a1 - a0);
  return [at(a0 - beyond, low), at(a1 + beyond, high)];
}

function lineEnds([x0, y0, x1, y1]: readonly number[], low: string, high: string): End[] {
  const length = Math.hypot(x1 - x0, y1 - y0);
  const [ux, uy] = [(x1 - x0) / length, (y1 - y0) / length];
  const at = (x: number, y: number, sign: number, text: string): End => {
    const [px, py] = [x + sign * ux * END_GAP, y + sign * uy * END_GAP];
    return { x: px, y: py + 4, text, anchor: px < x - 2 ? "end" : px > x + 2 ? "start" : "middle" };
  };
  return [at(x0, y0, -1, low), at(x1, y1, 1, high)];
}
