import { Tip } from "./tooltip";
import { Component, DestroyRef, ElementRef, computed, effect, inject, signal, untracked } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { NavigationEnd, Router } from "@angular/router";
import { CreateForm } from "../pages/create-form";
import type { Entity } from "@src/api/types";
import { nameOf, starOf, stellarObjects, type StellarObject } from "../sigma/model";
import { lastPhiRoute, rememberPhiRoute } from "../state/preferences";
import { ProjectState, desktop } from "../state/project";
import { SheetState } from "../state/sheets";
import { WorldState } from "../state/world";
import { LOGO, MODE_GLYPH, PICTO } from "./glyphs";
import { Grid } from "./grid";

interface Placement {
  label: string;
  type: string;
  parent: string | null;
  parentType: string | null;
}

const SIZES = { star: 16, planet: 11, moon: 6 };
const SYSTEM_LENSES = [
  { id: "neighborhood", name: "Stellar neighborhood", ready: true },
  { id: "galaxy", name: "Galaxy", ready: true },
  { id: "system", name: "Solar system", ready: true },
  { id: "matrix", name: "Matrix", ready: true },
];

@Component({
  selector: "sh-top-edge",
  imports: [Tip, CreateForm, Grid],
  host: { "(document:click)": "closeMenus($event)", "(document:keydown.escape)": "placing.set(null)" },
  template: `
    <div class="top" [class.menu-open]="menu() !== null">
      <div class="edge-left">
      <div class="menu-anchor">
        <button class="sh-logo" aria-label="Menu" [attr.aria-expanded]="menu() === 'main'" [innerHTML]="glyph.logo" (click)="toggle('main')"></button>
        @if (menu() === "main") {
          <div class="sh-menu" role="menu">
            <p class="about sh-micro">World · {{ world.draft()?.world?.name || "unnamed" }}</p>
            @if (bridge) {
              <button role="menuitem" (click)="act(project.open())">Open world…</button>
              <button role="menuitem" (click)="act(project.create())">New world…</button>
              @for (folder of project.recent(); track folder) {
                <button role="menuitem" class="recent" (click)="act(project.openRecent(folder))">{{ folder }}</button>
              }
            }
            <button role="menuitem" [disabled]="!project.info() && !bridge" (click)="act(project.info() ? project.save() : project.saveAs())">Save <span class="sub">ctrl+s</span></button>
            @if (bridge) { <button role="menuitem" [disabled]="!world.draft()" (click)="act(project.saveAs())">Save world as…</button> }
            <button role="menuitem" (click)="act(project.exportYaml())">Export .yml</button>
            <hr />
            <button role="menuitem" (click)="sheet('project')">Project…</button>
            @if (project.info()) { <button role="menuitem" (click)="sheet('job')">Build…</button> }
            <button role="menuitem" (click)="sheet('settings')">Settings…</button>
            <hr />
            <button role="menuitem" (click)="go(['/about'])">About</button>
            <div class="sh-theme-dots" role="group" aria-label="Theme">
              <button class="sh-theme-dot" data-theme-choice="light" aria-label="Day" [attr.aria-pressed]="theme() === 'light'" (click)="setTheme('light')"></button>
              <button class="sh-theme-dot" data-theme-choice="dark" aria-label="Night" [attr.aria-pressed]="theme() === 'dark'" (click)="setTheme('dark')"></button>
              <button class="sh-theme-dot" data-theme-choice="auto" aria-label="Auto" [attr.aria-pressed]="theme() === 'auto'" (click)="setTheme('auto')"></button>
            </div>
          </div>
        }
      </div>

      <div class="chooser-anchor">
        <button class="sh-chooser" aria-label="Solar system" [attr.aria-expanded]="menu() === 'chooser'" [disabled]="!world.draft()" (click)="toggle('chooser')">{{ star() ? nameOf(star()!) : "no star" }}</button>
        @if (menu() === "chooser") {
          <div class="sh-menu" role="menu">
            @for (s of world.stars(); track s.id) {
              <button role="menuitem" [attr.aria-checked]="s.id === star()?.id" (click)="pickSystem(s)">{{ nameOf(s) }} <span class="sub">{{ countOf(s) }} {{ countOf(s) === 1 ? "object" : "objects" }}</span></button>
            }
            @if (world.stars().length) { <hr /> }
            <button role="menuitem" (click)="newSystem()">New solar system…</button>
          </div>
        }
        @if (project.dirty()) { <span class="unsaved sh-micro" [shTip]="project.info() ? 'Save writes world.yml' : bridge ? 'Save world as… keeps it in a project folder' : 'Export .yml keeps it'">unsaved</span> }
      </div>
      </div>

      <nav class="sh-bodies" aria-label="Stellar objects">
        @for (group of groups(); track group[0].entity.id) {
          <span class="group">
            @for (o of group; track o.entity.id) {
              @if (!(mode() === "phi" && o.kind === "star")) {
              <span class="body-wrap" [class.pressed]="o.entity.id === bodyId()">
                <button class="sh-body" [class.star]="o.kind === 'star'" [attr.aria-pressed]="o.entity.id === bodyId()" [attr.aria-label]="o.name"
                        [class.off]="mode() === 'phi' && o.kind === 'star'" (click)="pick(o)">
                  <span class="disc" [style.width.px]="size(o)" [style.height.px]="size(o)" [style.background]="o.kind === 'star' ? starColour(o) : null"></span>
                </button>
                @if (mode() !== "phi") {
                  <span class="morphs" role="menu" [attr.aria-label]="o.name + ' objects'">
                    @for (m of o.morphs; track m.key) {
                      @if (m.key !== "foundation") {
                        <button class="morph" role="menuitem" [attr.aria-label]="m.name" (click)="openMorph(o, m.key)"
                                (mouseenter)="hoveredMorph.set(o.entity.id + '/' + m.name)" (mouseleave)="hoveredMorph.set(null)">
                          <i [style.background]="'var(--' + m.colour + ')'"></i>
                        </button>
                      }
                    }
                  </span>
                }
                <span class="label sh-micro">{{ labelOf(o) }}</span>
              </span>
              }
            }
          </span>
        }
        <button class="add-body" shTip="Add a planet or moon" [disabled]="!world.draft()" (click)="placing.set(placements()[0] ?? null)">+</button>
      </nav>

      <div class="edge-right">
      <div class="lenses sh-grid" shGrid [class.gone]="mode() === 'phi'" role="group" aria-label="Lenses">
        @for (lens of lenses; track lens.id) {
          <button class="sh-cell" [attr.aria-pressed]="lensId() === lens.id" [attr.aria-label]="lens.name" [disabled]="!lens.ready" (click)="go(['/sigma', 'lens', lens.id])">
            <span class="picto" [innerHTML]="glyph.picto[lens.id]"></span><span class="tip sh-micro">{{ lens.name }}</span>
          </button>
        }
      </div>

      <div class="sh-mode sh-grid" role="group" aria-label="Docs">
        <button [attr.aria-pressed]="sheets.open() === 'docs'" aria-label="Docs" [innerHTML]="glyph.docs" (click)="sheets.docs()"></button>
      </div>

      <div class="sh-mode sh-grid" shGrid role="group" aria-label="Mode">
        <button [attr.aria-pressed]="mode() === 'sigma'" aria-label="Parameters (Σ)" [innerHTML]="glyph.sigma" (click)="toSigma()"></button>
        <button [attr.aria-pressed]="mode() === 'phi'" aria-label="Mapping (φ)" [innerHTML]="glyph.phi" (click)="toPhi()"></button>
      </div>
      </div>
    </div>

    @if (placing(); as p) {
      <div class="sh-page">
      <div class="sheet paged body-sheet" role="dialog" aria-label="New body">
        <button class="sh-cell close" aria-label="Close" (click)="placing.set(null)">✕</button>
        @if (p.type === "Star") {
          <h2>New solar system</h2>
        } @else {
          <h2 class="new-line">new
            <select class="pill" aria-label="Type" (change)="placeType($any($event.target).value)">
              <option value="Planet" [selected]="p.type === 'Planet'">Planet</option>
              @if (planets().length) { <option value="Moon" [selected]="p.type === 'Moon'">Moon</option> }
            </select>
            @if (p.type === "Moon") {
              of
              <select class="pill" aria-label="Planet" (change)="placeParent($any($event.target).value)">
                @for (planet of planets(); track planet.entity.id) { <option [value]="planet.entity.id" [selected]="planet.entity.id === p.parent">{{ planet.name }}</option> }
              </select>
            }
          </h2>
        }
        @for (option of [p]; track option.type + option.parent) {
          <sh-create-form [parent]="option.parent" [parentType]="option.parentType" [only]="[option.type]" [head]="p.type === 'Star'" (closed)="placed()" />
        }
      </div>
      </div>
    }
  `,
  styles: `
    :host { display: block; position: relative; z-index: 20; }
    .top { app-region: drag; padding-right: max(8px, calc(100vw - env(titlebar-area-x, 0px) - env(titlebar-area-width, 100vw))); }
    .top button, .top .sh-menu, .top a { app-region: no-drag; }
    .group { display: flex; gap: 5px; align-items: flex-start; }
    .sh-bodies { align-items: center; gap: 30px; }
    .add-body { all: unset; width: 18px; height: 18px; display: grid; place-items: center; color: var(--ink-dim); border: var(--hairline) dashed var(--hair-strong); border-radius: 50%; cursor: pointer; opacity: 0.35; }
    .add-body:hover { opacity: 1; color: var(--accent-ink); border-color: var(--accent); }
    .picto { display: contents; }
    .unsaved { color: var(--warn); margin-left: 8px; }
    .sh-chooser:disabled { cursor: default; opacity: 0.4; }
    .sh-menu button[aria-checked="true"] { color: var(--accent-ink); }
    .about { margin: 4px 10px; }
    .sh-menu button:disabled { opacity: 0.4; cursor: default; }
    .new-line { display: flex; align-items: center; gap: 10px; text-transform: none; letter-spacing: 0.04em; }
    .pill { font: inherit; font-size: 15px; color: var(--on-field); background: var(--field); border: none; border-radius: 3px; padding: 3px 8px; }
    .pill option { color: var(--ink); background: var(--surface-raised); }
  `,
})
export class TopEdge {
  protected readonly world = inject(WorldState);
  protected readonly project = inject(ProjectState);
  protected readonly sheets = inject(SheetState);
  private readonly router = inject(Router);
  private readonly host = inject(ElementRef<HTMLElement>);
  protected readonly bridge = desktop;
  protected readonly lenses = SYSTEM_LENSES;
  protected readonly hoveredMorph = signal<string | null>(null);
  protected readonly menu = signal<"main" | "chooser" | null>(null);
  protected readonly placing = signal<Placement | null>(null);
  protected readonly theme = signal(themeChoice());
  private readonly url = signal(this.router.url);
  private lastSigma = "";
  private lastPhi = "";

  protected readonly glyph = (() => {
    const trust = inject(DomSanitizer);
    return {
      logo: trust.bypassSecurityTrustHtml(LOGO),
      sigma: trust.bypassSecurityTrustHtml(MODE_GLYPH.sigma),
      phi: trust.bypassSecurityTrustHtml(MODE_GLYPH.phi),
      docs: trust.bypassSecurityTrustHtml(MODE_GLYPH.docs),
      picto: Object.fromEntries(Object.entries(PICTO).map(([k, v]) => [k, trust.bypassSecurityTrustHtml(v)])),
    };
  })();

  protected readonly mode = computed(() => (this.url().startsWith("/phi") ? "phi" : "sigma"));
  protected readonly bodyId = computed(() => /^\/(?:sigma|phi)\/(?!lens\/)([^/]+)/.exec(this.url())?.[1] ?? null);
  protected readonly lensId = computed(() => /^\/sigma\/lens\/([^/]+)/.exec(this.url())?.[1] ?? null);
  protected readonly star = this.world.activeStar;
  protected readonly nameOf = nameOf;
  protected readonly objects = computed(() => stellarObjects(this.world.entities(), this.star()?.id));
  protected readonly groups = computed(() => {
    const groups: StellarObject[][] = [];
    for (const o of this.objects()) {
      if (o.kind === "moon") groups[groups.length - 1].push(o);
      else groups.push([o]);
    }
    return groups;
  });
  protected readonly planets = computed(() => this.objects().filter((o) => o.kind === "planet"));

  protected placeType(type: string): void {
    const star = this.star();
    if (type === "Planet" && star) this.placing.set({ label: "", type, parent: star.id, parentType: "Star" });
    const planet = this.planets().find((o) => o.entity.id === this.bodyId()) ?? this.planets()[0];
    if (type === "Moon" && planet) this.placing.set({ label: "", type, parent: planet.entity.id, parentType: "Planet" });
  }

  protected placeParent(parent: string): void {
    this.placing.update((p) => p && { ...p, parent });
  }

  protected readonly placements = computed<Placement[]>(() => {
    const selected = this.objects().find((o) => o.entity.id === this.bodyId());
    const star = this.star();
    const options: Placement[] = [];
    if (star) options.push({ label: `Planet of ${nameOf(star)}`, type: "Planet", parent: star.id, parentType: "Star" });
    if (selected?.kind === "planet") options.push({ label: `Moon of ${selected.name}`, type: "Moon", parent: selected.entity.id, parentType: "Planet" });
    return options;
  });

  constructor() {
    const subscription = this.router.events.subscribe((event) => {
      if (!(event instanceof NavigationEnd)) return;
      this.url.set(event.urlAfterRedirects);
      if (event.urlAfterRedirects.startsWith("/sigma")) this.lastSigma = event.urlAfterRedirects;
      if (event.urlAfterRedirects.startsWith("/phi/")) {
        this.lastPhi = event.urlAfterRedirects;
        rememberPhiRoute(this.lastPhi);
      }
      this.menu.set(null);
    });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
    effect(() => {
      const star = starOf(this.world.entities(), this.world.byId().get(this.bodyId() ?? ""));
      if (star) untracked(() => this.world.systemId.set(star.id));
    });
  }

  protected countOf(star: Entity): number {
    return stellarObjects(this.world.entities(), star.id).length;
  }

  protected pickSystem(star: Entity): void {
    this.menu.set(null);
    this.world.systemId.set(star.id);
    if (this.lensId()) return;
    if (this.mode() === "sigma") {
      this.router.navigate(["/sigma", star.id, "foundation"]);
      return;
    }
    const mapped = stellarObjects(this.world.entities(), star.id).find((o) => o.kind !== "star");
    if (mapped) this.pick(mapped);
  }

  protected newSystem(): void {
    this.menu.set(null);
    const galaxy = this.star()?.["parent_galaxy"];
    const parent = typeof galaxy === "string" && galaxy ? galaxy : null;
    this.placing.set({ label: "Solar system", type: "Star", parent, parentType: parent ? "Galaxy" : null });
  }

  protected starColour(o: StellarObject): string {
    const colour = o.entity["star_color"];
    return Array.isArray(colour) ? String(colour[1]) : "var(--star)";
  }

  protected labelOf(o: StellarObject): string {
    const hovered = this.hoveredMorph();
    return hovered?.startsWith(o.entity.id + "/") ? hovered.slice(o.entity.id.length + 1) : o.name;
  }

  protected size(o: StellarObject): number {
    return SIZES[o.kind];
  }

  protected toggle(menu: "main" | "chooser"): void {
    this.menu.update((open) => (open === menu ? null : menu));
  }

  protected closeMenus(event: MouseEvent): void {
    if (!(event.target as Element).closest(".menu-anchor, .chooser-anchor")) this.menu.set(null);
  }

  protected act(action: Promise<unknown>): void {
    this.menu.set(null);
    action.catch((error: Error) => this.world.failure.set(error));
  }

  protected go(commands: string[]): void {
    this.router.navigate(commands);
  }

  protected sheet(kind: "project" | "job" | "settings"): void {
    this.menu.set(null);
    this.sheets.open.set(kind);
  }

  protected setTheme(theme: string): void {
    this.theme.set(theme);
    applyTheme(theme);
  }

  protected pick(o: StellarObject): void {
    if (this.mode() === "phi") {
      if (o.kind !== "star") this.router.navigate(["/phi", o.entity.id, /^\/phi\/[^/]+\/([^/]+)/.exec(this.url())?.[1] ?? "terrain"]);
      return;
    }
    const morph = /^\/sigma\/[^/]+\/([^/]+)/.exec(this.url())?.[1] ?? "foundation";
    this.router.navigate(["/sigma", o.entity.id, o.morphs.some((m) => m.key === morph) ? morph : "foundation"]);
  }

  protected toSigma(): void {
    const first = this.objects()[0];
    this.router.navigateByUrl(this.lastSigma || (first ? `/sigma/${first.entity.id}/foundation` : "/sigma"));
  }

  protected toPhi(): void {
    this.router.navigateByUrl(this.lastPhi || lastPhiRoute() || "/phi");
  }

  protected placed(): void {
    this.placing.set(null);
    const made = this.world.draftEntity(this.world.selectedId() ?? "");
    if (made && ["Star", "Planet", "Moon"].includes(made.type)) this.router.navigate(["/sigma", made.id, "foundation"]);
  }

  protected openMorph(o: StellarObject, morph: string): void {
    this.router.navigate(["/sigma", o.entity.id, morph]);
  }
}

const THEME_KEY = "shamash-desktop.theme";
const DARK_SCHEME = matchMedia("(prefers-color-scheme: dark)");

export function themeChoice(): string {
  return localStorage.getItem(THEME_KEY) ?? "auto";
}

export function followSystemTheme(): void {
  DARK_SCHEME.addEventListener("change", () => {
    if (themeChoice() === "auto") applyTheme("auto");
  });
}

export function applyTheme(choice: string): void {
  localStorage.setItem(THEME_KEY, choice);
  const auto = DARK_SCHEME.matches ? "dark" : "light";
  document.documentElement.dataset["theme"] = choice === "auto" ? auto : choice;
  const style = getComputedStyle(document.documentElement);
  desktop?.setTitleBar(style.getPropertyValue("--ground").trim(), style.getPropertyValue("--ink").trim());
}
