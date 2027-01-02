import { Component, Injectable, Signal, computed, inject, linkedSignal, signal } from "@angular/core";
import { formatNumber } from "@src/lib/format";
import { Info } from "../../shell/info";
import { Select } from "../../shell/select";
import { Tip } from "../../shell/tooltip";
import { facesStar } from "../../state/locked";
import { TimeState } from "../../state/time";
import { WorldState } from "../../state/world";
import { clamp, numberOf } from "../drawing";
import { FIGURE_HOST, FigureDefs, FigureFit } from "../figures/frame";
import { LONG_DAY, NO_DAYS, hasLongDay } from "../notices";
import { lastGood, lensAnswer, type CalendarYear } from "./lens-data";

const KINDS: [string, string][] = [["lunar", "Lunar"], ["solar", "Solar"], ["lunisolar", "Lunisolar"]];
const SEASONS: Record<string, string> = {
  winter_solstice: "Winter solstice",
  spring_equinox: "Spring equinox",
  summer_solstice: "Summer solstice",
  autumn_equinox: "Autumn equinox",
};
const MOON_STARTS: [string, string][] = [
  ["nm_winter_solstice", "First new moon after the winter solstice"],
  ["nm_spring_equinox", "First new moon after the spring equinox"],
];
const YEAR_STARTS: Record<string, [string, string][]> = { solar: Object.entries(SEASONS), lunar: MOON_STARTS, lunisolar: MOON_STARTS };
const LAST_YEAR = 9999;

const [CX, CY, TAU] = [380, 380, 2 * Math.PI];
const RINGS = { moons: [216, 248], months: [264, 296], days: [297, 303], axis: [206, 313] };
const MOON_R = (RINGS.moons[0] + RINGS.moons[1]) / 2;
const MONTH_R = (RINGS.months[0] + RINGS.months[1]) / 2;
const NAMED_MONTHS = 13;
const MOST_MONTH_LABELS = 30;
const MOST_DAY_TICKS = 800;
const SEASON_CROWDED = 0.35;
const SMALLEST_RINGED = 2;

@Injectable({ providedIn: "root" })
export class CalendarView {
  private readonly world = inject(WorldState);
  private readonly time = inject(TimeState);
  readonly planet = signal<string | null>(null);
  readonly open = signal(false);
  readonly kind = linkedSignal<string | null, string>({ source: this.planet, computation: () => "solar" });
  readonly yearStart = linkedSignal<string, string | null>({ source: this.kind, computation: () => null });
  readonly picked = linkedSignal<string | null, string | null>({ source: this.planet, computation: () => null });
  readonly year = linkedSignal<string | null, number | null>({ source: this.planet, computation: () => null });
  readonly notice = computed(() => {
    const planet = this.world.byId().get(this.planet() ?? "");
    return facesStar(planet) ? NO_DAYS : hasLongDay(planet) ? LONG_DAY[0] : null;
  });
  readonly moon = computed(() => {
    const [picked, good] = [this.picked(), this.good()];
    return picked && this.world.byId().has(picked) ? picked : (good?.moon ?? null);
  });
  readonly countsMoons = computed(() => {
    const [planet, moon] = [this.planet(), this.moon()].map((id) => this.world.byId().get(id ?? ""));
    const [days, months] = [planet && numberOf(planet, "days_per_year"), moon && numberOf(moon, "months_per_year")];
    return !!days && !!months && months >= 1 && days >= months;
  });
  readonly shownKind = computed(() => (this.countsMoons() ? this.kind() : "solar"));
  readonly shownStart = computed(() => (this.shownKind() === this.kind() ? this.yearStart() : null));
  private readonly answer = lensAnswer<CalendarYear>(
    "calendar",
    computed(() => (this.open() && !this.notice() ? this.planet() : null)),
    () => {
      const moon = this.picked();
      return { kind: this.shownKind(), year_start: this.shownStart(), moon: moon && this.world.byId().has(moon) ? moon : null, year: this.year(), moment: this.time.sinceEpoch() };
    },
  );
  readonly calendar = this.answer.body;
  readonly problem = this.answer.problem;
  readonly good: Signal<CalendarYear | null> = lastGood(this.planet, this.calendar);
  readonly shownYear = computed(() => this.year() ?? this.good()?.year ?? 1);
}

const point = (r: number, a: number): [number, number] => [CX + r * Math.sin(a), CY - r * Math.cos(a)];
const xy = (r: number, a: number) => point(r, a).map((v) => v.toFixed(1)).join(" ");

function ring([inner, outer]: number[], from: number, to: number): string {
  const middle = (from + to) / 2;
  return `M${xy(outer, from)}A${outer} ${outer} 0 0 1 ${xy(outer, middle)}A${outer} ${outer} 0 0 1 ${xy(outer, to)}L${xy(inner, to)}A${inner} ${inner} 0 0 0 ${xy(inner, middle)}A${inner} ${inner} 0 0 0 ${xy(inner, from)}Z`;
}

@Component({
  selector: "sh-calendar-wheel",
  imports: [FigureDefs, FigureFit, Tip],
  styles: `
    ${FIGURE_HOST}
    :host { grid-template-rows: minmax(0, 1fr) auto; gap: 10px; }
    .month { fill: var(--surface-raised); stroke: var(--ink); stroke-width: 1; }
    .leap { fill: url(#hatch); stroke: var(--ink); stroke-width: 1; }
    .full { fill: var(--label-mask); stroke: var(--ink); stroke-width: 1; }
    .eclipse { fill: none; stroke: var(--ink); stroke-width: 1; stroke-dasharray: 2 2; }
    .stepper { display: inline-flex; align-items: center; }
    .stepper .sh-micro { min-width: 96px; text-align: center; color: var(--ink); }
    .hint { max-width: 50ch; text-align: center; }
  `,
  template: `
    @if (view.notice(); as notice) {
      <p class="hint">{{ notice }}</p>
    } @else if (wheel(); as w) {
      <svg class="fig" viewBox="0 0 760 760" shFit role="img" aria-label="Year wheel">
        <defs shFigureDefs></defs>
        @for (r of RINGS.moons; track r) { <circle [attr.cx]="CX" [attr.cy]="CY" [attr.r]="r" class="dim" /> }
        <path [attr.d]="w.ticks" class="dim" />
        @for (m of w.months; track $index) {
          <path [attr.d]="m.d" [class]="m.leap ? 'leap' : 'month'" [shTip]="m.tip" />
          @if (m.label) { <text [attr.x]="m.x" [attr.y]="m.y" text-anchor="middle" dominant-baseline="central" [attr.transform]="m.turn">{{ m.label }}</text> }
        }
        @if (w.leapDay) { <path [attr.d]="w.leapDay" class="leap" shTip="Leap day" /> }
        @for (s of w.seasons; track s.key) {
          <path class="ln" [attr.d]="s.d" />
          <text class="ink" [attr.x]="s.x" [attr.y]="s.y" [attr.text-anchor]="s.anchor"><tspan [attr.x]="s.x" [attr.dy]="s.lift + 'em'">{{ s.name[0] }}</tspan><tspan [attr.x]="s.x" dy="1.2em">{{ s.name[1] }}</tspan></text>
        }
        @for (m of w.moons; track $index) {
          @if (m.eclipse) { <circle [attr.cx]="m.x" [attr.cy]="m.y" [attr.r]="w.moonSize + 3" class="eclipse" /> }
          <path [attr.d]="m.d" [class]="m.full ? 'full' : 'inkfill'" [shTip]="m.tip" />
        }
        <text [attr.x]="CX" [attr.y]="CY - 10" text-anchor="middle">Year {{ w.cal.year }} · {{ w.cal.kind }}</text>
        <text class="big" [attr.x]="CX" [attr.y]="CY" dy="1em" text-anchor="middle">{{ w.cal.length }} {{ w.cal.length === 1 ? "day" : "days" }}</text>
        <text [attr.x]="CX" [attr.y]="CY" dy="3.4em" text-anchor="middle">{{ w.cal.months.length }} {{ w.cal.months.length === 1 ? "month" : "months" }}</text>
        @if (w.cal.leap) { <text [attr.x]="CX" [attr.y]="CY" dy="5em" text-anchor="middle">{{ w.cal.leap }}</text> }
      </svg>
    } @else {
      <p class="hint">{{ view.problem() ?? "computing the calendar…" }}</p>
    }
    @if (!view.notice() && view.good()) {
      <div class="sh-capsule stepper">
        <button class="sh-cell" type="button" aria-label="Previous year" [disabled]="view.shownYear() <= 1" (click)="view.year.set(view.shownYear() - 1)">‹</button>
        <span class="sh-micro">Year {{ view.shownYear() }}</span>
        <button class="sh-cell" type="button" aria-label="Next year" [disabled]="view.shownYear() >= LAST_YEAR" (click)="view.year.set(view.shownYear() + 1)">›</button>
      </div>
    }
  `,
})
export class CalendarWheel {
  protected readonly view = inject(CalendarView);
  protected readonly CX = CX;
  protected readonly CY = CY;
  protected readonly RINGS = RINGS;
  protected readonly LAST_YEAR = LAST_YEAR;

  protected readonly wheel = computed(() => {
    const cal = this.view.calendar();
    if (!cal) return null;
    const angle = (day: number) => (day / cal.length) * TAU;
    const ticks = cal.length > MOST_DAY_TICKS ? "" : Array.from({ length: cal.length }, (_, d) => `M${xy(RINGS.days[0], angle(d))}L${xy(RINGS.days[1], angle(d))}`).join("");

    const every = Math.ceil(cal.months.length / MOST_MONTH_LABELS);
    const months = cal.months.map((m, i) => {
      const middle = angle(m.start + m.length / 2);
      const [x, y] = point(MONTH_R, middle);
      const name = cal.months.length <= NAMED_MONTHS ? `month ${i + 1}` : `${i + 1}`;
      return {
        d: ring(RINGS.months, angle(m.start), angle(m.start + m.length)),
        leap: m.leap,
        label: i % every ? "" : name,
        tip: `${m.leap ? "leap month" : `month ${i + 1}`}, ${m.length} days`,
        x,
        y,
        turn: `rotate(${(middle * 360) / TAU + (Math.cos(middle) < 0 ? 180 : 0)} ${x} ${y})`,
      };
    });

    const seasons = cal.seasons.map(({ key, day }, i) => {
      const a = angle(day);
      const [sin, cos] = [Math.sin(a), Math.cos(a)];
      const before = cal.seasons[i - 1];
      const crowded = before ? a - angle(before.day) < SEASON_CROWDED : TAU - angle(cal.seasons.at(-1)!.day) + a < SEASON_CROWDED && i < cal.seasons.length - 1;
      const [x, y] = point(RINGS.axis[1] + 12, a);
      return {
        key: `${key} ${i}`,
        d: `M${xy(RINGS.axis[0], a)}L${xy(RINGS.axis[1], a)}`,
        x,
        y,
        anchor: sin > 0.3 ? "start" : sin < -0.3 ? "end" : crowded ? "start" : "middle",
        lift: cos > 0.7 ? -1.2 : cos < -0.7 ? 0.8 : -0.2,
        name: SEASONS[key].split(" "),
      };
    });

    const moonSize = clamp((MOON_R * TAU) / (4 * Math.max(1, cal.new_moons.length)), 1, 6);
    const moon = (full: boolean) => (m: { day: number; eclipse: boolean }) => {
      const [x, y] = point(MOON_R, angle(m.day));
      const name = full ? "Full moon" : "New moon";
      return {
        x,
        y,
        full,
        eclipse: m.eclipse && moonSize > SMALLEST_RINGED,
        d: `M${x} ${y - moonSize}L${x + moonSize * 0.7} ${y}L${x} ${y + moonSize}L${x - moonSize * 0.7} ${y}Z`,
        tip: m.eclipse ? `${name}, ${full ? "lunar" : "solar"} eclipse` : name,
      };
    };
    return {
      cal,
      ticks,
      months,
      seasons,
      moonSize,
      leapDay: cal.leap === "leap day" ? ring(RINGS.months, angle(cal.length - 1), TAU) : null,
      moons: [...cal.new_moons.map(moon(false)), ...cal.full_moons.map(moon(true))],
    };
  });
}

@Component({
  selector: "sh-calendar-settings",
  imports: [Select],
  styles: `
    :host { display: contents; }
    .stack { display: grid; gap: 6px; justify-items: start; }
  `,
  template: `
    @if (!view.notice()) {
      <section class="sh-card">
        <span class="title sh-micro">Calendar</span>
        <div class="sh-grid types" role="group" aria-label="Calendar type">
          @for (kind of KINDS; track kind[0]) {
            <button class="sh-cell" type="button" [attr.aria-pressed]="kind[0] === view.shownKind()" [disabled]="kind[0] !== 'solar' && !view.countsMoons()" (click)="view.kind.set(kind[0])">{{ kind[1] }}</button>
          }
        </div>
        <div class="stack">
          <span class="sh-micro">Year start</span>
          <sh-select label="Year start" [options]="YEAR_STARTS[view.shownKind()]" [value]="view.shownStart() ?? YEAR_STARTS[view.shownKind()][0][0]" (changed)="setStart($event)" />
        </div>
        @if (moons().length > 1) {
          <div class="stack">
            <span class="sh-micro">Moon</span>
            <sh-select label="Moon" [options]="moons()" [value]="view.moon()" (changed)="view.picked.set($event)" />
          </div>
        }
      </section>
    }
  `,
})
export class CalendarSettings {
  protected readonly view = inject(CalendarView);
  protected readonly KINDS = KINDS;
  protected readonly YEAR_STARTS = YEAR_STARTS;
  protected readonly moons = computed(() => (this.view.good()?.moons ?? []).map((m): [string, string] => [m.id, m.name]));
  protected setStart(start: string | null): void {
    this.view.kind.set(this.view.shownKind());
    this.view.yearStart.set(start);
  }
}

@Component({
  selector: "sh-calendar-summary",
  imports: [Info],
  styles: `
    :host { display: contents; }
    .row { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 6px 10px; }
    .large { font-size: 26px; line-height: 30px; font-weight: 300; font-variant-numeric: tabular-nums; }
    .large small { font-size: 12px; color: var(--ink-dim); margin-left: 6px; }
  `,
  template: `
    @if (view.calendar(); as cal) {
      <section class="sh-card">
        <span class="title sh-micro">Leap rule</span>
        <div class="large">{{ cal.rule.leaps }} in {{ cal.rule.years }}<small>{{ cal.kind === "lunisolar" ? "leap months / years" : "leap days / years" }}</small></div>
        <div class="row"><span class="sh-micro">Off by one day in</span><span class="sh-pill">@if (cal.rule.off_by_one_day_in === null) { never } @else { {{ fmt(cal.rule.off_by_one_day_in, 3) }}<small>years</small> }</span></div>
        @if (drift(); as d) {
          <div class="row"><span class="sh-micro">Drift <sh-info [text]="d.tip" /></span><span class="sh-pill">{{ d.days }}<small>days / year</small></span></div>
        }
      </section>
      <section class="sh-card">
        <span class="title sh-micro">Sky this year</span>
        <div class="row"><span class="sh-micro">New moons ◆</span><span class="sh-pill">{{ cal.sky.new_moons }}</span></div>
        <div class="row"><span class="sh-micro">Full moons ◇</span><span class="sh-pill">{{ cal.sky.full_moons }}</span></div>
        <div class="row"><span class="sh-micro">Eclipses, solar · lunar</span><span class="sh-pill">{{ cal.sky.solar_eclipses }} · {{ cal.sky.lunar_eclipses }}</span></div>
      </section>
    }
  `,
})
export class CalendarSummary {
  protected readonly view = inject(CalendarView);
  protected readonly fmt = (v: number, digits: number) => formatNumber(v, digits);
  protected readonly drift = computed(() => {
    const cal = this.view.calendar();
    if (cal?.kind !== "lunar") return null;
    const days = cal.rule.target - cal.days_per_year;
    const [moons, year] = [cal.rule.target, cal.days_per_year].map((v) => formatNumber(v, 5));
    return {
      days: `${days < 0 ? "−" : "+"}${formatNumber(Math.abs(days), 3)}`,
      tip: `${cal.months.length} months of the moon last ${moons} days, the solar year ${year} days, so each year begins ${formatNumber(Math.abs(days), 3)} days earlier against the seasons.`,
    };
  });
}
