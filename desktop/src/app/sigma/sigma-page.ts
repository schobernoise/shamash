import { SaveGraphic } from "../shell/save-graphic";
import { Tip } from "../shell/tooltip";
import { DestroyRef, Component, ElementRef, computed, effect, inject, input, signal, untracked } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { Router } from "@angular/router";
import { Grid } from "../shell/grid";
import { ApiError } from "@src/api/client";
import type { Entity } from "@src/api/types";
import { formatNumber, unitOf } from "@src/lib/format";
import { CreateForm } from "../pages/create-form";
import { TILE } from "../shell/glyphs";

const PICTURES = new Set(["atmosphere", "biosphere", "calendar", "foundation", "magnetosphere", "main-sequence", "moon-foundation", "plant-colour", "seasons", "star-foundation", "tectonics", "tides"]);
import { ViewportState } from "../state/viewport";
import { WorldState } from "../state/world";
import { numberOf } from "./drawing";
import { AtmosphereFigure } from "./figures/atmosphere";
import { BiosphereFigure } from "./figures/biosphere";
import { editNumbers } from "./figures/frame";
import { MagnetosphereFigure } from "./figures/magnetosphere";
import { TectonicsFigure } from "./figures/tectonics";
import { FoundationFigure } from "./foundation-figure";
import { HrDiagram } from "./hr-diagram";
import { lensesOf } from "./lenses/lenses";
import { PlantColourFigure } from "./lenses/plant-colour";
import { SeasonsFigure } from "./lenses/seasons";
import { ClimateFigure } from "./lenses/climate";
import { AtmosphereSliders } from "./widgets/atmosphere-sliders";
import { MeanTarget } from "./widgets/mean-target";
import { OrbitZone } from "./widgets/orbit-zone";
import { LifeTable } from "./lenses/life";
import { TidesFigure } from "./lenses/tides";
import { TideChart, TideSettings, TideSummary, TideView } from "./lenses/tide-chart";
import { CalendarSettings, CalendarSummary, CalendarView, CalendarWheel } from "./lenses/calendar";
import { StarGlyph } from "./widgets/star-glyph";
import { Cards } from "./cards";
import { Editable } from "./editable";
import { HEADER_FIELDS } from "./groups";
import { MassStrip } from "./mass-strip";
import { INSIDE_ROCHE, insideRoche } from "./notices";
import { MORPH_TYPES, addableTypes, stellarObjects, type StellarObject } from "./model";
import { inputRows, numbersOf, outputRows } from "./rows";
import { BeltFigure } from "./figures/belt";
import { BeltList } from "./belt-list";

const WORDS = { star: "Star", planet: "Planet", moon: "Moon", belt: "Asteroid belt" };
const GREENHOUSE = ["co_2", "water_vapor"];
const LEAF = [...GREENHOUSE, "o_2"];
const RAIL_SWIPE = 24;
const RAIL_STAYS = 80;
const SCROLL_SLACK = 4;

const DRAWN = new Set(["foundation", "magnetosphere", "atmosphere", "tectonics", "biosphere"]);

@Component({
  selector: "sh-sigma",
  imports: [SaveGraphic, Tip, Grid, Cards, Editable, AtmosphereFigure, BiosphereFigure, CreateForm, FoundationFigure, HrDiagram, MagnetosphereFigure, MassStrip, PlantColourFigure, SeasonsFigure, ClimateFigure, AtmosphereSliders, MeanTarget, OrbitZone, StarGlyph, TectonicsFigure, TidesFigure, LifeTable, TideChart, TideSettings, TideSummary, CalendarWheel, CalendarSettings, CalendarSummary, BeltFigure, BeltList],
  host: { "(document:pointerdown)": "outside($event)" },
  template: `
    @if (object(); as o) {
      <div class="params" (scroll)="scrolled($event)">
        <div class="rail-wrap" [class.away]="railAway()">
          <div class="rail-switch" role="group" aria-label="Objects or lenses">
            <button [attr.aria-pressed]="!lens()" shTip="Morphological objects" (click)="router.navigate(['/sigma', o.entity.id, 'foundation'])"></button>
            <button [attr.aria-pressed]="!!lens()" [disabled]="!lenses().length" [shTip]="lenses().length ? 'Lenses' : 'No lens for this object'"
                    (click)="router.navigate(['/sigma', o.entity.id, lenses()[0].key])"></button>
            <span class="sh-micro rail-kind">{{ lens() ? "Lenses" : "Objects" }}</span>
          </div>
          <div class="rail-pick">
          @if (mobile()) {
            <button class="rail-current" [attr.aria-label]="lens()?.name ?? morph()?.name" [attr.aria-expanded]="railOpen()"
                    (pointerdown)="railPressed = $event.clientY" (pointerup)="railReleased($event, o.entity.id)">
              <span class="sh-tile">@if (picture(o, currentKey()); as src) { <figure class="picture"><img [src]="src" alt="" /></figure> } @else { <span [innerHTML]="tiles[currentGlyph()]"></span> }</span>
              <i class="arrow"></i>
            </button>
          }
          <div class="rail-drop" [class.open]="railOpen()">
          @if (lens()) {
            <div class="sh-rail sh-grid" [class.vertical]="!mobile()" shGrid role="group" aria-label="Object lenses">
              @for (l of lenses(); track l.key) {
                <button class="sh-tile" [attr.aria-pressed]="l.key === lens()?.key" [attr.aria-label]="l.name"
                        [style.--tile-color]="l.key === lens()?.key ? 'var(--accent)' : 'var(--ink-faint)'"
                        (click)="router.navigate(['/sigma', o.entity.id, l.key])">
                  @if (picture(o, l.key); as src) { <figure class="picture"><img [src]="src" alt="" /></figure> } @else { <span [innerHTML]="tiles[l.glyph]"></span> }<span class="name sh-micro">{{ l.name }}</span>
                </button>
              }
            </div>
          } @else {
          <div class="sh-rail sh-grid" [class.vertical]="!mobile()" shGrid role="group" aria-label="Morphological objects">
            @for (m of o.morphs; track m.key) {
              <button class="sh-tile" [attr.aria-pressed]="m.key === morph()?.key" [attr.aria-label]="m.name"
                      [style.--tile-color]="'var(--' + (m.key === morph()?.key ? 'accent' : m.colour) + ')'"
                      (click)="router.navigate(['/sigma', o.entity.id, m.key])">
                @if (picture(o, m.key); as src) { <figure class="picture"><img [src]="src" alt="" /></figure> } @else { <span [innerHTML]="tiles[o.kind === 'belt' ? 'belt' : m.key]"></span> }<span class="name sh-micro">{{ m.name }}</span>
              </button>
            }
            <button class="sh-tile add" aria-label="Add a morphological object" [disabled]="!addable().length"
                    [shTip]="addable().length ? 'Add ' + addable().join(', ') : 'Nothing left to add'" (click)="adding.set(true)">+</button>
          </div>
          }
          </div>
          </div>
        </div>

        <div class="figure" [class.stacked]="lens()?.key === 'life' || (lens()?.key === 'tides' && o.kind === 'moon')">
          @if ((lens() || (morph() && hasDrawing(morph()!.key))) && !(lens()?.key === "tides" && o.kind === "moon")) { <sh-save-graphic [name]="o.entity.id + '-' + (lens()?.key ?? morph()!.key)" /> }
          @if (lens()?.key === "main-sequence") {
            <sh-hr-diagram class="hr" [mass]="starNumber('mass')" [age]="starNumber('current_age')" (massChange)="setStarMass($event)" />
          } @else if (lens()?.key === "seasons") {
            <sh-seasons-figure [planet]="o.entity" [orbit]="lens()!.entities[1] ?? null" />
          } @else if (lens()?.key === "climate") {
            <sh-climate-figure [planet]="o.entity" [tectonics]="lensEntity('Tectonics')" />
          } @else if (lens()?.key === "plant-colour") {
            <sh-plant-colour-figure [biosphere]="lens()!.entities[0]" />
          } @else if (lens()?.key === "life") {
            <sh-life-table [biosphere]="lens()!.entities[0]" [planet]="o.name" />
          } @else if (lens()?.key === "calendar") {
            <sh-calendar-wheel />
          } @else if (lens()?.key === "tides" && o.kind === "planet") {
            <sh-tide-chart />
          } @else if (lens()?.key === "tides") {
            <div class="moon-tides">
              <div class="drawing"><sh-save-graphic [name]="o.entity.id + '-tides'" /><sh-tides-figure [moon]="o.entity" /></div>
              <div class="drawing"><sh-save-graphic [name]="o.entity.id + '-tide-chart'" /><sh-tide-chart /></div>
            </div>
          } @else if (morph()?.key === "foundation" && o.kind === "belt") {
            <sh-belt-figure [belt]="o.entity" />
          } @else if (morph()?.key === "foundation") {
            <sh-foundation-figure [entity]="o.entity" (go)="router.navigate(['/sigma', $event, 'foundation'])" />
          } @else if (morph()?.key === "magnetosphere") {
            <sh-magnetosphere-figure [entity]="morph()!.entities[0]" />
          } @else if (morph()?.key === "atmosphere") {
            <sh-atmosphere-figure [entity]="morph()!.entities[0]" />
          } @else if (morph()?.key === "tectonics") {
            <sh-tectonics-figure [entity]="morph()!.entities[0]" />
          } @else if (morph()?.key === "biosphere") {
            <sh-biosphere-figure [entity]="morph()!.entities[0]" />
          } @else if (morph(); as m) {
            <div class="placeholder">
              <span class="tile" [innerHTML]="tiles[m.key]"></span>
              <p class="hint">No drawing for {{ m.name }} yet.</p>
            </div>
          }
          @if (adding()) {
            <div class="sheet">
              <h2>Add to {{ o.name }}</h2>
              <sh-create-form [parent]="o.entity.id" [parentType]="o.entity.type" [only]="addable()" (closed)="added($event)" />
            </div>
          }
        </div>

        <section class="panel">
          <div class="eyebrow sh-micro deletable">{{ word(o.kind) }} · @if (lens(); as l) {Lens · <span class="lens-name">{{ l.name }}</span>} @else {{{ morph()?.name }}}@if (!lens() && morph()?.key !== "foundation" && morph()?.entities?.[0]; as target) {<button class="delete" [attr.aria-label]="'Remove ' + morph()?.name" [shTip]="'Remove ' + morph()?.name" (click)="remove(target.id, false)">×</button>}</div>
          <h1 class="obj-name deletable" [class.star]="o.kind === 'star'">
            @if (head().id === o.entity.id) {
              <sh-editable [entityId]="o.entity.id" field="name" [value]="text(o.entity.id, 'name')" [placeholder]="o.entity.id" />
            } @else {
              {{ o.name }}
            }
            <button class="delete" [attr.aria-label]="'Remove ' + o.name" [shTip]="'Remove ' + o.name" (click)="remove(o.entity.id, false)">×</button>
          </h1>
          <div class="head-lines">
            <span class="sh-pill position" [shTip]="position().tip">{{ position().shown }}@if (position().unit) {<small>{{ position().unit }}</small>}</span>
            @if (head().id !== o.entity.id) {
              <sh-editable class="line name" [entityId]="head().id" field="name" [value]="text(head().id, 'name')" [placeholder]="head().id" />
            }
            <sh-editable class="line" [entityId]="head().id" field="description" [value]="text(head().id, 'description')" placeholder="Add a description" />
          </div>
          @if (o.kind !== "belt" && morph()?.key === "foundation" && (!lens() || lens()!.key === "main-sequence")) {
            <sh-mass-strip [entity]="o.entity" />
          } @else {
            <div style="height: 22px"></div>
          }
          @if (showsRoche()) { <p class="hint roche" [style.visibility]="roche() ? null : 'hidden'">{{ INSIDE_ROCHE }}</p> }
          @if (blocked(); as message) {
            <p class="hint blocked">{{ message }}</p>
            <div class="tools">
              <button class="sh-button danger" (click)="remove(blockedId(), true)">Remove with dependents</button>
              <button class="sh-button" (click)="blocked.set(null)">Keep</button>
            </div>
          }
          @if (o.kind === "belt" && !lens()) { <sh-belt-list [belt]="o.entity" /> }
          <div class="cols">
            <div class="col">
              <h2>Descriptive</h2>
              @if (lens()?.key === "climate") { <section class="sh-card"><span class="title sh-micro">Target</span><sh-mean-target /></section> }
              @if (lens()?.key === "calendar") { <sh-calendar-settings /> }
              @if (lens()?.key === "tides" && o.kind === "planet") { <sh-tide-settings /> }
              @for (group of inputs(); track group.id) {
                @if (inputs().length > 1 && group.rows.length) { <span class="sh-micro group">{{ group.type }} · {{ group.id }}</span> }
                @if (widgetOf(group.type) === "star") {
                  <section class="sh-card"><sh-star-glyph [starId]="group.id" /></section>
                } @else if (widgetOf(group.type) === "atmosphere") {
                  <section class="sh-card"><span class="title sh-micro">{{ lens()!.key === "climate" ? "Pressure and greenhouse gases" : "Pressure and gases" }}</span><sh-atmosphere-sliders [atmosphereId]="group.id" [gases]="lens()!.key === 'climate' ? GREENHOUSE : LEAF" /></section>
                } @else if (widgetOf(group.type) === "orbit" && lensStar(); as starId) {
                  <section class="sh-card"><span class="title sh-micro">Orbit</span><sh-orbit-zone [orbitId]="group.id" [starId]="starId" /></section>
                } @else {
                  <sh-cards [rows]="group.rows" [type]="group.type" [distance]="o.kind === 'moon' && !lens()" />
                }
              }
            </div>
            <div class="col dep">
              <h2>Dependent</h2>
              @if (lens()?.key === "calendar") { <sh-calendar-summary /> }
              @if (lens()?.key === "tides") { <sh-tide-summary /> }
              @for (group of outputGroups(); track group.id) {
                @if (outputGroups().length > 1) { <span class="sh-micro group">{{ group.type }} · {{ group.id }}</span> }
                <sh-cards [rows]="group.rows" [type]="group.type" [dependent]="true" [lead]="lead()" />
              }
              @if (!outputs().length && !lens()) { <p class="hint">Nothing derives from {{ morph()?.name }} yet.</p> }
              @if (sources().length) {
                <section class="sh-card sources">
                  <span class="title sh-micro">Sources</span>
                  @for (s of sources(); track s.link) { <a [href]="s.link" target="_blank" rel="noopener" [shTip]="s.title">{{ s.authors }} ({{ s.year }})</a> }
                </section>
              }
            </div>
          </div>
        </section>
      </div>
    } @else if (body()) {
      <p class="hint missing">No stellar object {{ body() }} in this world.</p>
    }
  `,
  styles: `
    .sources { gap: 6px; }
    .sources a { font-family: var(--font-micro); font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent-ink); }
    .placeholder { display: grid; justify-items: center; gap: 14px; }
    .placeholder .tile { display: grid; place-items: center; width: 156px; height: 186px; background: var(--ink); color: var(--on-ink); border-radius: var(--radius-capsule); --tile-color: var(--accent); }
    .placeholder .tile ::ng-deep svg { width: 102px; height: 138px; }
    .placeholder .tile ::ng-deep .ink { fill: none; stroke: currentColor; stroke-width: 1; stroke-linecap: round; }
    .placeholder .tile ::ng-deep .sun { fill: var(--tile-color); }
    .sh-tile > span:first-child { display: contents; }
    .group { margin-top: 6px; }
    .roche { margin-bottom: 10px; }
    .blocked { color: var(--warn); margin-bottom: 10px; }
    .tools { display: flex; gap: 8px; margin-bottom: 22px; }
    .deletable .delete { all: unset; margin-left: 10px; font-size: 14px; line-height: 1; letter-spacing: 0; vertical-align: middle; color: var(--ink-dim); cursor: pointer; opacity: 0; transition: opacity var(--dur-fast) var(--ease); }
    .obj-name.deletable .delete { font-size: 20px; }
    .deletable:hover .delete, .delete:focus-visible { opacity: 1; }
    .deletable .delete:hover { color: var(--bad); }
    .missing { padding: 40px; }
    .figure { position: relative; }
    .hr { width: min(100%, 760px); padding: 0 16px; }
    .moon-tides { position: absolute; inset: 0; display: grid; grid-template-rows: minmax(0, 1fr) auto; gap: 12px; }
    .moon-tides .drawing { position: relative; min-width: 0; min-height: 0; }
    .moon-tides sh-tides-figure { height: 100%; grid-template-rows: minmax(0, 1fr); }
    .stacked > sh-life-table { padding-top: 38px; }
    .params > .figure.stacked > sh-save-graphic { top: 8px; }
    @media (max-width: 1023px) {
      .params > .figure.stacked { display: block; height: auto; min-height: auto; }
      .moon-tides { position: static; grid-template-rows: min(80vw, 45vh) auto; }
    }
  `,
})
export class SigmaPage {
  protected readonly world = inject(WorldState);
  protected readonly router = inject(Router);
  private readonly viewport = inject(ViewportState);
  protected readonly mobile = computed(() => this.viewport.size() === "mobile");
  protected readonly railOpen = signal(false);
  protected readonly railAway = signal(false);
  protected railPressed = 0;
  private lastScroll = 0;
  protected readonly currentKey = computed(() => this.lens()?.key ?? this.morph()?.key ?? "foundation");
  protected readonly currentGlyph = computed(() => this.lens()?.glyph ?? (this.object()?.kind === "belt" ? "belt" : this.currentKey()));
  readonly body = input<string>("");
  readonly morphKey = input<string>("foundation", { alias: "morph" });
  protected readonly adding = signal(false);
  protected readonly blocked = signal<string | null>(null);
  protected readonly blockedId = signal("");
  protected readonly INSIDE_ROCHE = INSIDE_ROCHE;
  protected readonly GREENHOUSE = GREENHOUSE;
  protected readonly LEAF = LEAF;
  protected readonly showsRoche = computed(() => this.object()?.kind === "moon" && !this.lens() && this.morph()?.key === "foundation");
  protected readonly roche = computed(() => {
    const o = this.object();
    return o !== null && o !== undefined && this.showsRoche() && insideRoche(o.entity, this.world.byId().get(String(o.entity["parent_orbit"])));
  });
  protected picture(o: StellarObject, key: string): string | null {
    const name = key === "foundation" && o.kind !== "planet" ? `${o.kind}-foundation` : key;
    return PICTURES.has(name) ? `pictograms/${name}.webp` : null;
  }

  protected readonly tiles: Record<string, unknown> = Object.fromEntries(
    Object.entries(TILE).map(([key, svg]) => [key, inject(DomSanitizer).bypassSecurityTrustHtml(svg)]),
  );

  protected readonly object = computed(() => stellarObjects(this.world.entities()).find((o) => o.entity.id === this.body()));
  protected readonly lenses = computed(() => {
    const o = this.object();
    return o ? lensesOf(o, this.world.entities()) : [];
  });
  protected readonly lens = computed(() => this.lenses().find((l) => l.key === this.morphKey()) ?? null);
  protected hasDrawing(key: string): boolean {
    return DRAWN.has(key);
  }

  protected readonly morph = computed(() => {
    const morphs = this.object()?.morphs ?? [];
    return morphs.find((m) => m.key === this.morphKey()) ?? morphs.at(0);
  });
  protected readonly addable = computed(() => {
    const o = this.object();
    return o ? addableTypes(this.world.entities(), o.entity) : [];
  });
  protected readonly inputs = computed(() => {
    const l = this.lens();
    const entities = l?.fields ? l.entities : (l ? this.object()!.morphs[0].entities : this.morph()?.entities ?? []);
    return entities.map((entity, i) => ({
      id: entity.id,
      type: entity.type,
      rows: inputRows(entity, this.world.draftEntity(entity.id), this.world.errorKeys()).filter(
        (row) => !HEADER_FIELDS.includes(row.name) && (!l?.fields || l.fields.inputs[i].includes(row.name)),
      ),
    }));
  });
  protected readonly outputGroups = computed(() => {
    const l = this.lens();
    const entities = l?.fields ? l.entities : (l ? this.object()!.morphs[0].entities : this.morph()?.entities ?? []);
    return entities
      .map((entity, i) => ({
        id: entity.id,
        type: entity.type,
        rows: outputRows(entity).filter((row) => !l?.fields || l.fields.outputs[i].includes(row.name)),
      }))
      .filter((group) => group.rows.length);
  });
  protected readonly outputs = computed(() => this.outputGroups().flatMap((group) => group.rows));
  protected readonly sources = computed(() => [...new Map([...this.outputs().flatMap((row) => row.sources), ...(this.lens()?.sources ?? [])].map((s) => [s.link, s])).values()]);
  protected readonly head = computed(() => {
    const o = this.object()!;
    return this.lens() || this.morph()?.key === "foundation" ? o.entity : (this.morph()?.entities[0] ?? o.entity);
  });
  protected readonly position = computed(() => {
    const entity = this.object()?.entity;
    const distance =
      entity?.type === "Star" ? entity["galactic_centre_distance"] : this.world.byId().get(String(entity?.["parent_orbit"]))?.["semi_major_axis"];
    const [value] = numbersOf(distance);
    const tip = `Distance from the ${{ star: "galaxy's centre", planet: "star", moon: "planet", belt: "star" }[this.object()!.kind]}`;
    return value === undefined ? { shown: "—", unit: "", tip } : { shown: formatNumber(value, 4), unit: unitOf(distance), tip };
  });
  protected widgetOf(type: string): string | null {
    const key = this.lens()?.key;
    if (type === "Star" && (key === "plant-colour" || key === "climate")) return "star";
    if (type === "Atmosphere" && (key === "plant-colour" || key === "climate")) return "atmosphere";
    return type === "Orbit" && key === "climate" ? "orbit" : null;
  }
  protected lensEntity(type: string): Entity | null {
    return this.lens()?.entities.find((e) => e.type === type) ?? null;
  }
  protected readonly lensStar = computed(() => this.lens()?.entities.find((e) => e.type === "Star")?.id ?? null);
  protected readonly lead = computed(() => {
    const rows = this.outputs().filter((row) => !row.invalid && row.numbers.length);
    return rows.find((row) => row.name === this.lens()?.lead) ?? rows.at(0);
  });

  protected railReleased(event: PointerEvent, body: string): void {
    if (Math.abs(event.clientY - this.railPressed) < RAIL_SWIPE) {
      this.railOpen.update((open) => !open);
      return;
    }
    const lenses = this.lenses();
    if (this.lens()) this.router.navigate(["/sigma", body, "foundation"]);
    else if (lenses.length) this.router.navigate(["/sigma", body, lenses[0].key]);
  }

  protected scrolled(event: Event): void {
    const top = (event.target as HTMLElement).scrollTop;
    if (top !== this.lastScroll) this.railOpen.set(false);
    if (top > this.lastScroll + SCROLL_SLACK && top > RAIL_STAYS) this.railAway.set(true);
    else if (top < this.lastScroll - SCROLL_SLACK) this.railAway.set(false);
    this.lastScroll = top;
  }

  protected outside(event: PointerEvent): void {
    if (!(event.target as Element).closest(".rail-wrap")) this.railOpen.set(false);
  }

  constructor() {
    const [tides, calendar] = [inject(TideView), inject(CalendarView)];
    effect(() => {
      const [o, key] = [this.object(), this.lens()?.key];
      const planet = o?.kind === "moon" ? String(o.entity["parent_planet"]) : (o?.entity.id ?? null);
      for (const [view, open] of [[tides, key === "tides"], [calendar, key === "calendar"]] as const) {
        view.open.set(open);
        if (open) view.planet.set(planet);
      }
      tides.onMoon.set(o?.kind === "moon" ? o.entity.id : null);
    });
    inject(DestroyRef).onDestroy(() => [tides, calendar].forEach((view) => view.open.set(false)));
    effect(() => {
      const star = this.world.activeStar();
      if (!this.body() && star) this.router.navigate(["/sigma", star.id, "foundation"], { replaceUrl: true });
    });
    const host: HTMLElement = inject(ElementRef).nativeElement;
    effect(() => {
      this.body();
      this.morphKey();
      this.railOpen.set(false);
      if (untracked(this.viewport.compact)) host.querySelector(".params")?.scrollTo(0, 0);
    });
  }

  protected starNumber(field: string): number | null {
    const star = this.object()?.entity;
    return star ? numberOf(star, field) : null;
  }

  protected setStarMass(mass: number): void {
    const star = this.object()?.entity;
    if (star) editNumbers(this.world, star, { mass });
  }

  protected text(id: string, field: string): string {
    const value = (this.world.draftEntity(id) ?? this.world.entities().find((e) => e.id === id))?.[field];
    return typeof value === "string" ? value : "";
  }

  protected word(kind: keyof typeof WORDS): string {
    return WORDS[kind];
  }

  protected added(created: boolean): void {
    this.adding.set(false);
    if (!created) return;
    const made = this.world.draftEntity(this.world.selectedId() ?? "");
    const key = MORPH_TYPES.find(([type]) => type === made?.type)?.[1];
    if (key) this.router.navigate(["/sigma", this.body(), key]);
  }

  protected async remove(targetId: string, cascade: boolean): Promise<void> {
    const o = this.object();
    if (!targetId || !o) return;
    try {
      await this.world.remove(targetId, cascade);
      this.blocked.set(null);
      if (targetId === o.entity.id) {
        const star = this.world.activeStar();
        this.router.navigate(star ? ["/sigma", star.id, "foundation"] : ["/sigma"]);
      } else {
        this.router.navigate(["/sigma", o.entity.id, "foundation"]);
      }
    } catch (error) {
      if (error instanceof ApiError && error.code === "ENTITY_HAS_DEPENDENTS") {
        this.blockedId.set(targetId);
        this.blocked.set(error.message);
      }
      else this.world.failure.set(error as Error);
    }
  }
}
