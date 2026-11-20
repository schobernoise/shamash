import { Component, computed, effect, inject, input, signal } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { Router } from "@angular/router";
import { Grid } from "../shell/grid";
import { ApiError } from "@src/api/client";
import { CreateForm } from "../pages/create-form";
import { TILE } from "../shell/glyphs";
import { WorldState } from "../state/world";
import { numberOf } from "./drawing";
import { AtmosphereFigure } from "./figures/atmosphere";
import { BiosphereFigure } from "./figures/biosphere";
import { editNumber } from "./figures/frame";
import { MagnetosphereFigure } from "./figures/magnetosphere";
import { TectonicsFigure } from "./figures/tectonics";
import { FoundationFigure } from "./foundation-figure";
import { HrDiagram } from "./hr-diagram";
import { lensesOf } from "./lenses/lenses";
import { PlantColourFigure } from "./lenses/plant-colour";
import { SeasonsFigure } from "./lenses/seasons";
import { TidesFigure } from "./lenses/tides";
import { Field } from "./field";
import { MassStrip } from "./mass-strip";
import { MORPH_TYPES, addableTypes, stellarObjects } from "./model";
import { Readout } from "./readout";
import { inputRows, outputRows } from "./rows";

const WORDS = { star: "Star", planet: "Planet", moon: "Moon" };

@Component({
  selector: "sh-sigma",
  imports: [Grid, AtmosphereFigure, BiosphereFigure, CreateForm, Field, FoundationFigure, HrDiagram, MagnetosphereFigure, MassStrip, PlantColourFigure, Readout, SeasonsFigure, TectonicsFigure, TidesFigure],
  template: `
    @if (object(); as o) {
      <div class="params">
        <div class="rail-wrap">
          <div class="rail-switch" role="group" aria-label="Objects or lenses">
            <button [attr.aria-pressed]="!lens()" title="Morphological objects" (click)="router.navigate(['/sigma', o.entity.id, 'foundation'])"></button>
            <button [attr.aria-pressed]="!!lens()" [disabled]="!lenses().length" [title]="lenses().length ? 'Lenses' : 'No lens for this object'"
                    (click)="router.navigate(['/sigma', o.entity.id, lenses()[0].key])"></button>
            <span class="sh-micro rail-kind">{{ lens() ? "Lenses" : "Objects" }}</span>
          </div>
          @if (lens()) {
            <div class="sh-rail vertical" shGrid role="group" aria-label="Object lenses">
              @for (l of lenses(); track l.key) {
                <button class="sh-tile" [attr.aria-pressed]="l.key === lens()?.key" [attr.aria-label]="l.name"
                        [style.--tile-color]="l.key === lens()?.key ? 'var(--accent)' : 'var(--ink-faint)'"
                        (click)="router.navigate(['/sigma', o.entity.id, l.key])">
                  <span [innerHTML]="tiles[l.glyph]"></span><span class="name sh-micro">{{ l.name }}</span>
                </button>
              }
            </div>
          } @else {
          <div class="sh-rail vertical" shGrid role="group" aria-label="Morphological objects">
            @for (m of o.morphs; track m.key) {
              <button class="sh-tile" [attr.aria-pressed]="m.key === morph()?.key" [attr.aria-label]="m.name"
                      [style.--tile-color]="'var(--' + (m.key === morph()?.key ? 'accent' : m.colour) + ')'"
                      (click)="router.navigate(['/sigma', o.entity.id, m.key])">
                <span [innerHTML]="tiles[m.key]"></span><span class="name sh-micro">{{ m.name }}</span>
              </button>
            }
            <button class="sh-tile add" aria-label="Add a morphological object" [disabled]="!addable().length"
                    [title]="addable().length ? 'Add ' + addable().join(', ') : 'Nothing left to add'" (click)="adding.set(true)">+</button>
          </div>
          }
        </div>

        <div class="figure">
          @if (lens()?.key === "main-sequence") {
            <sh-hr-diagram class="hr" [mass]="starMass()" (massChange)="setStarMass($event)" />
          } @else if (lens()?.key === "seasons") {
            <sh-seasons-figure [planet]="o.entity" />
          } @else if (lens()?.key === "plant-colour") {
            <sh-plant-colour-figure [biosphere]="lens()!.entities[0]" />
          } @else if (lens()?.key === "tides") {
            <sh-tides-figure [moon]="o.entity" />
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
              <sh-create-form [parent]="o.entity.id" [parentType]="o.entity.type" [only]="addable()" (closed)="added()" />
            </div>
          }
        </div>

        <section class="panel">
          <div class="eyebrow sh-micro">{{ word(o.kind) }} · @if (lens(); as l) {Lens · <span class="lens-name">{{ l.name }}</span>} @else {{{ morph()?.name }}}</div>
          <h1 class="obj-name" [class.star]="o.kind === 'star'">{{ o.name }}</h1>
          @if (morph()?.key === "foundation" && (!lens() || lens()!.key === "main-sequence")) {
            <sh-mass-strip [entity]="o.entity" />
          } @else {
            <div style="height: 22px"></div>
          }
          @if (blocked(); as message) {
            <p class="hint blocked">{{ message }}</p>
            <div class="tools">
              <button class="sh-button" (click)="remove(true)">Remove with dependents</button>
              <button class="sh-button" (click)="blocked.set(null)">Keep</button>
            </div>
          }
          <div class="cols">
            <div class="col">
              <h2>Descriptive</h2>
              @for (group of inputs(); track group.id) {
                @if (inputs().length > 1) { <span class="sh-micro group">{{ group.type }} · {{ group.id }}</span> }
                @for (row of group.rows; track row.name) { <sh-field [row]="row" /> }
              }
            </div>
            <div class="col dep">
              <h2>Dependent</h2>
              @for (row of outputs(); track row.entityId + row.name) { <sh-readout [row]="row" [lead]="row === lead()" /> }
              @if (!outputs().length) { <p class="hint">Nothing derives from {{ morph()?.name }} yet.</p> }
            </div>
          </div>
          <p class="remove"><button class="sh-button" (click)="remove(false)">Remove {{ morph()?.key === "foundation" ? o.name : morph()?.name }}</button></p>
        </section>
      </div>
    } @else if (body()) {
      <p class="hint missing">No stellar object {{ body() }} in this world.</p>
    }
  `,
  styles: `
    .placeholder { display: grid; justify-items: center; gap: 14px; }
    .placeholder .tile { display: grid; place-items: center; width: 156px; height: 186px; background: var(--ink); color: var(--on-ink); border-radius: var(--radius-capsule); --tile-color: var(--accent); }
    .placeholder .tile ::ng-deep svg { width: 102px; height: 138px; }
    .placeholder .tile ::ng-deep .ink { fill: none; stroke: currentColor; stroke-width: 1; stroke-linecap: round; }
    .placeholder .tile ::ng-deep .sun { fill: var(--tile-color); }
    .sh-tile > span:first-child { display: contents; }
    .group { margin-top: 6px; }
    .blocked { color: var(--warn); margin-bottom: 10px; }
    .tools { display: flex; gap: 8px; margin-bottom: 22px; }
    .remove { margin-top: 36px; }
    .missing { padding: 40px; }
    .figure { position: relative; }
    .hr { width: min(100%, 760px); padding: 0 16px; }
  `,
})
export class SigmaPage {
  protected readonly world = inject(WorldState);
  protected readonly router = inject(Router);
  readonly body = input<string>("");
  readonly morphKey = input<string>("foundation", { alias: "morph" });
  protected readonly adding = signal(false);
  protected readonly blocked = signal<string | null>(null);
  protected readonly tiles: Record<string, unknown> = Object.fromEntries(
    Object.entries(TILE).map(([key, svg]) => [key, inject(DomSanitizer).bypassSecurityTrustHtml(svg)]),
  );

  protected readonly object = computed(() => stellarObjects(this.world.entities()).find((o) => o.entity.id === this.body()));
  protected readonly lenses = computed(() => {
    const o = this.object();
    return o ? lensesOf(o, this.world.entities()) : [];
  });
  protected readonly lens = computed(() => this.lenses().find((l) => l.key === this.morphKey()) ?? null);
  protected readonly morph = computed(() => {
    const morphs = this.object()?.morphs ?? [];
    return morphs.find((m) => m.key === this.morphKey()) ?? morphs.at(0);
  });
  protected readonly starMass = computed(() => {
    const star = this.object()?.entity;
    return star ? numberOf(star, "mass") : null;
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
        (row) => !l?.fields || l.fields.inputs[i].includes(row.name),
      ),
    }));
  });
  protected readonly outputs = computed(() => {
    const l = this.lens();
    if (l?.fields) return l.entities.flatMap((entity, i) => outputRows(entity).filter((row) => l.fields!.outputs[i].includes(row.name)));
    return (l ? this.object()!.morphs[0].entities : this.morph()?.entities ?? []).flatMap(outputRows);
  });
  protected readonly lead = computed(() => this.outputs().find((row) => !row.invalid && row.numbers.length));

  constructor() {
    effect(() => {
      const star = this.world.activeStar();
      if (!this.body() && star) this.router.navigate(["/sigma", star.id, "foundation"], { replaceUrl: true });
    });
  }

  protected setStarMass(mass: number): void {
    const star = this.object()?.entity;
    if (star) editNumber(this.world, star, "mass", mass);
  }

  protected word(kind: keyof typeof WORDS): string {
    return WORDS[kind];
  }

  protected added(): void {
    this.adding.set(false);
    const made = this.world.draftEntity(this.world.selectedId() ?? "");
    const key = MORPH_TYPES.find(([type]) => type === made?.type)?.[1];
    if (key) this.router.navigate(["/sigma", this.body(), key]);
  }

  protected async remove(cascade: boolean): Promise<void> {
    const target = this.morph()?.entities[0];
    const o = this.object();
    if (!target || !o) return;
    try {
      await this.world.remove(target.id, cascade);
      this.blocked.set(null);
      if (target.id === o.entity.id) {
        const star = this.world.activeStar();
        this.router.navigate(star ? ["/sigma", star.id, "foundation"] : ["/sigma"]);
      } else {
        this.router.navigate(["/sigma", o.entity.id, "foundation"]);
      }
    } catch (error) {
      if (error instanceof ApiError && error.code === "ENTITY_HAS_DEPENDENTS") this.blocked.set(error.message);
      else this.world.failure.set(error as Error);
    }
  }
}
