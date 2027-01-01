import { Tip } from "./tooltip";
import { Component, DestroyRef, ElementRef, computed, effect, inject, signal, untracked } from "@angular/core";
import { DomSanitizer } from "@angular/platform-browser";
import { NavigationEnd, Router } from "@angular/router";
import { CreateForm } from "../pages/create-form";
import type { Entity, EntityValue } from "@src/api/types";
import { isQuantity } from "@src/api/types";
import { nameOf, starOf, stellarObjects, type StellarObject } from "../sigma/model";
import { lastLens, rememberLens } from "../state/preferences";
import { JobState } from "../state/jobs";
import { LogState } from "../state/log";
import { ProjectState, desktop } from "../state/project";
import { SheetState } from "../state/sheets";
import { ViewportState } from "../state/viewport";
import { WatchState, ageLocked, newestSnapshot } from "../state/watch";
import { TimeState, UNITS, calendarOf, formatOffset, fromYears, offsetOf, momentOf, step, toYears, type Unit } from "../state/time";
import { WorldState } from "../state/world";
import { formatNumber, formatSnapshotId, formatValue, labelOf, unitOf } from "@src/lib/format";
import { COPY_GLYPH, LOGO, MODE_GLYPH, PICTO } from "./glyphs";
import { Grid } from "./grid";
import { Select } from "./select";

interface Placement {
  label: string;
  type: string;
  parent: string | null;
  parentType: string | null;
}

const LATEST_NOTES = 4;
const SIZES = { star: 16, planet: 11, moon: 6, belt: 14 };
const SYSTEM_LENSES = [
  { id: "neighborhood", name: "Stellar neighborhood", ready: true },
  { id: "galaxy", name: "Galaxy", ready: true },
  { id: "system", name: "Solar system", ready: true },
  { id: "matrix", name: "Matrix", ready: true },
];

const COPIED_MS = 1500;

@Component({
  selector: "sh-top-edge",
  imports: [Tip, CreateForm, Grid, Select],
  host: { "(document:click)": "closeMenus($event)" },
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
            @if (bridge && project.info()) {
              @if (closing()) {
                <div class="closing">
                  <p class="sh-micro">world.yml has unsaved changes</p>
                  <div class="actions">
                    <button class="sh-button go" (click)="act(saveAndClose())">Save</button>
                    <button class="sh-button danger" (click)="act(project.close())">Discard</button>
                    <button class="sh-button" (click)="closing.set(false)">Cancel</button>
                  </div>
                </div>
              } @else {
                <button role="menuitem" (click)="project.dirty() ? closing.set(true) : act(project.close())">Close world</button>
              }
            }
            <button role="menuitem" (click)="sheet('export')">Export…</button>
            <button role="menuitem" (click)="act(project.exportYaml())">Export .yml</button>
            <hr />
            <button role="menuitem" [disabled]="!world.history().length" (click)="undo()">Undo <span class="sub">ctrl+z</span></button>
            <button role="menuitem" [disabled]="!world.undone().length" (click)="redo()">Redo <span class="sub">ctrl+shift+z</span></button>
            <hr />
            <button role="menuitem" (click)="sheet('project')">Project…</button>
            @if (project.info()) { <button role="menuitem" (click)="sheet('build')">Build…</button> }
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
        <button class="sh-chooser" aria-label="Solar system" [attr.aria-expanded]="menu() === 'chooser'" [disabled]="!world.draft()" (click)="toggle('chooser')">@if (!viewport.compact()) {{{ star() ? nameOf(star()!) : "no star" }}}</button>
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

      @if (viewport.compact()) {
        <div class="bodies-anchor">
          <button class="sh-chooser bodies-pick" aria-label="Stellar objects" [attr.aria-expanded]="menu() === 'bodies'" [disabled]="!world.draft()" (click)="toggle('bodies')"><span class="picked">{{ chosenBody() ? chosenBody()!.name : star() ? nameOf(star()!) : "—" }}</span></button>
          @if (menu() === "bodies") {
            <div class="sh-menu" role="menu">
              @for (o of objects(); track o.entity.id) {
                @if (!(mode() === "phi" && (o.kind === "star" || o.kind === "belt"))) {
                  <button role="menuitem" class="body-item" [class.moon]="o.kind === 'moon'" [attr.aria-checked]="o.entity.id === bodyId()" (click)="pickBody(o)">
                    <span class="sh-body" [class.star]="o.kind === 'star'" [class.belt]="o.kind === 'belt'"><span class="disc" [style.width.px]="size(o)" [style.height.px]="size(o)" [style.background]="o.kind === 'star' ? starColour(o) : null"></span></span>{{ o.name }}
                  </button>
                }
              }
              <hr />
              <button role="menuitem" [disabled]="!placements().length" (click)="addBody()">Add a planet or moon…</button>
            </div>
          }
        </div>
      } @else {
      <nav class="sh-bodies" aria-label="Stellar objects">
        @for (group of groups(); track group[0].entity.id) {
          <span class="group">
            @for (o of group; track o.entity.id) {
              @if (!(mode() === "phi" && (o.kind === "star" || o.kind === "belt"))) {
              <span class="body-wrap" [class.pressed]="o.entity.id === bodyId()">
                <button class="sh-body" [class.star]="o.kind === 'star'" [class.belt]="o.kind === 'belt'" [attr.aria-pressed]="o.entity.id === bodyId()" [attr.aria-label]="o.name"
                        [class.off]="mode() === 'phi' && o.kind === 'star'" (click)="pick(o)">
                  <span class="disc" [style.width.px]="rowSize(o)" [style.height.px]="rowSize(o)" [style.background]="o.kind === 'star' ? starColour(o) : null"></span>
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
        <button class="add-body" shTip="Add a planet, moon or asteroid belt" [disabled]="!world.draft()" (click)="addBody()">+</button>
      </nav>
      }

      <div class="edge-right">
      @if (viewport.compact()) {
        <div class="lens-anchor" [class.gone]="mode() === 'phi'">
          <div class="lenses sh-grid" role="group" aria-label="Lenses">
            <button class="sh-cell" [attr.aria-pressed]="lensId() === shownLens().id" [attr.aria-label]="shownLens().name" (click)="go(['/sigma', 'lens', shownLens().id])">
              <span class="picto" [innerHTML]="glyph.picto[shownLens().id]"></span>
            </button>
            <button class="sh-cell more" aria-label="More lenses" [attr.aria-expanded]="menu() === 'lenses'" (click)="toggle('lenses')"></button>
          </div>
          @if (menu() === "lenses") {
            <div class="sh-menu" role="menu">
              @for (lens of lenses; track lens.id) {
                @if (lens.id !== shownLens().id) {
                  <button role="menuitem" class="lens-item" (click)="go(['/sigma', 'lens', lens.id])"><span class="picto" [innerHTML]="glyph.picto[lens.id]"></span>{{ lens.name }}</button>
                }
              }
            </div>
          }
        </div>
      } @else {
      <div class="lenses sh-grid" shGrid [class.gone]="mode() === 'phi'" role="group" aria-label="Lenses">
        @for (lens of lenses; track lens.id) {
          <button class="sh-cell" [attr.aria-pressed]="lensId() === lens.id" [attr.aria-label]="lens.name" [disabled]="!lens.ready" (click)="go(['/sigma', 'lens', lens.id])">
            <span class="picto" [innerHTML]="glyph.picto[lens.id]"></span><span class="tip sh-micro">{{ lens.name }}</span>
          </button>
        }
      </div>

      <div class="sh-mode sh-grid history-anchor" role="group" aria-label="History">
        <button [attr.aria-pressed]="menu() === 'history'" aria-label="History" [innerHTML]="glyph.history" (click)="toggle('history')"></button>
        @if (menu() === "history") {
          <div class="log-pop history-pop" role="menu" aria-label="Parameter changes">
            @for (change of changes(); track change.id) {
              <button class="row change" role="menuitem" shTip="Undo back to before this change" (click)="world.revert(change.id)">
                <span class="at">{{ change.at.toTimeString().slice(0, 5) }}</span>
                <span>@for (field of change.fields; track field.body + field.name) {<span class="line"><span class="what">{{ field.body }} · {{ field.name }}</span><span class="values">{{ field.before }} → {{ field.after }}</span></span>}</span>
              </button>
            } @empty {
              <p class="none">No changes yet</p>
            }
            @if (world.undone().length) {
              <button class="all" role="menuitem" (click)="world.redo()">redo {{ world.undone().length === 1 ? "the undone change" : "one of " + world.undone().length + " undone changes" }}</button>
            }
          </div>
        }
      </div>

      <div class="epoch-anchor">
        @if (sheets.selectedSnapshot(); as s) {
          <button class="sh-pill snap on" aria-label="Snapshot" [attr.aria-expanded]="menu() === 'snapshot'" [shTip]="formatSnapshotId(s.id)" (click)="toggle('snapshot')">S</button>
        } @else if (age()?.newest) {
          <button class="sh-pill snap" aria-label="Snapshot" aria-disabled="true" shTip="The playhead is not on a snapshot">S</button>
        }
        <button class="sh-pill epoch" aria-label="Epoch" [attr.aria-expanded]="menu() === 'epoch'" [disabled]="!age()" (click)="toggle('epoch')">Epoch <span class="offset">{{ age() ? offsetText() : "—" }}</span></button>
        @if (menu() === "snapshot" && sheets.selectedSnapshot(); as s) {
          <div class="sh-menu snapshot-pop" role="dialog" aria-label="Snapshot">
            <span class="sh-micro">snapshot</span>
            <span class="id">{{ formatSnapshotId(s.id) }}</span>
            <span class="path">{{ absolute(s.folder) }}</span>
            <div class="actions">
              @if (bridge) { <button class="sh-button" (click)="openFolder(s.folder)">open folder</button> }
              <button class="sh-cell copy" aria-label="copy path" [shTip]="copied() ? 'copied' : 'copy path'" [innerHTML]="glyph.copy" (click)="copyPath(s.folder)"></button>
            </div>
          </div>
        }
        @if (menu() === "epoch" && age(); as d) {
          <div class="sh-menu epoch-pop" role="dialog" aria-label="Epoch">
            <label><span class="sh-micro">epoch · after the star formed</span><span class="row"><input type="text" aria-label="Epoch" [value]="epochGa()" (change)="setEpoch($any($event.target).value)" /> Ga<button class="sh-chip" shTip="Make the moment the epoch" (click)="epochToMoment()">to the moment</button></span></label>
            <div class="units" role="group" aria-label="Moment">
              <span class="sh-micro head">moment · {{ offset().sign < 0 ? "before" : "after" }} the epoch</span>
              @for (unit of UNITS; track unit) {
                <span class="unit" [shTip]="unitTip(unit)">{{ unit }}</span>
                <button class="sh-cell" [attr.aria-label]="'− 1 ' + unit" (click)="stepUnit(unit, -1)">−</button>
                <input type="text" inputmode="decimal" [attr.aria-label]="unit" [value]="offset().parts[unit]" (change)="setPart(unit, $any($event.target))" />
                <button class="sh-cell" [attr.aria-label]="'+ 1 ' + unit" (click)="stepUnit(unit, 1)">+</button>
              }
            </div>
            <label><span class="sh-micro">star's age · the end of its newest snapshot</span><span class="row"><input type="text" aria-label="Star's age" [value]="d.age" [readOnly]="!!d.newest" [shTip]="d.newest ? ageLocked(d.newest) : ''" (change)="setAge($any($event.target).value)" /> Gyr<button class="sh-chip" shTip="Move the moment to the star's age" (click)="momentToAge()">go there</button></span></label>
          </div>
        }
      </div>

      <div class="sh-mode sh-grid" role="group" aria-label="Import, export and build">
        @if (project.info()) {
          <button [attr.aria-pressed]="sheets.open() === 'import'" aria-label="Map Import" shTip="Map Import" [innerHTML]="glyph.import" (click)="sheet('import')"></button>
        }
        <button [attr.aria-pressed]="sheets.open() === 'export'" aria-label="Export" shTip="Export" [innerHTML]="glyph.export" (click)="sheet('export')"></button>
        @if (project.info()) {
          <button class="anchored" [attr.aria-pressed]="sheets.open() === 'build'" aria-label="Build" shTip="Build" (click)="sheet('build')">
            <span [innerHTML]="glyph.build"></span>
            @if (jobs.running()) { <i class="log-spin" aria-hidden="true"></i> } @else if (log.outcome(); as outcome) { <i class="log-dot" [class.ok]="outcome === 'succeeded'" aria-hidden="true"></i> }
          </button>
        }
      </div>

      <div class="sh-mode sh-grid log-anchor" role="group" aria-label="Log and docs">
        <button class="anchored" [attr.aria-pressed]="menu() === 'log' || sheets.open() === 'log'" aria-label="Log" (click)="toggle('log')">
          <span [innerHTML]="glyph.log"></span>
          @if (log.alert()) { <i class="log-dot" aria-hidden="true"></i> }
        </button>
        <button [attr.aria-pressed]="sheets.open() === 'docs'" aria-label="Docs" [innerHTML]="glyph.docs" (click)="sheets.toggleDocs()"></button>
        @if (menu() === "log") {
          <div class="log-pop" role="menu" aria-label="Latest log entries">
            @for (entry of latestNotes(); track entry.id) {
              <div class="row"><span class="at">{{ entry.at.toTimeString().slice(0, 5) }}</span><span [class.bad]="entry.weight === 'major'">{{ entry.text }}</span></div>
            }
            <button class="all" role="menuitem" (click)="sheet('log')">open the log</button>
          </div>
        }
      </div>
      }

      @if (project.created()) {
      <div class="sh-mode sh-grid" shGrid role="group" aria-label="Mode">
        <button [attr.aria-pressed]="mode() === 'sigma'" aria-label="Parameters (Σ)" [disabled]="jobs.locked()" [innerHTML]="glyph.sigma" (click)="toSigma()"></button>
        <button [attr.aria-pressed]="mode() === 'phi'" aria-label="Mapping (φ)" [innerHTML]="glyph.phi" (click)="toPhi()"></button>
      </div>
      }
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
            <sh-select class="pill" label="Type" [options]="placeTypes()" [value]="p.type" (changed)="placeType($event)" />
            @if (p.type === "Moon") {
              of
              <sh-select class="pill" label="Planet" [options]="planetChoices()" [value]="p.parent" (changed)="placeParent($event)" />
            }
          </h2>
        }
        @for (option of [p]; track option.type + option.parent) {
          <sh-create-form [parent]="option.parent" [parentType]="option.parentType" [only]="[option.type]" [head]="p.type === 'Star'" (closed)="placed($event)" />
        }
      </div>
      </div>
    }
  `,
  styles: `
    .sh-mode button.anchored { position: relative; }
    .sh-mode button span { display: contents; }
    .log-anchor, .history-anchor, .epoch-anchor { position: relative; }
    .epoch-anchor { display: flex; }
    .snap { border: none; background: transparent; color: var(--ink); box-shadow: var(--shadow-raise); cursor: pointer; border-top-right-radius: 0; border-bottom-right-radius: 0; }
    .snap.on { background: var(--accent); color: var(--on-accent); }
    .snap[aria-disabled="true"] { color: var(--ink-faint); cursor: default; }
    .snap + .epoch { border-top-left-radius: 0; border-bottom-left-radius: 0; }
    .snapshot-pop { top: calc(100% + 10px); right: 0; width: 300px; gap: 8px; padding: 14px; }
    .snapshot-pop .id { font-size: 15px; }
    .snapshot-pop .path { font-size: 12px; color: var(--ink-dim); overflow-wrap: anywhere; }
    .snapshot-pop .actions { display: flex; align-items: center; gap: 8px; }
    .snapshot-pop .copy { width: 32px; height: 28px; display: grid; place-items: center; }
    .snapshot-pop .copy ::ng-deep svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.3; stroke-linecap: round; stroke-linejoin: round; }
    .epoch { border: none; background: transparent; color: var(--ink); box-shadow: var(--shadow-raise); cursor: pointer; white-space: nowrap; }
    .epoch:disabled { cursor: default; opacity: 0.4; }
    .epoch .offset { margin-left: 4px; font-variant-numeric: tabular-nums; }
    .epoch-pop { top: calc(100% + 10px); right: 0; width: 300px; gap: 12px; padding: 14px; }
    .epoch-pop label { display: grid; gap: 4px; }
    .epoch-pop .row { display: flex; align-items: center; gap: 8px; font-size: 13px; }
    .epoch-pop .row .sh-chip { margin-left: auto; white-space: nowrap; }
    .epoch-pop .unit { font-size: 13px; color: var(--ink-dim); }
    .epoch-pop input[type="text"] { width: 100%; min-width: 0; color: var(--on-field); background: var(--field); border: none; border-radius: 3px; box-shadow: var(--shadow-press); padding: 3px 10px; font-size: 15px; font-variant-numeric: tabular-nums; }
    .epoch-pop input[readonly] { opacity: 0.6; }
    .epoch-pop .units { display: grid; grid-template-columns: 4ch 28px 1fr 28px; gap: 4px 6px; align-items: center; }
    .epoch-pop .units .head { grid-column: 1 / -1; }
    .epoch-pop .units .sh-cell { height: 26px; display: grid; place-items: center; }
    .epoch-pop .units input { text-align: right; }
    .history-pop { max-height: 60vh; overflow-y: auto; }
    .history-pop .change { all: unset; display: grid; grid-template-columns: 6ch 1fr; gap: 8px; width: 100%; padding: 4px 0; border-bottom: 1px solid var(--hair); cursor: pointer; box-sizing: border-box; }
    .history-pop .change:hover .what, .history-pop .change:focus-visible .what { color: var(--accent-ink); }
    .history-pop .change span { display: inline; }
    .history-pop .change .line { display: block; }
    .history-pop .values { margin-left: 8px; color: var(--ink-dim); font-variant-numeric: tabular-nums; }
    .history-pop .none { margin: 2px 0; color: var(--ink-dim); }
    .log-spin { position: absolute; inset: 3px; border-radius: 50%; border: 1.5px solid transparent; border-top-color: var(--accent); border-right-color: var(--accent); pointer-events: none; animation: log-turn 1s linear infinite; }
    .log-dot { position: absolute; top: 4px; right: 4px; width: 7px; height: 7px; border-radius: 50%; background: var(--bad); box-shadow: 0 0 0 1.5px var(--surface-raised); pointer-events: none; }
    .log-dot.ok { background: var(--ok); }
    @keyframes log-turn { to { transform: rotate(360deg); } }
    @media (prefers-reduced-motion: reduce) { .log-spin { animation: none; } }
    .log-pop { position: absolute; top: calc(100% + 8px); right: 0; z-index: 30; width: 340px; padding: 10px 12px; border-radius: 6px; background: var(--surface-raised); box-shadow: var(--shadow-float), inset 0 0 0 1px var(--hair); font-size: 12px; color: var(--ink); text-align: left; }
    .log-pop .row { display: grid; grid-template-columns: 6ch 1fr; gap: 8px; padding: 4px 0; border-bottom: 1px solid var(--hair); }
    .log-pop .at { font-family: var(--font-micro); font-size: 10px; color: var(--ink-faint); }
    .log-pop .bad { color: var(--bad); }
    .log-pop .all { all: unset; display: block; margin-top: 8px; font-family: var(--font-micro); font-size: 10px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent-ink); cursor: pointer; }
    :host { display: block; position: relative; z-index: 50; }
    .top { app-region: drag; padding-right: max(8px, calc(100vw - env(titlebar-area-x, 0px) - env(titlebar-area-width, 100vw))); }
    .top button, .top .sh-menu, .top .log-pop, .top .log-pop *, .top .log-spin, .top .log-dot, .top a { app-region: no-drag; }
    .group { display: flex; gap: 14px; align-items: flex-start; }
    .group > .body-wrap:first-child:not(:last-child) .label { right: 0; }
    .group > .body-wrap:last-child:not(:first-child) .label { left: 0; }
    .top .sh-bodies { app-region: no-drag; }
    .sh-bodies { align-items: center; gap: 30px; }
    @media (max-width: 1023px) {
      .top { padding-right: 0; padding-top: max(18px, calc(env(titlebar-area-height, 0px) + 2px)); border-image: linear-gradient(to top, var(--hair) var(--hairline), var(--surface) var(--hairline)) fill 0 / / 0 100vmax; }
    }
    .add-body { all: unset; width: 18px; height: 18px; display: grid; place-items: center; color: var(--ink-dim); border: var(--hairline) dashed var(--hair-strong); border-radius: 50%; cursor: pointer; opacity: 0.35; }
    .add-body:hover { opacity: 1; color: var(--accent-ink); border-color: var(--accent); }
    .picto { display: contents; }
    .unsaved { color: var(--warn); margin-left: 8px; }
    @media (max-width: 599px) {
      .unsaved { position: absolute; top: calc(100% + 3px); left: 0; margin: 0; }
    }
    .sh-chooser:disabled { cursor: default; opacity: 0.4; }
    .sh-menu button[aria-checked="true"] { color: var(--accent-ink); }
    .about { margin: 4px 10px; }
    .sh-menu button:disabled { opacity: 0.4; cursor: default; }
    .new-line { display: flex; align-items: center; gap: 10px; text-transform: none; letter-spacing: 0.04em; }
    .pill { font-size: 15px; }
    .bodies-anchor { position: relative; justify-self: center; min-width: 0; max-width: 100%; }
    .bodies-pick { box-sizing: border-box; max-width: min(172px, 100%); }
    .bodies-pick::after { flex: none; }
    .picked { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .bodies-anchor .sh-menu { top: calc(100% + 10px); left: 0; min-width: 200px; }
    .closing { display: grid; gap: 8px; padding: 6px 10px 8px; }
    .closing p { margin: 0; color: var(--warn); }
    .closing .actions { display: flex; gap: 6px; }
    .body-item { justify-content: flex-start; align-items: center; gap: 10px; }
    .body-item.moon { padding-left: 30px; }
    .body-item .sh-body { min-width: 18px; }
    .sh-body.belt .disc { background: none; border: 1.5px dashed var(--ink); }
    .sh-body.belt[aria-pressed="true"] .disc { border-color: var(--accent); }
  `,
})
export class TopEdge {
  protected readonly world = inject(WorldState);
  protected readonly project = inject(ProjectState);
  protected readonly sheets = inject(SheetState);
  protected readonly viewport = inject(ViewportState);
  private readonly router = inject(Router);
  private readonly host = inject(ElementRef<HTMLElement>);
  protected readonly bridge = desktop;
  protected readonly lenses = SYSTEM_LENSES;
  protected readonly hoveredMorph = signal<string | null>(null);
  protected readonly closing = signal(false);
  protected readonly menu = signal<"main" | "chooser" | "bodies" | "lenses" | "log" | "history" | "epoch" | "snapshot" | null>(null);
  protected readonly jobs = inject(JobState);
  protected readonly log = inject(LogState);
  protected readonly latestNotes = computed(() => this.log.entries().filter((e) => e.weight !== "build").slice(-LATEST_NOTES));
  protected readonly changes = computed(() =>
    this.world.history().map((change) => {
      return {
        id: change.id,
        at: change.at,
        fields: [change, ...change.carried].flatMap(({ entityId, before, after }) => {
          const name = this.world.draftEntity(entityId)?.["name"];
          const body = typeof name === "string" && name ? name : entityId;
          return Object.keys(after).map((key) => ({ body, name: labelOf(key), before: withUnit(before[key]), after: withUnit(after[key]) }));
        }),
      };
    }).reverse(),
  );
  protected readonly placing = signal<Placement | null>(null);
  protected readonly placeTypes = computed((): [string, string][] => [
    ["Planet", "Planet"],
    ...(this.planets().length ? [["Moon", "Moon"] as [string, string]] : []),
    ...(this.beltPossible() ? [["AsteroidBelt", "Asteroid belt"] as [string, string]] : []),
  ]);
  protected readonly beltPossible = computed(() => {
    const star = this.star();
    return !!star && isQuantity(star["asteroid_belt"]) && !this.objects().some((o) => o.kind === "belt");
  });
  protected readonly planetChoices = computed(() => this.planets().map((planet): [string, string] => [planet.entity.id, planet.name]));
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
      log: trust.bypassSecurityTrustHtml(MODE_GLYPH.log),
      build: trust.bypassSecurityTrustHtml(MODE_GLYPH.build),
      export: trust.bypassSecurityTrustHtml(MODE_GLYPH.export),
      import: trust.bypassSecurityTrustHtml(MODE_GLYPH.import),
      history: trust.bypassSecurityTrustHtml(MODE_GLYPH.history),
      copy: trust.bypassSecurityTrustHtml(COPY_GLYPH),
      picto: Object.fromEntries(Object.entries(PICTO).map(([k, v]) => [k, trust.bypassSecurityTrustHtml(v)])),
    };
  })();

  protected readonly mode = computed(() => (this.url().startsWith("/phi") ? "phi" : "sigma"));
  protected readonly bodyId = computed(() => /^\/(?:sigma|phi)\/(?!lens\/)([^/]+)/.exec(this.url())?.[1] ?? null);
  protected readonly lensId = computed(() => /^\/sigma\/lens\/([^/]+)/.exec(this.url())?.[1] ?? null);
  private readonly lastLensId = signal(lastLens());
  protected readonly shownLens = computed(() => this.lenses.find((lens) => lens.id === (this.lensId() ?? this.lastLensId())) ?? this.lenses[0]);
  protected readonly star = this.world.activeStar;
  private readonly watch = inject(WatchState);
  protected readonly age = computed(() => {
    const star = this.star();
    if (!star) return null;
    const age = (this.world.draftEntity(star.id) ?? star)["current_age"];
    const gyr = isQuantity(age) && typeof age.value === "number" && age.unit === "Gyr" ? age.value : null;
    return { age: gyr === null ? "—" : formatNumber(gyr, 4), newest: newestSnapshot(this.watch.fingerprint(), this.world.entities(), star.id) };
  });
  protected readonly ageLocked = ageLocked;
  protected readonly formatSnapshotId = formatSnapshotId;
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
  protected readonly chosenBody = computed(() => this.objects().find((o) => o.entity.id === this.bodyId()));

  protected placeType(type: string): void {
    const star = this.star();
    if (type === "Planet" && star) this.placing.set({ label: "", type, parent: star.id, parentType: "Star" });
    const planet = this.planets().find((o) => o.entity.id === this.bodyId()) ?? this.planets()[0];
    if (type === "Moon" && planet) this.placing.set({ label: "", type, parent: planet.entity.id, parentType: "Planet" });
    if (type === "AsteroidBelt" && star) this.placing.set({ label: "", type, parent: star.id, parentType: "Star" });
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
    this.host.nativeElement.addEventListener("click", (event: MouseEvent) => this.closePages(event), true);
    const subscription = this.router.events.subscribe((event) => {
      if (!(event instanceof NavigationEnd)) return;
      this.url.set(event.urlAfterRedirects);
      if (event.urlAfterRedirects.startsWith("/sigma")) this.lastSigma = event.urlAfterRedirects;
      if (event.urlAfterRedirects.startsWith("/phi/") && this.project.created()) this.lastPhi = event.urlAfterRedirects;
      this.menu.set(null);
    });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
    effect(() => {
      const lens = this.lensId();
      if (!lens) return;
      rememberLens(lens);
      this.lastLensId.set(lens);
    });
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
    const mapped = stellarObjects(this.world.entities(), star.id).find((o) => o.kind === "planet" || o.kind === "moon");
    if (mapped) this.pick(mapped);
  }

  protected addBody(): void {
    this.menu.set(null);
    this.placing.set(this.placements()[0] ?? null);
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

  protected rowSize(o: StellarObject): number {
    return 2 * SIZES[o.kind];
  }

  protected readonly copied = signal(false);

  protected absolute(folder: string): string {
    const root = this.project.info()?.path ?? "";
    const separator = root.includes("\\") ? "\\" : "/";
    return root ? root + separator + folder.replaceAll(/[\\/]/g, separator) : folder;
  }

  protected openFolder(folder: string): void {
    desktop!.openInProject(folder).then((error) => error && this.world.failure.set(new Error(error)));
  }

  protected copyPath(folder: string): void {
    navigator.clipboard.writeText(this.absolute(folder)).then(
      () => {
        this.copied.set(true);
        setTimeout(() => this.copied.set(false), COPIED_MS);
      },
      (error: Error) => this.world.failure.set(error),
    );
  }

  private readonly time = inject(TimeState);
  protected readonly UNITS = UNITS;
  protected readonly calendar = computed(() => {
    const chosen = this.chosenBody();
    const planetId = chosen?.kind === "planet" ? chosen.entity.id : chosen?.kind === "moon" ? String(chosen.entity["parent_planet"]) : this.planets()[0]?.entity.id;
    return calendarOf(this.world.byId().get(planetId ?? ""), this.world.entities());
  });
  protected readonly offset = computed(() => offsetOf(this.time.moment(), this.time.epoch(), this.calendar()));
  protected readonly offsetText = computed(() => formatOffset(this.offset()));
  protected readonly epochGa = computed(() => String(Number((toYears(this.time.epoch()) / 1e9).toPrecision(10))));

  protected unitTip(unit: Unit): string {
    const days = (this.calendar().year / this.calendar().day).toFixed(2);
    const named: Partial<Record<Unit, string>> = {
      Ga: "a billion years",
      Ma: "a million years",
      ka: "a thousand years",
      a: `the planet's year, ${days} of its days`,
      d: `the planet's day, ${(this.calendar().day / 3600).toFixed(2)} h`,
    };
    return named[unit] ?? unit;
  }

  protected stepUnit(unit: Unit, by: number): void {
    const star = this.star();
    if (star) this.time.setMoment(star.id, step(this.time.moment(), unit, by, this.calendar()));
  }

  protected setPart(unit: Unit, field: HTMLInputElement): void {
    const text = field.value;
    const [star, value] = [this.star(), Number(text.trim().replace(",", "."))];
    if (!star) return;
    if (text.trim() === "" || !Number.isFinite(value) || value < 0) return this.world.failure.set(new Error(`${unit}: "${text}" is not a number of 0 or more`));
    const offset = this.offset();
    this.time.setMoment(star.id, momentOf(this.time.epoch(), { ...offset, parts: { ...offset.parts, [unit]: value } }, this.calendar()));
    field.value = String(this.offset().parts[unit]);
  }

  protected setEpoch(text: string): void {
    const [star, value] = [this.star(), Number(text.trim().replace(",", "."))];
    if (!star) return;
    if (text.trim() === "" || !Number.isFinite(value) || value < 0) return this.world.failure.set(new Error(`epoch: "${text}" is not a number of 0 or more`));
    this.time.setEpoch(star.id, fromYears(value * 1e9));
  }

  protected epochToMoment(): void {
    const star = this.star();
    if (star) this.time.setEpoch(star.id, this.time.moment());
  }

  protected momentToAge(): void {
    const star = this.star();
    if (star) this.time.setMoment(star.id, this.time.ageOf(star.id));
  }

  protected setAge(text: string): void {
    const [star, value] = [this.star(), Number(text.trim().replace(",", "."))];
    if (!star) return;
    if (text.trim() === "" || !Number.isFinite(value)) return this.world.failure.set(new Error(`age: "${text}" is not a number`));
    this.world.edit(star.id, { current_age: { value, unit: "Gyr" } });
  }

  protected toggle(menu: "main" | "chooser" | "bodies" | "lenses" | "log" | "history" | "epoch" | "snapshot"): void {
    if (menu === "log") this.log.seen();
    this.closing.set(false);
    this.menu.update((open) => (open === menu ? null : menu));
  }

  private closePages(event: MouseEvent): void {
    const button = (event.target as Element).closest(".top button");
    if (!button || button.matches(".sh-logo, .sh-chooser, .epoch, .snap, .snapshot-pop button, .more, [aria-label=Log], [aria-label=History], .history-pop button")) return;
    if (!button.matches("[aria-label=Docs], [aria-label=Export], [aria-label='Map Import'], [aria-label=Build]")) this.sheets.open.set(null);
    this.placing.set(null);
  }

  protected closeMenus(event: MouseEvent): void {
    if (!(event.target as Element).closest(".menu-anchor, .chooser-anchor, .bodies-anchor, .lens-anchor, .log-anchor, .history-anchor, .epoch-anchor")) this.menu.set(null);
  }

  protected undo(): void {
    this.menu.set(null);
    this.world.undo();
  }

  protected redo(): void {
    this.menu.set(null);
    this.world.redo();
  }

  protected async saveAndClose(): Promise<boolean> {
    await this.project.save();
    if (this.project.dirty()) throw new Error("world.yml was not saved: it changed on disk; resolve that first");
    return this.project.close();
  }

  protected act(action: Promise<unknown>): void {
    this.menu.set(null);
    action.catch((error: Error) => this.world.failure.set(error));
  }

  protected go(commands: string[]): void {
    this.router.navigate(commands);
  }

  protected sheet(kind: "project" | "log" | "settings" | "export" | "import" | "build"): void {
    this.menu.set(null);
    if (kind === "build") this.log.outcomeSeen();
    this.sheets.open.set(kind);
  }

  protected setTheme(theme: string): void {
    this.theme.set(theme);
    applyTheme(theme);
  }

  protected pick(o: StellarObject): void {
    if (this.mode() === "phi") {
      if (o.kind === "planet" || o.kind === "moon") this.router.navigate(["/phi", o.entity.id, /^\/phi\/[^/]+\/([^/]+)/.exec(this.url())?.[1] ?? "terrain"]);
      return;
    }
    const morph = /^\/sigma\/[^/]+\/([^/]+)/.exec(this.url())?.[1] ?? "foundation";
    this.router.navigate(["/sigma", o.entity.id, o.morphs.some((m) => m.key === morph) ? morph : "foundation"]);
  }

  protected pickBody(o: StellarObject): void {
    this.menu.set(null);
    this.pick(o);
  }

  protected toSigma(): void {
    const first = this.objects()[0];
    this.router.navigateByUrl(this.lastSigma || (first ? `/sigma/${first.entity.id}/foundation` : "/sigma"));
  }

  protected toPhi(): void {
    if (this.lastPhi) return void this.router.navigateByUrl(this.lastPhi);
    const chosen = this.chosenBody();
    const planet = chosen?.kind === "planet" ? chosen : this.planets()[0];
    this.router.navigateByUrl(planet ? `/phi/${planet.entity.id}/tectonics` : "/phi");
  }

  protected placed(created: boolean): void {
    this.placing.set(null);
    if (!created) return;
    const made = this.world.draftEntity(this.world.selectedId() ?? "");
    if (made && ["Star", "Planet", "Moon", "AsteroidBelt"].includes(made.type)) this.router.navigate(["/sigma", made.id, "foundation"]);
  }

  protected openMorph(o: StellarObject, morph: string): void {
    this.router.navigate(["/sigma", o.entity.id, morph]);
  }
}

function withUnit(value: EntityValue | undefined): string {
  const unit = unitOf(value);
  return unit ? `${formatValue(value)} ${unit}` : formatValue(value);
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
  desktop?.setTitleBar(style.getPropertyValue("--titlebar").trim(), style.getPropertyValue("--ink").trim());
}
